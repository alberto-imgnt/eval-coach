"""Part 5 lessons, glossary terms and quick checks (OpenSpec change part-5-course, spec part-5-course and the lesson caps in
course-structure and mission-lesson-shape). The worked example's numbers are tested in test_part_5_worked.py."""
from __future__ import annotations

import json
import re
import unittest

import helpers

from eval_coach import lessons as L
from eval_coach import resources, state

LESSON_ORDER = ["p5-mission", "p5-load-bearing", "p5-map-it", "p5-cut-and-measure", "p5-worked-example", "p5-handoff"]
CAPS = {"p5-mission": 450, "p5-load-bearing": 300, "p5-map-it": 300, "p5-cut-and-measure": 300,
        "p5-worked-example": 300, "p5-handoff": 400}
MISSION_TEXT = ("Understand which instructions in a prompt earn their place, and show someone else how to check your "
                "work from a folder alone.")
MISSION_LABELS = ("**The goal.**", "**Why it matters to you.**", "**What you will do.**", "**What you leave with.**")
STEP_CHECK_STEPS = ["audit-start", "audit-map", "audit-hypothesis", "audit-edit", "audit-measure", "audit-decide",
                    "audit-package", "audit-handoff"]
NEW_TERMS = {"Direction": "idea", "Load-bearing": "idea"}
LAST = "p5-handoff"

BANNED = (
    ("did not help", r"did not help"), ("no benefit", r"no benefit"), ("did better", r"did better"),
    ("pick the best answer", r"(?:pick|choose|take) (?:your|the) best answer"),
    ("session", r"\bsessions?\b"), ("presenter", r"\bpresenters?\b"), ("facilitator", r"\bfacilitators?\b"),
    ("room", r"\brooms?\b"), ("breakout", r"\bbreakouts?\b"), ("handout", r"\bhandouts?\b"),
    ("neighbor", r"\bneighbou?rs?\b"), ("clock", r"\bclocks?\b"), ("Copilot Chat", r"copilot\s+chat"),
    ("Northwind", r"Northwind"),
    ("group work", r"\bswap\b|\bpartner\b|share \w+ with|discuss \w+ with|contact |reach out|office hours|"
                   r"AIR discussion"),
    ("submission step", r"https?://|\bupload\b|\bsubmission form\b|\bsend (?:it|them) to\b|\bhow to submit\b"),
)
STAGE_THREE = re.compile(r"stage\s*3|certif", re.I)
BARE_CLI = re.compile(r"\bCLIs?\b")


def course_data():
    return json.loads(resources.read_text("content/part-5-lessons.json"))


def glossary_terms():
    return json.loads(resources.read_text("content/glossary.json"))["terms"]


def lesson(lesson_id):
    return next(x for x in course_data()["lessons"] if x["id"] == lesson_id)


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)


def passage(body, label):
    return body.split(label, 1)[1].split("\n\n")[0]


