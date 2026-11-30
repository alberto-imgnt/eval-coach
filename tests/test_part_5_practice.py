"""Part 5's Practice task (OpenSpec change part-5-course, task 2.2): the bundled files, the start that copies and scores
them, and a full practice cut, package and rerun kept apart from the participant's own files. No AI is called."""
from __future__ import annotations

import shutil

import helpers
from helpers import GOLDEN, NORTHWIND

from test_part_4_attempts import log_entry
from test_part_5_round import PREDICTION, RoundBase
from eval_coach import audit, baseline, gates, package as P, project, resources, state as store
from eval_coach import attempts as A
from eval_coach.parsers import parse_iteration_log, parse_test_cases

KIT = helpers.ROOT / "app" / "eval_coach" / "kit" / "part5" / "practice"
AFTER = GOLDEN / "part5-worked" / "after"
REDUNDANT = "- Read the rough notes carefully before you start."
PLAN = "- End with one line on the plan for next week."
WORKED_MAP = """| # | Direction | Rule | Reason |
| --- | --- | --- | --- |
| 1 | Turn my rough notes into an end-of-week update | C6 | |
| 2 | Read the rough notes carefully before you start | no rule | Repeats the first direction |
| 3 | Send it as a Teams message, not an email | C4 | |
| 4 | Keep it under 150 words | C1 | |
| 5 | Group the work by client, not by day | C2 | |
| 6 | Call out the blocker with a Blocker: label | C3 | |
| 7 | Say what I need with a Need: label | C3 | |
| 8 | Keep the tone factual, not self-promotional | C5 | |
| 9 | End with one line on the plan for next week | no rule | gap: no rule checks the plan line |
"""


class BundledFiles(RoundBase):
    def test_the_prompt_has_one_redundant_direction_and_one_requirement_no_rule_checks(self):
        prompt = (KIT / "prompt-v0.md").read_text(encoding="utf-8")
        self.assertEqual(prompt.count(REDUNDANT), 1)
        self.assertEqual(prompt.count(PLAN), 1)
        directions = [line for line in prompt.splitlines() if line.startswith("- ") and "Mon" not in line
                      and "Wed" not in line and "Thu" not in line and "Fri" not in line]
        self.assertEqual(len(directions), 8)  # plus the Task line: nine directions in all
        rules = resources.read_text("kit/northwind/northwind-test-cases-reference.md")
        self.assertEqual([c["id"] for c in parse_test_cases(rules)], [f"C{i}" for i in range(1, 7)])
        self.assertNotIn("next week", rules.lower())

    def test_the_practice_task_is_for_practice_and_never_a_submission(self):
        log = (KIT / "iteration-log.md").read_text(encoding="utf-8")
        self.assertIn("practice only", log)
        self.assertIn("cannot be submitted", log)

    def test_iteration_0_in_the_log_matches_what_the_checker_counts(self):
        root = self.tmp / "scratch"
        (root / "runs").mkdir(parents=True)
        shutil.copy(str(helpers.ROOT / "app" / "eval_coach" / "kit" / "part4" / "practice" / "check.py"),
                    str(root / "check.py"))
        for n in range(1, 6):
            shutil.copy(str(KIT / f"sample-run-{n}.txt"), str(root / "runs" / f"run-{n}.txt"))
        summary = baseline.summarize(baseline.run_checks(root, "script"))
        self.assertEqual(summary["overall"], {"passes": 27, "total": 30})
        entries = parse_iteration_log((KIT / "iteration-log.md").read_text(encoding="utf-8"))
        problems = A._baseline_problems()
        self.assertEqual([e["number"] for e in entries], [0])
        self.assertEqual(gates.baseline_count_problems(entries[0], summary, problems), [])
        self.assertEqual(gates.baseline_not_checked_problems(entries[0], summary, problems), [])

    def test_the_worked_map_gives_7_of_9_and_7_of_8_after_the_cut(self):
        ids = [f"C{i}" for i in range(1, 7)]
        before = audit.check_map(WORKED_MAP, ids)
        self.assertEqual((before["mapped"], before["total"], before["gaps"], before["reasoned"]), (7, 9, ["9"], ["2"]))
        self.assertTrue(before["complete"])
        after = audit.check_map("\n".join(line for line in WORKED_MAP.splitlines() if "Read the rough" not in line),
                                ids)
        self.assertEqual((after["mapped"], after["total"], after["share"]["meets"]), (7, 8, False))
        self.assertEqual(after["share"]["percent"], 87)


