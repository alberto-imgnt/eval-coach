# Design

## Context

See proposal.md for why. Part 4 is built: `attempts.py` keeps the manifest (`parts.part-4.attempts`, hashes and counts only), the kept pointer is derived by `Attempts.kept()`, and `check_log` reads the log with `parsers.parse_iteration_log`. `docs/SPEC.md` "Evidence handoff" is the agreed contract for Part 5 and moves into the specs here. Step panels are looked up by step id (`PANELS[step.id]` in `app.js` and `views.js`), not by kind, and a step with no panel renders the generic page with "Check my work". `kit/` has no material on "load-bearing", so teaching content is authored in this change.

This is one change by the user's preference (2026-11-27). It is ordered in three phases (engine, content, wiring and verification) with a backend run at the end of each, so a late failure does not hide earlier work.

## Goals / Non-Goals

**Goals:**
- Reuse `Attempts` mechanics, `baseline.py`, `promptfoo.py` and Part 4's `file://` copy rules; add no new runtime dependency.
- Make every audit decision from files, with a pure, testable gate.
- Keep Parts 1 to 4 behavior and saved progress unchanged.

**Non-Goals:**
- No interface work beyond the authorized step-id registration.
- No grading of explanations, no ZIP or export wizard, no real-CLI run.

## Decisions

**D1. The direction map is a project file (`audit-map.md`), parsed by the app.**
A markdown table, one row per direction: `# | Direction (the participant's words) | Rule id or "no rule" | Reason`. The app cannot count directions from the prompt, so the participant states them; the gate checks every row has a known rule id or a reason, flags a requirement marked as a gap, and computes the fraction. Alternatives: an interface form (needs new panels and would put prompt text in `progress.json`, which is forbidden); asking an AI to list directions (the app never calls a model). The file is also a package deliverable. The app never writes it. A starter template is copied create-only into the project by the first step, with a header and one example row, as Part 3 does for its own files.

**D2. A new module `audit.py` holds the gate, map parser and fraction; `audit_steps.py` holds step kinds.**
`audit_start_check(attempts, paths) -> {ok, codes, practice_offered}` is a pure function over the manifest and files. Codes map to existing machinery: the four hash codes reuse `Attempts` stale detection, `results_missing` checks `results.json`, `log_mismatch` calls `check_log(through=n)`, `coverage_changed` reads the existing coverage flag. Fraction: `mapped * 100 >= 90 * total`, shown as "8 of 9" with a whole-number percentage truncated down; zero rows never meets. Coverage-gap and reason-only rows count toward "audit complete" but not toward `mapped`.

