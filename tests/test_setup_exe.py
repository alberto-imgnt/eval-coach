"""Runs the real packaging/stub (eval-coach.exe), assembled with a stand-in app, under a scrubbed PATH and a temporary profile.

Nothing here touches the real %USERPROFILE%. The stub is built once with the pinned values from
packaging/runtime-manifest.json; the tests that unpack Python need the spike's downloaded archive.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
import zipapp
from pathlib import Path

from helpers import ROOT

if sys.platform != "win32":
    raise unittest.SkipTest("this tests the Windows launcher")
if shutil.which("go") is None:
    raise unittest.SkipTest("Go is needed to build the launcher stub")

sys.path.insert(0, str(ROOT / "tools"))
import build_pyz  # noqa: E402
from test_setup_cmd import (  # noqa: E402
    ARCHIVE, PRIVATE_FIXTURE, STUB_MAIN, SYSTEM_ROOT, needs_archive, needs_private_python,
    real_python_dir, rmtree_with_retries,
)

TMP_ROOT = ROOT / "tests" / ".tmp-setup-exe"
EXE_NAME = "eval-coach.exe"
REAL_PROFILE_RUNTIME = Path(os.environ["USERPROFILE"]) / ".eval-coach" / "runtime"
PORTAL = "Company Portal or Software Center"

SHIM_SOURCE = """package main

import (
\t"os"
\t"time"
)

var mode string

