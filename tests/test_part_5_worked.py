"""Part 5's worked example (OpenSpec change part-5-course, task 2.4): the lesson's numbers are not typed here. The reveal's
tables are compared with what the reference checker computes on the Practice task's five saved answers and the five
authored answers in tests/golden/part5-worked, and nothing of the worked answer is readable before the prediction."""
from __future__ import annotations

import importlib.util
import json
import unittest

import helpers
from helpers import GOLDEN

from eval_coach import audit, lessons as L, resources

_spec = importlib.util.spec_from_file_location("reference_check_part_5", str(GOLDEN / "reference-check.py"))
reference = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reference)
RULE_NAMES = {cid: f"{cid} {name}" for cid, name, _fn in reference.CRITERIA}
KIT = helpers.ROOT / "app" / "eval_coach" / "kit" / "part5" / "practice"
AFTER = GOLDEN / "part5-worked" / "after"
CUT_LINE = "- Read the rough notes carefully before you start."
HIDDEN_BEFORE_PREDICTION = ("7 of 9 directions serve a rule (77%)", "7 of 8 directions serve a rule (87%)",
                            "| After the cut |", "Iteration 1. Hypothesis", "The edit removes one line",
                            "no rule: repeats direction 1", "no rule: gap, no rule checks it",
                            "Closing it means adding a rule")


def course():
    return json.loads(resources.read_text("content/part-5-lessons.json"))


def lesson(lesson_id):
    return next(x for x in course()["lessons"] if x["id"] == lesson_id)


def activity(lesson_id, activity_id):
    return next(a for a in lesson(lesson_id)["activities"] if a["id"] == activity_id)


def read(path):
    return path.read_text(encoding="utf-8")


def counts(texts):
    return {cid: sum(1 for text in texts if fn(text)[0]) for cid, _name, fn in reference.CRITERIA}


def before_answers():
    return [read(KIT / f"sample-run-{n}.txt") for n in range(1, 6)]


def after_answers():
    return [read(AFTER / f"run-{n}.txt") for n in range(1, 6)]


def rows_of(text):
    """{first cell: [other cells]} for every table row in the text."""
    rows = {}
    for line in text.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows[cells[0]] = cells[1:]
    return rows


class WorkedResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predict = activity("p5-worked-example", "we-predict")
        cls.reveal = cls.predict["reveal"]
        cls.rows = rows_of(cls.reveal)
        cls.before, cls.after = counts(before_answers()), counts(after_answers())

    def test_the_ten_answers_are_five_and_five(self):
        self.assertEqual((len(before_answers()), len(after_answers())), (5, 5))
        self.assertEqual(len(set(before_answers() + after_answers())), 10)

    def test_the_scores_table_matches_the_reference_checker_on_every_rule(self):
        for cid, label in RULE_NAMES.items():
            self.assertEqual(self.rows[label], [f"{self.before[cid]} of 5", f"{self.after[cid]} of 5"], label)
        self.assertEqual(self.rows["Overall"], [f"{sum(self.before.values())} of 30", f"{sum(self.after.values())} of 30"])
        self.assertEqual(self.rows["NOT CHECKED"], ["none", "none"])

    def test_the_cut_leaves_every_rule_at_its_old_score_so_the_result_is_unchanged_and_not_a_gain(self):
        self.assertEqual(self.before, self.after)
        self.assertEqual(sum(self.before.values()), 27)
        self.assertIn("simpler prompt with an unchanged score", self.reveal)
        self.assertIn("It is not a gain", self.reveal)

    def test_the_lessons_iteration_0_is_what_the_checker_gives_the_saved_answers(self):
        body = lesson("p5-worked-example")["body"]
        self.assertIn(f"{sum(self.before.values())} of 30 overall", body)
        for cid, label in RULE_NAMES.items():
            self.assertIn(f"{label} {self.before[cid]} of 5", body)
        self.assertIn("NOT CHECKED: none", body)

    def test_the_answers_fail_different_runs_after_the_cut_which_is_why_the_counts_not_the_runs_are_compared(self):
        def failing(texts):
            return {cid: [n for n, t in enumerate(texts, 1) if not fn(t)[0]] for cid, _n, fn in reference.CRITERIA}

        self.assertNotEqual(failing(before_answers()), failing(after_answers()))
        self.assertIn("A different answer fails each rule in a different place", self.reveal)

    def test_the_cut_line_is_the_prompts_repeated_direction_and_only_that_line_is_removed(self):
        prompt = read(KIT / "prompt-v0.md")
        self.assertEqual(prompt.count(CUT_LINE), 1)
        self.assertIn(f"`{CUT_LINE}`", self.reveal)
        self.assertEqual(self.reveal.count("The edit removes one line"), 1)

    def test_the_reveals_map_gives_7_of_9_and_7_of_8_through_the_apps_own_arithmetic(self):
        table = []
        for number, (label, cells) in enumerate(((k, v) for k, v in self.rows.items() if k.isdigit()), start=1):
            rule = cells[1]
            if rule.startswith("no rule:"):
                table.append(f"| {label} | {cells[0]} | no rule | {rule.split(':', 1)[1].strip()} |")
            else:
                table.append(f"| {label} | {cells[0]} | {rule} | |")
        header = "| # | Direction | Rule | Reason |\n| --- | --- | --- | --- |\n"
        ids = list(RULE_NAMES)
        before = audit.check_map(header + "\n".join(table), ids)
        self.assertEqual((before["mapped"], before["total"], before["share"]["percent"], before["share"]["meets"]),
                         (7, 9, 77, False))
        self.assertEqual((before["gaps"], before["reasoned"], before["complete"]), (["9"], ["2"], True))
        after = audit.check_map(header + "\n".join(row for row in table if "Read the rough" not in row), ids)
        self.assertEqual((after["mapped"], after["total"], after["share"]["percent"], after["share"]["meets"]),
                         (7, 8, 87, False))
        self.assertIn("7 of 9 directions serve a rule (77%)", self.reveal)
        self.assertIn("7 of 8 directions serve a rule (87%)", self.reveal)

    def test_the_reveal_keeps_the_gap_visible_and_never_hides_it_or_invents_a_rule(self):
        self.assertIn("never deleted or given a made-up rule", self.reveal)
        self.assertIn("two separate results", self.reveal)
        self.assertIn("What the score does not tell you", self.reveal)

    def test_the_reveal_says_it_is_saved_answers_with_no_recorded_model_and_not_a_measurement(self):
        self.assertIn("saved answers, not a measurement", self.reveal)
        self.assertIn("no recorded model", self.reveal)
        self.assertIn("numbers may differ", self.reveal)
        body = lesson("p5-worked-example")["body"]
        self.assertIn("A worked example, not a measurement", body)
        self.assertIn("for practice only and never something to submit", body)

    def test_the_new_log_entry_has_the_four_written_parts_and_a_decision(self):
        entry = self.reveal.split("**New log entry.**", 1)[1].split("\n\n")[0]
        for part in ("Hypothesis:", "Change:", "Result:", "Reasoning:", "Decision: kept"):
            self.assertIn(part, entry)

    def test_the_prediction_has_one_item_per_rule_and_the_share_and_the_buckets_are_what_the_checker_shows(self):
        self.assertEqual([b["id"] for b in self.predict["buckets"]], ["rises", "stays", "falls"])
        items = {i["text"]: i["bucket"] for i in self.predict["items"]}
        for cid, label in RULE_NAMES.items():
            expected = "rises" if self.after[cid] > self.before[cid] else "falls" if self.after[cid] < self.before[cid] \
                else "stays"
            self.assertEqual(items[label], expected, label)
        self.assertEqual(items["Share of directions that serve a rule"], "rises")
        self.assertEqual(len(items), 7)

    def test_the_choice_matches_the_maps_one_cut_one_gap_and_seven_kept(self):
        choose = activity("p5-worked-example", "we-choose")
        buckets = [i["bucket"] for i in choose["items"]]
        self.assertEqual((buckets.count("keep"), buckets.count("cut"), buckets.count("gap")), (7, 1, 1))
        self.assertEqual(len(choose["items"]), 9)
        self.assertEqual(next(i for i in choose["items"] if i["bucket"] == "cut")["text"],
                         "Read the rough notes carefully before you start")


