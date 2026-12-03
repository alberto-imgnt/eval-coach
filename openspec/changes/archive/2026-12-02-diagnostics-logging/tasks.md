## 1. Logging module

- [x] 1.1 Create `app/eval_coach/diaglog.py`: JSON Lines formatter, `RotatingFileHandler` (1 MB x 5, UTF-8), `setup(home)`, `event()` helper, run id, request id (`contextvars`), redaction filter, control-character escaping, no-op fallback when the folder is unwritable, `sys.excepthook` and `threading.excepthook`. Add `tests/test_diaglog.py` (format, rotation, redaction, injection, unwritable folder). Verify: `python -m unittest discover -s tests -p "test_diaglog.py"`.
- [x] 1.2 Wire `__main__.py`: call `setup` after the home is known, write the start-up and shut-down records (version, OS, Python, Node, masked home, port, tool and model). Verify: `python -m unittest discover -s tests -p "test_diaglog.py"`.

## 2. Instrumentation

- [x] 2.1 `server.py`: set the request id, log internal errors with traceback, keep `log_message` a no-op and keep the response unchanged. Test that the response is unchanged and the log has the traceback. Verify: `python -m unittest discover -s tests -p "test_http.py"`.
- [x] 2.2 `engine.py`, `gates.py`, `runner.py`, `reset.py`: step transitions, gate refusals, checker runs (exit code, duration only), reset and restart events. Verify: `python -m unittest discover -s tests -p "test_engine_gates.py"`, then `-p "test_reset.py"`.
- [x] 2.3 `preflight.py`, `models.py`, `terminal.py`, `conpty.py`, `ptyterm.py`, `attempt_steps.py`: setup job events (command name, status, duration), AI window start and exit (tool, model, exit code, duration from the process object), and a warning or exception record in every silent `except` that has none. Do not log terminal output. Verify: `python -m unittest discover -s tests -p "test_preflight.py"`, then `-p "test_models.py"`, `-p "test_ptyterm.py"`, `-p "test_part_4_attempts.py"` (one at a time).

## 3. Reset keeps logs

- [x] 3.1 Add `logs` to `HOME_KEPT` in `app/eval_coach/reset.py` and add a test in `tests/test_reset.py` that both resets leave `logs` and keep it out of the backup. Verify: `python -m unittest discover -s tests -p "test_reset.py"`.

## 4. Launcher log

- [x] 4.1 `packaging/stub/` (Go) and `packaging/launcher.cmd`: append start-up stderr to `<home>\logs\launcher.log`, creating the folder, ignoring failures; keep `launcher.cmd` plain ASCII and CRLF with no backward goto or call. Verify: `python -m unittest discover -s tests -p "test_integration_setup.py"` (run it alone) and `python tools\build_pyz.py --smoke`.
- [x] 4.2 `packaging/launcher.sh` and `packaging/macapp/` (Swift): same behavior. Verify: the Mac-only CI checks on `macos-15` and `macos-15-intel`; state that the real-Mac manual check is not done.

## 5. Privacy guard and docs

- [x] 5.1 Add the sentinel test: plant distinctive text in a prompt, test cases, answers, a locked prediction and the answer key, drive the course on the stand-in, and assert none of it, no token and no profile path is in any file under `logs`. Verify: `python -m unittest discover -s tests -p "test_diaglog_sentinel.py"`.
- [x] 5.2 Update `docs/SPEC.md` (Diagnostics section: location, format, rotation, redaction, reset behavior, "nothing is sent"). Verify: `python -m unittest discover -s tests -p "test_participant_vocabulary.py"`.
- [x] 5.3 Full gates are run once by the archive step; do not re-run them here. Verify: `python tools\verify_receipt.py check --change diagnostics-logging --require backend --require backend-embedded --require build`.
