# Design

## Context

No logging exists today: `server.py` `Handler.log_message` is a no-op (the access log carries the token in the query string, so it must stay off), and about 99 `except Exception` / `except OSError` sites across `app/eval_coach/` swallow errors or reduce them to a UI string. `__main__.py` prints fatal errors to stderr only. The storage folder (`default_home()`, `.eval-coach` under the user's home, or `--home`) already holds app-owned data, and `reset.py` classifies every top-level entry of it (`HOME_SCRATCH`, `HOME_SETUP_*`, `HOME_KEPT`, `sealed`); an unlisted entry classifies as `None`.

Constraints: stdlib only, Python 3.9 syntax; AGENTS.md rule 3 (nothing decided from, and nothing logged from, terminal output); rule 9 (no answer keys or fixture text outside sealed storage); rule 13 (OS-specific code only in the launchers, `hostos.py`, `conpty.py`, `ptyterm.py`).

## Goals / Non-Goals

**Goals:**
- A bounded, redacted, machine-readable local log that makes a reported failure investigable.
- Replace silent failures with records without changing behavior.
- Capture launcher start-up failures that happen before Python runs.

**Non-Goals:**
- Any interface, content or `web/` change (these belong to `diagnostics-support-bundle`).
- Browser error intake, export, zip bundle, `--diagnostics`.
- Upload, telemetry, metrics, log viewing in the app.

## Decisions

1. **Module `app/eval_coach/diaglog.py`**, using Python `logging` with a `RotatingFileHandler` (1 MB x 5, UTF-8) on the `eval_coach` logger hierarchy; modules use `logging.getLogger(__name__)`. A custom `Formatter` emits JSON Lines with `ts` (UTC ISO 8601), `level`, `event`, `msg`, `run_id`, `request_id`, `attrs`. Alternative (hand-written file appends) rejected: no rotation or thread safety for free.
2. **Events are explicit.** Call sites pass an event name and an attributes dict (`log.info("step.started", extra={"event": ..., "attrs": {...}})` via a small helper `diaglog.event(log, name, **attrs)`). Free-text messages are secondary, so attributes are allow-listed values (ids, codes, durations), not arbitrary text.
3. **Redaction filter** runs on message and every string attribute: the per-run server token and any `token=`/`t=` query value, `Bearer ...`, API-key-like strings, the user profile path (replaced by `~`), email addresses; control characters (`\r`, `\n`, other C0) are escaped. Exception text is logged as type plus redacted message; tracebacks are redacted line by line. Redaction is the second line of defense: the first is not passing participant text, checker output or terminal text to the logger at all.
4. **Run id and request id.** A random run id per process; a request id per HTTP request held in a `contextvars` variable set in the handler.
5. **Failure hooks.** `server.py` logs the traceback in its `internal` handler and keeps the response; `sys.excepthook` and `threading.excepthook` are installed by `diaglog.setup()`. Silent handlers get `log.warning`/`log.exception`; `except` bodies otherwise stay as they are.
6. **Where events come from.** Step transitions and gate refusals in `engine.py`/`gates.py` paths; checker runs in `runner.py`/`engine.py` (exit code, duration only); reset and restart in `reset.py`; setup jobs in `preflight.py` (command name, status, duration, never command output); AI window start/exit in `terminal.py` (tool, model, exit code, duration from the process object, not terminal text).
7. **Never fail the app.** `diaglog.setup()` catches `OSError` and falls back to a no-op handler; every logging call is inside the logging framework, which already swallows handler errors (`logging.raiseExceptions = False`).
8. **Launcher log.** The Go stub, `launcher.cmd`, `launcher.sh` and the Mac app append their start-up stderr to `<home>\logs\launcher.log` (create folder if absent; ignore failures). Plain append, no rotation; trimmed by the launcher when over 256 KB. The Mac app's logging is covered by CI on `macos-15` only; the manual check on real Macs stays partial and is stated, not claimed.
9. **Reset keeps logs.** Add `logs` to `HOME_KEPT` in `reset.py` so it classifies as keep. Dialog text is unchanged.
10. **Home masking.** The start-up record shows the home folder with the user profile prefix replaced by `~`.

**Files and storage touched**

| Location | Created by | Kept or cleared |
|---|---|---|
| `<home>\logs\eval-coach.log` (+ `.1`..`.4`) | app | kept on both resets |
| `<home>\logs\launcher.log` | launchers | kept on both resets |
| `progress.json`, sealed storage, project folder | untouched | no log content ever written there |

## Risks / Trade-offs

- **Participant text leaking through exception messages** (a parser error echoing file content). Mitigation: log exception type and a length-capped, redacted message; sentinel test that plants distinctive text in prompts, test cases, answers, a locked prediction and the answer key, runs the course on the stand-in, and asserts it appears in no file under `logs`.
- **Editing ~99 handlers is wide.** Mitigation: scope to the listed modules and to handlers that swallow with no record; keep behavior identical (existing suite as the guard).
- **Launchers are in three languages** (Go, batch, shell/Swift). Mitigation: one behavior (append stderr to one file), tested with the existing launcher integration tests where they exist.
- **Privacy:** the log stays on the machine; nothing is sent automatically (rule 5 holds).

## Open Questions

1. Should Reset ever delete the logs? Assumed default: no, both resets keep them.
2. Approve `<home>\logs` as a new on-disk location? Assumed default: yes.
3. Is the Mac launcher log in scope for this change, given Mac checks run only in CI? Assumed default: yes, with CI as its only verification.