class Shape(unittest.TestCase):
    def test_the_lessons_are_in_the_course_order_and_pass_the_schema(self):
        self.assertEqual([x["id"] for x in course_data()["lessons"]], LESSON_ORDER)
        self.assertEqual([item for kind, item in state.COURSE_5 if kind == "lesson"], LESSON_ORDER)
        self.assertEqual(course_data()["mission"], MISSION_TEXT)
        self.assertEqual(course_data()["placement"], [])
        L.validate_course(course_data(), L.validate_glossary({"terms": glossary_terms()}), state.PART_5)

    def test_bodies_stay_within_their_caps(self):
        for lesson_id, cap in CAPS.items():
            with self.subTest(lesson=lesson_id):
                self.assertLessEqual(L.word_count(lesson(lesson_id)["body"]), cap)

    def test_no_lesson_is_skippable(self):
        for item in course_data()["lessons"]:
            self.assertIs(item["skippable"], False, item["id"])

    def test_the_mission_has_the_four_passages_in_order_and_no_questions(self):
        mission = lesson("p5-mission")
        body = mission["body"]
        self.assertEqual((mission["activities"], mission["retrieval"]), ([], []))
        self.assertTrue(body.startswith("**The goal.**"))
        positions = [body.index(label) for label in MISSION_LABELS]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(len(re.findall(r"(?m)^\*\*[^*\n]+\.\*\*", body)), 4)
        self.assertIn(MISSION_TEXT, passage(body, "**The goal.**"))
        for absent in ("sounds sure of itself", "you-are-here", "six-part"):
            self.assertNotIn(absent, body)

    def test_the_mission_names_the_leaner_prompt_the_log_entry_the_folder_and_practice_only(self):
        body = lesson("p5-mission")["body"]
        leave = passage(body, "**What you leave with.**")
        self.assertIn("leaner prompt you can defend", leave)
        self.assertIn("log entry", leave)
        self.assertIn("without asking where anything is", leave)
        self.assertIn("for practice only and never something to submit", body)

    def test_each_later_lesson_opens_with_the_method_then_the_idea_and_keeps_mechanics_to_one_passage(self):
        for lesson_id in LESSON_ORDER[1:]:
            body = lesson(lesson_id)["body"]
            with self.subTest(lesson=lesson_id):
                self.assertTrue(body.startswith("**In the method.**"))
                self.assertLess(body.index("**In the method.**"), body.index("**The idea.**"))
                self.assertEqual(body.count("**How this course does it.**"), 1)
                self.assertLess(body.index("**The idea.**"), body.index("**How this course does it.**"))
                mechanics = passage(body, "**How this course does it.**")
                self.assertLessEqual(L.word_count(mechanics), 120)
                self.assertIn("Other approaches work too", mechanics)
                self.assertIn("answer them or move on", body)
                outside = body.replace(mechanics, "")
                for mechanic in ("attempt folder", "iteration-log.md", "audit-map.md", "run-1"):
                    self.assertNotIn(mechanic, outside)

    def test_each_later_lesson_has_activities_review_questions_and_sources(self):
        for lesson_id in LESSON_ORDER[1:]:
            data = lesson(lesson_id)
            with self.subTest(lesson=lesson_id):
                self.assertGreaterEqual(len(data["activities"]), 1)
                self.assertGreaterEqual(len(data["retrieval"]), 2)
                self.assertTrue(data["primary_source"]["why"].strip())
                self.assertIn(data["primary_source"]["ref"], [s["ref"] for s in data["sources"]])

    def test_activity_types_are_existing_ones_and_nothing_gates_continue(self):
        types = {a["type"] for x in course_data()["lessons"] for a in x["activities"]}
        self.assertTrue(types <= {"choice", "order", "sort", "reflection"}, types)

    def test_options_have_equal_word_counts_and_one_right_answer_everywhere(self):
        data = course_data()
        groups = [a for x in data["lessons"] for a in x["activities"] + x["retrieval"] if "options" in a]
        groups += data["step_checks"]
        self.assertGreaterEqual(len(groups), 20)
        for group in groups:
            with self.subTest(item=group["id"]):
                self.assertEqual(len({L.word_count(o["text"]) for o in group["options"]}), 1)
                self.assertEqual(sum(1 for o in group["options"] if o["correct"]), 1)

    def test_every_source_is_a_readable_bundled_file_and_nothing_is_external(self):
        refs = {s["ref"] for x in course_data()["lessons"] for s in x["sources"] + [x["primary_source"]]}
        self.assertTrue(refs)
        for ref in refs:
            with self.subTest(ref=ref):
                self.assertTrue(ref.startswith("kit:part5/"))
                self.assertTrue(L.kit_ref_allowed(ref))
                self.assertTrue(resources.read_text(L.kit_read_path(ref)).strip())

    def test_related_lessons_and_glossary_terms_exist(self):
        known = {t["term"].casefold() for t in glossary_terms()}
        for item in course_data()["lessons"]:
            for other in item["related"]["lessons"]:
                self.assertIn(other, LESSON_ORDER)
            for term in item["related"]["glossary"]:
                self.assertIn(term.casefold(), known, term)
        used = {t.casefold() for x in course_data()["lessons"] for t in x["related"]["glossary"]}
        for term in NEW_TERMS:
            self.assertIn(term.casefold(), used, term)


