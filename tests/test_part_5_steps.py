"""Part 5's step kinds through the engine (OpenSpec change part-5-course): the starting point, the direction map, the four
steps of the cut, the package and the handoff. Everything runs on the stand-in files and the fake terminal; no AI is
called and no answer is typed by the app."""
from __future__ import annotations

import json
from pathlib import Path

import helpers
from helpers import GOLDEN

from eval_coach import attempts as A
from eval_coach import audit, gates, resources, state as store
from eval_coach.engine import EngineError
from test_part_4_attempts import HYPOTHESIS, REFERENCE, SAMPLE, log_entry
from test_part_4_steps import P4
from test_part_5_practice import REDUNDANT, WORKED_MAP

PART = store.PART_5
AFTER = {n: (GOLDEN / "part5-worked" / "after" / f"run-{n}.txt").read_text(encoding="utf-8") for n in range(1, 6)}
PREDICTION = "No rule should change, because the removed line repeats the first direction."
LEAN_MAP = """| # | Direction | Rule | Reason |
| --- | --- | --- | --- |
| 1 | Write the update | C6 | |
| 2 | Send it as a Teams message | C4 | |
| 3 | Keep it under 150 words | C1 | |
| 4 | Group the work by client | C2 | |
| 5 | Label the blocker and the need | C3 | |
| 6 | Keep the tone factual | C5 | |
"""


class P5(P4):
    def open_to(self, step):
        block = self.engine._progress_of(PART)
        lessons = self.engine._lessons_block()["per_lesson"]
        done = []
        for kind, item in PART.course:
            if item == step:
                break
            if kind == "lesson":
                lessons[item] = {"status": "done", "activities": {}}
            else:
                done.append(item)
        block["done"][:] = done
        self.engine._save()

    def block(self):
        return self.engine.progress["parts"].get("part-5") or store.new_part_progress(PART)

    def cut(self, n=1, practice=True):
        return self.paths.part5_attempt(n, practice=practice)

    def choose_practice(self):
        self.open_to("audit-start")
        self.submit("audit-start", action="choose", choice="practice")

    def fill_map(self, text=WORKED_MAP, practice=True):
        path = self.paths.part5_practice.audit_map if practice else self.paths.audit_map
        path.write_text(text, encoding="utf-8")
        self.open_to("audit-map")
        self.engine.step_check("audit-map")

    def collect_cut(self, sources=AFTER):
        self.open_to("audit-measure")
        for k in range(1, 6):
            self.engine.step_start("audit-measure")
            start = self.terminal.starts[-1]
            (Path(start["cwd"]) / "output.txt").write_text(sources[k], encoding="utf-8")
            self.assertTrue(helpers.wait_until(lambda k=k: gates.has_text(self.cut().run_file(k))), f"answer {k}")
            self.assertTrue(helpers.wait_until(lambda: not self.terminal.running))

    def practice_cut_kept(self):
        self.choose_practice()
        self.fill_map()
        self.open_to("audit-hypothesis")
        self.submit("audit-hypothesis", action="save", text=PREDICTION)
        self.open_to("audit-edit")
        prompt = self.cut().prompt.read_text(encoding="utf-8").replace(REDUNDANT + "\n", "")
        self.submit("audit-edit", action="save", prompt=prompt)
        self.collect_cut()
        self.submit("audit-measure", action="score")
        self.open_to("audit-decide")
        self.submit("audit-decide", action="decide", choice="keep")
        summary = store.read_json(self.cut().results)
        log = self.paths.part5_practice.iteration_log
        log.write_text(log.read_text(encoding="utf-8") + "\n" + log_entry(summary, 1, "kept", PREDICTION),
                       encoding="utf-8")
        self.engine.step_check("audit-decide")

    def own_kept_part_4(self):
        """Part 3 finished, and one Part 4 attempt kept and logged, as the participant's own work."""
        self.finish_part_3()
        at = A.Attempts.for_engine(self.engine)
        at.choose_start("own")
        n = at.start()["n"]
        at.save_hypothesis(n, HYPOTHESIS)
        for k in range(1, 6):
            at.paths.attempt(n).run_file(k).write_text(SAMPLE[1], encoding="utf-8")
        at.score(n)
        at.decide(n, "keep")
        zero = self.engine._load_result("baseline")["summary"]
        self.paths.iteration_log.write_text(
            log_entry(zero, 0, None, "") + "\n" + log_entry(store.read_json(self.paths.attempt(n).results), n, "kept",
                                                            HYPOTHESIS), encoding="utf-8")