class PracticeRound(RoundBase):
    def start_practice(self):
        self.round.choose_start("practice")

    def practice(self):
        return self.paths.part5_practice

    def test_choosing_copies_the_bundled_files_scores_iteration_0_and_reads_no_own_file(self):
        (self.proj / "prompt-v0.md").write_text("MY OWN PROMPT\n", encoding="utf-8")
        own = {p: p.read_bytes() for p in self.proj.rglob("*") if p.is_file()}
        self.progress["done"] = []
        self.start_practice()
        p = self.practice()
        for path in (p.prompt, p.test_cases, p.checker(self.track), p.iteration_log, p.audit_map,
                     *[p.run_file(n) for n in range(1, 6)]):
            self.assertTrue(path.is_file(), path)
        self.assertNotIn("Catch-up copy", p.test_cases.read_text(encoding="utf-8"))
        self.assertFalse(p.checker("promptfoo" if self.track == "script" else "script").exists())
        self.assertEqual(self.round._zero_summary()["overall"], {"passes": 27, "total": 30})
        self.assertEqual(p.audit_map.read_text(encoding="utf-8"), audit.starter_text())
        self.assertEqual({q: q.read_bytes() for q in own}, own)
        block = self.progress["parts"]["part-5"]
        self.assertEqual((block["start"], block["origin"]), ("practice", None))
        self.assertTrue(self.round.practice_only())

    def test_the_starting_files_are_never_overwritten(self):
        self.practice().project.mkdir(parents=True)
        self.practice().prompt.write_text("mine\n", encoding="utf-8")
        self.start_practice()
        self.assertEqual(self.practice().prompt.read_text(encoding="utf-8"), "mine\n")

    def test_a_practice_cut_is_scored_kept_and_documented_in_the_practice_log(self):
        self.practice_cut_kept()
        self.assertEqual((self.proj / "iteration-log.md").read_bytes(), self.own_log)
        self.assertTrue(self.round.completion()["ok"])

    def practice_cut_kept(self):
        self.start_practice()
        self.own_log = (self.proj / "iteration-log.md").read_bytes()
        n = self.round.start()["n"]
        cut = self.paths.part5_attempt(n, practice=True)
        self.assertEqual(cut.project, self.proj / "part-5" / "practice" / "attempts" / "1")
        cut.prompt.write_text(cut.prompt.read_text(encoding="utf-8").replace(REDUNDANT + "\n", ""), encoding="utf-8")
        self.round.save_hypothesis(n, PREDICTION)
        for i in range(1, 6):
            cut.run_file(i).write_text((AFTER / f"run-{i}.txt").read_text(encoding="utf-8"), encoding="utf-8")
        view = self.round.score(n)
        self.assertEqual(view["five_answers"]["passes"], 27)
        self.assertTrue(view["notes"]["unchanged"])
        view = self.round.decide(n, "keep")
        self.assertFalse(view["evidence"]["gain"])
        self.assertEqual(self.manifest5()[0]["log_entry"], 1)
        summary = store.read_json(cut.results)
        log = self.practice().iteration_log
        log.write_text(log.read_text(encoding="utf-8") + "\n" + log_entry(summary, 1, "kept", PREDICTION),
                       encoding="utf-8")
        self.assertTrue(self.round.check_log(through=1)["ok"], self.round.check_log(through=1))

    def test_the_practice_package_is_marked_practice_only_and_reruns_from_another_folder(self):
        self.practice_cut_kept()
        self.practice().audit_map.write_text(WORKED_MAP.replace("| 2 | Read the rough notes carefully before you "
                                                              "start | no rule | Repeats the first direction |\n", ""),
                                             encoding="utf-8")
        pkg = P.Package(self.round)
        built = pkg.build()
        folder = self.paths.part5_package(practice=True)
        self.assertEqual(folder, self.proj / "part-5" / "practice" / "package")
        self.assertTrue(built["practice_only"])
        self.assertIn("cannot be submitted", built["text"])
        self.assertIn("cannot be submitted", (folder / "HOW-TO-RUN.txt").read_text(encoding="utf-8"))
        self.assertNotIn(REDUNDANT, (folder / "prompt.md").read_text(encoding="utf-8"))
        self.assertFalse(self.paths.part5_package().exists())
        result = pkg.rerun()
        self.assertTrue(result["ok"] and result["matches"], result)
        self.assertEqual(self.round.map_report()["total"], 8)


class PracticeRoundOnThePromptfooTrack(PracticeRound):
    track = "promptfoo"

    def test_the_bundled_files_need_no_own_project(self):
        self.start_practice()
        self.assertTrue(self.practice().config_yaml.is_file())
