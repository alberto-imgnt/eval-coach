"""The local diagnostic log: format, rotation, redaction, injection and an unwritable folder."""
from __future__ import annotations

import contextlib
import io
import json
import logging
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401 - puts app/ on the path

from eval_coach import diaglog

log = logging.getLogger("eval_coach.test")


class DiaglogTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)
        self.addCleanup(diaglog.close)
        self.path = diaglog.setup(self.home)

    def records(self, path=None):
        text = (path or self.path).read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines()]

    def test_each_event_is_one_json_line_with_the_fields(self):
        diaglog.event(log, "step.started", step="cold", n=2)
        [rec] = self.records()
        self.assertEqual(self.path, self.home / "logs" / "eval-coach.log")
        for key in ("ts", "level", "event", "msg", "run_id", "attrs"):
            self.assertIn(key, rec)
        self.assertTrue(rec["ts"].endswith("Z"))
        self.assertEqual(rec["event"], "step.started")
        self.assertEqual(rec["attrs"], {"step": "cold", "n": 2})
        self.assertNotIn("request_id", rec)

    def test_request_id_is_recorded_while_set(self):
        rid = diaglog.new_request_id()
        self.addCleanup(diaglog.clear_request_id)
        diaglog.event(log, "x")
        self.assertEqual(self.records()[0]["request_id"], rid)

    def test_secrets_are_redacted(self):
        diaglog.add_secret("tok-ABCDEFGHIJKLMNOP")
        profile = str(Path.home())
        diaglog.event(log, "e", level=logging.WARNING,
                      text=f"bad tok-ABCDEFGHIJKLMNOP at {profile}\\x me@example.com "
                           "http://h/?t=abc123 Bearer abc.def ghp_abcdefghijklmnop1234")
        text = self.path.read_text(encoding="utf-8")
        for leaked in ("tok-ABCDEFGHIJKLMNOP", "me@example.com", "abc123", "abc.def", "ghp_abcdefghijklmnop1234"):
            self.assertNotIn(leaked, text)
        self.assertNotIn(profile.replace("\\", "\\\\"), text)
        self.assertIn("[redacted]", text)
        self.assertIn("~", text)

    def test_a_newline_cannot_forge_a_record(self):
        forged = '{"event":"forged"}'
        diaglog.event(log, "e", text="a\n" + forged + "\r\x1b[0m")
        self.assertEqual(len(self.path.read_text(encoding="utf-8").splitlines()), 1)
        [rec] = self.records()
        self.assertEqual(rec["event"], "e")
        self.assertNotIn("\n", rec["attrs"]["text"])

    def test_exceptions_carry_type_redacted_message_and_traceback(self):
        try:
            raise ValueError("boom for me@example.com")
        except ValueError as exc:
            diaglog.failure(log, "thing.failed", exc, step="s")
        [rec] = self.records()
        self.assertTrue(rec["attrs"]["exception"].startswith("ValueError: boom"))
        self.assertNotIn("me@example.com", json.dumps(rec))
        self.assertTrue(rec["attrs"]["traceback"])

    def test_long_values_are_capped(self):
        diaglog.event(log, "e", text="x" * 5000)
        self.assertLess(len(self.records()[0]["attrs"]["text"]), 600)

    def test_rotation_keeps_five_files(self):
        diaglog.close()
        self.path = diaglog.setup(self.home, max_bytes=2000)
        for i in range(400):
            diaglog.event(log, "fill", i=i, pad="p" * 40)
        names = sorted(p.name for p in (self.home / "logs").iterdir())
        self.assertEqual(names, ["eval-coach.log", "eval-coach.log.1", "eval-coach.log.2",
                                 "eval-coach.log.3", "eval-coach.log.4"])
        for rec in self.records(self.home / "logs" / "eval-coach.log.1"):
            self.assertEqual(rec["event"], "fill")

    def test_an_unwritable_folder_is_not_an_error(self):
        diaglog.close()
        blocker = self.home / "file"
        blocker.write_text("x", encoding="utf-8")
        self.assertIsNone(diaglog.setup(blocker))  # <file>/logs cannot be created
        diaglog.event(log, "still.fine")
        diaglog.failure(log, "also.fine", ValueError("x"))
        with mock.patch.object(Path, "mkdir", side_effect=PermissionError("no")):
            self.assertIsNone(diaglog.setup(self.home / "other"))
        diaglog.event(log, "still.fine")

    def test_start_and_stop_are_recorded_with_the_home_masked(self):
        from eval_coach import __main__ as entry
        from eval_coach.server import AppServer
        diaglog.close()
        home = self.home / "app-home"
        with mock.patch.object(AppServer, "serve_forever", side_effect=KeyboardInterrupt), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(entry.main(["--home", str(home), "--no-browser", "--port", "0"]), 0)
        recs = self.records(home / "logs" / "eval-coach.log")
        self.assertEqual([r["event"] for r in recs], ["app.start", "app.stop"])
        facts = recs[0]["attrs"]
        for key in ("version", "os", "python", "home", "port"):
            self.assertIn(key, facts)
        profile = str(Path.home())
        if str(home).lower().startswith(profile.lower()):
            self.assertTrue(facts["home"].startswith("~"))
        self.assertNotIn(profile.lower(), json.dumps(recs).lower().replace("\\\\", "\\"))

    def test_ai_window_start_and_exit_share_a_window_id_and_hold_no_output(self):
        from helpers import FakePty, wait_until
        from eval_coach.terminal import TerminalManager
        FakePty.created = []
        manager = TerminalManager(pty_factory=FakePty, argv_parser=lambda c, env=None: c.split(),
                                  command_checker=lambda c, env=None: None)
        manager.start("mytool --flag", str(self.home), "label", owner="cold")
        FakePty.created[0].feed(b"SECRET TERMINAL TEXT")
        FakePty.created[0].finish(7)
        wait_until(lambda: not manager.running)
        recs = {r["event"]: r for r in self.records()}
        start, end = recs["ai_window.start"], recs["ai_window.exit"]
        self.assertEqual(start["attrs"]["window"], end["attrs"]["window"])
        self.assertEqual((end["attrs"]["program"], end["attrs"]["owner"], end["attrs"]["exit_code"]),
                         ("mytool", "cold", 7))
        self.assertNotIn("SECRET TERMINAL TEXT", self.path.read_text(encoding="utf-8"))

    def test_uncaught_thread_errors_are_written(self):
        import threading

        def boom():
            raise RuntimeError("thread died")
        with contextlib.redirect_stderr(io.StringIO()):
            t = threading.Thread(target=boom)
            t.start()
            t.join()
        events = [r["event"] for r in self.records()]
        self.assertIn("uncaught.thread", events)


if __name__ == "__main__":
    unittest.main()
