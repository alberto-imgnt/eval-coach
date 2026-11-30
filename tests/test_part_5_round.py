"""Part 5's audit round (OpenSpec change part-5-course, task 1.3): the cut, its prediction, its score, the decision and
the log check, on top of Part 4's attempt engine and the stand-in files. No AI is called."""
from __future__ import annotations

import json

from test_part_4_attempts import Base, C5_NOT_CHECKED, DROP_C6, HYPOTHESIS, SAMPLE, log_entry
from eval_coach import audit, state as store
from eval_coach.audit_round import AuditRound

PREDICTION = "Removing the second greeting will leave every rule at five of five."


class RoundBase(Base):
    def setUp(self):
        super().setUp()
        self.part4 = self.attempts
        self.round = self.make_round()

    def make_round(self, skipped=False):
        return AuditRound(self.paths, self.progress, self.save, self.part4, track=self.track, runtime=self.runtime,
                          model=lambda: "sonnet", skipped=lambda: skipped)

    def keep_part_4(self, n_sources=(1, 1, 1, 1, 1)):
        n, _ = self.run_attempt(sources=n_sources, decide="keep")
        self.write_log(self.log_for((n, "kept")))
        return n

    def begin(self):
        self.keep_part_4()
        self.round.choose_start("own")

    def cut_answers(self, n, sources=(1, 1, 1, 1, 1)):
        ap = self.paths.part5_attempt(n)
        for i, source in enumerate(sources, start=1):
            ap.run_file(i).write_text(SAMPLE[source], encoding="utf-8")

    def run_cut(self, sources=(1, 1, 1, 1, 1), prediction=PREDICTION, decide=None):
        n = self.round.start()["n"]
        self.round.save_hypothesis(n, prediction)
        self.cut_answers(n, sources)
        view = self.round.score(n)
        if decide:
            view = self.round.decide(n, decide)
        return n, view

    def manifest5(self):
        return self.progress["parts"]["part-5"]["attempts"]

    def cut_summary(self, n):
        return store.read_json(self.paths.part5_attempt(n).results)

    def log_with_cut(self, n, decision, prediction=PREDICTION, tweak=None):
        entry = log_entry(self.cut_summary(n), self.manifest5()[n - 1]["log_entry"], decision, prediction, tweak)
        self.write_log(self.log_for((1, "kept")) + "\n" + entry)

    def outside_part_5(self):
        return {str(p.relative_to(self.proj)): p.read_bytes() for p in sorted(self.proj.rglob("*"))
                if p.is_file() and "part-5" not in p.relative_to(self.proj).parts
                and p.name != "iteration-log.md"}

    def code(self, call, *args, **kwargs):
        return super().code(call, *args, **kwargs)


