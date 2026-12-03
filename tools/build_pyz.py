"""Build dist/eval-coach.pyz, dist/eval-coach.exe, dist/eval-coach.cmd, dist/eval-coach.command, dist/Eval Coach.app and dist/eval-coach-mac.zip.

Eval Coach.app is built only on a Mac (swiftc for arm64 and x86_64, lipo, ad-hoc codesign) from packaging/macapp,
with the .pyz inside; elsewhere a message says it was not built and the rest still builds. dist/eval-coach-mac.zip
then holds the app and eval-coach.command (made with ditto so modes and the signature survive), or only the
.command where the app cannot be built.

dist/eval-coach.exe is the Go stub in packaging/stub followed by the .pyz bytes, and
dist/eval-coach.cmd is packaging/launcher.cmd followed by the .pyz bytes: each is one file
that finds or installs Python, then runs the app from itself. The .exe is the primary
Windows download and needs Go to build; the .cmd is the fallback. dist/eval-coach.command
is the same for a Mac (packaging/launcher.sh), and dist/eval-coach-mac.zip holds it
with the executable bit set so a double-click works. The pinned runtime values in both
launchers are stamped from packaging/runtime-manifest.json.

Usage:
    python tools/build_pyz.py            build all of them (the .exe is skipped, with a message, when Go is missing)
    python tools/build_pyz.py --require-exe   fail when the .exe cannot be built
    python tools/build_pyz.py --smoke    build them, then start each launcher the system can
                                         run and check that static files and the kit load
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipapp
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "dist" / "eval-coach.pyz"
LAUNCHER_SOURCE = ROOT / "packaging" / "launcher.cmd"
LAUNCHER_TARGET = ROOT / "dist" / "eval-coach.cmd"
LAUNCHER_MARKER = b"rem ===== eval-coach.pyz follows =====\r\n"
MAC_LAUNCHER_SOURCE = ROOT / "packaging" / "launcher.sh"
MAC_LAUNCHER_TARGET = ROOT / "dist" / "eval-coach.command"
MAC_LAUNCHER_MARKER = b"# ===== eval-coach.pyz follows =====\n"
MAC_ZIP_TARGET = ROOT / "dist" / "eval-coach-mac.zip"
MACAPP_DIR = ROOT / "packaging" / "macapp"
MAC_APP_TARGET = ROOT / "dist" / "Eval Coach.app"
MAC_APP_NAME = "Eval Coach.app"
MAC_APP_EXECUTABLE = "eval-coach"
MAC_APP_SOURCES = ["Pins.swift", "Messages.swift", "PythonSupport.swift", "Installer.swift",
                   "ServerController.swift", "AppDelegate.swift", "main.swift"]
MAC_APP_RESOURCES = ["AppIcon.icns", "guard.sh"]
MAC_APP_ARCHS = ("arm64", "x86_64")
MAC_APP_MINIMUM = "13.0"
MANIFEST = ROOT / "packaging" / "runtime-manifest.json"
STUB_DIR = ROOT / "packaging" / "stub"
EXE_TARGET = ROOT / "dist" / "eval-coach.exe"
GOVERSIONINFO = "github.com/josephspurrier/goversioninfo/cmd/goversioninfo@v1.4.1"
INIT_FILE = ROOT / "app" / "eval_coach" / "__init__.py"
EMBEDDED_PYTHON = ROOT / "spikes" / "phase0-preflight" / "runtime" / "python-embed-3.13.17-nopth" / "python.exe"


def _include(path):
    return "__pycache__" not in path.parts and path.suffix != ".pyc"


def load_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def assemble_launcher(script_bytes, pyz_bytes):
    """The launcher script, which ends with the marker line, followed by the app archive."""
    if not script_bytes.endswith(LAUNCHER_MARKER):
        raise ValueError("the launcher script must end with the marker line")
    return script_bytes + pyz_bytes


def assemble_mac_launcher(script_bytes, pyz_bytes):
    """The Mac launcher script, which must be LF-only and end with its marker line, followed by the app archive."""
    if b"\r" in script_bytes:
        raise ValueError("the Mac launcher script must use LF line endings")
    if not script_bytes.endswith(MAC_LAUNCHER_MARKER):
        raise ValueError("the Mac launcher script must end with the marker line")
    return script_bytes + pyz_bytes


def _stamp(script, pattern, value, name):
    """Replace the quoted value of one pinned variable; fail if the variable is not there exactly once."""
    regex = re.compile(pattern.replace("{name}", re.escape(name)), re.M)
    if len(regex.findall(script)) != 1:
        raise ValueError(f"the launcher must set {name} exactly once")
    return regex.sub(lambda m: m.group(1) + value + m.group(3), script)


def stamp_cmd(script_bytes, manifest):
    """launcher.cmd with its Python pin taken from the manifest."""
    python = manifest["windows"]["python"]
    script = script_bytes.decode("ascii")
    for name, key in (("EC_PY_VERSION", "version"), ("EC_PY_SHA256", "sha256"), ("EC_PY_URL", "url")):
        script = _stamp(script, r'^(set "{name}=)(.*?)(")(?=\r?$)', python[key], name)
    return script.encode("ascii")


def stamp_sh(script_bytes, manifest):
    """launcher.sh with its Python pins taken from the manifest."""
    python = manifest["mac"]["python"]
    script = script_bytes.decode("ascii")
    values = {"EC_PY_VERSION": python["version"], "EC_PY_RELEASE": python["release"]}
    for chip, prefix in (("arm64", "EC_PY_ARM64"), ("x86_64", "EC_PY_X64")):
        values[prefix + "_URL"] = python[chip]["url"]
        values[prefix + "_SHA256"] = python[chip]["sha256"]
        values[prefix + "_BYTES"] = str(python[chip]["download_bytes"])
    for name, value in values.items():
        script = _stamp(script, r'^({name}=")(.*?)(")(?=$)', value, name)
    return script.encode("ascii")


def app_version():
    match = re.search(r'^__version__ = "(\d+)\.(\d+)\.(\d+)"', INIT_FILE.read_text(encoding="utf-8"), re.M)
    if not match:
        raise ValueError("app/eval_coach/__init__.py must set __version__ as major.minor.patch")
    return ".".join(match.groups())


def stamp_swift(source_bytes, manifest):
    """Pins.swift with its Python pins taken from the manifest."""
    python = manifest["mac"]["python"]
    script = source_bytes.decode("ascii")
    values = {"pythonVersion": python["version"]}
    for chip, prefix in (("arm64", "arm64"), ("x86_64", "x64")):
        values[prefix + "URL"] = python[chip]["url"]
        values[prefix + "SHA256"] = python[chip]["sha256"]
        values[prefix + "Bytes"] = str(python[chip]["download_bytes"])
    for name, value in values.items():
        script = _stamp(script, r'^(    static let {name} = ")(.*?)(")(?=$)', value, name)
    return script.encode("ascii")


def stamp_plist(plist_bytes, version):
    """Info.plist with the app version in both version keys."""
    text = plist_bytes.decode("utf-8")
    for key in ("CFBundleShortVersionString", "CFBundleVersion"):
        text, count = re.subn(r"(<key>" + key + r"</key>\s*<string>)[^<]*(</string>)",
                              lambda m: m.group(1) + version + m.group(2), text)
        if count != 1:
            raise ValueError(f"Info.plist must set {key} exactly once")
    return text.encode("utf-8")


def mac_app_unavailable():
    """Why the Mac app cannot be built here, or None when it can."""
    if sys.platform != "darwin":
        return "this is not a Mac"
    missing = [tool for tool in ("swiftc", "lipo", "codesign", "ditto") if shutil.which(tool) is None]
    if missing:
        return "these tools are missing: " + ", ".join(missing)
    return None


def _run(command, **kwargs):
    result = subprocess.run(command, capture_output=True, text=True, timeout=900, **kwargs)
    if result.returncode != 0:
        raise RuntimeError(f"{command[0]} failed: " + (result.stderr or result.stdout).strip())
    return result


def build_mac_app(pyz_bytes, manifest, target=MAC_APP_TARGET):
    """Build, assemble and ad-hoc sign Eval Coach.app (a program for both chips with the app archive inside)."""
    with tempfile.TemporaryDirectory(prefix="eval-coach-macapp-") as folder:
        work = Path(folder)
        sources = []
        for name in MAC_APP_SOURCES:
            data = (MACAPP_DIR / name).read_bytes()
            if name == "Pins.swift":
                data = stamp_swift(data, manifest)
            (work / name).write_bytes(data)
            sources.append(str(work / name))
        slices = []
        for arch in MAC_APP_ARCHS:
            output = work / ("slice-" + arch)
            _run(["swiftc", "-O", "-target", f"{arch}-apple-macos{MAC_APP_MINIMUM}", "-o", str(output)] + sources)
            slices.append(str(output))
        if target.exists():
            shutil.rmtree(target)
        contents = target / "Contents"
        (contents / "MacOS").mkdir(parents=True)
        (contents / "Resources").mkdir()
        _run(["lipo", "-create", "-output", str(contents / "MacOS" / MAC_APP_EXECUTABLE)] + slices)
        (contents / "Info.plist").write_bytes(stamp_plist((MACAPP_DIR / "Info.plist").read_bytes(), app_version()))
        (contents / "Resources" / "eval-coach.pyz").write_bytes(pyz_bytes)
        for name in MAC_APP_RESOURCES:
            shutil.copyfile(MACAPP_DIR / name, contents / "Resources" / name)
        (contents / "Resources" / "guard.sh").chmod(0o755)
        (contents / "MacOS" / MAC_APP_EXECUTABLE).chmod(0o755)
        _run(["codesign", "--force", "--sign", "-", "--deep", str(target)])
        _run(["codesign", "--verify", "--deep", "--strict", str(target)])
    return target


def build_mac_zip_with_app(command_bytes, app, target=MAC_ZIP_TARGET):
    """A zip, made with ditto so modes and the signature survive, that holds the app and eval-coach.command."""
    with tempfile.TemporaryDirectory(prefix="eval-coach-zip-") as folder:
        stage = Path(folder)
        subprocess.run(["ditto", str(app), str(stage / MAC_APP_NAME)], check=True, timeout=300)
        command = stage / "eval-coach.command"
        command.write_bytes(command_bytes)
        command.chmod(0o755)
        target.unlink(missing_ok=True)
        _run(["ditto", "-c", "-k", "--sequesterRsrc", str(stage), str(target)])
    # Never publish a zip whose unpacked app does not verify.
    with tempfile.TemporaryDirectory(prefix="eval-coach-unzip-") as folder:
        _run(["unzip", "-q", str(target), "-d", folder])
        _run(["codesign", "--verify", "--deep", "--strict", str(Path(folder) / MAC_APP_NAME)])
        if not os.access(Path(folder) / MAC_APP_NAME / "Contents" / "MacOS" / MAC_APP_EXECUTABLE, os.X_OK):
            raise RuntimeError("the app lost its executable bit in the zip")
        if not os.access(Path(folder) / "eval-coach.command", os.X_OK):
            raise RuntimeError("eval-coach.command lost its executable bit in the zip")


def build_mac_package(pyz, manifest):
    """The Mac zip: with the app where this Mac can build it, otherwise only eval-coach.command (with a message)."""
    command = MAC_LAUNCHER_TARGET.read_bytes()
    reason = mac_app_unavailable()
    if reason is not None:
        shutil.rmtree(MAC_APP_TARGET, ignore_errors=True)
        print(f"Skipped: {MAC_APP_NAME} was not built because {reason} (the other files were).")
        build_mac_zip(command)
        return False
    app = build_mac_app(pyz, manifest)
    build_mac_zip_with_app(command, app)
    return True


def build_mac_zip(command_bytes, target=MAC_ZIP_TARGET):
    """A zip that holds only eval-coach.command, with mode 0755 so a double-click runs it."""
    info = zipfile.ZipInfo("eval-coach.command", date_time=(2026, 1, 1, 0, 0, 0))
    info.create_system = 3  # Unix, so the mode bits below are read
    info.external_attr = 0o100755 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr(info, command_bytes)


def app_version():
    match = re.search(r'^__version__ = "(\d+)\.(\d+)\.(\d+)"', INIT_FILE.read_text(encoding="utf-8"), re.M)
    if not match:
        raise ValueError("app/eval_coach/__init__.py must set __version__ as major.minor.patch")
    return ".".join(match.groups())


def stub_ldflags(manifest):
    """The -X stamps that carry the pinned Python values into the stub."""
    python = manifest["windows"]["python"]
    values = {"pyVersion": python["version"], "pySHA256": python["sha256"], "pyURL": python["url"]}
    return " ".join(f"-X main.{name}={value}" for name, value in values.items())


def assemble_exe(stub_bytes, pyz_bytes):
    """The stub program followed by the app archive; Python reads the archive from the end of the file."""
    if not stub_bytes.startswith(b"MZ"):
        raise ValueError("the stub is not a Windows program")
    if not pyz_bytes.startswith(b"#!") and not pyz_bytes.startswith(b"PK"):
        raise ValueError("the app archive is not a zip archive")
    return stub_bytes + pyz_bytes


def _go(*args, cwd=STUB_DIR, env=None):
    return subprocess.run(["go", *args], cwd=str(cwd), capture_output=True, text=True, timeout=600,
                          env={**os.environ, **(env or {})})


def build_stub(manifest, target, version=None, ldflags=None):
    """Build the Go stub (with its icon, version information and manifest) into `target`."""
    version = version or app_version()
    parts = [int(n) for n in version.split(".")] + [0]
    resource = STUB_DIR / "resource_windows_amd64.syso"
    info = _go("run", GOVERSIONINFO, "-64", "-icon", "eval-coach.ico", "-manifest", "eval-coach.manifest",
               "-o", resource.name, "-product-name", "eval-coach", "-description", "eval-coach launcher",
               "-internal-name", "eval-coach", "-original-name", "eval-coach.exe",
               "-company", "Improving", "-copyright", "Improving",
               "-file-version", f"{version}.0", "-product-version", f"{version}.0",
               "-ver-major", str(parts[0]), "-ver-minor", str(parts[1]), "-ver-patch", str(parts[2]), "-ver-build", "0",
               "-product-ver-major", str(parts[0]), "-product-ver-minor", str(parts[1]),
               "-product-ver-patch", str(parts[2]), "-product-ver-build", "0", "versioninfo.json")
    if info.returncode != 0:
        raise RuntimeError("could not make the file properties: " + (info.stderr or info.stdout).strip())
    built = _go("build", "-trimpath", "-buildvcs=false", "-ldflags", ldflags or stub_ldflags(manifest),
                "-o", str(target), ".", env={"GOOS": "windows", "GOARCH": "amd64", "CGO_ENABLED": "0"})
    if built.returncode != 0:
        raise RuntimeError("could not build the stub: " + (built.stderr or built.stdout).strip())
    return target


def build_exe(pyz, manifest, require):
    """dist/eval-coach.exe, or a clear message (and a failure when `require`) if Go is not here."""
    if shutil.which("go") is None:
        EXE_TARGET.unlink(missing_ok=True)
        message = "Go is not installed, so dist/eval-coach.exe was not built (the .cmd and the Mac files were)."
        if require:
            raise RuntimeError(message)
        print("Skipped:", message)
        return False
    with tempfile.TemporaryDirectory(prefix="eval-coach-stub-") as folder:
        stub = build_stub(manifest, Path(folder) / "stub.exe")
        EXE_TARGET.write_bytes(assemble_exe(stub.read_bytes(), pyz))
    return True


def build(require_exe=False):
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    zipapp.create_archive(str(ROOT / "app"), str(TARGET), main="eval_coach.__main__:main",
                          filter=_include, compressed=True)
    pyz = TARGET.read_bytes()
    manifest = load_manifest()
    LAUNCHER_TARGET.write_bytes(assemble_launcher(stamp_cmd(LAUNCHER_SOURCE.read_bytes(), manifest), pyz))
    MAC_LAUNCHER_TARGET.write_bytes(
        assemble_mac_launcher(stamp_sh(MAC_LAUNCHER_SOURCE.read_bytes(), manifest), pyz))
    build_mac_package(pyz, manifest)
    build_exe(pyz, manifest, require_exe)
    return TARGET


def _request(url, method="GET", token=None, body=None):
    headers = {}
    data = None
    if token:
        headers["X-Eval-Token"] = token
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def smoke(command, archive=TARGET):
    """Start the app from `command` (a list that ends with the file to run) and walk its main routes."""
    temp = Path(tempfile.mkdtemp(prefix="eval-coach-smoke-"))
    cli = "cmd.exe" if sys.platform == "win32" else "sh"
    proc = subprocess.Popen(list(command) + ["--no-browser", "--port", "0", "--home", str(temp / "home")],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=(sys.platform != "win32"))
    found = {}

    def read_url():
        # A launcher prints its own status lines before the app prints the URL.
        for line in proc.stdout:
            found["line"] = line
            if "?t=" in line:
                break

    reader = threading.Thread(target=read_url, daemon=True)
    reader.start()
    reader.join(30)
    try:
        match = re.search(r"http://127\.0\.0\.1:(\d+)/\?t=(\S+)", found.get("line", ""))
        if not match:
            print("FAIL: no URL printed:", found.get("line"))
            return 1
        base = f"http://127.0.0.1:{match.group(1)}"
        token = match.group(2)
        print("URL printed:", match.group(0).split("?")[0] + "?t=<token>")

        status, page = _request(base + "/")
        print("GET / ->", status, len(page), "bytes")
        if status != 200:
            print("FAIL: static index not served from the archive")
            return 1

        project = temp / "project"
        status, raw = _request(base + "/api/setup", "POST", token,
                               {"project_path": str(project), "cli_command": cli, "starter": "northwind"})
        body = json.loads(raw)
        print("POST /api/setup ->", status, "ok =", body.get("ok"))
        if status != 200 or not body.get("ok"):
            print("FAIL:", raw[:500])
            return 1

        expected = [project / "prompt-v0.md", project / "test-cases.md",
                    project / "skills" / "build-eval-script" / "SKILL.md",
                    project / "skills" / "make-eval-fixtures" / "SKILL.md",
                    project / "skills" / "build-promptfoo-config" / "SKILL.md"]
        missing = [str(p) for p in expected if not p.is_file()]
        if missing:
            print("FAIL: kit files not written:", missing)
            return 1
        print("Kit written from inside the archive:", len(expected), "files checked")

        status, raw = _request(base + "/api/state", token=token)
        state = json.loads(raw)
        print("GET /api/state ->", status, "steps:", [s["id"] for s in state["steps"]])
        status, raw = _request(base + "/api/quit", "POST", token, {})
        print("POST /api/quit ->", status)
        proc.wait(timeout=15)
        print("Process exit code:", proc.returncode)
        return 0 if proc.returncode == 0 else 1
    finally:
        _stop_everything(proc)
        shutil.rmtree(temp, ignore_errors=True)


def _stop_everything(proc):
    """End the launcher and the app it started. Killing only the launcher would leave the app listening."""
    if sys.platform == "win32":
        if proc.poll() is None:
            taskkill = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "taskkill.exe")
            try:
                subprocess.run([taskkill, "/T", "/F", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=15)
            except (OSError, subprocess.SubprocessError):
                pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)  # the smoke command runs in its own process group
        except OSError:
            pass
    if proc.poll() is None:
        proc.kill()
    proc.wait(10)


def check_mac_files():
    """Checks of the Mac files that need no Mac: the launcher's shape, and the zip's mode bit and contents."""
    data = MAC_LAUNCHER_TARGET.read_bytes()
    script, marker, archive = data.partition(MAC_LAUNCHER_MARKER)
    problems = []
    if not script.startswith(b"#!/bin/bash\n"):
        problems.append("the Mac launcher does not start with #!/bin/bash")
    if marker != MAC_LAUNCHER_MARKER or not archive.startswith(b"PK"):
        problems.append("the app archive does not follow the marker line")
    if b"\r" in script:
        problems.append("the Mac launcher script has CR characters")
    with zipfile.ZipFile(MAC_ZIP_TARGET) as bundle:
        names = bundle.namelist()
        app_entries = [n for n in names if n.startswith(MAC_APP_NAME + "/")]
        if names != ["eval-coach.command"] and not app_entries:
            problems.append(f"the Mac zip holds {names}, not eval-coach.command or the app with it")
        if "eval-coach.command" not in names:
            problems.append("the Mac zip does not hold eval-coach.command")
        else:
            mode = (bundle.getinfo("eval-coach.command").external_attr >> 16) & 0o777
            if mode != 0o755:
                problems.append(f"eval-coach.command has mode {oct(mode)} in the zip, not 0o755")
            if bundle.read("eval-coach.command") != data:
                problems.append("the zip does not hold the built eval-coach.command")
        if app_entries:
            expected = {f"{MAC_APP_NAME}/Contents/Info.plist", f"{MAC_APP_NAME}/Contents/MacOS/{MAC_APP_EXECUTABLE}",
                        f"{MAC_APP_NAME}/Contents/Resources/eval-coach.pyz",
                        f"{MAC_APP_NAME}/Contents/Resources/guard.sh"}
            missing = sorted(expected - set(names))
            if missing:
                problems.append(f"the app in the Mac zip lacks {missing}")
    for problem in problems:
        print("FAIL:", problem)
    return 0 if not problems else 1


def run_quiet(command, **kwargs):
    return subprocess.run(command, capture_output=True, text=True, timeout=120, **kwargs)


def check_mac_app():
    """Level 2, on a Mac only: the signature, both chips in the program, and the zip unpacked with the system tool."""
    if not MAC_APP_TARGET.is_dir():
        print("Skipped: Eval Coach.app was not built, so its signature and chips were not checked.")
        return 0
    problems = []
    program = MAC_APP_TARGET / "Contents" / "MacOS" / MAC_APP_EXECUTABLE
    archs = run_quiet(["lipo", "-archs", str(program)]).stdout.split()
    if sorted(archs) != sorted(MAC_APP_ARCHS):
        problems.append(f"the app program holds {archs}, not {list(MAC_APP_ARCHS)}")
    verified = run_quiet(["codesign", "--verify", "--deep", "--strict", str(MAC_APP_TARGET)])
    if verified.returncode != 0:
        problems.append("codesign does not verify the app: " + verified.stderr.strip())
    with tempfile.TemporaryDirectory(prefix="eval-coach-unzip-") as folder:
        unzipped = run_quiet(["unzip", "-q", str(MAC_ZIP_TARGET), "-d", folder])
        if unzipped.returncode != 0:
            problems.append("unzip could not unpack the Mac zip")
        else:
            app = Path(folder) / MAC_APP_NAME
            if not os.access(app / "Contents" / "MacOS" / MAC_APP_EXECUTABLE, os.X_OK):
                problems.append("the app program is not executable after unzip")
            if run_quiet(["codesign", "--verify", "--deep", "--strict", str(app)]).returncode != 0:
                problems.append("the signature does not verify after unzip")
            if not os.access(Path(folder) / "eval-coach.command", os.X_OK):
                problems.append("eval-coach.command is not executable after unzip")
    for problem in problems:
        print("FAIL:", problem)
    return 0 if not problems else 1


def _server_processes(marker):
    listing = run_quiet(["ps", "-axo", "pid=,command="]).stdout.splitlines()
    return [int(line.split(None, 1)[0]) for line in listing if marker in line and "--no-browser" in line]


def _wait_until(test, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if test():
            return True
        time.sleep(0.2)
    return test()


STAND_IN_WRAPPER = """#!/bin/sh
# Stand-in for the app's Python: probes pass straight through; a real start first leaves stubborn
# processes in this process group, then becomes the server.
case "$1" in -c) exec "@REAL@" "$@" ;; esac
/bin/sh -c 'trap "" INT TERM HUP; echo $$ >> "$EVAL_COACH_STAND_IN_PIDS"; while :; do sleep 1; done' &
"@REAL@" -c 'import os, signal, time
for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP): signal.signal(s, signal.SIG_IGN)
open(os.environ["EVAL_COACH_STAND_IN_PIDS"], "a").write(str(os.getpid()) + "\\n")
time.sleep(3600)' &
exec "@REAL@" "$@"
"""


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def smoke_mac_app():
    """Level 3, on a Mac only: the app starts the server, opens once, quits cleanly, and cleans up after a force-quit.

    The app runs against this Python and a throwaway home. The hooks change where things live, never a hash."""
    if not MAC_APP_TARGET.is_dir():
        print("Skipped: Eval Coach.app was not built, so it was not started.")
        return 0
    program = str(MAC_APP_TARGET / "Contents" / "MacOS" / MAC_APP_EXECUTABLE)
    marker = str(MAC_APP_TARGET / "Contents" / "Resources" / "eval-coach.pyz")
    home = Path(tempfile.mkdtemp(prefix="eval-coach-app-smoke-"))
    url_file = home / "url.txt"
    env = {**os.environ, "HOME": str(home), "EVAL_COACH_TEST_PYTHON": sys.executable,
           "EVAL_COACH_TEST_URL_FILE": str(url_file), "EVAL_COACH_TEST_NO_BROWSER": "1"}
    apps = []
    log = open(home / 'app.log', 'wb')
    result = {'code': 1}

    def start():
        url_file.unlink(missing_ok=True)
        app = subprocess.Popen([program], env=env, stdout=log, stderr=subprocess.STDOUT)
        apps.append(app)
        if not _wait_until(url_file.is_file, 60):
            raise RuntimeError("the app did not write the server address")
        url = url_file.read_text(encoding="utf-8")
        match = re.match(r"(http://127\.0\.0\.1:\d+)/\?t=(\S+)", url)
        if not match:
            raise RuntimeError("the app wrote an address that is not the server's")
        return app, match.group(1), match.group(2)

    try:
        app, base, token = start()
        status, page = _request(base + "/")
        if status != 200:
            print("FAIL: the app's server did not serve the page")
            return 1
        print("App started the server:", base)

        second = subprocess.Popen([program], env=env, stdout=log, stderr=subprocess.STDOUT)
        apps.append(second)
        try:
            second.wait(timeout=20)
        except subprocess.TimeoutExpired:
            print("FAIL: a second open of the app did not hand over to the first")
            return 1
        if len(_server_processes(marker)) != 1:
            print("FAIL: a second open started a second server")
            return 1
        print("A second open started no second server")

        os.kill(app.pid, signal.SIGTERM)  # the same road as Command-Q
        try:
            app.wait(timeout=30)
        except subprocess.TimeoutExpired:
            print("FAIL: the app did not quit")
            return 1
        if not _wait_until(lambda: not _server_processes(marker), 10):
            print("FAIL: the server was left running after Quit")
            return 1
        print("Quit left no server running")

        app, base, token = start()
        status, _ = _request(base + "/api/quit", "POST", token, {})
        try:
            app.wait(timeout=30)
        except subprocess.TimeoutExpired:
            print("FAIL: the app did not quit after the page's Quit")
            return 1
        print("Quit from the page ended the app")

        app, base, token = start()
        os.kill(app.pid, signal.SIGKILL)
        app.wait(10)  # reap it: a zombie still looks alive to the guard, which a real parent (launchd) never leaves
        if not _wait_until(lambda: not _server_processes(marker), 15):
            print("FAIL: the guard did not stop the server after a force-quit")
            return 1
        app, base, token = start()
        print("Force-quit was cleaned up and the app starts again")
        os.kill(app.pid, signal.SIGTERM)
        app.wait(timeout=30)
        # A stand-in for the AI window's process tree: stubborn programs in the server's own process group that
        # ignore SIGINT, SIGTERM and SIGHUP. Quit and a force-quit must both end them.
        wrapper = home / "stand-in-python.sh"
        pids_file = home / "stand-in-pids.txt"
        wrapper.write_text(STAND_IN_WRAPPER.replace("@REAL@", sys.executable), encoding="ascii")
        wrapper.chmod(0o755)
        env["EVAL_COACH_TEST_PYTHON"] = str(wrapper)
        env["EVAL_COACH_STAND_IN_PIDS"] = str(pids_file)
        for how in ("quit", "force-quit"):
            pids_file.unlink(missing_ok=True)
            app, base, token = start()
            if not _wait_until(lambda: pids_file.is_file() and len(pids_file.read_text().split()) >= 2, 20):
                print("FAIL: the stand-in processes did not start")
                return 1
            strays = [int(p) for p in pids_file.read_text().split()]
            os.kill(app.pid, signal.SIGTERM if how == "quit" else signal.SIGKILL)
            app.wait(30)
            if not _wait_until(lambda: not any(_alive(p) for p in strays) and not _server_processes(marker), 20):
                print(f"FAIL: after {how}, processes that ignore a polite stop were left running:",
                      [p for p in strays if _alive(p)])
                return 1
            print(f"{how.capitalize()} ended stand-in processes that ignore SIGINT and SIGTERM")
        result['code'] = 0
        return 0
    except RuntimeError as err:
        print("FAIL:", err)
        return 1
    finally:
        for app in apps:
            if app.poll() is None:
                app.kill()
        log.close()
        if result['code'] != 0:
            print('--- app output ---')
            print((home / 'app.log').read_text(errors='replace')[-3000:])
            server_log = home / '.eval-coach' / 'logs' / 'launcher.log'
            if server_log.is_file():
                print('--- server output ---')
                print(server_log.read_text(errors='replace')[-3000:])
        for pid in _server_processes(marker):
            try:
                os.killpg(pid, signal.SIGKILL)
            except OSError:
                pass
        shutil.rmtree(home, ignore_errors=True)


def check_mac_app_sources():
    """Level 1, anywhere: the app's source files, its stamped pins and its plist keys."""
    problems = []
    for name in MAC_APP_SOURCES + MAC_APP_RESOURCES + ["Info.plist"]:
        if not (MACAPP_DIR / name).is_file():
            problems.append(f"packaging/macapp/{name} is missing")
    if not problems:
        pins = (MACAPP_DIR / "Pins.swift").read_bytes()
        if stamp_swift(pins, load_manifest()) != pins:
            problems.append("packaging/macapp/Pins.swift does not match packaging/runtime-manifest.json")
        try:
            stamp_plist((MACAPP_DIR / "Info.plist").read_bytes(), app_version())
        except ValueError as err:
            problems.append(str(err))
    for problem in problems:
        print("FAIL:", problem)
    return 0 if not problems else 1


