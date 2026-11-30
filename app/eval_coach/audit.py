"""Part 5's evidence gate, the direction map and the load-bearing share.

Everything here reads files and writes none: the audit never repairs a participant's file, never counts directions
itself and never calls a model. The words are in content/part-5-audit.json.
"""
from __future__ import annotations

import functools
import json
import re

from . import baseline, gates, parsers, resources

TARGET_PERCENT = 90
CODES = ("prompt_changed", "rules_changed", "checker_changed", "answers_changed", "results_missing", "log_mismatch",
         "coverage_changed")
_STALE_CODES = {"prompt": "prompt_changed", "test_cases": "rules_changed", "checker": "checker_changed",
                "runs": "answers_changed"}
_LOG_ITEMS = ("entry", "decision", "counts", "not_checked")
_RULE_ID = re.compile(r"\bC\s*(\d+)\b", re.I)
_NO_RULE = re.compile(r"\bno\s+rules?\b|^(?:none|n\s*/\s*a|[-\u2013\u2014])$", re.I)
_GAP = re.compile(r"^\s*gap\b", re.I)
_SEPARATOR = re.compile(r"^:?-{2,}:?$")
_EXAMPLE = re.compile(r"^(?:example|e\.g\.?)\b", re.I)


@functools.lru_cache(maxsize=None)
def _words_json():
    return resources.read_text("content/part-5-audit.json")


def load_words():
    return json.loads(_words_json())


# --- the evidence gate -----------------------------------------------------------


def _answers_saved(paths):
    return all(gates.has_text(paths.run_file(n)) for n in range(1, baseline.RUNS + 1))


def _log_ok(entry, summary, problems):
    return (entry is not None and not gates.baseline_count_problems(entry, summary, problems)
            and not gates.baseline_not_checked_problems(entry, summary, problems))


def _kept_attempt_codes(part4, kept):
    rec = part4._find(kept)
    codes = [_STALE_CODES[key] for key in part4._stale(rec)]
    if "answers_changed" not in codes and not _answers_saved(part4._ap(kept)):
        codes.append("answers_changed")
    summary, _ = part4._saved_summary(rec) if rec["hashes"] is not None else (None, None)
    if summary is None:
        codes.append("results_missing")
    elif not any(code in codes for code in ("prompt_changed", "rules_changed", "checker_changed", "answers_changed")):
        entries, problem = part4._log_entries()
        items = part4._attempt_items(rec, entries, problem)
        if any(not ok for key, ok, _ in items if key in _LOG_ITEMS):
            codes.append("log_mismatch")
    if part4.coverage(rec)["changed"]:
        codes.append("coverage_changed")
    return codes


def _iteration_zero_codes(part4):
    base, codes = part4._base(), []
    summary = part4._zero_summary()
    if part4._practice():
        saved = None
    else:
        saved = part4.progress["steps"].get("baseline", {})
        if saved.get("run_runs_hash") and saved["run_runs_hash"] != baseline.runs_hash(base):
            codes.append("answers_changed")
        if saved.get("run_check_hash") and saved["run_check_hash"] != gates.file_sha256(base.checker(part4.track)):
            codes.append("checker_changed")
    if "answers_changed" not in codes and not _answers_saved(base):
        codes.append("answers_changed")
    if summary is None:
        codes.append("results_missing")
    elif "checker_changed" not in codes and "answers_changed" not in codes:
        entry, _ = gates.baseline_log_entry(base, part4._baseline_problems)
        if not _log_ok(entry, summary, part4._baseline_problems):
            codes.append("log_mismatch")
    return codes


def audit_start_check(part4, skipped=False, words=None):
    """Whether the audit can start from the version Part 4 kept, and if not, which reasons say so.

    `part4` is Part 4's `Attempts`; `skipped` says the participant skipped Part 4. Nothing is written. A refused set
    always offers the Practice task path. The seven codes in CODES are the mismatches; `part_4_skipped` and
    `no_baseline` say there is no evidence at all.
    """
    text = (words or load_words())["start"]

    def result(codes, kept=None):
        ok = not codes
        return {"ok": ok, "codes": codes, "reasons": [text["reasons"][c] for c in codes], "kept": kept,
                "practice_offered": not ok, "practice_text": None if ok else text["practice_offer"],
                "text": text["ok"] if ok else None, "never_repairs": None if ok else text["never_repairs"]}

    if skipped:
        return result(["part_4_skipped"])
    if not part4._baseline_done():
        return result(["no_baseline"])
    kept = part4.kept()
    found = _kept_attempt_codes(part4, kept) if kept else _iteration_zero_codes(part4)
    return result([code for code in CODES if code in found], kept)


# --- the direction map -----------------------------------------------------------