class Start(RoundBase):
    def test_the_audit_starts_from_the_kept_version_and_leaves_part_4_alone(self):
        self.keep_part_4()
        before = self.outside_part_5()
        self.round.choose_start("own")
        view = self.round.start()
        cut = self.paths.part5_attempt(1)
        self.assertEqual((view["n"], view["parent"], view["decision"]), (1, 0, "pending"))
        self.assertEqual(cut.project, self.proj / "part-5" / "attempts" / "1")
        self.assertEqual(cut.prompt.read_bytes(), self.paths.attempt(1).prompt.read_bytes())
        self.assertEqual(cut.test_cases.read_bytes(), self.paths.attempt(1).test_cases.read_bytes())
        self.assertEqual(cut.check_py.read_bytes(), self.paths.attempt(1).check_py.read_bytes())
        self.assertEqual(self.outside_part_5(), before)
        self.assertEqual(len(self.part4.manifest()), 1)

    def test_the_cut_continues_the_log_after_part_4s_last_entry(self):
        self.keep_part_4()
        self.round.choose_start("own")
        self.round.start()
        self.assertEqual(self.manifest5()[0]["log_entry"], 2)
        self.assertEqual(self.progress["parts"]["part-5"]["origin"], {"kept": 1, "log_entry": 1, "log_top": 1})

    def test_the_audit_starts_from_the_kept_attempt_not_the_latest(self):
        self.keep_part_4()
        self.paths.attempt(1).prompt.write_text("kept prompt\n", encoding="utf-8")
        self.run_attempt(sources=(4, 4, 4, 4, 4), decide="undo")
        self.write_log(self.log_for((1, "kept"), (2, "undone")))
        self.paths.attempt(1).prompt.write_text("Write the Northwind update.\n", encoding="utf-8")
        self.round.choose_start("own")
        self.assertEqual(self.progress["parts"]["part-5"]["origin"]["kept"], 1)
        self.assertEqual(self.progress["parts"]["part-5"]["origin"]["log_top"], 2)
        self.round.start()
        self.assertEqual(self.manifest5()[0]["log_entry"], 3)

    def test_a_start_from_iteration_zero_when_part_4_kept_nothing(self):
        self.write_log(self.log_for())
        self.round.choose_start("own")
        view = self.round.start()
        self.assertEqual(self.paths.part5_attempt(1).prompt.read_bytes(), (self.proj / "prompt-v0.md").read_bytes())
        self.assertEqual(self.manifest5()[0]["log_entry"], 1)
        self.assertEqual(view["start_rules"][0]["id"], "C1")

    def test_a_refused_gate_stops_the_start_names_the_reason_and_writes_nothing(self):
        self.keep_part_4()
        self.paths.attempt(1).prompt.write_text("changed after scoring\n", encoding="utf-8")
        before = self.outside_part_5()
        error = self.code(self.round.choose_start, "own")
        self.assertEqual(error.code, "evidence_refused")
        self.assertIn("prompt of your kept version was changed", error.message)
        self.assertIn("Nothing in your project was changed", error.message)
        self.assertFalse(self.paths.part5.exists())
        self.assertEqual(self.outside_part_5(), before)
        self.assertEqual(self.round.manifest(), [])

    def test_a_skipped_part_4_is_refused_for_the_own_path(self):
        self.write_log(self.log_for())
        round_ = self.make_round(skipped=True)
        self.assertEqual(self.code(round_.choose_start, "own").code, "evidence_refused")
        self.assertEqual(round_.start_check()["codes"], ["part_4_skipped"])

    def test_a_cut_cannot_start_before_a_starting_point_is_chosen(self):
        self.write_log(self.log_for())
        self.assertEqual(self.code(self.round.start).code, "no_baseline")

    def test_the_starting_point_is_fixed_once_the_cut_exists(self):
        self.begin()
        self.round.start()
        self.round.choose_start("own")  # the same choice again is harmless
        self.assertEqual(self.code(self.round.choose_start, "practice").code, "start_fixed")
        self.assertEqual(self.code(self.round.choose_start, "nonsense").code, "bad_start")

    def test_an_existing_cut_file_is_never_overwritten(self):
        self.begin()
        cut = self.paths.part5_attempt(1)
        cut.project.mkdir(parents=True)
        cut.prompt.write_text("mine\n", encoding="utf-8")
        self.round.start()
        self.assertEqual(cut.prompt.read_text(encoding="utf-8"), "mine\n")


class Prediction(RoundBase):
    def test_scoring_needs_a_saved_prediction_first(self):
        self.begin()
        n = self.round.start()["n"]
        self.cut_answers(n)
        error = self.code(self.round.score, n)
        self.assertEqual(error.code, "hypothesis_needed")
        self.assertIn("prediction", error.message)
        self.assertIsNone(self.manifest5()[0]["hashes"])
        self.assertFalse(self.paths.part5_attempt(n).results.exists())

    def test_the_prediction_cannot_change_once_an_answer_is_saved(self):
        self.begin()
        n = self.round.start()["n"]
        self.round.save_hypothesis(n, PREDICTION)
        self.cut_answers(n)
        error = self.code(self.round.save_hypothesis, n, "Now I know.")
        self.assertEqual(error.code, "hypothesis_locked")
        self.assertIn("not a prediction", error.message)

    def test_five_fresh_answers_are_needed(self):
        self.begin()
        n = self.round.start()["n"]
        self.round.save_hypothesis(n, PREDICTION)
        self.cut_answers(n)
        self.paths.part5_attempt(n).run_file(2).write_text("\n", encoding="utf-8")
        error = self.code(self.round.score, n)
        self.assertEqual(error.code, "answers_missing")
        self.assertIn("run-2.txt", error.message)


