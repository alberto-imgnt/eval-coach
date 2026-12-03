"""Privacy guard: what a participant writes, and the answer key, never reach the diagnostic log."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

import helpers  # noqa: F401 - puts app/ on the path
from test_engine_gates import EngineCase, KEY_SENTINEL

from eval_coach import diaglog

PROMPT_SENTINEL = "SENTINEL-PROMPT-TEXT-7f3a"
CASES_SENTINEL = "SENTINEL-TEST-CASES-TEXT-91bc"
ANSWER_SENTINEL = "SENTINEL-PREDICTION-ANSWER-55de"


class SentinelWalk(EngineCase):
    PREDICT = dict(EngineCase.PREDICT, answers={"wrong": ANSWER_SENTINEL, "catches": ANSWER_SENTINEL,
                                                "worst_guess": ANSWER_SENTINEL})

    def setUp(self):
        super().setUp()
        self.log_path = diaglog.setup(self.home)
        self.addCleanup(diaglog.close)

    def do_generate(self, model=None):
        with (self.paths.project / "prompt-v0.md").open("a", encoding="utf-8") as handle:
            handle.write(f"\n{PROMPT_SENTINEL}\n")
        with (self.paths.project / "test-cases.md").open("a", encoding="utf-8") as handle:
            handle.write(f"\n{CASES_SENTINEL}\n")
        super().do_generate(model)

    def test_nothing_the_participant_wrote_is_in_any_log_file(self):
        self.to_step("fix")
        self.assertTrue(self.paths.sealed_key.is_file())
        self.engine.reset_progress(True)
        diaglog.close()

        files = [p for p in (self.home / "logs").rglob("*") if p.is_file()]
        self.assertTrue(files)
        text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in files)
        events = {json.loads(line)["event"] for line in text.splitlines()}
        self.assertTrue({"step.done", "checker.run", "app.reset"} <= events, events)

        profile = str(Path.home())
        lowered = text.lower()
        for secret in (PROMPT_SENTINEL, CASES_SENTINEL, ANSWER_SENTINEL, KEY_SENTINEL, "sentinel-"):
            self.assertNotIn(secret.lower(), lowered)
        for variant in (profile, profile.replace("\\", "\\\\"), profile.replace("\\", "/")):
            self.assertNotIn(variant.lower(), lowered)


if __name__ == "__main__":
    unittest.main()