class Teaching(unittest.TestCase):
    def test_the_two_questions_are_named_and_kept_apart(self):
        body = lesson("p5-load-bearing")["body"]
        self.assertIn("**Which rule does this serve?**", body)
        self.assertIn("**What would be lost without it?**", body)
        self.assertIn("A link to a rule is a reason to look closer, not proof", body)
        kit = resources.read_text("kit/part5/load-bearing.md")
        self.assertIn("**Which rule does this serve?**", kit)
        self.assertIn("**What would be lost without it?**", kit)

    def test_three_kinds_of_direction_are_contrasted_and_a_gap_is_not_filler(self):
        body = lesson("p5-load-bearing")["body"]
        for text in ("A useful one", "A redundant one", "That is not filler", "never invent a rule link"):
            self.assertIn(text, body)

    def test_the_share_is_exact_never_rounded_and_the_threshold_is_not_permission(self):
        body = lesson("p5-map-it")["body"]
        self.assertIn("9 of 10 meets 90%, and 8 of 9 does not", body)
        self.assertIn("never rounded up", body)
        self.assertIn("The 90% is the rubric's number, and mapping is this course's way of teaching it", body)
        self.assertIn("not permission to keep filler", body)
        self.assertIn("separately", body)
        self.assertIn("You can finish the audit below 90%", body)

    def test_the_cut_lesson_covers_prediction_first_unchanged_score_a_drop_and_a_green_score(self):
        body = lesson("p5-cut-and-measure")["body"]
        for text in ("before anything is scored", "a simpler prompt with an unchanged score", "valid result and not a gain",
                     "Never change the checker", "A green score is not proof", "same model and the same rules"):
            self.assertIn(text, body)

    def test_the_handoff_names_the_package_the_rerun_and_what_a_score_does_not_prove(self):
        body = lesson(LAST)["body"]
        for text in ("direction map and your log", "A README is optional", "starts no AI",
                     "checker that reads a file outside the folder fails",
                     "does not show that the prompt works on another AI", "nor does it judge your reasoning"):
            self.assertIn(text, body)

    def test_the_last_lesson_points_to_part_6_and_my_own_task_and_nothing_else_does(self):
        self.assertIn("Part 6 is where you choose My own task", lesson(LAST)["body"])
        for item in course_data()["lessons"]:
            if item["id"] != LAST:
                with self.subTest(lesson=item["id"]):
                    self.assertNotIn("Part 6", "\n".join(strings(item)))

    def test_stage_3_is_named_only_in_the_optional_note_of_the_last_lesson(self):
        data = course_data()
        for item in data["lessons"]:
            text = "\n".join(strings(item))
            if item["id"] == LAST:
                label = "**Stage 3 note (optional).**"
                self.assertEqual(len(STAGE_THREE.findall(text)),
                                 len(STAGE_THREE.findall(label + passage(item["body"], label))))
                self.assertGreaterEqual(len(STAGE_THREE.findall(text)), 1)
                continue
            self.assertIsNone(STAGE_THREE.search(text), item["id"])
        self.assertIsNone(STAGE_THREE.search("\n".join(strings(data["step_checks"]))))
        self.assertIsNone(STAGE_THREE.search("\n".join(strings(glossary_terms()[-2:]))))
        note = passage(lesson(LAST)["body"], "**Stage 3 note (optional).**")
        self.assertIn("nothing in this note is needed to finish this Part", note)
        self.assertIn("decide what to submit", note)
        self.assertIsNone(re.search(r"\b20\d\d\b|https?://|@|\bupload\b", note))
        self.assertLessEqual(L.word_count(note), 70)

    def test_the_stage_3_note_gates_nothing(self):
        for activity in lesson(LAST)["activities"]:
            self.assertNotIn("Stage 3", json.dumps(activity))

    def test_the_evidence_wording_is_the_course_wording(self):
        text = "\n".join(strings(course_data()))
        self.assertIn("unchanged score", text)
        self.assertIn("not a gain", text)
        self.assertNotRegex(" ".join(text.split()), r"(?i)\b(?:did not help|no benefit|did better|pick your best answer)\b")

    def test_every_mention_of_the_practice_task_is_practice_only(self):
        for item in course_data()["lessons"]:
            body = item["body"]
            if "Practice task" in body:
                with self.subTest(lesson=item["id"]):
                    self.assertRegex(body, r"for practice only")
                    self.assertNotRegex(body.lower(), r"submit (?:the|your) practice")

    def test_no_banned_word_or_phrase_is_in_the_lessons_or_the_new_glossary_entries(self):
        entries = [t for t in glossary_terms() if t["term"] in NEW_TERMS]
        self.assertEqual({t["term"] for t in entries}, set(NEW_TERMS))
        for where, text in [("lessons", " ".join("\n".join(strings(course_data())).split())),
                            ("glossary", " ".join("\n".join(strings(entries)).split()))]:
            for name, pattern in BANNED:
                with self.subTest(where=where, banned=name):
                    self.assertIsNone(re.search(pattern, text, re.I))

    def test_the_lessons_say_part_and_never_a_bare_cli(self):
        text = "\n".join(strings(course_data()))
        self.assertIsNone(BARE_CLI.search(text))
        self.assertNotRegex(text, r"(?i)\bsessions?\b")


class Glossary(unittest.TestCase):
    def test_direction_and_load_bearing_are_defined_once_each(self):
        terms = glossary_terms()
        for term, kind in NEW_TERMS.items():
            matches = [t for t in terms if t["term"].casefold() == term.casefold()]
            with self.subTest(term=term):
                self.assertEqual(len(matches), 1)
                self.assertEqual(matches[0]["kind"], kind)
                self.assertEqual(matches[0]["lesson"], "p5-load-bearing")
                self.assertIs(matches[0]["card"], False)

    def test_the_two_questions_are_in_the_load_bearing_entry(self):
        entry = next(t for t in glossary_terms() if t["term"] == "Load-bearing")
        self.assertIn("which rule does it serve", entry["meaning"])
        self.assertIn("what would be lost without it", entry["meaning"])
        self.assertIn("not proof", entry["meaning"])


class StepChecks(unittest.TestCase):
    def test_there_is_one_quick_check_for_each_of_the_eight_steps(self):
        checks = course_data()["step_checks"]
        self.assertEqual([c["step"] for c in checks], STEP_CHECK_STEPS)
        self.assertEqual(STEP_CHECK_STEPS, list(state.PART_5.step_ids))

    def test_step_checks_never_gate_and_use_the_evidence_wording(self):
        text = " ".join("\n".join(strings(course_data()["step_checks"])).split())
        self.assertIn("simpler prompt that has an unchanged score", text)
        self.assertNotRegex(text, r"(?i)\b(?:did not help|no benefit|did better)\b")


if __name__ == "__main__":
    unittest.main()
