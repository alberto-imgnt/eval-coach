# Proposal

## Why

`diagnostics-logging` (issue #35, Phase 1) gives the app a local diagnostic log, but a participant still cannot hand it to anyone: finding `<home>\logs` and zipping the right files is manual, and browser errors (`reportError` and `unhandledrejection` in `web/js/app.js`) only reach the page and `console.error`. This change makes the diagnostics shareable and complete.

## What Changes

Phase 2 of issue #35. **Depends on `diagnostics-logging` being applied and archived first** (it needs the log, the redaction filter and `logs\`).

- `POST /api/log/client`: token-authenticated, size-limited and rate-limited intake of browser errors, written to the log with `source=browser`. The browser sends them from the existing error paths; nothing is shown differently.
- Support bundle: a zip with the logs, `environment.json` (versions, OS, masked paths, chosen tool and model), a step-state summary (step ids and statuses only) and `MANIFEST.txt` listing every file. It never includes participant files, prompts, test cases, answers, answer-key storage, credentials or CLI settings. The participant sees a preview of what goes in before anything is saved. Sharing is manual; the app sends nothing.
- Command-line fallback `eval-coach --diagnostics` that writes the same bundle when the interface cannot start.
- Settings gets a "Help" section: Export diagnostic report, Open logs folder, and a log-level toggle (normal or detailed). All words live in `content/settings.json`.
- `docs/SPEC.md`: bundle contents, the new route and the Help section; "no telemetry" still holds.

**Interface authorization (AGENTS.md rule 11):** this change touches `web/` and `content/settings.json` (a Settings "Help" section, a preview dialog, and the browser error reporter). The scope is exactly those three items. **Authorized by the user on 2026-12-02** for exactly this scope (Settings "Help" section, preview dialog, browser error reporter call). Nothing else in the layout, styling, components or existing ids changes.

**Out of scope:** automatic upload or any network send; remote telemetry; viewing logs inside the app; changing rule 3; the backend log itself (Phase 1).

## Capabilities

### New Capabilities
- `support-bundle`: preview and export of a diagnostic zip from Settings or `--diagnostics`, its contents and exclusions, the Help section and the log-level choice.
- `browser-error-log`: intake of browser errors into the diagnostic log with authentication and limits.

### Modified Capabilities

(none)

## Impact

- `app/eval_coach/server.py` (new routes), new `app/eval_coach/diagbundle.py`, `__main__.py` (`--diagnostics`), `diaglog.py` (level change), `hostos.py` (open folder, OS-specific code stays there per rule 13).
- `app/eval_coach/web/js/app.js` and the Settings view; `app/eval_coach/content/settings.json`.
- Tests: new backend tests, `tests/frontend/ui.spec.js` additions, vocabulary checks (`tests/test_participant_vocabulary.py`).
- `docs/SPEC.md`; rebuild with `python tools\build_pyz.py --smoke`.
