"""Part 5's evidence gate, direction map and load-bearing share (OpenSpec change part-5-course, task 1.1).

The gate runs over Part 4's real attempt engine on the stand-in files. Nothing here calls an AI, and every check is
proved to leave the participant's files as they were."""
from __future__ import annotations

import unittest

from test_part_4_attempts import Base, DROP_C6, HYPOTHESIS, log_entry
from eval_coach import audit


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class Gate(Base):
    def keep(self, **kwargs):
        n, _ = self.run_attempt(decide="keep", **kwargs)
        self.write_log(self.log_for((n, "kept")))
        return n

    def check(self, skipped=False):
        before = tree(self.proj)
        result = audit.audit_start_check(self.attempts, skipped=skipped)
        self.assertEqual(tree(self.proj), before, "the gate must not write a file")
        return result

    def test_a_kept_attempt_with_matching_evidence_starts_the_audit(self):
        self.keep()
        result = self.check()
        self.assertEqual((result["ok"], result["codes"], result["kept"]), (True, [], 1))
        self.assertFalse(result["practice_offered"])

    def test_the_audit_starts_from_the_kept_attempt_when_the_second_edit_was_undone(self):
        self.keep()
        n, _ = self.run_attempt(sources=(4, 4, 4, 4, 4), decide="undo")
        self.write_log(self.log_for((1, "kept"), (n, "undone")))
        result = self.check()
        self.assertEqual((result["ok"], result["kept"]), (True, 1))
        self.assertEqual(self.attempts.manifest()[1]["decision"], "undone")

    def test_each_change_to_a_kept_file_is_named_by_its_own_code(self):
        cases = {
            "prompt_changed": lambda ap: ap.prompt.write_text("A different prompt.\n", encoding="utf-8"),
            "rules_changed": lambda ap: ap.test_cases.write_text(ap.test_cases.read_text(encoding="utf-8") + "\nx\n",
                                                                 encoding="utf-8"),
            "checker_changed": lambda ap: ap.check_py.write_text(ap.check_py.read_text(encoding="utf-8") + "\n# x\n",
                                                                 encoding="utf-8"),
            "answers_changed": lambda ap: ap.run_file(3).write_text("another answer", encoding="utf-8"),
        }
        for code, change in cases.items():
            with self.subTest(code=code):
                self.setUp()
                self.keep()
                change(self.paths.attempt(1))
                result = self.check()
                self.assertEqual(result["codes"], [code])
                self.assertFalse(result["ok"])
                self.assertTrue(result["practice_offered"])
                self.assertEqual(len(result["reasons"]), 1)

    def test_four_answers_instead_of_five_is_answers_changed_and_nothing_is_repaired(self):
        self.keep()
        self.paths.attempt(1).run_file(5).unlink()
        result = self.check()
        self.assertEqual(result["codes"], ["answers_changed"])
        self.assertFalse(self.paths.attempt(1).run_file(5).exists())

    def test_missing_results_are_named(self):
        self.keep()
        self.paths.attempt(1).results.unlink()
        self.assertEqual(self.check()["codes"], ["results_missing"])

    def test_a_log_entry_that_differs_from_the_saved_results_is_a_log_mismatch(self):
        n, _ = self.run_attempt(decide="keep")
        head, _, tail = self.log_for((n, "kept")).rpartition("5/5")
        self.write_log(head + "4/5" + tail)
        self.assertEqual(self.check()["codes"], ["log_mismatch"])

    def test_a_missing_log_entry_is_a_log_mismatch(self):
        self.run_attempt(decide="keep")
        self.assertEqual(self.check()["codes"], ["log_mismatch"])

    def test_a_different_set_of_rules_is_coverage_changed_and_never_a_gain(self):
        n = self.attempts.start()["n"]
        self.paths.attempt(n).check_py.write_text(DROP_C6, encoding="utf-8")
        self.attempts.save_hypothesis(n, HYPOTHESIS)
        self.answers(n)
        self.attempts.score(n)
        self.attempts.rerun_iteration_zero()
        self.attempts.decide(n, "keep")
        self.write_log(self.log_for((n, "kept")))
        result = self.check()
        self.assertEqual(result["codes"], ["coverage_changed"])
        self.assertIn("different set of rules", result["reasons"][0])

    def test_iteration_zero_is_the_kept_version_when_nothing_was_kept(self):
        self.write_log(self.log_for())
        result = self.check()
        self.assertEqual((result["ok"], result["kept"]), (True, 0))

    def test_iteration_zero_with_no_results_or_a_changed_log_or_answers_is_refused(self):
        self.write_log(self.log_for())
        self.zero = None
        self.assertEqual(self.check()["codes"], ["results_missing"])
        self.setUp()
        self.assertEqual(self.check()["codes"], ["log_mismatch"])  # the log has no Iteration 0 entry
        self.setUp()
        self.write_log(self.log_for())
        self.progress["steps"]["baseline"]["run_runs_hash"] = "not-the-saved-hash"
        self.assertEqual(self.check()["codes"], ["answers_changed"])

    def test_a_skipped_part_4_or_no_baseline_offers_the_practice_path(self):
        self.write_log(self.log_for())
        skipped = self.check(skipped=True)
        self.assertEqual((skipped["ok"], skipped["codes"], skipped["practice_offered"]),
                         (False, ["part_4_skipped"], True))
        self.assertIn("practice only", skipped["practice_text"])
        self.progress["done"] = []
        self.assertEqual(self.check()["codes"], ["no_baseline"])