class Order(P5):
    def test_the_course_list_is_the_documented_order(self):
        items = [(i["kind"], i["id"]) for i in self.engine.get_state(part="part-5")["course"]]
        self.assertEqual(items, list(PART.course))

    def test_a_step_is_locked_until_the_one_before_it_is_done(self):
        self.open_to("audit-start")
        self.assertEqual(self.status("audit-start"), "active")
        self.assertEqual(self.status("audit-map"), "locked")
        self.refused("step_locked", self.engine.get_state, step="audit-hypothesis")

    def test_the_series_row_is_a_course_with_a_state_a_count_and_an_open_control(self):
        rows = {p["id"]: p for p in self.engine.get_state()["series"]["parts"]}
        row = rows["part-5"]
        self.assertEqual((row["kind"], row["state"], row["done"], row["total"]),
                         ("course", "not_started", 0, len(PART.course)))
        self.assertEqual([x["id"] for x in row["lessons"]], list(PART.lesson_ids))
        self.assertEqual(rows["part-6"]["kind"], "live")
        for part_id in ("part-1", "part-2", "part-3", "part-4"):
            self.assertNotEqual(rows[part_id]["kind"], "soon")

    def test_part_5_offers_no_restart(self):
        self.assertIsNone(PART.restart)


class StartingPoint(P5):
    def test_nothing_is_chosen_and_nothing_is_created_until_a_choice_is_submitted(self):
        self.open_to("audit-start")
        data = self.data("audit-start")
        self.assertIsNone(data["chosen"])
        self.assertEqual([c["id"] for c in data["choices"]], ["own", "practice"])
        self.assertFalse(data["choices"][0]["available"])
        self.assertTrue(data["choices"][1]["available"])
        self.assertIn("practice only", data["practice_only"])
        self.assertFalse(self.paths.part5.exists())
        self.assertFalse(self.paths.audit_map.exists())

    def test_a_skipped_part_4_makes_the_own_choice_unavailable_with_a_reason_and_offers_the_practice_task(self):
        self.engine.part_skip("part-4", True)
        self.open_to("audit-start")
        data = self.data("audit-start")
        self.assertIn("skipped Part 4", data["choices"][0]["reason"])
        self.assertIn("Practice task", data["practice_offer"])
        self.refused("evidence_refused", self.submit, "audit-start", action="choose", choice="own")
        self.assertFalse(self.paths.part5.exists())

    def test_an_evidence_mismatch_is_named_in_plain_words_and_nothing_is_repaired(self):
        self.own_kept_part_4()
        self.paths.attempt(1).prompt.write_text("changed after scoring\n", encoding="utf-8")
        self.open_to("audit-start")
        own = self.data("audit-start")["choices"][0]
        self.assertFalse(own["available"])
        self.assertIn("prompt of your kept version was changed", own["reason"])
        self.assertIn("Nothing in your project was changed", own["reason"])
        error = self.refused("evidence_refused", self.submit, "audit-start", action="choose", choice="own")
        self.assertIn("prompt of your kept version", error.message)
        self.assertEqual(self.paths.attempt(1).prompt.read_text(encoding="utf-8"), "changed after scoring\n")

    def test_the_kept_version_can_be_chosen_and_the_starter_map_is_created_without_overwriting(self):
        self.own_kept_part_4()
        self.open_to("audit-start")
        self.paths.audit_map.write_text("my own map\n", encoding="utf-8")
        self.submit("audit-start", action="choose", choice="own")
        self.assertEqual(self.status("audit-start"), "done")
        self.assertEqual(self.block()["start"], "own")
        self.assertEqual(self.paths.audit_map.read_text(encoding="utf-8"), "my own map\n")

    def test_the_starter_map_is_created_when_there_is_none(self):
        self.own_kept_part_4()
        self.open_to("audit-start")
        self.submit("audit-start", action="choose", choice="own")
        self.assertEqual(self.paths.audit_map.read_text(encoding="utf-8"), audit.starter_text())

    def test_the_practice_task_is_copied_apart_from_the_participants_files(self):
        before = {p.name: p.read_bytes() for p in self.paths.project.glob("*") if p.is_file()}
        self.choose_practice()
        self.assertEqual(self.status("audit-start"), "done")
        self.assertEqual(self.block()["start"], "practice")
        self.assertTrue(self.paths.part5_practice.prompt.is_file())
        self.assertEqual({p.name: p.read_bytes() for p in self.paths.project.glob("*") if p.is_file()}, before)
        self.assertFalse(self.paths.audit_map.exists())

    def test_a_bad_choice_is_refused_and_changes_nothing(self):
        self.open_to("audit-start")
        for bad in ({"action": "choose", "choice": "both"}, {"action": "choose"}, {"action": "x", "choice": "own"}, []):
            self.refused("bad_input", self.engine.step_submit, "audit-start", bad)
        self.assertFalse(self.paths.part5.exists())