class Scoring(RoundBase):
    def test_an_unchanged_score_is_a_valid_result_and_not_a_gain(self):
        self.begin()
        n, view = self.run_cut()
        self.assertTrue(view["notes"]["unchanged"])
        self.assertIn("simpler prompt with an unchanged score is a valid result", view["notes"]["texts"][0])
        view = self.round.decide(n, "keep")
        self.assertFalse(view["evidence"]["gain"])
        self.assertEqual(view["evidence"]["verdict"], "a simpler prompt with an unchanged score")
        self.assertIn("went from 30 of 30 to 30 of 30", view["evidence"]["text"])

    def test_a_drop_names_the_rule_and_never_offers_to_change_the_checker(self):
        self.begin()
        n, view = self.run_cut(sources=(2, 3, 5, 5, 3))
        names = [d["id"] for d in view["notes"]["drops"]]
        self.assertIn("C2", names)
        text = view["notes"]["texts"][0]
        self.assertIn("C2", text)
        self.assertIn("Investigate why, or undo the cut", text)
        self.assertIn("Do not change the checker", text)
        view = self.round.decide(n, "keep")
        self.assertFalse(view["evidence"]["gain"])
        self.assertEqual(view["evidence"]["verdict"], "a drop on at least one rule")

    def test_every_result_asks_the_participant_to_read_an_answer(self):
        self.begin()
        _, view = self.run_cut()
        self.assertIn("A green score is not proof", view["notes"]["read_one"])

    def test_the_score_compares_with_the_kept_version(self):
        self.begin()
        _, view = self.run_cut()
        self.assertEqual(view["compare"]["before"], {"passes": 30, "total": 30})
        self.assertEqual({r["id"] for r in view["compare"]["rules"]}, {f"C{i}" for i in range(1, 7)})

    def test_a_changed_set_of_rules_is_flagged_and_there_is_no_checker_repair(self):
        self.begin()
        n = self.round.start()["n"]
        self.paths.part5_attempt(n).check_py.write_text(DROP_C6, encoding="utf-8")
        self.round.save_hypothesis(n, PREDICTION)
        self.cut_answers(n)
        view = self.round.score(n)
        self.assertEqual(view["coverage"]["removed"], ["C6"])
        self.assertIsNone(self.round.rerun_needed())
        view = self.round.decide(n, "keep")
        self.assertFalse(view["evidence"]["gain"])
        self.assertIn("not counted as a gain", view["evidence"]["text"])

    def test_a_rule_that_became_not_checked_is_lost_coverage(self):
        self.begin()
        n = self.round.start()["n"]
        self.paths.part5_attempt(n).check_py.write_text(C5_NOT_CHECKED, encoding="utf-8")
        self.round.save_hypothesis(n, PREDICTION)
        self.cut_answers(n)
        view = self.round.score(n)
        self.assertEqual(view["coverage"]["lost"], ["C5"])
        self.assertTrue(view["notes"]["drops"])

    def test_a_different_checker_alone_is_flagged(self):
        self.begin()
        n = self.round.start()["n"]
        checker = self.paths.part5_attempt(n).check_py
        checker.write_text(checker.read_text(encoding="utf-8") + "\n# looser\n", encoding="utf-8")
        self.round.save_hypothesis(n, PREDICTION)
        self.cut_answers(n)
        view = self.round.score(n)
        self.assertTrue(view["coverage"]["changed"])
        self.assertIn("checker is different", view["coverage"]["text"])

    def test_a_file_changed_after_scoring_makes_the_result_stale(self):
        self.begin()
        n, _ = self.run_cut()
        self.paths.part5_attempt(n).prompt.write_text("edited after scoring\n", encoding="utf-8")
        error = self.code(self.round.decide, n, "keep")
        self.assertEqual(error.code, "stale")
        self.assertIn("prompt", error.message)
        self.assertIn("cut 1", error.message)


class Undo(RoundBase):
    def test_an_undone_cut_stays_in_the_manifest_and_the_package_version_is_the_kept_one(self):
        self.begin()
        n, view = self.run_cut(sources=(2, 3, 5, 5, 3), decide="undo")
        self.assertEqual(view["decision"], "undone")
        self.assertEqual(self.manifest5()[0]["decision"], "undone")
        version = self.round.version()
        self.assertEqual((version["n"], version["log_entry"]), (0, 1))
        self.assertEqual(version["paths"].prompt, self.paths.attempt(1).prompt)

    def test_a_kept_cut_becomes_the_version(self):
        self.begin()
        n, _ = self.run_cut(decide="keep")
        version = self.round.version()
        self.assertEqual((version["n"], version["log_entry"]), (1, 2))
        self.assertEqual(version["paths"].prompt, self.paths.part5_attempt(1).prompt)

    def test_the_version_waits_for_the_decision(self):
        self.begin()
        self.run_cut()
        self.assertEqual(self.code(self.round.version).code, "undecided")

    def test_a_second_cut_after_an_undo_starts_from_the_kept_version_again(self):
        self.begin()
        self.run_cut(decide="undo")
        self.paths.part5_attempt(1).prompt.write_text("the rejected cut\n", encoding="utf-8")
        view = self.round.start()
        self.assertEqual((view["n"], view["parent"]), (2, 0))
        self.assertEqual(self.paths.part5_attempt(2).prompt.read_bytes(), self.paths.attempt(1).prompt.read_bytes())


