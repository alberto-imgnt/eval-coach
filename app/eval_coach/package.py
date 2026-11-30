"""Part 5's package and the relocated rerun.

`build` copies the audited version's files into `<project>/part-5/package/` (or `part-5/practice/package/`): the prompt,
the test cases, the checker (or the promptfoo config with the local files it reads), the five saved answers, the
direction map and the iteration log, plus a short HOW-TO-RUN.txt made from content. The originals are only read.

`rerun` copies the package to a new temporary folder and runs the check there on its own five answers: no AI process,
no credential and no project path in the environment. It compares the per-criterion counts with the package's log,
saves the counts, and always removes the temporary folder.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path

from . import attempts as A
from . import audit, baseline, gates, parsers, project
from . import state as store

SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|AUTH", re.I)
_MISSING_FILE = re.compile(r"(?:No such file or directory|cannot find the (?:file|path) specified|ENOENT[^'\"]*)"
                           r"[:,]?\s*['\"]?([^'\"\r\n]+?)['\"]?\s*(?:\r|\n|$)", re.I)
_PY_MISSING = re.compile(r"\[Errno 2\][^:\r\n]*:\s*['\"]([^'\"]+)['\"]")
HOW_TO_RUN = "HOW-TO-RUN.txt"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def folder_hash(folder):
    """One hash over every file under the folder: the path of each (forward slashes) and a hash of its bytes."""
    folder = Path(folder)
    digest = hashlib.sha256()
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        digest.update(path.relative_to(folder).as_posix().encode("utf-8") + b"\0" + _sha(path.read_bytes()).encode())
    return digest.hexdigest()


def clean_env(env, project_root):
    """The environment for the rerun: none of the project's paths and nothing that looks like a credential."""
    root = os.path.normcase(os.path.abspath(str(project_root)))
    out = {}
    for key, value in (env if env is not None else os.environ).items():
        if SECRET_NAME.search(key) or root in os.path.normcase(str(value)):
            continue
        out[key] = value
    return out


class _Folder:
    """The accessors the checker scan reads, for the package folder."""

    def __init__(self, folder):
        self.folder = Path(folder)

    def checker(self, track="script"):
        return self.folder / ("promptfooconfig.yaml" if track == "promptfoo" else "check.py")


def _error(code, message):
    return A._error(code, message)