class DirectionMap(P5):
    def test_a_map_with_no_directions_does_not_finish_and_says_what_the_file_is(self):
        self.choose_practice()
        self.fill_map(audit.starter_text())
        view = self.view("audit-map")
        self.assertEqual(view["status"], "active")
        detail = " ".join(i["detail"] for i in view["last_check"]["items"] if not i["ok"])
        self.assertIn("no directions yet", detail)

    def test_a_row_that_still_needs_a_decision_is_counted_in_words(self):
        self.choose_practice()
        rows = WORKED_MAP.replace("| 2 | Read the rough notes carefully before you start | no rule | Repeats the first direction |",
                                  "| 2 | Read the rough notes carefully before you start | | |")
        self.fill_map(rows)
        detail = " ".join(i["detail"] for i in self.view("audit-map")["last_check"]["items"] if not i["ok"])
        self.assertIn("7 of 9 directions have a rule. One still needs a decision.", detail)
        self.assertEqual(self.status("audit-map"), "active")

    def test_a_complete_map_finishes_the_step_below_90_percent_and_shows_the_exact_share(self):
        self.choose_practice()
        self.fill_map()
        self.assertEqual(self.status("audit-map"), "done")
        data = self.data("audit-map")
        self.assertIn("7 of 9 directions serve a rule (77%)", data["share"])
        self.assertIn("does not meet the 90% mark", data["share"])
        self.assertEqual(self.block()["map_hash"], gates.file_sha256(self.paths.part5_practice.audit_map))
        self.assertEqual(self.block()["cut_on"], "own")

    def test_the_map_file_is_never_edited_by_the_app(self):
        self.choose_practice()
        path = self.paths.part5_practice.audit_map
        path.write_text(WORKED_MAP, encoding="utf-8")
        before = path.read_bytes()
        self.open_to("audit-map")
        self.engine.step_check("audit-map")
        self.assertEqual(path.read_bytes(), before)


