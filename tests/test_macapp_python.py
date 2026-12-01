"""The Swift side of Eval Coach.app that can be tested without opening the app: Python discovery and probing, and the
private Python install (declined, wrong hash, installed, two at once). Needs macOS and swiftc; the scenarios are in
tests/macapp/main.swift. No real download happens: the test hook points the download at a local file, and the hash
the file must match is never changed by it."""
from __future__ import annotations

import hashlib
import io
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

import helpers
from test_launcher_mac import FAKE_PYTHON

ROOT = helpers.ROOT
APP = ROOT / "packaging" / "macapp"
SOURCES = [APP / name for name in ("Pins.swift", "Messages.swift", "PythonSupport.swift", "Installer.swift")]
TEST_MAIN = ROOT / "tests" / "macapp" / "main.swift"
SKIP = "needs macOS with swiftc" if not (sys.platform == "darwin" and shutil.which("swiftc")) else None


@unittest.skipIf(SKIP, SKIP or "")
class SwiftScenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="ec-macapp-")).resolve()
        cls.program = cls.tmp / "pure-tests"
        built = subprocess.run(["swiftc", "-o", str(cls.program)] + [str(s) for s in SOURCES] + [str(TEST_MAIN)],
                               capture_output=True, text=True, timeout=900)
        if built.returncode != 0:
            raise AssertionError("swiftc failed:\n" + built.stderr)
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            data = FAKE_PYTHON.encode("ascii")
            info = tarfile.TarInfo("python/bin/python3")
            info.size = len(data)
            info.mode = 0o755
            archive.addfile(info, io.BytesIO(data))
        cls.archive = cls.tmp / "python.tar.gz"
        cls.archive.write_bytes(buffer.getvalue())
        cls.sha = hashlib.sha256(buffer.getvalue()).hexdigest()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def scenario(self, name):
        folder = Path(tempfile.mkdtemp(prefix=name + "-", dir=self.tmp))
        result = subprocess.run([str(self.program), name, str(folder), str(self.archive), self.sha],
                                capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK " + name, result.stdout)

    def test_pure_functions_and_probing(self):
        self.scenario("pure")

    def test_declining_downloads_nothing(self):
        self.scenario("decline")

    def test_a_wrong_hash_installs_nothing_and_deletes_the_file(self):
        self.scenario("badhash")

    def test_a_good_download_installs(self):
        self.scenario("install")

    def test_two_installs_at_once_download_once(self):
        self.scenario("two")


if __name__ == "__main__":
    unittest.main()
