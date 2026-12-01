"""Eval Coach.app (packaging/macapp): the checks that need no Mac. The build, signature and run checks are in
tools/build_pyz.py --smoke, and the Swift scenarios in test_macapp_python.py."""
from __future__ import annotations

import json
import plistlib
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import helpers

ROOT = helpers.ROOT
sys.path.insert(0, str(ROOT / "tools"))

import build_pyz  # noqa: E402

APP = ROOT / "packaging" / "macapp"
MANIFEST = json.loads((ROOT / "packaging" / "runtime-manifest.json").read_text(encoding="utf-8"))


class BundleShape(unittest.TestCase):
    def plist(self):
        return plistlib.loads((APP / "Info.plist").read_bytes())

    def test_the_source_files_the_build_expects_exist(self):
        for name in build_pyz.MAC_APP_SOURCES + build_pyz.MAC_APP_RESOURCES + ["Info.plist"]:
            self.assertTrue((APP / name).is_file(), name)

    def test_plist_keys(self):
        plist = self.plist()
        self.assertEqual(plist["CFBundleExecutable"], build_pyz.MAC_APP_EXECUTABLE)
        self.assertEqual(plist["CFBundleIdentifier"], "com.improving.eval-coach")
        self.assertEqual(plist["CFBundleName"], "Eval Coach")
        self.assertEqual(plist["CFBundlePackageType"], "APPL")
        self.assertEqual(plist["LSMinimumSystemVersion"], "13.0")
        self.assertEqual(plist["CFBundleIconFile"], "AppIcon")
        self.assertTrue(plist["LSMultipleInstancesProhibited"])

    def test_the_app_stays_in_the_dock(self):
        for key in ("LSUIElement", "LSBackgroundOnly"):
            self.assertNotIn(key, self.plist())

    def test_the_version_is_stamped_into_both_keys(self):
        stamped = plistlib.loads(build_pyz.stamp_plist((APP / "Info.plist").read_bytes(), "9.8.7"))
        self.assertEqual(stamped["CFBundleShortVersionString"], "9.8.7")
        self.assertEqual(stamped["CFBundleVersion"], "9.8.7")

    def test_the_icon_is_an_icns_file(self):
        self.assertEqual((APP / "AppIcon.icns").read_bytes()[:4], b"icns")

    def test_the_guard_is_plain_sh(self):
        text = (APP / "guard.sh").read_text(encoding="ascii")
        self.assertTrue(text.startswith("#!/bin/sh\n"))
        self.assertNotIn("\r", text)
        shell = shutil.which("sh")
        if shell:
            result = subprocess.run([shell, "-n", str(APP / "guard.sh")], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_app_is_not_built_where_there_is_no_mac(self):
        if sys.platform == "darwin":
            self.skipTest("this is a Mac")
        self.assertIn("not a Mac", build_pyz.mac_app_unavailable())


class PinsStayInStep(unittest.TestCase):
    def test_pins_swift_is_already_stamped(self):
        source = (APP / "Pins.swift").read_bytes()
        self.assertEqual(build_pyz.stamp_swift(source, MANIFEST), source)

    def test_stamping_changes_exactly_the_pinned_values(self):
        source = (APP / "Pins.swift").read_bytes()
        changed = json.loads(json.dumps(MANIFEST))
        changed["mac"]["python"]["x86_64"]["sha256"] = "e" * 64
        stamped = build_pyz.stamp_swift(source, changed)
        self.assertIn(b'static let x64SHA256 = "' + b"e" * 64 + b'"', stamped)
        self.assertEqual(len(stamped.splitlines()), len(source.splitlines()))

    def test_a_missing_value_fails_the_build(self):
        with self.assertRaises(ValueError):
            build_pyz.stamp_swift(b"enum Pins {}\n", MANIFEST)

    def test_no_other_swift_file_holds_a_pin(self):
        python = MANIFEST["mac"]["python"]
        values = [python[chip][key] for chip in ("arm64", "x86_64") for key in ("sha256", "url")]
        for source in APP.glob("*.swift"):
            if source.name == "Pins.swift":
                continue
            text = source.read_text(encoding="utf-8")
            for value in values:
                self.assertNotIn(value, text, source.name)

    def test_level_one_of_the_smoke_check_passes(self):
        self.assertEqual(build_pyz.check_mac_app_sources(), 0)


class DialogTexts(unittest.TestCase):
    """Every word a participant reads in a dialog lives in Messages.swift."""

    def source(self):
        return (APP / "Messages.swift").read_text(encoding="utf-8")

    def literals(self):
        return re.findall(r'"((?:[^"\\\n]|\\.)*)"', self.source())

    def test_no_forbidden_wording(self):
        banned = ("presenter", "facilitator", "breakout", "handout", "neighbor", "contact", "call us", "help desk",
                  "sudo", "xattr", "gatekeeper", "northwind", "cli", "session")
        text = " ".join(self.literals()).lower()
        for word in banned:
            self.assertIsNone(re.search(r"\b" + re.escape(word) + r"\b", text), word)

    def test_every_failure_says_what_to_do_next(self):
        blocks = re.split(r"\n    static ", self.source())
        failures = [b for b in blocks if "Dialog(" in b and not b.startswith(("func consent", "let installHint"))]
        self.assertGreater(len(failures), 12)
        for block in failures:
            self.assertIn("what to do next", block.lower(), block.splitlines()[0])

    def test_the_consent_dialog_carries_every_required_fact(self):
        block = re.search(r"static func consent\(.*?\n    }\n", self.source(), re.S).group(0)
        for fact in ("What:", "Size:", "Where:", "Download address:", "Free space", "No administrator rights"):
            self.assertIn(fact, block)

    def test_an_app_error_shows_its_exit_code(self):
        self.assertRegex(self.source(), r"serverStopped\(code: Int32\)[\s\S]*?\(code \\\(code\)\)")


class NothingIsDecidedFromOutput(unittest.TestCase):
    def test_the_server_is_judged_by_its_address_and_exit_status_only(self):
        # AGENTS.md rule 3: the one line read from the server is its address; nothing else is parsed.
        text = (APP / "ServerController.swift").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r'contains\("\?t="\)', text)), 1)


if __name__ == "__main__":
    unittest.main()
