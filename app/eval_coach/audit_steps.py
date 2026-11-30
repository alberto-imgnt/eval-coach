"""The step kinds Part 5 uses, each driven by the step's content in content/part-5-steps.json.

audit_start    choose the version Part 4 kept, or the Practice task, after the evidence gate (`audit-start`)
audit_map      read the direction map the participant filled in and report the exact share (`audit-map`)
audit_hypothesis, audit_edit, audit_measure, audit_decide
               the one cut: the same four phases as a Part 4 round, delegated to `AuditRound` (`audit-hypothesis` ...)
audit_package  build the package from the version the audit describes (`audit-package`)
audit_handoff  rerun the package from another folder and report the two results (`audit-handoff`)

Every step is a thin wrapper over `audit_round.AuditRound`, `audit.py` and `package.py`. When the participant's own map
shows a prompt with nothing to cut, the cut runs on the Practice task in its own folder (`PracticeCut`), apart from their
files. Nothing here reads terminal output, answers a prompt in the AI window, edits a participant file or calls a model.
"""
from __future__ import annotations

from . import attempt_steps as AS
from . import audit, gates, part_steps, project
from . import state as store
from .audit_round import AuditRound
from .package import Package

CUT = 1


class PracticeCut(AuditRound):
    """The cut on the Practice task, kept in its own small manifest inside `parts.part-5`."""

    def _block(self, create=False):
        parent = super()._block(create)
        sub = parent.get("practice_cut")
        if sub is None:
            sub = {"attempts": [], "rerun": None, "iteration_0": None, "start": None, "origin": None}
            if create:
                parent["practice_cut"] = sub
        return sub


def _model(engine, step):
    return (lambda: engine._step(step)["model"]) if step == "audit-measure" else None


def own_round(engine, step=None):
    """The audit round of the participant's chosen starting point: the map, the package and, usually, the cut."""
    return AuditRound.for_engine(engine, _model(engine, step))


def cut_round(engine, step=None):
    """The round the cut steps work on: the participant's own, or the Practice cut when their prompt is already lean."""
    own = own_round(engine, step)
    if own._block().get("cut_on") == "practice":
        return PracticeCut.for_engine(engine, _model(engine, step))
    return own


def _practice_cut_started(engine):
    return bool(PracticeCut.for_engine(engine).manifest())


# --- the starting point -------------------------------------------------------


class AuditStart:
    def report(self, engine, step):
        chosen = own_round(engine).chosen() in ("own", "practice")
        return AS._report(engine._text(step), [("chosen", chosen, {})]).result()

    def detail(self, engine, step):
        text = engine._text(step)
        ui = text["ui"]
        own = own_round(engine)
        check = own.start_check()
        reason = None if check["ok"] else " ".join(check["reasons"] + [check["never_repairs"]])
        fixed = bool(own.manifest()) or _practice_cut_started(engine)
        data = {
            "choices": [
                {"id": "own", "label": ui["own"], "available": check["ok"], "reason": reason},
                {"id": "practice", "label": ui["practice"], "available": True, "reason": None,
                 "note": ui["practice_only"]},
            ],
            "chosen": own.chosen(), "fixed": fixed,
            "fixed_note": text["messages"]["start_fixed"] if fixed else None,
            "little_gap": None, "practice_only": ui["practice_only"],
            "practice_offer": check["practice_text"],
        }
        return AS._view(engine, step, text, data)

    def submit(self, engine, step, data):
        with engine._lock:
            AS._require_open(engine, step)
            text = engine._text(step)
            AS._data(data, ("choose",))
            choice = data.get("choice")
            if choice not in ("own", "practice"):
                raise part_steps._error("bad_input", text["messages"]["bad_choice"])
            own = own_round(engine)
            if own.manifest() or _practice_cut_started(engine):
                raise part_steps._error("start_fixed", text["messages"]["start_fixed"])
        own.choose_start(choice)  # the Practice choice runs a checker, so the page is not held while it does
        if choice == "own":
            audit.write_starter(engine.paths.audit_map)
        with engine._lock:
            AS._settle(engine, step, self.report(engine, step))

    def check(self, engine, step):
        with engine._lock:
            engine._require_active(step)
            AS._settle(engine, step, self.report(engine, step))