RULES = ["C1", "C2", "C3"]


def table(*rows, header=True):
    lines = ["| # | Direction | Rule | Reason |", "| --- | --- | --- | --- |"] if header else []
    return "\n".join(lines + [f"| {r} |" for r in rows]) + "\n"


class DirectionMap(unittest.TestCase):
    def mapped(self, count, total):
        rows = [f"{i} | Direction {i} | C1 |" for i in range(1, count + 1)]
        rows += [f"{i} | Filler {i} | no rule | decorative" for i in range(count + 1, total + 1)]
        return audit.check_map(table(*rows), RULES)

    def test_eight_of_nine_does_not_meet_and_nine_of_ten_does(self):
        eight, nine = self.mapped(8, 9), self.mapped(9, 10)
        self.assertEqual((eight["mapped"], eight["total"], eight["share"]["meets"], eight["share"]["percent"]),
                         (8, 9, False, 88))
        self.assertIn("does not meet the 90% mark", audit.share_text(eight))
        self.assertIn("8 of 9", audit.share_text(eight))
        self.assertEqual((nine["share"]["meets"], nine["share"]["percent"]), (True, 90))
        self.assertIn("9 of 10", audit.share_text(nine))
        self.assertIn("meets the 90% mark", audit.share_text(nine))

    def test_the_share_is_never_rounded_up(self):
        self.assertFalse(audit.share(899, 1000)["meets"])
        self.assertTrue(audit.share(900, 1000)["meets"])
        self.assertEqual(audit.share(899, 1000)["percent"], 89)

    def test_zero_directions_show_no_share_and_do_not_meet(self):
        report = audit.check_map(table(), RULES)
        self.assertEqual((report["total"], report["share"], report["complete"]), (0, None, False))
        self.assertIn("no directions yet", report["problems"][0])
        self.assertIn("not met", audit.share_text(report))
        self.assertFalse(audit.share(0, 0)["meets"])

    def test_a_missing_file_says_what_it_is_and_changes_nothing(self):
        report = audit.check_map(None, RULES)
        self.assertFalse(report["exists"])
        self.assertIn("audit-map.md", report["problems"][0])
        self.assertIn("project folder", report["problems"][0])

    def test_an_unknown_rule_id_names_the_row(self):
        report = audit.check_map(table("1 | Say hi | C1 |", "2 | Be brief | C9 |"), RULES)
        self.assertEqual(report["unknown"], ["2"])
        self.assertEqual((report["mapped"], report["total"]), (1, 2))
        self.assertFalse(report["complete"])
        self.assertIn("Row 2 names C9", report["problems"][0])
        self.assertIn("not one of your rules", report["problems"][0])

    def test_text_in_the_rule_column_that_is_no_rule_id_is_an_unknown_rule(self):
        report = audit.check_map(table("1 | Say hi | the tone rule |"), RULES)
        self.assertEqual(report["unknown"], ["1"])

    def test_a_row_with_neither_rule_nor_reason_still_needs_a_decision(self):
        rows = [f"{i} | Direction {i} | C2 |" for i in range(1, 10)] + ["10 | Undecided | |"]
        report = audit.check_map(table(*rows), RULES)
        self.assertEqual(report["undecided"], ["10"])
        self.assertEqual(report["summary"], "9 of 10 directions have a rule. One still needs a decision.")
        self.assertFalse(report["complete"])

    def test_several_open_rows_are_counted_in_words(self):
        report = audit.check_map(table("1 | a | C1 |", "2 | b | |", "3 | c | |", "4 | d | |"), RULES)
        self.assertEqual(report["summary"], "1 of 4 directions have a rule. Three still need a decision.")

    def test_a_short_row_is_an_open_row(self):
        report = audit.check_map(table("1 | a | C1 |", "2 | Say hi"), RULES)
        self.assertEqual(report["undecided"], ["2"])

    def test_a_coverage_gap_is_flagged_not_counted_and_does_not_hold_the_audit_back(self):
        report = audit.check_map(table("1 | a | C1 |", "2 | Keep the date | no rule | gap: nothing checks the date"), RULES)
        self.assertEqual((report["gaps"], report["mapped"], report["total"], report["complete"]), (["2"], 1, 2, True))
        self.assertIn("coverage gap", report["problems"][0])
        self.assertFalse(report["lean"] or report["share"]["meets"])

    def test_a_reason_without_a_rule_counts_toward_complete_not_toward_the_share(self):
        report = audit.check_map(table("1 | a | C1 |", "2 | Filler | no rule | said twice already"), RULES)
        self.assertEqual((report["reasoned"], report["mapped"], report["complete"], report["lean"]),
                         (["2"], 1, True, False))

    def test_one_direction_serving_two_rules_is_one_row(self):
        report = audit.check_map(table("1 | a | C1, C3 |"), RULES)
        self.assertEqual((report["mapped"], report["total"], report["lean"]), (1, 1, True))

    def test_the_example_row_and_blank_rows_are_not_directions(self):
        report = audit.check_map(audit.starter_text(), RULES)
        self.assertEqual(report["total"], 0)
        self.assertIn("no directions yet", report["problems"][0])

    def test_columns_are_found_by_their_headings(self):
        text = "| Reason | Rule | # | Direction |\n| --- | --- | --- | --- |\n| | C2 | 1 | Say hi |\n"
        report = audit.check_map(text, RULES)
        self.assertEqual((report["mapped"], report["total"]), (1, 1))

    def test_the_starter_is_create_only(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "audit-map.md"
            self.assertTrue(audit.write_starter(path))
            path.write_text("my own map", encoding="utf-8")
            self.assertFalse(audit.write_starter(path))
            self.assertEqual(path.read_text(encoding="utf-8"), "my own map")


class Outcomes(unittest.TestCase):
    def report(self, mapped, total):
        rows = [f"{i} | d | C1 |" for i in range(1, mapped + 1)] + [f"{i} | d | no rule | filler" for i in range(mapped + 1, total + 1)]
        return audit.check_map(table(*rows), RULES)

    def test_complete_but_below_the_criterion_reports_the_two_separately(self):
        result = audit.outcome(self.report(8, 9), cut_documented=True, package_built=True, rerun_ok=True)
        self.assertTrue(result["complete"])
        self.assertFalse(result["meets"])
        self.assertIn("not meet", result["meets_text"])
        self.assertIn("two separate results", result["separate_text"])

    def test_meets_the_criterion_but_not_complete_before_the_rerun(self):
        result = audit.outcome(self.report(10, 10), cut_documented=True, package_built=True, rerun_ok=False)
        self.assertEqual((result["complete"], result["meets"]), (False, True))
        self.assertIn("rerun your package", result["complete_text"])

    def test_every_missing_part_is_listed(self):
        result = audit.outcome(audit.check_map(None, RULES), False, False, False)
        self.assertEqual(len(result["todo"]), 3)
        self.assertFalse(result["meets"])


if __name__ == "__main__":
    unittest.main()
