"""The support bundle: a zip a participant can read, save and share by hand.

The content is an allow-list. Only files this module names go in, so anything else (project files, prompts, test
cases, answers, the sealed answer key, credentials, CLI settings, the access token) is out by construction.
"""
from __future__ import annotations

import json
import platform
import re
import zipfile
from datetime import datetime
from pathlib import Path

from . import __version__, diaglog, hostos

MANIFEST = "MANIFEST.txt"
ENVIRONMENT = "environment.json"
STEPS_SUMMARY = "steps-summary.json"
LOGS_FOLDER = "logs"
DETAIL_FILE = "diagnostics.json"
DETAILS = ("normal", "detailed")
STATUSES = ("locked", "active", "done", "skipped")
_LOG_NAME = re.compile(r"^eval-coach\.log(\.\d+)?$")


class BundleError(Exception):
    pass


# --- the log detail choice ---------------------------------------------------------

def load_detail(home):
    try:
        data = json.loads((Path(home) / DETAIL_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "normal"
    value = data.get("detail") if isinstance(data, dict) else None
    return value if value in DETAILS else "normal"


def save_detail(home, detail):
    if detail not in DETAILS:
        raise ValueError(detail)
    path = Path(home) / DETAIL_FILE
    if detail == "normal":
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        return
    path.write_text(json.dumps({"detail": detail}), encoding="utf-8")


# --- what goes in ---------------------------------------------------------------------

def _log_entries(home):
    folder = diaglog.log_dir(home)
    try:
        names = sorted(p.name for p in folder.iterdir() if _LOG_NAME.match(p.name) and p.is_file())
    except OSError:
        return []
    entries = []
    for name in names:
        try:
            text = (folder / name).read_bytes().decode("utf-8", "replace")
        except OSError:
            continue
        entries.append((f"{LOGS_FOLDER}/{name}", diaglog.redact(text).encode("utf-8"),
                        "Diagnostic log (already has tokens, keys and your user folder removed)"))
    return entries


def _environment(home, facts):
    info = {"app_version": __version__, "os": platform.platform(), "python": platform.python_version(),
            "home": diaglog.mask_path(home)}
    for key in ("node", "tool", "model"):
        if facts.get(key):
            info[key] = diaglog.clean(facts[key], 120)
    return info


def _steps_summary(steps):
    """Step ids and one of four statuses. Nothing else is copied, so no participant text can get in."""
    out = {}
    for part, items in (steps or {}).items():
        out[diaglog.clean(part, 40)] = [{"id": diaglog.clean(i, 60), "status": s if s in STATUSES else "unknown"}
                                        for i, s in items]
    return out


def entries(home, facts=None):
    """Every file of the bundle as (name, bytes, what it is), in manifest order, with the manifest last."""
    facts = facts or {}
    items = [(ENVIRONMENT, _json(_environment(home, facts)), "App version, operating system, tool versions, masked paths"),
             (STEPS_SUMMARY, _json(_steps_summary(facts.get("steps"))), "Step ids and their status only, no text")]
    items.extend(_log_entries(home))
    lines = ["eval-coach diagnostic report", "",
             "This report stays on your computer until you choose to share it. eval-coach sends nothing.", "",
             "Files in this report:"]
    for name, data, note in items:
        lines.append(f"- {name} ({len(data)} bytes): {note}")
    lines.append(f"- {MANIFEST}: this list")
    lines += ["", "Never included: your project files, prompts, test cases, answers, the answer key, credentials,",
              "your AI's settings, or the app's access token."]
    items.append((MANIFEST, ("\n".join(lines) + "\n").encode("utf-8"), "This list"))
    return items


def _json(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def preview(home, facts=None):
    """Names and sizes of what an export would save, plus the folder it would save into."""
    return {"files": [{"name": name, "size": len(data)} for name, data, _ in entries(home, facts)],
            "folder": diaglog.mask_path(save_folder(home))}


# --- saving --------------------------------------------------------------------------

def save_folder(home):
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path(home)


def export(home, facts=None, folder=None, now=None):
    """Write the zip into the save folder under a new name and return its path. An existing file is never replaced."""
    folder = Path(folder) if folder is not None else save_folder(home)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    items = entries(home, facts)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for attempt in range(1, 100):
            suffix = "" if attempt == 1 else f"-{attempt}"
            path = folder / f"eval-coach-diagnostics-{stamp}{suffix}.zip"
            try:
                handle = open(path, "xb")
            except FileExistsError:
                continue
            break
        else:
            raise BundleError("no free file name")
        try:
            with handle, zipfile.ZipFile(handle, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, data, _ in items:
                    archive.writestr(name, data)
        except BaseException:
            try:
                path.unlink()
            except OSError:
                pass
            raise
    except OSError as exc:
        raise BundleError(str(exc)) from exc
    return path


def open_logs_folder(home):
    folder = diaglog.log_dir(home)
    folder.mkdir(parents=True, exist_ok=True)
    hostos.open_folder(folder)
    return folder
