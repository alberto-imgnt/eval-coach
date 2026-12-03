# Proposal

## Why

The app writes no diagnostic record. The HTTP handler's `log_message` is a no-op, `except Exception` handlers return a bare `internal` error (about 99 `except Exception` / `except OSError` sites in `app/eval_coach/`), setup jobs keep only `"{Type}: {msg}"` in UI state, and `__main__.py` prints fatal errors to stderr, which nobody sees on a double-click launch. When a participant reports a problem, there is nothing to investigate (issue #35).

## What Changes

Phase 1 of issue #35: backend only, **no interface change**.

- New local diagnostic log: JSON Lines at `<home>\logs\eval-coach.log` (home is `.eval-coach` in the user's home folder, or `--home`), size-rotated, UTF-8.
- Each record carries time (UTC), level, event name, message, run id, request id and attributes. Secrets, tokens, the user profile path and email addresses are redacted, and control characters are neutralized.
- A start-up record (app version, OS, Python and Node versions, masked home, port, chosen tool and model) and a shut-down record.
- Recorded events: HTTP failures with tracebacks (the access log stays off), step transitions and gate refusals, checker runs (exit code, duration), resets and restarts, setup jobs (command name, status, duration), AI window start and exit (tool, model, exit code, duration).
- Silent `except` handlers in the listed modules (`server.py`, `preflight.py`, `models.py`, `conpty.py`, `ptyterm.py`, `attempt_steps.py`) log a warning or the exception instead of swallowing it. Behavior of those paths does not change.
- `sys.excepthook` and `threading.excepthook` write uncaught errors to the log.
- The launchers (`eval-coach.exe`, `eval-coach.cmd`, `eval-coach.command`, `Eval Coach.app`) write their start-up stderr to `<home>\logs\launcher.log`.
- Reset keeps `<home>\logs` (assumed default; see design Open Questions).
- `docs/SPEC.md` gains a Diagnostics section; "no telemetry" still holds, nothing is sent anywhere.

**Out of scope:** the browser-error route, the support bundle, the Settings "Help" section and `--diagnostics` (all in `diagnostics-support-bundle`, which needs interface authorization); automatic upload; remote telemetry; any change to AGENTS.md rule 3 (nothing derived from terminal output is logged or used to decide anything).

## Capabilities

### New Capabilities
- `diagnostic-logging`: the local rotating diagnostic log, its record format, redaction, what is and is not recorded, and the launcher log.

### Modified Capabilities
- `configuration-reset`: Reset keeps the diagnostic logs (ADDED requirement; existing requirements unchanged).

## Impact

- New module `app/eval_coach/diaglog.py`; edits to `__main__.py`, `server.py`, `engine.py`, `preflight.py`, `models.py`, `conpty.py`, `ptyterm.py`, `attempt_steps.py`, `terminal.py`, `reset.py` (`HOME_KEPT`).
- Launcher sources: `packaging/stub/` (Go), `packaging/launcher.cmd`, `packaging/launcher.sh`, `packaging/macapp/`. Rebuild with `tools\build_pyz.py`.
- New on-disk location `<home>\logs\` (needs the user's approval; recorded as authorized by the request that created this change, to be confirmed in review).
- Tests in `tests/` (new `test_diaglog.py` plus additions); `docs/SPEC.md`.
- No interface, content or `web/` change, so AGENTS.md rule 11 is not triggered.