**D3. The audit cut is an attempt on top of the kept version, wrapped, not merged into Part 4.**
`AuditRound` composes an `Attempts` instance rooted under `part-5\attempts\1\` (own prompt, test cases, checker, `runs\run-1..5`, `hypothesis.md`, `results.json`), starting from copies of the kept version, create-only. It reuses `save_hypothesis`, `score`, `decide` and `check_log`, and the manifest lives in `parts.part-5` (via `Part.new_extra`, like Part 4). Part 4's two-round completion and `part-4\` paths are untouched. This needs `AttemptPaths` to accept the Part 5 root; that is a path-argument addition, not a behavior change, and Part 4 tests must stay green. Alternative: add rounds to `parts.part-4`, which couples Parts and risks verified behavior.

**D4. Practice task path.** `start` is `own` or `practice` as in Part 4. Practice copies a bundled starting set from `kit/part5/practice/` (prompt with one redundant direction, test cases, a requirement no rule checks, five sample answers, the checker per track, an Iteration 0 log, a prefilled map for the worked answer is NOT copied) into `part-5\practice\`. If the participant's own map is lean, the cut practice runs here. The worked answer lives in the lesson `reveal` of a prediction activity (existing mechanism, as `p4-worked-example`); its ten authored answers go under `tests/golden/part5-worked/` (not shipped) and a test scores them with the reference checker.

**D5. Package and relocated rerun.**
`package.py` builds `<project>\part-5\package\` from the kept attempt's files (and, for promptfoo, the config with the local files it reads, using Part 4's reference rules: no `runs\` outside the package, no absolute or `..` paths), plus `audit-map.md`, `iteration-log.md` and a short `HOW-TO-RUN.txt` created by the app from content. `rerun()` copies the package to a fresh folder under the system temp directory, runs `baseline.run_checks` there with a different working directory, no project path in the environment and no network, compares per-criterion counts with the log, and always removes the folder. A checker that reads a path outside the package fails with the missing file named. The promptfoo rerun uses the private Node and the pinned promptfoo offline and states the prerequisites in `HOW-TO-RUN.txt`.

**D6. Step ids and panels.**
Ids are globally unique, so Part 5 uses `audit-` prefixed ids: `audit-start`, `audit-map`, `audit-hypothesis`, `audit-edit`, `audit-measure`, `audit-decide`, `audit-package`, `audit-handoff`. The five Part 5 AI-window ids are registered in `ATTEMPT_STEP_PANELS` to the existing renderers (`renderChoose`, `renderHypothesis`, `renderEdit`, `renderMeasure`, `renderDecide`). The renderers read `step.id` only for display ids and for the `round`; if one reads a round number from the id, the step handler supplies it in `step.data` instead, and if that is not enough the work stops and returns to the user. `audit-map`, `audit-package` and `audit-handoff` use no panel.

**D7. Course shape.** Mission `p5-mission`, then lessons `p5-load-bearing` (directions and the two questions), `p5-map-it` (mapping, gaps, the exact share), `p5-cut-and-measure` (predict, cut, unchanged score, undo), `p5-worked-example`, `p5-handoff` (package, rerun, what the score does not tell you). The order interleaves steps: `audit-start`, `audit-map`, hypothesis, edit, measure, decide, `audit-package`, `audit-handoff`. The last lesson carries the optional Stage 3 note and the Part 6 pointer. Continuity table (each lesson builds on): `p5-load-bearing` on Part 2 rules and Part 3 NOT CHECKED, `p5-map-it` on Part 2 criteria, `p5-cut-and-measure` on Part 4 one change at a time, `p5-handoff` on Part 4 log and kept version.

**D8. Storage and reset.** Files kept by a progress reset and moved by a configuration reset: `<project>\audit-map.md`, `<project>\part-5\` (`reset.PROJECT_PART5_DIR`, mirroring `PROJECT_PART4_DIR`). Scratch: `<home>\part5\blind\` (cleared by new chat like `part4\blind`, added to `HOME_SCRATCH`), the rerun temp folder (deleted after use). Saved: `progress.json` `parts.part-5` with `start`, `attempts`, `map_hash`, `package_hash`, and `rerun` result counts; hashes, counts and ids only. Older progress without it loads unchanged.

**D9. Content location.** `content/part-5-lessons.json`, `content/part-5-steps.json`, `content/part-5-audit.json` (gate and feedback messages), `glossary.json` (two terms), `series.json` (`kind: course`, Part 5 `ui`), `kit/part5/`. Lessons cite only bundled `kit:` files (enforced by a test), so the load-bearing material is authored as `kit/part5/load-bearing.md` and cited.

## Risks / Trade-offs

- [Authored teaching content has no source to ground it] → Mark the 90% threshold as the rubric's and the mapping as this course's method, cite only bundled kit files, and ask the user to review the content before archive.
- [`AttemptPaths` reuse touches verified Part 4 code] → Add the root as an optional argument with Part 4 defaults, and run the Part 4 suites at the end of Phase 1.
- [An existing panel needs something Part 5 does not supply] → Checked: the five Part 4 renderers use `step.id` only as an opaque key and never read a round from it. Remaining risk is the `step.data` keys (including `ui`) they read; Phase 3 starts with a spike that lists those keys per renderer, the Part 5 handlers return the same keys, and a Playwright test opens every Part 5 step and fails on a missing key or console error. Only a renderer that still needs an edit stops the work and returns to the user.
- [promptfoo offline rerun may still reach for the network or the original folder] → Prove it on the stand-in first and run it with a scrubbed environment; the unchanged original config is asserted by test.
- [A checker with an absolute path passes in place but fails relocated] → That is the point of the rerun; a test covers it.
- [Windows temp paths and long paths] → Use short temp folder names and backslash-safe `pathlib` code; Mac stays in `hostos.py` only.

## Migration Plan

No data migration. `parts.part-5` is created on first use and absent for existing users. Rollback is switching `series.json` Part 5 back to `soon`; participant files under `part-5\` are never deleted.

## Open Questions

- Who reviews the authored Part 5 teaching content before archive? Assumed: the user, as a gate in `tasks.md`.
- Should the audit-map starter be copied create-only by `audit-start`, or only described? Assumed: copied create-only.
- Is a three-row-minimum on the map needed, or is any non-empty map enough? Assumed: any non-empty map.
- Does the Practice task reuse Northwind's weekly update prompt, or a new redundant-direction variant? Assumed: a variant of the Part 4 Practice prompt with one added redundant direction, so Part 4's practice results stay unchanged.