class TheCut(P5):
    def test_the_prediction_is_needed_before_anything_can_be_scored(self):
        self.choose_practice()
        self.fill_map()
        self.open_to("audit-edit")
        self.refused("hypothesis_needed", self.submit, "audit-edit", action="save", prompt="x\n")

    def test_the_cut_steps_return_the_data_the_part_4_panels_read(self):
        self.choose_practice()
        self.fill_map()
        self.open_to("audit-hypothesis")
        self.assertEqual({"attempt", "start", "start_rules", "start_overall", "hypothesis", "saved", "locked",
                          "locked_note", "round", "source", "practice_only"} - set(self.data("audit-hypothesis")), set())
        self.submit("audit-hypothesis", action="save", text=PREDICTION)
        self.open_to("audit-edit")
        self.assertEqual({"attempt", "prompt", "start_prompt", "changed", "locked", "locked_note", "hypothesis",
                          "round", "practice_only"} - set(self.data("audit-edit")), set())
        self.open_to("audit-measure")
        self.assertEqual({"attempt", "runs", "all_saved", "model", "model_note", "can_score", "rerun_needed", "rerun_text",
                          "round", "practice_only"} - set(self.data("audit-measure")), set())
        self.open_to("audit-decide")
        self.assertEqual({"attempt", "decided", "decision", "can_decide", "log_file", "rerun_needed", "rerun_text",
                          "reflection", "round", "practice_only"} - set(self.data("audit-decide")), set())

    def test_the_cut_runs_in_part_5_files_and_leaves_the_practice_baseline_and_part_4_alone(self):
        self.choose_practice()
        self.fill_map()
        before = self.paths.part5_practice.prompt.read_bytes()
        self.open_to("audit-hypothesis")
        self.submit("audit-hypothesis", action="save", text=PREDICTION)
        self.assertEqual(self.cut().project, self.paths.project / "part-5" / "practice" / "attempts" / "1")
        self.assertEqual(self.cut().prompt.read_bytes(), before)
        self.assertFalse(self.paths.part4.exists())
        self.assertEqual(self.paths.part5_practice.prompt.read_bytes(), before)

    def test_a_full_cut_is_scored_as_unchanged_kept_logged_and_finishes_the_step(self):
        self.practice_cut_kept()
        self.assertEqual(self.status("audit-decide"), "done")
        view = self.attempts_view()
        self.assertEqual(view["decision"], "kept")
        self.assertTrue(view["notes"]["unchanged"])
        self.assertEqual(view["evidence"]["verdict"], "a simpler prompt with an unchanged score")
        self.assertEqual(self.data("audit-decide")["attempt"]["five_answers"]["passes"], 27)

    def attempts_view(self):
        from eval_coach.audit_steps import cut_round
        return cut_round(self.engine).view(1)

    def test_the_results_page_carries_the_unchanged_wording_and_the_read_one_answer_reminder(self):
        self.choose_practice()
        self.fill_map()
        self.open_to("audit-hypothesis")
        self.submit("audit-hypothesis", action="save", text=PREDICTION)
        self.open_to("audit-edit")
        self.submit("audit-edit", action="save", prompt=self.cut().prompt.read_text(encoding="utf-8").replace(
            REDUNDANT + "\n", ""))
        self.collect_cut()
        self.submit("audit-measure", action="score")
        five = self.data("audit-measure")["attempt"]["five_answers"]
        self.assertIn("valid result", five["next_step"])
        self.assertIn("not a gain", five["next_step"])
        self.assertIn("A green score is not proof", five["next_step"])
        self.assertNotIn("95%", five["text"])

    def test_the_decide_line_names_part_5_files_and_the_logs_new_entry(self):
        self.practice_cut_kept()
        line = self.view("audit-decide")["cli"]["line"]
        self.assertIn("part-5/practice/attempts/1/runs/run-1.txt", line)
        self.assertIn("part-5/practice/iteration-log.md as Iteration 1", line)
        self.assertNotIn("part-4", line)


class Handoff(P5):
    def test_the_package_is_built_on_check_and_marks_the_practice_task_as_practice_only(self):
        self.practice_cut_kept()
        self.open_to("audit-package")
        self.assertIsNone(self.view("audit-package")["last_check"])
        self.engine.step_check("audit-package")
        self.assertEqual(self.status("audit-package"), "done")
        folder = self.paths.part5_package(practice=True)
        self.assertTrue((folder / "prompt.md").is_file())
        self.assertNotIn(REDUNDANT, (folder / "prompt.md").read_text(encoding="utf-8"))
        self.assertIn("cannot be submitted", (folder / "HOW-TO-RUN.txt").read_text(encoding="utf-8"))
        data = self.data("audit-package")
        self.assertTrue(data["built"])
        self.assertIn("practice only", data["practice_note"])

    def test_the_audit_is_complete_below_90_percent_and_the_two_results_are_separate(self):
        self.practice_cut_kept()
        self.open_to("audit-package")
        self.engine.step_check("audit-package")
        self.open_to("audit-handoff")
        self.engine.step_check("audit-handoff")
        self.assertEqual(self.status("audit-handoff"), "done")
        outcome = self.data("audit-handoff")["outcome"]
        self.assertTrue(outcome["complete"])
        self.assertFalse(outcome["meets"])
        self.assertIn("Audit complete", outcome["complete_text"])
        self.assertIn("Does not meet the criterion", outcome["meets_text"])
        self.assertIn("two separate results", outcome["separate_text"])
        self.assertIn("results match your log", self.data("audit-handoff")["rerun"])

    def test_the_audit_is_not_complete_before_the_rerun_even_when_the_share_would_meet(self):
        self.practice_cut_kept()
        self.paths.part5_practice.audit_map.write_text(
            "| # | Direction | Rule | Reason |\n| - | - | - | - |\n" + "\n".join(
                f"| {i} | d{i} | C1 | |" for i in range(1, 11)) + "\n", encoding="utf-8")
        self.open_to("audit-handoff")
        view = self.view("audit-handoff")
        self.assertEqual(view["status"], "active")
        outcome = view["data"]["outcome"]
        self.assertTrue(outcome["meets"])
        self.assertFalse(outcome["complete"])
        self.assertIn("build your package", outcome["complete_text"])

    def test_a_checker_that_needs_a_file_outside_the_package_is_named_and_the_step_stays_open(self):
        self.practice_cut_kept()
        self.open_to("audit-package")
        self.engine.step_check("audit-package")
        folder = self.paths.part5_package(practice=True)
        checker = folder / "check.py"
        checker.write_text("open('extra-rules.txt').close()\n" + checker.read_text(encoding="utf-8"), encoding="utf-8")
        self.open_to("audit-handoff")
        self.engine.step_check("audit-handoff")
        view = self.view("audit-handoff")
        self.assertEqual(view["status"], "active")
        detail = " ".join(i["detail"] for i in view["last_check"]["items"] if not i["ok"])
        self.assertIn("extra-rules.txt", detail)

    def test_progress_holds_hashes_counts_and_ids_but_no_participant_text(self):
        self.practice_cut_kept()
        self.open_to("audit-package")
        self.engine.step_check("audit-package")
        saved = json.dumps(self.engine.progress["parts"]["part-5"])
        for text in (PREDICTION, "Read the rough notes", SAMPLE[1][:30], "Repeats the first direction"):
            self.assertNotIn(text, saved)