func main() {
\tswitch mode {
\tcase "marker":
\t\tos.WriteFile(os.Getenv("EC_SHIM_MARKER"), []byte("ran"), 0o644)
\tcase "hang":
\t\ttime.Sleep(120 * time.Second)
\tcase "noise":
\t\tos.Stdout.WriteString("Python 3.12.0\\r\\n")
\t}
}
"""

STUB_BYTES = b""
SHIMS: dict[str, Path] = {}


def setUpModule():
    global STUB_BYTES
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    manifest = build_pyz.load_manifest()
    built = build_pyz.build_stub(manifest, TMP_ROOT / "stub.exe")
    STUB_BYTES = built.read_bytes()

    source = TMP_ROOT / "shim-src"
    source.mkdir()
    (source / "main.go").write_text(SHIM_SOURCE, encoding="ascii")
    (source / "go.mod").write_text("module shim\n\ngo 1.21\n", encoding="ascii")
    for mode in ("marker", "hang", "noise"):
        target = TMP_ROOT / f"shim-{mode}.exe"
        result = subprocess.run(["go", "build", "-ldflags", f"-X main.mode={mode}", "-o", str(target), "."],
                                cwd=str(source), capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise RuntimeError(result.stderr)
        SHIMS[mode] = target


def tearDownModule():
    rmtree_with_retries(TMP_ROOT)


class Result:
    def __init__(self, proc, output):
        self.code = proc.returncode
        self.output = output


class ExeTestCase(unittest.TestCase):
    profile_name = "Plain User"

    def setUp(self):
        self.real_runtime_before = REAL_PROFILE_RUNTIME.exists()
        self.work = TMP_ROOT / f"{self.id().rsplit('.', 1)[-1]}-{os.getpid()}"
        self.work.mkdir(parents=True)
        self.addCleanup(rmtree_with_retries, self.work)
        self.profile = self.work / self.profile_name
        self.temp = self.profile / "AppData" / "Local" / "Temp"
        self.temp.mkdir(parents=True)
        self.install_dir = self.profile / "Downloads" / "eval-coach"
        self.record = self.work / "launched.json"
        self.put_package(self.install_dir)
        self.private_exe = self.profile / ".eval-coach" / "runtime" / "python" / "python.exe"
        self.runtime = self.private_exe.parent.parent

    def tearDown(self):
        self.assertEqual(self.real_runtime_before, REAL_PROFILE_RUNTIME.exists(),
                         "the real profile runtime folder must not change")

    def put_package(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        source = self.work / "stub-src"
        source.mkdir(exist_ok=True)
        (source / "__main__.py").write_text(STUB_MAIN, encoding="utf-8")
        app = io.BytesIO()
        zipapp.create_archive(source, app)
        (folder / EXE_NAME).write_bytes(build_pyz.assemble_exe(STUB_BYTES, app.getvalue()))

    def run_exe(self, answers="", url=None, path_extra=(), script=None, extra_env=None, timeout=180):
        env = {
            "SystemRoot": SYSTEM_ROOT,
            "windir": SYSTEM_ROOT,
            "SystemDrive": os.environ["SystemDrive"],
            "PATHEXT": ".COM;.EXE;.BAT;.CMD",
            "PATH": os.pathsep.join(str(p) for p in path_extra),
            "USERPROFILE": str(self.profile),
            "TEMP": str(self.temp),
            "TMP": str(self.temp),
            "EC_TEST_RECORD": str(self.record),
            "EVAL_COACH_PYTHON_URL": url or (self.work / "never.zip").as_uri(),
        }
        if extra_env:
            env.update(extra_env)
        target = script or (self.install_dir / EXE_NAME)
        answers_file = self.work / "answers.txt"
        answers_file.write_bytes(answers.encode("ascii"))
        with open(answers_file, "rb") as stdin:
            proc = subprocess.run([str(target)], stdin=stdin, env=env, cwd=str(self.work),
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        return Result(proc, proc.stdout.decode("utf-8", errors="replace"))

    def launched(self):
        self.assertTrue(self.record.exists(), "the app was not launched")
        return json.loads(self.record.read_text(encoding="utf-8"))

    def assert_launched_with(self, python: Path):
        data = self.launched()
        self.assertEqual(["--python", str(python)], data["argv"])
        self.assertEqual(os.path.normcase(str(python)), os.path.normcase(data["executable"]))

    def assert_private_installed(self):
        self.assertTrue(self.private_exe.exists())
        self.assertFalse(list(self.private_exe.parent.glob("python*._pth")), "the _pth file must be deleted")
        self.assertEqual(["python"], [p.name for p in self.runtime.iterdir()])

    def assert_nothing_installed(self):
        self.assertFalse(self.private_exe.exists())
        if self.runtime.exists():
            self.assertEqual([], [p.name for p in self.runtime.iterdir()])

    def assert_consent_text(self, output):
        for phrase in ("Python 3.13.17", "about 11 MB", "about 22 MB", "No administrator rights",
                       str(self.runtime), "Free space on this drive"):
            self.assertIn(phrase, output)

    def assert_plain_words(self, output):
        self.assertNotRegex(output.lower(), r"\bcontact\b|facilitator|presenter|help ?desk")
        self.assertNotRegex(output, r"(?i)eval-coach\.(exe|cmd)")

    def copy_private_runtime(self):
        if not PRIVATE_FIXTURE.exists():
            self.skipTest("the spike's private Python is not on this machine")
        shutil.copytree(PRIVATE_FIXTURE, self.private_exe.parent)

    def shim(self, mode, folder):
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SHIMS[mode], folder / "python.exe")
        return folder


class NoPythonTests(ExeTestCase):
    @needs_archive
    def test_no_python_installs_private_copy_and_launches(self):
        result = self.run_exe("Y\r\n", url=ARCHIVE.as_uri())
        self.assertEqual(0, result.code, result.output)
        self.assert_consent_text(result.output)
        self.assert_private_installed()
        self.assert_launched_with(self.private_exe)
        self.assert_plain_words(result.output)

    @needs_archive
    def test_an_unclear_answer_asks_again(self):
        result = self.run_exe('maybe & "\r\nY\r\n', url=ARCHIVE.as_uri())
        self.assertEqual(0, result.code, result.output)
        self.assertIn("Please type Y for yes or N for no.", result.output)
        self.assert_private_installed()

    def test_declined_exits_cleanly_with_a_next_step(self):
        result = self.run_exe("N\r\n")
        self.assertEqual(0, result.code, result.output)
        self.assert_consent_text(result.output)
        self.assertIn("Nothing was installed", result.output)
        self.assertIn("start eval-coach again", result.output)
        self.assertIn(PORTAL, result.output)
        self.assertFalse(self.record.exists())
        self.assert_nothing_installed()
        self.assert_plain_words(result.output)

    def test_no_answer_at_all_counts_as_declined(self):
        result = self.run_exe("")
        self.assertEqual(0, result.code, result.output)
        self.assertIn("Nothing was installed", result.output)
        self.assertFalse(self.record.exists())
        self.assert_nothing_installed()

    def test_three_unclear_answers_count_as_declined(self):
        result = self.run_exe("a\r\nb\r\nc\r\nY\r\n")
        self.assertEqual(0, result.code, result.output)
        self.assertIn("Nothing was installed", result.output)
        self.assert_nothing_installed()

    def test_a_download_that_does_not_match_its_fingerprint_is_deleted(self):
        corrupted = self.work / "corrupted.zip"
        corrupted.write_bytes(b"this is not the real archive")
        result = self.run_exe("Y\r\n", url=corrupted.as_uri())
        self.assertEqual(1, result.code, result.output)
        self.assertIn("failed its safety check", result.output)
        self.assertIn("It has been deleted", result.output)
        self.assertIn("cannot be turned off", result.output)
        self.assertIn(PORTAL, result.output)
        self.assertFalse(self.record.exists())
        self.assert_nothing_installed()
        self.assertTrue(corrupted.exists(), "the source copy must be left alone")
        self.assert_plain_words(result.output)

    def test_no_environment_value_changes_the_required_fingerprint(self):
        corrupted = self.work / "corrupted.zip"
        corrupted.write_bytes(b"this is not the real archive")
        fake = hashlib.sha256(corrupted.read_bytes()).hexdigest()
        result = self.run_exe("Y\r\n", url=corrupted.as_uri(), extra_env={
            "EVAL_COACH_PYTHON_SHA256": fake, "EC_PY_SHA256": fake})
        self.assertEqual(1, result.code, result.output)
        self.assertIn("failed its safety check", result.output)
        self.assert_nothing_installed()

    def test_a_failed_download_explains_the_next_step(self):
        result = self.run_exe("Y\r\n", url=(self.work / "does-not-exist.zip").as_uri())
        self.assertEqual(1, result.code, result.output)
        self.assertIn("could not be downloaded", result.output)
        self.assertIn(PORTAL, result.output)
        self.assertFalse(self.record.exists())
        self.assert_nothing_installed()
        self.assert_plain_words(result.output)

    def test_the_app_failing_is_reported_with_its_code(self):
        self.copy_private_runtime()
        result = self.run_exe("", extra_env={"EC_TEST_EXIT": "7"})
        self.assertEqual(7, result.code, result.output)
        self.assertIn("eval-coach stopped because of a problem (code 7)", result.output)
        self.assertIn("start eval-coach again", result.output)
        self.assert_plain_words(result.output)


class DetectionTests(ExeTestCase):
    def test_real_python_on_path_is_used_without_asking(self):
        python_dir = real_python_dir()
        self.assertNotIn("windowsapps", str(python_dir).lower())
        result = self.run_exe("", path_extra=[python_dir])
        self.assertEqual(0, result.code, result.output)
        self.assertNotIn("Install it now", result.output)
        self.assert_launched_with(python_dir / "python.exe")
        self.assertFalse(self.runtime.exists())

    @needs_archive
    def test_the_store_placeholder_is_never_run_and_the_private_copy_is_offered(self):
        marker = self.work / "placeholder-ran.txt"
        store = self.shim("marker", self.work / "AppData" / "Local" / "Microsoft" / "WindowsApps")
        result = self.run_exe("Y\r\n", url=ARCHIVE.as_uri(), path_extra=[store],
                              extra_env={"EC_SHIM_MARKER": str(marker)})
        self.assertEqual(0, result.code, result.output)
        self.assertFalse(marker.exists(), "a WindowsApps candidate was executed")
        self.assert_consent_text(result.output)
        self.assert_private_installed()
        self.assert_launched_with(self.private_exe)

    def test_a_program_that_prints_no_token_is_rejected(self):
        folder = self.shim("noise", self.work / "shims")
        result = self.run_exe("N\r\n", path_extra=[folder])
        self.assertEqual(0, result.code, result.output)
        self.assertIn("Install it now", result.output)
        self.assertFalse(self.record.exists())

    def test_a_hung_candidate_is_stopped_and_the_next_step_is_taken(self):
        folder = self.shim("hang", self.work / "hung")
        started = time.monotonic()
        result = self.run_exe("N\r\n", path_extra=[folder])
        self.assertLess(time.monotonic() - started, 100)
        self.assertEqual(0, result.code, result.output)
        self.assertIn("Install it now", result.output)

    def test_the_exe_alone_in_its_folder_starts_the_app(self):
        self.assertEqual([EXE_NAME], [p.name for p in self.install_dir.iterdir()])
        self.copy_private_runtime()
        result = self.run_exe("")
        self.assertEqual(0, result.code, result.output)
        self.assert_launched_with(self.private_exe)

    def test_the_private_copy_is_used_without_asking_or_downloading(self):
        self.copy_private_runtime()
        result = self.run_exe("")
        self.assertEqual(0, result.code, result.output)
        self.assertNotIn("Install it now", result.output)
        self.assertNotIn("Downloading", result.output)
        self.assert_launched_with(self.private_exe)

    @needs_archive
    def test_a_damaged_private_copy_is_replaced_after_asking(self):
        self.private_exe.parent.mkdir(parents=True)
        self.private_exe.write_bytes(b"not a program")
        (self.private_exe.parent / "leftover.txt").write_text("old", encoding="ascii")
        result = self.run_exe("Y\r\n", url=ARCHIVE.as_uri())
        self.assertEqual(0, result.code, result.output)
        self.assertIn("damaged", result.output)
        self.assert_private_installed()
        self.assertFalse((self.private_exe.parent / "leftover.txt").exists())
        self.assert_launched_with(self.private_exe)

    def test_arguments_reach_the_app(self):
        self.copy_private_runtime()
        result = self.run_exe("", extra_env={})
        self.assertEqual(0, result.code, result.output)
        # The stand-in app records its arguments; --python comes first, then whatever the exe was given.
        self.assertEqual(["--python", str(self.private_exe)], self.launched()["argv"])
        shutil.copyfile(self.install_dir / EXE_NAME, self.work / EXE_NAME)
        self.record.unlink()
        command = [str(self.work / EXE_NAME), "--no-browser", "--port", "0"]
        env = {"SystemRoot": SYSTEM_ROOT, "USERPROFILE": str(self.profile), "TEMP": str(self.temp),
               "TMP": str(self.temp), "PATH": "", "EC_TEST_RECORD": str(self.record)}
        proc = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        self.assertEqual(0, proc.returncode, proc.stdout)
        self.assertEqual(["--python", str(self.private_exe), "--no-browser", "--port", "0"], self.launched()["argv"])


class UnusualNameTests(ExeTestCase):
    def test_a_folder_with_special_characters_starts_the_app(self):
        folder = self.work / "My Files & (Old)!"
        self.put_package(folder)
        self.copy_private_runtime()
        result = self.run_exe("", script=folder / EXE_NAME)
        self.assertEqual(0, result.code, result.output)
        self.assert_launched_with(self.private_exe)

    @needs_private_python
    def test_python_on_a_path_with_special_characters_is_used(self):
        python_dir = self.work / "Py & Tools (x64)"
        shutil.copytree(PRIVATE_FIXTURE, python_dir)
        result = self.run_exe("", path_extra=[python_dir])
        self.assertEqual(0, result.code, result.output)
        self.assert_launched_with(python_dir / "python.exe")


class AwkwardProfileTests(ExeTestCase):
    profile_name = "Ann & Bob (R&D) Smith"

    @needs_archive
    def test_install_and_launch(self):
        result = self.run_exe("Y\r\n", url=ARCHIVE.as_uri())
        self.assertEqual(0, result.code, result.output)
        self.assert_private_installed()
        self.assert_launched_with(self.private_exe)

    def test_declined(self):
        result = self.run_exe("N\r\n")
        self.assertEqual(0, result.code, result.output)
        self.assertIn("Nothing was installed", result.output)
        self.assert_nothing_installed()


class AccentedProfileTests(ExeTestCase):
    profile_name = "Jos\u00e9 N\u00fa\u00f1ez"

    @needs_archive
    def test_install_and_launch(self):
        result = self.run_exe("Y\r\n", url=ARCHIVE.as_uri())
        self.assertEqual(0, result.code, result.output)
        self.assert_private_installed()
        self.assert_launched_with(self.private_exe)


if __name__ == "__main__":
    unittest.main()