class Package:
    def __init__(self, audit_round, words=None):
        self.round = audit_round
        self.words = (words or audit.load_words())["package"]

    @property
    def paths(self):
        return self.round.paths

    def folder(self):
        return self.paths.part5_package(practice=self.round._practice())

    def _fail(self, code, **fmt):
        return _error(code, self.words["errors"][code].format(**fmt))

    # --- building -------------------------------------------------------------------

    def _how_to_run(self, track, practice):
        w = self.words["how_to_run"]
        lines = [w["title"], "", w["intro"], ""] + w[track] + ["", w["files"]]
        if practice:
            lines += ["", w["practice"]]
        return ("\r\n".join(lines) + "\r\n").encode("utf-8")

    def _read(self, path, name):
        try:
            return Path(path).read_bytes()
        except OSError:
            raise self._fail("file_missing", name=name) from None

    def _contents(self, version):
        """{relative path: bytes} for the audited version. Raises the plain reason when something is missing."""
        track, src = self.round.track, version["paths"]
        files = {"prompt.md": self._read(src.prompt, "prompt.md"),
                 "test-cases.md": self._read(src.test_cases, "test-cases.md")}
        checker = self._read(src.checker(track), src.checker(track).name)
        if track == "promptfoo":
            text = A.strip_generated(checker.decode("utf-8", errors="replace"))
            files["promptfooconfig.yaml"] = text.encode("utf-8")
            for rel in A.local_files(text):
                source = Path(src.project) / rel
                if source.is_file():
                    files[rel] = source.read_bytes()
        else:
            files["check.py"] = checker
        ordinals = self.words["ordinals"]
        for n in range(1, baseline.RUNS + 1):
            path = src.run_file(n)
            if not gates.has_text(path):
                raise self._fail("answer_missing", ordinal=ordinals[n - 1])
            files[f"runs/run-{n}.txt"] = path.read_bytes()
        files["audit-map.md"] = self._read(self.round.map_path(), "audit-map.md")
        files["iteration-log.md"] = self._read(self.round._log_path(), "iteration-log.md")
        files[HOW_TO_RUN] = self._how_to_run(track, self.round.practice_only())
        return files

    def build(self):
        """Build the package from the audited version, and return where it is and what was left as it was.

        A file the app wrote earlier and nobody changed is replaced by the new copy. A file that was changed since, or
        that the app never wrote, is left alone and listed in `kept_existing`.
        """
        with self.round._lock:
            version = self.round.version()
            files = self._contents(version)
            folder = self.folder()
            block = self.round._block(create=True)
            saved = dict(block.get("package_files") or {})
            kept_existing, written = [], {}
            try:
                for rel, data in files.items():
                    dest = folder / Path(*rel.split("/"))
                    if not dest.exists():
                        project._write_new(dest, data)
                    elif dest.is_file():
                        now = _sha(dest.read_bytes())
                        if now != _sha(data) and saved.get(rel) == now:
                            store.write_bytes_atomic(dest, data)
                        elif now != _sha(data):
                            kept_existing.append(rel)
                            continue
                    written[rel] = _sha(data)
                for rel, old in saved.items():
                    dest = folder / Path(*rel.split("/"))
                    if rel not in files and dest.is_file() and _sha(dest.read_bytes()) == old:
                        dest.unlink()  # an earlier copy the app made that this version no longer needs
            except OSError as exc:
                raise self._fail("folder_busy", error=exc) from exc
            block["package_files"] = written
            block["package_hash"] = folder_hash(folder)
            block["rerun"] = None
            self.round._save_progress()
            practice = self.round.practice_only()
            text = [self.words["built"].format(folder=folder)]
            if kept_existing:
                text.append(self.words["kept_existing"].format(files=", ".join(kept_existing)))
            if practice:
                text.append(self.words["practice_only"])
            return {"folder": str(folder), "files": sorted(files), "kept_existing": kept_existing,
                    "practice_only": practice, "package_hash": block["package_hash"], "version": version["n"],
                    "text": " ".join(text)}

    # --- the relocated rerun ------------------------------------------------------------

    def _log_entry(self, folder, number):
        log = folder / "iteration-log.md"
        if not log.is_file():
            raise self._fail("log_missing")
        problem = ""
        try:
            entries = [e for e in parsers.parse_iteration_log(gates.read_text(log)) if e["number"] == number]
            if len(entries) == 1:
                return entries[0]
            problem = self.round.words["gate"]["problems"]["no_entry"].format(n=number) if not entries else \
                self.round.words["gate"]["problems"]["two_entries"].format(n=number)
        except parsers.IterationLogError as exc:
            problem = str(exc)
        raise self._fail("log_entry", problem=problem)

    @staticmethod
    def _missing_file(raw, folder):
        for pattern in (_PY_MISSING, _MISSING_FILE):
            found = pattern.search(raw or "")
            if found:
                name = found.group(1).strip()
                parent = str(folder)
                return name.replace(parent + os.sep, "").replace(parent + "/", "")
        return None

    def rerun(self):
        """Run the package's own check from a new folder and compare its counts with the package's log.

        Returns {"ok", "matches", "counts", "problems", "missing", "text", "package_hash"}. `ok` says the check ran;
        `matches` says its counts equal the log's. A package that cannot run from another folder is a result, not an
        exception, and it names the file it was missing when the check says which.
        """
        with self.round._lock:
            folder = self.folder()
            if not folder.is_dir():
                raise self._fail("package_missing")
            version = self.round.version()
            ordinals = self.words["ordinals"]
            for n in range(1, baseline.RUNS + 1):
                if not gates.has_text(folder / "runs" / f"run-{n}.txt"):
                    raise self._fail("answer_missing", ordinal=ordinals[n - 1])
            entry = self._log_entry(folder, version["log_entry"])
            track = self.round.track
            problems = gates.scan_messages(_Folder(folder), track)
            if problems:
                return self._record(folder, {"ok": False, "matches": False, "counts": None, "missing": None,
                                             "problems": [p["message"] for p in problems],
                                             "text": self.words["errors"]["rerun_failed"].format(
                                                 error=" ".join(p["message"] for p in problems))})
            env, options = self.round._options()
            env = clean_env(env, self.paths.project)
            self.round._begin_run()
        temp = Path(tempfile.mkdtemp(prefix="ec5-"))
        copy = temp / "package"
        try:
            shutil.copytree(str(folder), str(copy))
            result = baseline.run_checks(copy, track, env=env, **options)
        except OSError as exc:
            result = {"ok": False, "error": str(exc), "raw": str(exc)}
        finally:
            shutil.rmtree(str(temp), ignore_errors=True)
            self.round._end_run()
        if not result["ok"]:
            missing = self._missing_file(result.get("raw") or result.get("error"), copy)
            text = (self.words["errors"]["rerun_file"].format(file=missing) if missing
                    else self.words["errors"]["rerun_failed"].format(error=result.get("error") or ""))
            return self._record(folder, {"ok": False, "matches": False, "counts": None, "missing": missing,
                                         "problems": [], "text": text})
        summary = baseline.summarize(result)
        mismatch = gates.baseline_count_problems(entry, summary, A._baseline_problems()) \
            + gates.baseline_not_checked_problems(entry, summary, A._baseline_problems())
        text = self.words["rerun_ok"] if not mismatch else self.words["rerun_differs"].format(problems=" ".join(mismatch))
        return self._record(folder, {"ok": True, "matches": not mismatch, "counts": A.compact(summary),
                                     "missing": None, "problems": mismatch, "text": text})

    def _record(self, folder, result):
        with self.round._lock:
            now = folder_hash(folder) if folder.is_dir() else None
            self.round._block(create=True)["rerun"] = {"package_hash": now, "ok": result["ok"],
                                                       "matches": result["matches"], "counts": result["counts"],
                                                       "missing": result["missing"]}
            self.round._save_progress()
        return dict(result, package_hash=now)

    def describe(self):
        """The plain words for the saved rerun, rebuilt from the saved counts and the package's own log. None when no
        rerun was saved, or the package changed after it."""
        with self.round._lock:
            record = self.round._block().get("rerun")
            folder = self.folder()
            if not record or not folder.is_dir() or record["package_hash"] != folder_hash(folder):
                return None
            if not record["ok"]:
                if record.get("missing"):
                    return self.words["errors"]["rerun_file"].format(file=record["missing"])
                return self.words["errors"]["rerun_failed"].format(error="")
            if record["matches"]:
                return self.words["rerun_ok"]
            try:
                entry = self._log_entry(folder, self.round.version()["log_entry"])
            except Exception:  # the log is checked when the rerun runs; here only the words are rebuilt
                return self.words["rerun_differs"].format(problems="")
            counts = record["counts"]
            summary = {"criteria": [{"id": k, "passes": v["passes"], "checked_runs": v["checked_runs"],
                                     "not_checked": k in counts["not_checked"]} for k, v in counts.items()
                                    if k != "not_checked"],
                       "overall": {"passes": sum(v["passes"] for k, v in counts.items() if k != "not_checked"),
                                   "total": sum(v["checked_runs"] for k, v in counts.items() if k != "not_checked")},
                       "not_checked": counts["not_checked"]}
            problems = A._baseline_problems()
            found = gates.baseline_count_problems(entry, summary, problems) \
                + gates.baseline_not_checked_problems(entry, summary, problems)
            return self.words["rerun_differs"].format(problems=" ".join(found))

    def status(self):
        """What is known about the package without running anything: built, and whether its rerun is still current."""
        with self.round._lock:
            block = self.round._block()
            folder = self.folder()
            built = folder.is_dir() and bool(block.get("package_hash"))
            rerun = block.get("rerun")
            current = built and folder_hash(folder)
            fresh = bool(rerun and built and rerun["package_hash"] == current)
            return {"built": built, "rerun": rerun, "rerun_ok": bool(fresh and rerun["ok"] and rerun["matches"]),
                    "changed_since_build": bool(built and block["package_hash"] != current)}