# --- the direction map --------------------------------------------------------


class AuditMap:
    report = None  # the generic page: no live gate, and "Check my work" runs `check`

    def _read(self, engine):
        own = own_round(engine)
        return (own.map_report() if own.chosen() else None), own

    def _gate(self, engine, step):
        text = engine._text(step)
        report, own = self._read(engine)
        found = bool(report and report["exists"] and report["total"])
        complete = bool(found and report["complete"])
        fmt = {"problem": " ".join(report["problems"]) if report else text["messages"]["not_started"]}
        decided = {"summary": (report or {}).get("summary") or "", "share": audit.share_text(report) if report else "",
                   "problems": " ".join((report or {}).get("problems", []))}
        return AS._report(text, [("exists", found, fmt), ("decided", complete, decided)]).result()

    def detail(self, engine, step):
        text = engine._text(step)
        report, own = self._read(engine)
        data = {"file": own.map_path().relative_to(engine.paths.project).as_posix() if own.chosen() else None,
                "share": audit.share_text(report) if report and report["exists"] else None,
                "summary": report["summary"] if report else None, "lean": bool(report and report["lean"]),
                "cut_on": own._block().get("cut_on"), "practice_only": own.practice_only() if own.chosen() else False}
        return AS._view(engine, step, text, data)

    def submit(self, engine, step, data):
        self.check(engine, step)

    def check(self, engine, step):
        with engine._lock:
            engine._require_active(step)
            report, own = self._read(engine)
            ok = bool(report and report["exists"] and report["total"] and report["complete"])
            block = own._block(create=True) if ok else None
            lean = bool(ok and report["lean"] and own.source() == "own" and not own.manifest()
                        and block.get("cut_on") != "own")
            if ok:
                own.record_map()
                if not lean and not block.get("cut_on"):
                    block["cut_on"] = "own"
                    engine._save()
        if lean:
            practice = PracticeCut.for_engine(engine)
            if not practice.chosen():
                practice.choose_start("practice")  # runs a checker, so the page is not held while it does
            with engine._lock:
                own._block(create=True)["cut_on"] = "practice"
                engine._save()
        with engine._lock:
            AS._settle(engine, step, self._gate(engine, step))


# --- the cut ------------------------------------------------------------------


class _Cut:
    """The four phases of the one cut. They are Part 4's steps with round 1 and the audit round behind them."""

    BASE_DIR = "part-5"

    def _n(self, step):
        return CUT

    def _at(self, engine, step=None):
        return cut_round(engine, step)

    def _prepare_blind(self, engine, prompt):
        project.prepare_part5_blind(engine.paths, prompt)
        return engine.paths.part5_blind, engine.paths.part5_blind_output


class AuditHypothesis(_Cut, AS.Hypothesis):
    pass


class AuditEdit(_Cut, AS.Edit):
    pass


class AuditMeasure(_Cut, AS.Measure):
    pass


class AuditDecide(_Cut, AS.Decide):
    pass


# --- the package and the handoff ----------------------------------------------


def _package(engine):
    return Package(own_round(engine))


def _cut_documented(engine):
    return cut_round(engine).completion()["ok"]