def smoke_commands(python):
    """(file, command) pairs this system can start: every launcher on Windows, the Mac launcher itself on a Mac."""
    if sys.platform == "darwin":
        return [(TARGET, [sys.executable, str(TARGET)]), (MAC_LAUNCHER_TARGET, ["/bin/bash", str(MAC_LAUNCHER_TARGET)])]
    commands = [(path, [str(python), str(path)]) for path in (TARGET, LAUNCHER_TARGET, MAC_LAUNCHER_TARGET)]
    if sys.platform == "win32" and EXE_TARGET.is_file():
        commands.append((EXE_TARGET, [str(EXE_TARGET)]))  # the exe finds its own Python
    return commands


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--require-exe", action="store_true", help="fail when dist/eval-coach.exe cannot be built")
    parser.add_argument("--python", default=str(EMBEDDED_PYTHON) if EMBEDDED_PYTHON.is_file() else sys.executable)
    args = parser.parse_args()
    try:
        target = build(args.require_exe)
    except RuntimeError as err:
        print("FAIL:", err)
        return 1
    print("Built", target, target.stat().st_size, "bytes")
    for built in (EXE_TARGET, LAUNCHER_TARGET, MAC_LAUNCHER_TARGET, MAC_ZIP_TARGET):
        if built.is_file():
            print("Built", built, built.stat().st_size, "bytes")
    if MAC_APP_TARGET.is_dir():
        print("Built", MAC_APP_TARGET)
    if args.smoke:
        if check_mac_files() != 0 or check_mac_app_sources() != 0:
            return 1
        print("Mac launcher shape, zip and app sources checked")
        if check_mac_app() != 0:
            return 1
        for archive, command in smoke_commands(args.python):
            print("Smoke check:", archive.name)
            if smoke(command, archive) != 0:
                print("FAIL:", archive.name)
                return 1
        print("Smoke checks passed:", ", ".join(path.name for path, _ in smoke_commands(args.python)))
        if smoke_mac_app() != 0:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