class LeanPrompt(P5):
    def test_a_lean_map_moves_the_cut_to_the_practice_task_and_leaves_own_files_alone(self):
        self.own_kept_part_4()
        self.open_to("audit-start")
        self.submit("audit-start", action="choose", choice="own")
        self.paths.audit_map.write_text(LEAN_MAP, encoding="utf-8")
        before = {str(p): p.read_bytes() for p in self.paths.project.rglob("*")
                  if p.is_file() and "part-5" not in p.parts and ".learning" not in p.parts}
        self.open_to("audit-map")
        self.engine.step_check("audit-map")
        self.assertEqual(self.status("audit-map"), "done")
        self.assertEqual(self.block()["cut_on"], "practice")
        self.assertTrue(self.paths.part5_practice.prompt.is_file())
        self.open_to("audit-hypothesis")
        data = self.data("audit-hypothesis")
        self.assertEqual(data["source"], "practice")
        self.assertIn("practice only", data["practice_only"])
        self.submit("audit-hypothesis", action="save", text=PREDICTION)
        self.assertTrue(self.cut().project.is_dir())
        self.assertEqual({k: v for k, v in before.items() if Path(k).exists() and Path(k).read_bytes() != v}, {})
        self.assertEqual(self.engine.progress["parts"]["part-5"]["attempts"], [])

    def test_a_prompt_with_something_to_cut_keeps_the_cut_on_the_participants_own_prompt(self):
        self.own_kept_part_4()
        self.open_to("audit-start")
        self.submit("audit-start", action="choose", choice="own")
        self.paths.audit_map.write_text(LEAN_MAP.replace("| 6 | Keep the tone factual | C5 | |",
                                                         "| 6 | Keep the tone factual | no rule | filler |"),
                                        encoding="utf-8")
        self.open_to("audit-map")
        self.engine.step_check("audit-map")
        self.assertEqual(self.block()["cut_on"], "own")
        self.assertFalse(self.paths.part5_practice.project.exists())


class StepText(P5):
    def test_every_part_4_ui_key_the_panels_read_is_in_the_matching_part_5_step(self):
        four = json.loads(resources.read_text("content/part-4-steps.json"))["steps"]
        five = json.loads(resources.read_text("content/part-5-steps.json"))["steps"]
        pairs = {"audit-start": "starting-point", "audit-hypothesis": "hypothesis-1", "audit-edit": "edit-1",
                 "audit-measure": "measure-1", "audit-decide": "decide-1"}
        for new, old in pairs.items():
            with self.subTest(step=new):
                self.assertEqual(set(four[old]["ui"]) - set(five[new]["ui"]), set())
                self.assertEqual(set(four[old]["gate"]) - set(five[new]["gate"]), set())
                if new != "audit-start":
                    self.assertEqual(set(four[old]["messages"]) - set(five[new]["messages"]), set())

    def test_the_words_never_say_session_or_offer_a_submission(self):
        text = resources.read_text("content/part-5-steps.json")
        import re
        self.assertIsNone(re.search(r"(?i)\bsessions?\b|\bpresenter|\bfacilitator|\bhandout|\bwebsite", text))
        self.assertIsNone(re.search(r"\bCLIs?\b", text))
        self.assertNotIn("Stage 3", text)


if __name__ == "__main__":
    import unittest
    unittest.main()