class AuditPackage:
    report = None  # the generic page: no live gate, and "Check my work" runs `check`

    def _gate(self, engine, step):
        text = engine._text(step)
        pkg = _package(engine)
        status = pkg.status() if pkg.round.chosen() else {"built": False, "changed_since_build": False}
        return AS._report(text, [
            ("cut", _cut_documented(engine) if pkg.round.chosen() else False, {}),
            ("built", bool(status["built"] and not status["changed_since_build"]),
             {"folder": pkg.folder().relative_to(engine.paths.project).as_posix()}),
        ]).result()

    def detail(self, engine, step):
        text = engine._text(step)
        pkg = _package(engine)
        chosen = pkg.round.chosen()
        status = pkg.status() if chosen else None
        data = {"folder": pkg.folder().relative_to(engine.paths.project).as_posix() if chosen else None,
                "built": bool(status and status["built"]), "changed": bool(status and status["changed_since_build"]),
                "practice_only": pkg.round.practice_only() if chosen else False,
                "practice_note": text["ui"]["practice_only"] if chosen and pkg.round.practice_only() else None}
        return AS._view(engine, step, text, data)

    def submit(self, engine, step, data):
        self.check(engine, step)

    def check(self, engine, step):
        """Build the package when the cut is documented, then see whether the step is done."""
        with engine._lock:
            engine._require_active(step)
            if own_round(engine).chosen() and _cut_documented(engine):
                _package(engine).build()
            AS._settle(engine, step, self._gate(engine, step))


class AuditHandoff:
    report = None  # the generic page: no live gate, and "Check my work" runs `check`

    def _facts(self, engine):
        own = own_round(engine)
        if not own.chosen():
            return None
        pkg = Package(own)
        status = pkg.status()
        report = own.map_report()
        outcome = audit.outcome(report, _cut_documented(engine), status["built"], status["rerun_ok"])
        return {"own": own, "pkg": pkg, "status": status, "map": report, "outcome": outcome}

    def _gate(self, engine, step):
        facts = self._facts(engine)
        text = engine._text(step)
        if facts is None:
            return AS._report(text, [("rerun", False, {"words": ""}), ("complete", False, {"todo": ""})]).result()
        words = facts["pkg"].describe() or text["messages"]["not_run"]
        return AS._report(text, [
            ("rerun", facts["status"]["rerun_ok"], {"words": words}),
            ("complete", facts["outcome"]["complete"], {"todo": ", ".join(facts["outcome"]["todo"])}),
        ]).result()

    def detail(self, engine, step):
        text = engine._text(step)
        facts = self._facts(engine)
        data = {"outcome": None}
        if facts:
            outcome = facts["outcome"]
            data = {"outcome": {"complete": outcome["complete"], "meets": outcome["meets"],
                                "complete_text": outcome["complete_text"], "meets_text": outcome["meets_text"],
                                "separate_text": outcome["separate_text"]},
                    "share": audit.share_text(facts["map"]) if facts["map"]["total"] else None,
                    "rerun": facts["pkg"].describe(), "can_run": bool(facts["status"]["built"]),
                    "practice_only": facts["own"].practice_only()}
        return AS._view(engine, step, text, data)

    def submit(self, engine, step, data):
        self.check(engine, step)

    def check(self, engine, step):
        """Rerun the package from another folder when it is built and the cut is documented, then see if it is done."""
        with engine._lock:
            engine._require_active(step)
            facts = self._facts(engine)
            run = bool(facts and facts["status"]["built"] and _cut_documented(engine))
            pkg = facts["pkg"] if run else None
        if run:
            pkg.rerun()  # runs the checker from another folder, so the page is not held while it does
        with engine._lock:
            AS._settle(engine, step, self._gate(engine, step))


def finished_text(engine, course_text):
    """Part 5's finished words: the Practice version when the participant worked on the Practice task."""
    if "finished_body_practice" not in course_text or engine.paths is None:
        return course_text
    if not own_round(engine).practice_only():
        return course_text
    return dict(course_text, finished_body=course_text["finished_body_practice"])


store.STEP_KINDS.setdefault("audit_start", AuditStart())
store.STEP_KINDS.setdefault("audit_map", AuditMap())
store.STEP_KINDS.setdefault("audit_hypothesis", AuditHypothesis())
store.STEP_KINDS.setdefault("audit_edit", AuditEdit())
store.STEP_KINDS.setdefault("audit_measure", AuditMeasure())
store.STEP_KINDS.setdefault("audit_decide", AuditDecide())
store.STEP_KINDS.setdefault("audit_package", AuditPackage())
store.STEP_KINDS.setdefault("audit_handoff", AuditHandoff())
