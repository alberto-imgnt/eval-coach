# Proposal

## Why

Parts 1 to 4 take a participant from a structured prompt to a measured, logged improvement, but the series stops short of two things the Stage 3 "The Prompt" card asks for: a prompt in which at least 90% of the instructions each serve an evaluation criterion, and a folder that someone else can rerun without asking the author where anything is. Part 5 ("Load-bearing audit and packaging", issue #14) teaches both, now that Part 4 saves the kept version and its evidence in the form `docs/SPEC.md` "Evidence handoff (contract for Parts 4 and 5)" agreed in #16. The Series map still shows Part 5 as "Coming soon".

## What Changes

- Add the Part 5 course: a mission, lessons, exercise steps, quick checks, retrieval questions and glossary terms, in new content files, switched on by changing `series.json` Part 5 `kind` from `soon` to `course`.
- Author the teaching material for "load-bearing" (none exists in `kit/` or the docs). It builds on Part 1 to 4 vocabulary (rule, NOT CHECKED, coverage, Iteration 0, kept version, log), names where each claim comes from (the Stage 3 rubric states the 90% threshold; mapping each direction to a rule is this course's method), and adds only two new terms, "direction" and "load-bearing", each defined once in the glossary.
- Add a **mismatch gate** that reads the kept Part 4 attempt, recomputes its hashes and refuses to start the audit on `prompt_changed`, `rules_changed`, `checker_changed`, `answers_changed`, `results_missing`, `log_mismatch` or `coverage_changed`, saying which one in plain words and offering the labelled Practice task path. It never repairs or overwrites a file.
- Add the **direction map**: a project file `audit-map.md` that the participant edits and the app reads (one row per direction with a rule id, or "no rule" and a reason). The app computes the load-bearing share with integer arithmetic (never rounded up), shows it with whether it meets 90%, flags a real requirement no rule checks as a coverage gap and rejects a missing row or an unknown rule id.
- Add the **audit round**: predict, cut, five fresh answers, score, keep or undo, and a new log iteration, built on the existing `Attempts` mechanics through a thin Part 5 wrapper with its own `parts.part-5` block (the audit attempt, the map hash and the package hash; hashes and counts only).
- Add the **package** and the **relocated rerun**: a folder built from the kept attempt only (prompt, test cases, checker or promptfoo config with the local files it reads, the five saved answers, the map and the log), copied to a new temporary location and rerun there with no AI call, credentials or original folder, then compared with the logged per-criterion results on both tracks.
- Add a bundled Practice task for Part 5 (one redundant direction, one requirement no rule checks) under `kit/part5\`, practice only and never a submission option. The worked answer is revealed only after the prediction is locked.
- Close with a pointer to Part 6 and **My own task**; certification orientation stays in the Part's last lesson only.
- Update `docs/SPEC.md`, the Parts table and the rubric rows in `docs/CONTENT-RULES.md`, and add tests and a stand-in harness stage on both tracks.

### Interface authorization (AGENTS.md rule 11)

Authorized by the user on 2026-11-27, with this scope only: register the Part 5 step ids in `web/js/attempt-steps.js` (`ATTEMPT_STEP_PANELS`) so they use the existing Part 4 panel renderers (`renderHypothesis`, `renderEdit`, `renderMeasure`, `renderDecide` and the choose and check panels). No new component, style, element id, file, `lesson-ui.json` key or interface copy. `panels.js` already spreads `ATTEMPT_STEP_PANELS`, so it does not change. Steps that need no panel (the map, the package and the relocated rerun) use the generic step page and "Check my work". If the existing renderers cannot serve a step unchanged, the work stops and returns to the user before any other `web/` edit.

## Capabilities

### New Capabilities
- `part-5-course`: the Part 5 mission, lessons, ordered course, glossary terms, Series map row, Practice task and worked example, and the closing pointer to Part 6.
- `part-5-audit`: the evidence-handoff gate with its seven mismatch codes, the `audit-map.md` format, the exact load-bearing fraction, coverage-gap handling, and the two separately reported outcomes (audit complete, meets the criterion).
- `part-5-package`: the audit round and its manifest, the package built from the kept attempt only, and the relocated offline rerun that must reproduce the logged results on both tracks.

### Modified Capabilities
- `series-map`: Part 5's row changes from "Coming soon" to a course, so no Part is "coming soon" and the Part 6 row stays the only row without an open control.

## Impact

- Code: new engine module(s) for the gate, map parser, audit wrapper and packager in `app/eval_coach/`; step-kind registration through `state.STEP_KINDS`; `state.py` registers `PART_5`; `reset.py` treats `part-5\` as the participant's own work; reuses `attempts.py`, `parsers.parse_iteration_log`, `baseline.py`, `promptfoo.py`; one small registration edit in `web/js/attempt-steps.js`.
- Content: `part-5-lessons.json`, `part-5-steps.json`, `part-5-audit.json`, `glossary.json`, `series.json`, `kit/part5\`.
- Docs: `docs/SPEC.md` (the Part 5 side of "Evidence handoff" moves into the specs), `docs/CONTENT-RULES.md`, `AGENTS.md` status.
- Tests: new backend tests, the `tests/frontend` check that the registered ids render, and a `part5` stage in `e2e-work/harness` on both tracks with `fake_cli.py`.
- Storage: `progress.json` `parts.part-5`; project files `audit-map.md` and `part-5\`.

## Out of scope

- Partner review of packages, any community channel, and judging the quality of the participant's reasoning (the app checks evidence; it does not grade explanations or certify the work).
- An audit dashboard, an export or ZIP wizard, and any interface change beyond the authorized registration.
- Checking the rubric's "mid-tier models or lower" claim; the lesson says the app does not verify it.
- Real-CLI runs (they need separate approval), Part 6 content, and any change to Part 3 or Part 4 behavior.
- The 95% coaching target and the 95% known-good check are not Part 5 gates.
