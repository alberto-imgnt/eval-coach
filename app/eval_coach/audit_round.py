"""Part 5's audit round: one cut of the prompt, measured and logged, on top of the attempt engine.

`AuditRound` is an `Attempts` whose cuts live under `<project>/part-5/attempts/<n>/` and whose starting version is the
one Part 4 kept (or the bundled Practice set). It reuses the prediction, scoring, decision and log checks of
`attempts.py` unchanged, and adds what the audit needs: the starting version, the "unchanged score" and "drop" wording,
and the files the package is built from. Its manifest is `parts.part-5.attempts`: hashes, counts and ids only.

Nothing here calls a model, reads terminal output or edits a participant file.
"""
from __future__ import annotations

import copy
import json

from . import attempts as A
from . import audit, baseline, gates, parsers, project, resources
from . import state as store


def _merge(base, over):
    out = copy.deepcopy(base)
    for key, value in over.items():
        out[key] = _merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def round_words():
    """Part 4's attempt words with Part 5's own wording laid over them."""
    return _merge(json.loads(resources.read_text("content/part-4-attempts.json")), audit.load_words()["round"])


def _read_summary(path):
    try:
        data = store.read_json(path)
        return {key: data[key] for key in ("criteria", "overall", "not_checked", "runs")}
    except (OSError, KeyError, TypeError, store.CorruptStateError):
        return None


