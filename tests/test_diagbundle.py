"""The support bundle: fixed contents, a manifest, no participant work, and the command-line fallback."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401 - puts app/ on the path
import test_diaglog_sentinel as sentinel
from test_diaglog_sentinel import ANSWER_SENTINEL, CASES_SENTINEL, PROMPT_SENTINEL
from test_engine_gates import KEY_SENTINEL

from eval_coach import __main__ as entry
from eval_coach import diagbundle, diaglog


class BundleCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="eval-coach-bundle-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "home"
        self.addCleanup(diaglog.close)
        diaglog.setup(self.home)
        diaglog.event(diaglog.get_logger("eval_coach.test"), "app.start", version="x")
        self.out = self.tmp / "out"

    def names(self, path):
        with zipfile.ZipFile(path) as archive:
            return archive.namelist()


class Contents(BundleCase):
    def test_only_the_fixed_files_go_in_and_the_manifest_names_each(self):
        (self.home / "project").mkdir()
        (self.home / "project" / "prompt-v0.md").write_text(PROMPT_SENTINEL, encoding="utf-8")
        (self.home / "progress.json").write_text(ANSWER_SENTINEL, encoding="utf-8")
        (self.home / "logs" / "notes.txt").write_text("not a log", encoding="utf-8")
        path = diagbundle.export(self.home, {"tool": "claude", "steps": {"part-3": [("inputs", "active")]}},
                                 folder=self.out)
        names = self.names(path)
        self.assertEqual(names, ["environment.json", "steps-summary.json", "logs/eval-coach.log", "MANIFEST.txt"])
        with zipfile.ZipFile(path) as archive:
            manifest = archive.read("MANIFEST.txt").decode("utf-8")
            env = json.loads(archive.read("environment.json"))
            steps = json.loads(archive.read("steps-summary.json"))
        for name in names[:-1]:
            self.assertIn(name, manifest)
        self.assertEqual(env["tool"], "claude")
        self.assertEqual(steps, {"part-3": [{"id": "inputs", "status": "active"}]})
        self.assertNotIn(str(Path.home()), json.dumps(env))

    def test_an_unknown_status_is_not_copied(self):
        steps = diagbundle._steps_summary({"p": [("a", "SENTINEL words")]})
        self.assertEqual(steps, {"p": [{"id": "a", "status": "unknown"}]})

    def test_an_existing_file_is_never_overwritten(self):
        when = datetime(2026, 1, 2, 3, 4, 5)
        first = diagbundle.export(self.home, folder=self.out, now=when)
        first.write_bytes(b"keep me")
        second = diagbundle.export(self.home, folder=self.out, now=when)
        self.assertNotEqual(first, second)
        self.assertEqual(first.read_bytes(), b"keep me")

    def test_preview_matches_what_is_saved(self):
        preview = diagbundle.preview(self.home)
        path = diagbundle.export(self.home, folder=self.out)
        with zipfile.ZipFile(path) as archive:
            sizes = {i.filename: i.file_size for i in archive.infolist()}
        self.assertEqual({f["name"]: f["size"] for f in preview["files"]}, sizes)

    def test_tokens_in_a_log_are_removed_even_if_written_earlier(self):
        (self.home / "logs" / "eval-coach.log.1").write_text("url http://h/?t=SECRETVALUE99 end\n", encoding="utf-8")
        path = diagbundle.export(self.home, folder=self.out)
        with zipfile.ZipFile(path) as archive:
            text = b"".join(archive.read(n) for n in archive.namelist()).decode("utf-8")
        self.assertNotIn("SECRETVALUE99", text)

    def test_detail_choice_round_trips(self):
        self.assertEqual(diagbundle.load_detail(self.home), "normal")
        diagbundle.save_detail(self.home, "detailed")
        self.assertEqual(diagbundle.load_detail(self.home), "detailed")
        diagbundle.save_detail(self.home, "normal")
        self.assertEqual(diagbundle.load_detail(self.home), "normal")


class CommandLine(BundleCase):
    def test_diagnostics_flag_works_with_an_empty_home_and_prints_the_path(self):
        empty = self.tmp / "empty-home"
        out = io.StringIO()
        with mock.patch("eval_coach.diagbundle.save_folder", return_value=self.out), \
                mock.patch("eval_coach.__main__.AppServer") as server, contextlib.redirect_stdout(out):
            code = entry.main(["--diagnostics", "--home", str(empty)])
        self.assertEqual(code, 0)
        server.assert_not_called()
        [saved] = list(self.out.glob("eval-coach-diagnostics-*.zip"))
        self.assertIn(str(saved), out.getvalue())
        self.assertEqual(self.names(saved)[0], "environment.json")
        self.assertEqual(self.names(saved)[-1], "MANIFEST.txt")


class ParticipantWork(sentinel.SentinelWalk):
    def test_nothing_the_participant_wrote_is_in_the_zip(self):
        self.to_step("fix")
        self.assertTrue(self.paths.sealed_key.is_file())
        path = diagbundle.export(self.home, self.engine.diagnostics_facts(), folder=self.home.parent / "bundle-out")
        with zipfile.ZipFile(path) as archive:
            text = "\n".join(archive.read(n).decode("utf-8", "replace") for n in archive.namelist()).lower()
            names = archive.namelist()
        for secret in (PROMPT_SENTINEL, CASES_SENTINEL, ANSWER_SENTINEL, KEY_SENTINEL, "sentinel-"):
            self.assertNotIn(secret.lower(), text)
        self.assertNotIn("answer-key", " ".join(names))
        steps = json.loads(zipfile.ZipFile(path).read("steps-summary.json"))
        self.assertTrue(steps)


if __name__ == "__main__":
    unittest.main()