class Log(RoundBase):
    def test_a_matching_entry_passes_and_completes_the_round(self):
        self.begin()
        n, _ = self.run_cut(decide="keep")
        self.assertFalse(self.round.completion()["ok"])
        self.log_with_cut(n, "kept")
        report = self.round.check_log(through=1)
        self.assertTrue(report["ok"], report["items"])
        done = self.round.completion()
        self.assertTrue(done["ok"])
        self.assertEqual(done["text"], "You have documented your cut.")

    def test_results_older_than_the_prompt_ask_for_a_new_score(self):
        self.begin()
        n, _ = self.run_cut(decide="undo")
        self.log_with_cut(n, "undone")
        self.paths.part5_attempt(n).prompt.write_text("changed later\n", encoding="utf-8")
        details = " ".join(i["detail"] for i in self.round.check_log(through=1)["items"] if not i["ok"])
        self.assertIn("results are older than the prompt", details)

    def test_a_count_that_differs_names_the_criterion_and_both_counts_and_leaves_the_log_alone(self):
        self.begin()
        n, _ = self.run_cut(decide="keep")
        self.log_with_cut(n, "kept", tweak={"C3": 2})
        before = (self.proj / "iteration-log.md").read_bytes()
        report = self.round.check_log(through=1)
        self.assertFalse(report["ok"])
        detail = " ".join(i["detail"] for i in report["items"] if not i["ok"])
        self.assertIn("C3", detail)
        self.assertIn("2 of 5", detail)
        self.assertIn("5 of 5", detail)
        self.assertEqual((self.proj / "iteration-log.md").read_bytes(), before)

    def test_a_prediction_that_is_not_the_saved_one_is_named(self):
        self.begin()
        n, _ = self.run_cut(decide="keep")
        self.log_with_cut(n, "kept", prediction="Something I wrote afterwards.")
        detail = " ".join(i["detail"] for i in self.round.check_log(through=1)["items"] if not i["ok"])
        self.assertIn("not the prediction you saved", detail)

    def test_the_cut_does_not_count_before_it_is_decided(self):
        self.begin()
        self.run_cut()
        self.assertEqual(self.round.completion()["rounds"], 0)


class Saved(RoundBase):
    def test_progress_holds_hashes_counts_and_ids_but_no_text(self):
        self.begin()
        n, _ = self.run_cut(decide="keep")
        self.log_with_cut(n, "kept")
        self.round.record_map()
        saved = json.dumps(self.progress["parts"]["part-5"])
        for text in (PREDICTION, SAMPLE[1][:40], "Write the Northwind update.", HYPOTHESIS):
            self.assertNotIn(text, saved)
        block = self.progress["parts"]["part-5"]
        self.assertEqual(sorted(block), sorted(list(store.new_part_5_extra()) + ["done", "steps"]))
        self.assertEqual(set(block["attempts"][0]), {"n", "parent", "log_entry", "model", "hashes", "results",
                                                    "decision", "hypothesis_hash", "known_good"})

    def test_old_progress_without_a_part_5_block_loads_unchanged(self):
        data = store.validate_progress(json.loads(json.dumps(self.progress)))
        self.assertNotIn("part-5", data["parts"])
        data["parts"]["part-5"] = {"done": [], "steps": {}}
        again = store.validate_progress(json.loads(json.dumps(data)))
        self.assertEqual(again["parts"]["part-5"]["attempts"], [])
        self.assertEqual(again["parts"]["part-5"]["start"], None)

    def test_the_map_is_read_against_the_rules_of_the_audited_version(self):
        self.begin()
        self.assertEqual(self.round.rule_ids(), [f"C{i}" for i in range(1, 7)])
        self.assertFalse(self.round.map_report()["exists"])
        self.assertEqual(self.round.map_path(), self.proj / "audit-map.md")
        self.round.map_path().write_text("| # | Direction | Rule | Reason |\n| - | - | - | - |\n| 1 | a | C1 | |\n"
                                         "| 2 | b | C9 | |\n", encoding="utf-8")
        report = self.round.map_report()
        self.assertEqual((report["mapped"], report["unknown"]), (1, ["2"]))
        self.assertEqual(audit.read_map(self.round.map_path()).count("C9"), 1)


class PromptfooRound(RoundBase):
    track = "promptfoo"

    def test_a_cut_starts_scores_and_is_decided_on_the_promptfoo_track(self):
        self.begin()
        n, view = self.run_cut(decide="keep")
        cut = self.paths.part5_attempt(n)
        self.assertTrue(cut.config_yaml.is_file())
        self.assertEqual(view["five_answers"]["passes"], 30)
        self.assertTrue(view["notes"]["unchanged"])
        self.assertFalse((cut.project / "known-good.txt").exists())