class Hidden(unittest.TestCase):
    """The worked answer stays out of everything a participant can read before the prediction is passed."""

    @classmethod
    def setUpClass(cls):
        cls.activity = activity("p5-worked-example", "we-predict")

    def readable(self):
        found = []
        for item in course()["lessons"]:
            found.append((f"{item['id']} body", item["body"]))
            for other in item["activities"] + item["retrieval"]:
                shown = {k: v for k, v in other.items() if k != "reveal"}
                found.append((f"{item['id']} {other['id']}", json.dumps(shown)))
                if item["activities"].count(other):
                    found.append((f"{item['id']} public {other['id']}", json.dumps(
                        L.public_activity(item["id"], other, None, "seed", {}))))
            for source in item["sources"]:
                found.append((source["ref"], resources.read_text(L.kit_read_path(source["ref"]))))
        found.append(("step checks", json.dumps(course()["step_checks"])))
        found.append(("glossary", json.dumps(json.loads(resources.read_text("content/glossary.json")))))
        return found

    def test_nothing_of_the_worked_answer_is_readable_before_the_prediction(self):
        for where, text in self.readable():
            flat = " ".join(text.split())
            for hidden in HIDDEN_BEFORE_PREDICTION:
                with self.subTest(where=where, hidden=hidden[:40]):
                    self.assertNotIn(hidden, flat)

    def entry(self, placements, passed):
        return {"passed": passed, "last": {"placements": placements}, "attempts": 1}

    def right(self):
        return {i["id"]: i["bucket"] for i in self.activity["items"]}

    def view(self, entry):
        return L.public_activity("p5-worked-example", self.activity, entry, "seed", {})

    def test_an_unanswered_view_holds_no_feedback_bucket_or_reveal(self):
        view = self.view(None)
        self.assertNotIn("reveal", view)
        dumped = json.dumps(view)
        for item in self.activity["items"]:
            self.assertNotIn(item["feedback"], dumped)
        self.assertNotIn('"bucket"', dumped)

    def test_a_wrong_placement_shows_feedback_for_the_wrong_item_only_and_no_reveal(self):
        placements = self.right()
        wrong = next(i for i in self.activity["items"] if i["text"] == "Share of directions that serve a rule")
        placements[wrong["id"]] = "stays"
        view = self.view(self.entry(placements, False))
        self.assertNotIn("reveal", view)
        shown = {f["item"]: f["feedback"] for f in view["result"]["feedback"]}
        self.assertEqual(shown, {wrong["id"]: wrong["feedback"]})
        dumped = " ".join(json.dumps(view).split())
        for hidden in HIDDEN_BEFORE_PREDICTION:
            self.assertNotIn(hidden, dumped)

    def test_a_pass_returns_the_reveal_beside_the_prediction(self):
        view = self.view(self.entry(self.right(), True))
        self.assertEqual(view["reveal"], self.activity["reveal"])

    def test_the_choice_activity_has_no_reveal_so_it_cannot_leak_the_answer(self):
        self.assertNotIn("reveal", activity("p5-worked-example", "we-choose"))


if __name__ == "__main__":
    unittest.main()
