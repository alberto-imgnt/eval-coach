"""Part 5's package and relocated rerun (OpenSpec change part-5-course, task 1.4) on both tracks, on the stand-in files.
No AI is called, and the rerun is proved to leave the originals as they were."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest import mock

from test_part_4_attempts import HYPOTHESIS
from test_part_5_round import PREDICTION, RoundBase
from eval_coach import baseline, package as P

MAP = "| # | Direction | Rule | Reason |\n| - | - | - | - |\n| 1 | Name the Blocker | C3 | |\n"


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}


class PackageBase(RoundBase):
    def setUp(self):
        super().setUp()
        self.pkg = P.Package(self.round)

    def ready(self):
        """Part 4 keeps attempt 1, the audit starts from it, and the direction map is saved."""
        self.begin()
        self.paths.audit_map.write_text(MAP, encoding="utf-8")

    def folder(self):
        return self.paths.part5_package()

    def keep_cut(self):
        self.ready()
        n, _ = self.run_cut(decide="keep")
        self.log_with_cut(n, "kept")
        return n

    def keep_part_4_with(self, change):
        """Part 4 keeps an attempt whose checker or config `change` rewrote before it was scored."""
        n = self.part4.start()["n"]
        ap = self.paths.attempt(n)
        change(ap)
        self.part4.save_hypothesis(n, HYPOTHESIS)
        self.answers(n)
        self.part4.score(n)
        self.part4.decide(n, "keep")
        self.write_log(self.log_for((n, "kept")))
        self.round.choose_start("own")
        self.paths.audit_map.write_text(MAP, encoding="utf-8")


class Build(PackageBase):
    def test_the_package_holds_the_kept_cut_and_the_list_of_files(self):
        self.keep_cut()
        result = self.pkg.build()
        wanted = {"prompt.md", "test-cases.md", "check.py", "audit-map.md", "iteration-log.md", "HOW-TO-RUN.txt",
                  *(f"runs/run-{n}.txt" for n in range(1, 6))}
        self.assertEqual(set(result["files"]), wanted)
        self.assertEqual(set(tree(self.folder())), wanted)
        self.assertEqual((self.folder() / "prompt.md").read_bytes(), self.paths.part5_attempt(1).prompt.read_bytes())
        self.assertEqual((self.folder() / "audit-map.md").read_bytes(), self.paths.audit_map.read_bytes())
        self.assertEqual((self.folder() / "iteration-log.md").read_bytes(), (self.proj / "iteration-log.md").read_bytes())
        self.assertFalse(result["practice_only"])
        self.assertIn("python check.py", (self.folder() / "HOW-TO-RUN.txt").read_text(encoding="utf-8"))

    def test_an_undone_cut_leaves_the_kept_version_in_the_package(self):
        self.ready()
        n = self.round.start()["n"]
        self.paths.part5_attempt(n).prompt.write_text("A cut prompt nobody keeps.\n", encoding="utf-8")
        self.round.save_hypothesis(n, PREDICTION)
        self.cut_answers(n)
        self.round.score(n)
        self.round.decide(n, "undo")
        self.write_log(self.log_for((1, "kept")))
        self.pkg.build()
        self.assertEqual((self.folder() / "prompt.md").read_bytes(), self.paths.attempt(1).prompt.read_bytes())
        self.assertNotIn("nobody keeps", (self.folder() / "prompt.md").read_text(encoding="utf-8"))
        self.assertEqual(self.round.manifest()[0]["decision"], "undone")

    def test_nothing_original_is_changed_by_building(self):
        self.keep_cut()
        before = tree(self.proj)
        self.pkg.build()
        after = tree(self.proj)
        self.assertEqual({k: v for k, v in after.items() if "package" not in k}, before)

    def test_a_missing_saved_answer_names_the_one_the_checker_needs(self):
        self.keep_cut()
        self.paths.part5_attempt(1).run_file(5).unlink()
        error = self.code(self.pkg.build)
        self.assertEqual(error.code, "answer_missing")
        self.assertEqual(error.message, "The checker needs the fifth saved answer. Add it to the package and try again.")
        self.assertFalse(self.folder().exists())

    def test_a_missing_map_is_named(self):
        self.keep_cut()
        self.paths.audit_map.unlink()
        error = self.code(self.pkg.build)
        self.assertEqual(error.code, "file_missing")
        self.assertIn("audit-map.md", error.message)

    def test_a_cut_still_waiting_for_its_decision_is_refused(self):
        self.ready()
        self.run_cut()
        self.assertEqual(self.code(self.pkg.build).code, "undecided")

    def test_a_file_you_changed_in_the_package_is_never_overwritten(self):
        self.keep_cut()
        self.pkg.build()
        (self.folder() / "audit-map.md").write_text("my notes\n", encoding="utf-8")
        self.paths.audit_map.write_text(MAP.replace("Blocker", "Need"), encoding="utf-8")
        result = self.pkg.build()
        self.assertEqual((self.folder() / "audit-map.md").read_text(encoding="utf-8"), "my notes\n")
        self.assertEqual(result["kept_existing"], ["audit-map.md"])
        self.assertIn("left as it is", result["text"])

    def test_a_package_file_nobody_changed_is_replaced_by_the_new_copy(self):
        self.keep_cut()
        self.pkg.build()
        newer = MAP.replace("Blocker", "Need")
        self.paths.audit_map.write_text(newer, encoding="utf-8")
        result = self.pkg.build()
        self.assertEqual((self.folder() / "audit-map.md").read_text(encoding="utf-8"), newer)
        self.assertEqual(result["kept_existing"], [])

    def test_the_progress_block_holds_hashes_only(self):
        self.keep_cut()
        self.pkg.build()
        block = self.progress["parts"]["part-5"]
        self.assertEqual(block["package_hash"], P.folder_hash(self.folder()))
        self.assertTrue(all(len(v) == 64 for v in block["package_files"].values()))


class Rerun(PackageBase):
    def test_the_package_reproduces_the_log_from_another_folder(self):
        self.keep_cut()
        self.pkg.build()
        before = tree(self.proj)
        made = []
        real = tempfile.mkdtemp

        def spy(*args, **kwargs):
            path = real(*args, **kwargs)
            made.append(path)
            return path

        with mock.patch.object(tempfile, "mkdtemp", spy):
            result = self.pkg.rerun()
        self.assertTrue(result["ok"] and result["matches"], result)
        self.assertEqual(result["counts"]["C1"], {"passes": 5, "checked_runs": 5})
        self.assertIn("results match your log", result["text"])
        self.assertEqual(tree(self.proj), before)
        self.assertTrue(made and not any(os.path.exists(m) for m in made), "the temporary folder is removed")
        self.assertTrue(self.pkg.status()["rerun_ok"])

    def test_the_rerun_runs_elsewhere_with_no_project_path_and_no_credential(self):
        self.keep_cut()
        self.pkg.build()
        seen = {}
        real = baseline.run_checks

        def spy(project, track="script", env=None, **options):
            seen.update(project=Path(project), env=dict(env or {}))
            return real(project, track, env=env, **options)

        with mock.patch.dict(os.environ, {"MY_SERVICE_API_KEY": "secret-value", "WHERE_IS_IT": str(self.proj)}), \
                mock.patch.object(baseline, "run_checks", spy):
            self.assertTrue(self.pkg.rerun()["matches"])
        self.assertNotIn(self.proj, seen["project"].parents)
        self.assertNotEqual(seen["project"], self.folder())
        self.assertNotIn("MY_SERVICE_API_KEY", seen["env"])
        self.assertFalse([v for v in seen["env"].values() if str(self.proj) in v])

    def test_a_log_that_differs_from_the_checker_is_reported_and_is_not_a_proven_handoff(self):
        self.keep_cut()
        self.pkg.build()
        log = self.folder() / "iteration-log.md"
        head, _, tail = log.read_text(encoding="utf-8").rpartition("5/5")
        log.write_text(head + "3/5" + tail, encoding="utf-8")
        result = self.pkg.rerun()
        self.assertTrue(result["ok"])
        self.assertFalse(result["matches"])
        self.assertIn("results differ from your log", result["text"])
        self.assertFalse(self.pkg.status()["rerun_ok"])

    def test_a_checker_that_only_works_in_its_original_folder_names_the_file_it_missed(self):
        self.ready()
        n = self.round.start()["n"]
        cut = self.paths.part5_attempt(n)
        (cut.project / "extra-rules.txt").write_text("not packaged\n", encoding="utf-8")
        cut.check_py.write_text("open('extra-rules.txt').close()\n" + cut.check_py.read_text(encoding="utf-8"),
                                encoding="utf-8")
        self.round.save_hypothesis(n, PREDICTION)
        self.cut_answers(n)
        self.round.score(n)
        self.round.decide(n, "keep")
        self.log_with_cut(n, "kept")
        self.pkg.build()
        result = self.pkg.rerun()
        self.assertFalse(result["ok"])
        self.assertEqual(result["missing"], "extra-rules.txt")
        self.assertIn("extra-rules.txt", result["text"])
        self.assertFalse(self.pkg.status()["rerun_ok"])

    def test_a_package_missing_an_answer_is_refused_before_it_runs(self):
        self.keep_cut()
        self.pkg.build()
        (self.folder() / "runs" / "run-4.txt").unlink()
        error = self.code(self.pkg.rerun)
        self.assertEqual(error.code, "answer_missing")
        self.assertIn("fourth", error.message)

    def test_a_package_that_was_not_built_is_refused(self):
        self.keep_cut()
        self.assertEqual(self.code(self.pkg.rerun).code, "package_missing")

    def test_changing_the_package_after_the_rerun_makes_the_result_old(self):
        self.keep_cut()
        self.pkg.build()
        self.pkg.rerun()
        (self.folder() / "HOW-TO-RUN.txt").write_text("edited", encoding="utf-8")
        status = self.pkg.status()
        self.assertTrue(status["changed_since_build"])
        self.assertFalse(status["rerun_ok"])

    def test_an_unsafe_checker_is_refused_and_not_run(self):
        self.keep_cut()
        self.pkg.build()
        checker = self.folder() / "check.py"
        checker.write_text(checker.read_text(encoding="utf-8") + "\nimport socket\n", encoding="utf-8")
        result = self.pkg.rerun()
        self.assertFalse(result["ok"])
        self.assertTrue(result["problems"])


class PromptfooPackage(PackageBase):
    track = "promptfoo"

    def test_the_package_holds_the_config_and_reruns_offline_from_another_folder(self):
        self.keep_cut()
        self.pkg.build()
        text = (self.folder() / "HOW-TO-RUN.txt").read_text(encoding="utf-8")
        self.assertIn("promptfoo@0.125.1", text)
        self.assertTrue((self.folder() / "promptfooconfig.yaml").is_file())
        self.assertFalse((self.folder() / "check.py").exists())
        original = self.paths.part5_attempt(1).config_yaml.read_bytes()
        self.fake.calls.clear()
        result = self.pkg.rerun()
        self.assertTrue(result["ok"] and result["matches"], result)
        call = self.fake.calls[-1]
        self.assertNotIn(str(self.proj), call["cwd"])
        self.assertEqual(call["env"].get("npm_config_offline"), "true")
        self.assertIn("--filter-pattern", call["argv"])
        self.assertEqual(self.paths.part5_attempt(1).config_yaml.read_bytes(), original)
        self.assertEqual((self.folder() / "promptfooconfig.yaml").read_bytes(), original)

    def test_a_local_file_the_config_reads_is_in_the_package(self):
        def change(ap):
            (ap.project / "rubric.txt").write_text("the rubric\n", encoding="utf-8")
            ap.config_yaml.write_text(ap.config_yaml.read_text(encoding="utf-8").replace(
                "tests:", "# reads file://rubric.txt\ntests:", 1), encoding="utf-8")

        self.keep_part_4_with(change)
        self.pkg.build()
        self.assertEqual((self.folder() / "rubric.txt").read_text(encoding="utf-8"), "the rubric\n")