def share(mapped, total):
    """The load-bearing share with whole-number arithmetic: never rounded up, and zero directions never meet."""
    meets = total > 0 and mapped * 100 >= TARGET_PERCENT * total
    return {"mapped": mapped, "total": total, "percent": mapped * 100 // total if total else None, "meets": meets}


def _table_rows(text):
    lines = parsers._without_fences(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"))
    rows = []
    for line in lines:
        if "|" not in line:
            continue
        cells = parsers._cells(line)
        if cells and all(not c or _SEPARATOR.match(c) for c in cells):
            continue
        rows.append(cells)
    return rows


def parse_map(text):
    """The direction rows of audit-map.md: [{"label", "direction", "rules", "no_rule", "reason", "raw_rule"}].

    The table has the columns #, Direction, Rule and Reason, found by their headings when the heading row is there.
    The row marked example and blank rows are left out.
    """
    table = _table_rows(text)
    columns = {"label": 0, "direction": 1, "rule": 2, "reason": 3}
    out = []
    for cells in table:
        names = [parsers._plain(c).lower() for c in cells]
        if "direction" in names and "rule" in names:
            for key, index in (("label", next((i for i, n in enumerate(names) if n in ("#", "no", "no.")), 0)),
                               ("direction", names.index("direction")),
                               ("rule", names.index("rule")),
                               ("reason", next((i for i, n in enumerate(names) if n == "reason"), 3))):
                columns[key] = index
            continue

        def cell(key):
            index = columns[key]
            return cells[index].strip() if index < len(cells) else ""

        label, direction, raw_rule, reason = cell("label"), cell("direction"), cell("rule"), cell("reason")
        if _EXAMPLE.match(label.lower()) or not (direction or raw_rule or reason):
            continue
        ids = []
        for number in _RULE_ID.findall(raw_rule):
            rule = f"C{int(number)}"
            if rule not in ids:
                ids.append(rule)
        out.append({"label": label if label.isdigit() else str(len(out) + 1), "direction": direction, "rules": ids,
                    "no_rule": not ids and bool(_NO_RULE.search(raw_rule.strip())), "reason": reason,
                    "raw_rule": raw_rule})
    return out


def _count_word(count, counts):
    return counts.get({1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
                       9: "nine", 10: "ten"}.get(count), str(count))


def check_map(text, rule_ids, words=None):
    """Read the direction map against the rule ids of the version being audited. Returns the report below.

    {"exists", "total", "mapped", "gaps", "reasoned", "undecided", "unknown", "share", "complete", "lean",
    "problems", "summary"}. `gaps`, `reasoned`, `undecided` and `unknown` hold the row labels. A row counts as mapped
    only when every rule it names is one of the participant's rules; a coverage gap and a reasoned row count toward
    "complete" but not toward the share.
    """
    w = (words or load_words())["map"]
    report = {"exists": text is not None, "total": 0, "mapped": 0, "gaps": [], "reasoned": [], "undecided": [],
              "unknown": [], "share": None, "complete": False, "lean": False, "problems": [], "summary": None,
              "rows": []}
    if text is None:
        report["problems"].append(w["missing"])
        return report
    rows = parse_map(text)
    known = set(rule_ids)
    if not rows:
        report["problems"].append(w["empty"])
        return report
    for row in rows:
        label = row["label"]
        unknown = [rid for rid in row["rules"] if rid not in known]
        if row["rules"] and not unknown:
            kind = "mapped"
        elif row["rules"] or (row["raw_rule"] and not row["no_rule"]):
            kind = "unknown"
            report["unknown"].append(label)
            names = ", ".join(unknown) if unknown else row["raw_rule"]
            report["problems"].append(w["unknown_rule"].format(row=label, ids=names))
        elif row["reason"] and _GAP.match(row["reason"]):
            kind = "gap"
            report["gaps"].append(label)
            report["problems"].append(w["gap_row"].format(row=label))
        elif row["reason"]:
            kind = "reasoned"
            report["reasoned"].append(label)
        else:
            kind = "undecided"
            report["undecided"].append(label)
            report["problems"].append(w["undecided_row"].format(row=label))
        report["rows"].append(dict(row, kind=kind))
    total = len(rows)
    mapped = sum(1 for r in report["rows"] if r["kind"] == "mapped")
    report.update(total=total, mapped=mapped, share=share(mapped, total))
    waiting = len(report["undecided"]) + len(report["unknown"])
    report["complete"] = waiting == 0
    report["lean"] = mapped == total
    if waiting:
        report["summary"] = w["undecided_summary"].format(
            mapped=mapped, total=total, count=_count_word(waiting, w["counts"]),
            verb=w["verb_one"] if waiting == 1 else w["verb_many"])
    else:
        report["summary"] = w["decided_summary"]
    return report


def share_text(report, words=None):
    """The share in plain words: the exact fraction, and whether it meets 90%. No share for zero directions."""
    w = (words or load_words())["share"]
    if not report["total"]:
        return w["none"]
    s = report["share"]
    line = w["line"].format(mapped=s["mapped"], total=s["total"], percent=s["percent"])
    return f"{line} {w['meets'] if s['meets'] else w['below']}"


def read_map(path):
    """The text of audit-map.md, or None when the file is not there or cannot be read."""
    text = gates.read_text(path)
    return text if path.is_file() else None


def starter_text(words=None):
    return "\n".join((words or load_words())["map"]["starter"]) + "\n"


def write_starter(path, words=None):
    """Create audit-map.md with the starter table. An existing file is never replaced. Returns True when written."""
    from . import project
    if path.exists():
        return False
    project._write_new(path, starter_text(words).encode("utf-8"))
    return True


# --- the two outcomes ------------------------------------------------------------


def outcome(map_report, cut_documented, package_built, rerun_ok, words=None):
    """"Audit complete" and "meets the criterion" as two results. 90% is never needed to finish."""
    w = (words or load_words())["outcome"]
    todo = []
    if not map_report["exists"] or not map_report["total"] or not map_report["complete"]:
        todo.append(w["todo_map"])
    if not cut_documented:
        todo.append(w["todo_cut"])
    if not package_built:
        todo.append(w["todo_package"])
    elif not rerun_ok:
        todo.append(w["todo_rerun"])
    complete = not todo
    meets = bool(map_report["share"] and map_report["share"]["meets"])
    return {"complete": complete, "meets": meets, "todo": todo,
            "complete_text": w["complete"] if complete else w["not_complete"].format(todo=", ".join(todo)),
            "meets_text": w["meets"] if meets else w["not_meets"], "separate_text": w["separate"]}
