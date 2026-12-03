# Design

## Context

Phase 1 (`diagnostics-logging`) provides `diaglog.py`, the redaction filter and `<home>\logs`. The server authenticates API calls with a per-run token (`_token_ok` in `server.py`). The browser has one error path, `reportError` plus an `unhandledrejection` listener in `web/js/app.js`, which only shows text and calls `console.error`. `content/settings.json` holds Settings words. OS-specific calls belong in `hostos.py` (rule 13).

## Goals / Non-Goals

**Goals:** browser errors in the same log; a previewed, safe, manual-share zip; a CLI fallback; a minimal Settings Help section.

**Non-Goals:** upload or any network send; in-app log viewing; changes to existing layout, styling, ids or copy; rule 3 changes.

## Decisions

1. **Route `POST /api/log/client`.** Same token check as other API routes; body limit 4 KB; allow-listed fields (`kind`, `message`, `area`, `stack`) each length-capped; token-bucket limit (for example 20 per minute) with one "dropped N" record per interval. Records pass through the Phase 1 redaction. Alternative (beacon with no auth) rejected: anything on localhost could fill the log.
2. **Bundle builder `diagbundle.py`** with an explicit allow-list: `logs\*.log*`, a generated `environment.json`, a generated `steps-summary.json` (step id and status from state, no text fields) and `MANIFEST.txt`. Anything not on the list is excluded by construction, not by filtering. The same module serves the preview (names and sizes) and the save.
3. **Routes:** `GET /api/diagnostics/preview` and `POST /api/diagnostics/export`. The zip is written to the participant's Downloads folder (or the storage folder when absent) with a timestamped name; the response gives the path. Never overwrite an existing file.
4. **`--diagnostics`** in `__main__.py` runs the builder directly, prints the path, exits 0; it works when the home has no progress file.
5. **Open logs folder** via `hostos.py` (`os.startfile` on Windows, `open` on Mac), triggered by `POST /api/diagnostics/open`.
6. **Log detail toggle** stored as a display-style preference next to the existing text-size choices; changes the `eval_coach` logger level (INFO or DEBUG) immediately and at start-up. Reset keeps `logs` (Phase 1) and returns this choice to normal as a display choice.
7. **Interface scope (needs authorization, recorded in the proposal):** a Settings "Help" section, a preview dialog reusing the existing dialog component, and a call to the intake from `reportError` and the `unhandledrejection` listener. No other `web/` change. Words in `content/settings.json`, with `tests/test_participant_vocabulary.py` as the guard.

**Files and storage touched**

| Location | Change | Kept or cleared |
|---|---|---|
| `<home>\logs\` | read for the bundle; intake appends | kept on reset |
| Downloads (or `<home>`) `eval-coach-diagnostics-<time>.zip` | created on confirm | never touched by the app afterwards |
| display-style preference (log detail) | new key | cleared on Reset app configuration with other display choices |
| `progress.json`, sealed storage, project folder | read only for step ids and statuses | unchanged |

## Risks / Trade-offs

- **Bundle leaks participant work.** The allow-list plus a sentinel test (distinctive text in prompts, tests, answers, key; assert absent from zip) is the guard; the preview is the participant's check.
- **Step-state summary could carry text.** It is built from ids and enumerated statuses only, never copied from state values.
- **Log flooding from the page.** Size and rate limits, drop record.
- **Interface change without approval.** Apply must not start until the proposal's authorization line is filled in by the user.

## Open Questions

1. Authorize the interface scope above (Settings Help section, preview dialog, error reporter call)? Assumed default: no until the user says yes.
2. Save location for the zip: Downloads, with the storage folder as fallback? Assumed default: yes.
3. Should the log detail toggle be reset by Reset app configuration? Assumed default: yes, it is a display choice.
4. Rate limit and size values (20 per minute, 4 KB)? Assumed default: as stated.