class AuditRound(A.Attempts):
    PART = store.PART_5
    ROUNDS_NEEDED = 1

    def __init__(self, paths, progress, save, part4, track="script", runtime=None, model=None, lock=None, words=None,
                 skipped=None):
        super().__init__(paths, progress, save, track=track, runtime=runtime, model=model,
                         lock=lock or part4._lock, words=words or round_words())
        self.part4 = part4
        self._skipped = skipped or (lambda: False)

    @classmethod
    def for_engine(cls, engine, model=None):
        """The audit round of the engine's current project, reading Part 4's attempts as the starting version."""
        part4 = A.Attempts.for_engine(engine)

        def skipped():
            return store.PART_4.id in engine._lessons_block()["skipped_parts"]

        return cls(engine.paths, lambda: engine.progress, engine._save, part4, engine._track, part4._runtime,
                   model or engine._model_name, engine._lock, skipped=skipped)

    # --- the starting version ----------------------------------------------------

    def _origin(self):
        """The Part 4 version the audit started from, recorded once: {kept, log_entry, log_top}. None for Practice."""
        return self._block().get("origin")

    def _kept_from(self):
        origin = self._origin()
        return origin["kept"] if origin else self.part4.kept()

    def _base(self):
        if self._practice():
            return self.paths.part5_practice
        kept = self._kept_from()
        return self.part4._ap(kept) if kept else self.part4._base()

    def _ap(self, n):
        return self.paths.part5_attempt(n, practice=self._practice())

    def _log_path(self):
        return self.paths.part5_practice.iteration_log if self._practice() else self.part4._base().iteration_log

    def _log_name(self):
        return "part-5/practice/iteration-log.md" if self._practice() else self.part4._log_name()

    def _baseline_done(self):
        return self._practice() or bool(self._origin())

    def _zero_summary(self):
        if self._practice():
            return _read_summary(self.paths.part5_practice.results)
        kept = self._kept_from()
        return _read_summary(self.part4._ap(kept).results) if kept else self.part4._zero_summary()

    def practice_only(self):
        """True when the evidence is the bundled Practice set, directly or through Part 4's Practice baseline."""
        return self._practice() or self.part4._practice()

    def start_check(self):
        """The evidence gate over Part 4's kept version (see audit.audit_start_check). Reads only."""
        return audit.audit_start_check(self.part4, skipped=self._skipped())

    def choose_start(self, source):
        """Save the starting point, once.

        "own" needs the evidence gate to pass and records the kept version and the log entries it came with. "practice"
        copies the bundled Practice set into part-5/practice/ create-only and scores it. Neither writes a file of the
        participant's own.
        """
        with self._lock:
            if source not in A.START_CHOICES:
                raise self._fail("bad_start")
            if self.manifest():
                if self.source() == source and self._block().get("start") == source:
                    return
                raise self._fail("start_fixed")
            if source == "own":
                check = self.start_check()
                if not check["ok"]:
                    raise self._fail("evidence_refused", reason=" ".join(check["reasons"]),
                                     never_repairs=check["never_repairs"] or "")
                kept = self.part4.kept()
                rec = self.part4._find(kept) if kept else None
                top = max((r["log_entry"] for r in self.part4.manifest()), default=0)
                block = self._block(create=True)
                block["start"] = "own"
                block["origin"] = {"kept": kept, "log_entry": rec["log_entry"] if rec else 0, "log_top": top}
                self._save_progress()
                return
            try:
                project.write_part5_practice(self.paths, self.track)
            except OSError as exc:
                raise self._fail("practice_busy", error=exc) from exc
            practice = self.paths.part5_practice
            env, options = self._options()
            self._begin_run()
        try:
            result = baseline.run_checks(practice.project, self.track, env=env, **options)
        finally:
            self._end_run()
        if not result["ok"]:
            raise self._fail("checker_failed", error=result["error"])
        summary = baseline.summarize(result)
        if summary is None:
            raise self._fail("checker_failed", error=baseline._consistency_problem(result) or "")
        with self._lock:
            if self.manifest():
                raise self._fail("start_fixed")
            try:
                store.write_json_atomic(practice.results, dict(summary, track=self.track))
            except OSError as exc:
                raise self._fail("practice_busy", error=exc) from exc
            block = self._block(create=True)
            block["start"], block["origin"] = "practice", None
            self._save_progress()

    # --- starting a cut ----------------------------------------------------------

    def start(self):
        """Create the next cut from the kept version. Its log entry follows the last entry Part 4 made."""
        with self._lock:
            view = super().start()
            rec = self._find(view["n"])
            origin = self._origin()
            rec["log_entry"] = (origin["log_top"] if origin else 0) + rec["n"]
            self._save_progress()
            return self.view(rec["n"])

    # --- what the cut did to the score ---------------------------------------------

    def _coverage_extra(self, rec):
        mine = (rec["hashes"] or {}).get("checker")
        theirs = A.checker_hash(self._base().checker(self.track), self.track)
        if mine is not None and theirs is not None and mine != theirs:
            return [self.words["coverage"]["checker"]]
        return []

    def rerun_needed(self):
        """The audit never offers to change the checker, so there is never a corrected Iteration 0 to rerun."""
        return None

    def _check_repair(self, n):
        return None

    def notes(self, rec):
        """How the cut moved each rule: {gain, unchanged, drops, texts, read_one}. None until it is scored."""
        compare = self.compare(rec)
        if compare is None:
            return None
        words = self.words["notes"]
        drops = [{"id": r["id"], "name": r["name"], "before": r["before"], "after": r["after"], "lost": r["lost"]}
                 for r in compare["rules"] if r["change"] == "down" or r["lost"]]
        moved = any(r["change"] in ("up", "down") or r["lost"] for r in compare["rules"])
        before, after = A.overall(self._results_of(rec["parent"])), A.overall(rec["results"])
        gain = not drops and A._better(after, before)
        unchanged = not moved
        texts = []
        if drops:
            names = ", ".join(f"{d['id']} {d['name']}" for d in drops)
            texts.append(words["drop"].format(names=names))
        elif unchanged:
            texts.append(words["unchanged"])
        elif gain:
            texts.append(words["gain"])
        return {"gain": gain, "unchanged": unchanged, "drops": drops, "texts": texts, "read_one": words["read_one"]}

    def _five_answers(self, rec):
        """The five-answer line without Part 4's 95% target. What the cut did, and the reminder to read one answer,
        go where the page already shows a next step."""
        base = super()._five_answers(rec)
        notes = self.notes(rec) if base else None
        if base:
            base["next_step"] = " ".join(notes["texts"] + [notes["read_one"]]) if notes else None
        return base

    def evidence(self, rec):
        results, start = rec["results"], self._results_of(rec["parent"])
        if results is None or start is None or rec["decision"] == "pending":
            return None
        notes = self.notes(rec)
        coverage = self.coverage(rec)
        words = self.words["evidence"]
        gain = rec["decision"] == "kept" and not coverage["changed"] and notes["gain"]
        key = "gain" if gain else "drop" if notes["drops"] else "unchanged" if notes["unchanged"] else "no_gain"
        before, after = A.overall(start), A.overall(results)
        text = words["line"].format(n=rec["n"], verdict=words[key], before=A._fraction(before),
                                    after=A._fraction(after))
        if coverage["changed"]:
            text += " " + words["coverage_not_gain"]
        return {"gain": gain, "verdict": words[key], "text": text}

    def view(self, n):
        with self._lock:
            data = super().view(n)
            rec = self._require(n)
            data["notes"] = self.notes(rec) if rec["results"] is not None else None
            data["practice_only"] = self.practice_only()
            return data

    # --- the version the package describes -------------------------------------------

    def version(self, allow_pending=False):
        """The version the final audit describes: the last kept cut, or the starting version when none was kept.

        {"n", "paths", "log_entry"}. `n` is 0 for the starting version. A cut still waiting for its decision refuses,
        unless `allow_pending` (reading the rules only).
        """
        with self._lock:
            manifest = self.manifest()
            if not self._baseline_done():
                raise self._fail("no_baseline")
            if not allow_pending and manifest and manifest[-1]["decision"] == "pending":
                raise self._fail("undecided", n=manifest[-1]["n"])
            n = self.kept()
            if n:
                return {"n": n, "paths": self._ap(n), "log_entry": self._find(n)["log_entry"]}
            origin = self._origin()
            return {"n": 0, "paths": self._base(), "log_entry": origin["log_entry"] if origin else 0}

    def rule_ids(self):
        """The rule ids in the test cases of the version the audit describes."""
        text = gates.read_text(self.version(allow_pending=True)["paths"].test_cases)
        return [c["id"] for c in parsers.parse_test_cases(text)]

    def map_path(self):
        return self.paths.part5_practice.audit_map if self._practice() else self.paths.audit_map

    def map_report(self):
        """The direction map read against the rules of the audited version. Reads only, and writes nothing."""
        return audit.check_map(audit.read_map(self.map_path()), self.rule_ids())

    def record_map(self):
        """Save the map's hash, so the package can say which map it was built with."""
        with self._lock:
            self._block(create=True)["map_hash"] = gates.file_sha256(self.map_path())
            self._save_progress()
