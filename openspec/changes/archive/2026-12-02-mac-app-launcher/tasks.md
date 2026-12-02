# Tasks

Open Questions in design.md are tasks-neutral at their assumed defaults. If the user changes one, update design.md and the affected task before applying.

## 1. Native app: bundle and build

- [x] 1.1 Add `packaging/macapp/` with `Info.plist` (bundle id, macOS 13 minimum, Dock icon), the app icon and an empty Swift entry point that opens an `NSApplication` and quits. Verify: `python -m unittest discover -s tests -p "test_macapp_bundle.py"` checks the plist keys and file list on any system.
- [x] 1.2 Add the macOS-only build step to `tools/build_pyz.py`: `swiftc` for arm64 and x86_64, `lipo`, assemble `Eval Coach.app` with `Resources/eval-coach.pyz`, `codesign --force --sign - --deep`, and a message instead of a failure on other systems. Verify: on Windows `python tools\build_pyz.py` prints that the app was not built and still builds the other files; on a Mac `lipo -archs` shows arm64 and x86_64 and `codesign --verify --deep --strict` passes.
- [x] 1.3 Build `eval-coach-mac.zip` with `ditto` on a Mac so it holds `Eval Coach.app` and `eval-coach.command`, keeping modes and signature; keep the current `.command`-only zip where the app cannot be built. Verify: unpack with `unzip` and the system tool on a Mac, then run `codesign --verify --deep --strict` and check the executable bit; the unit test lists the expected names.

## 2. Native app: Python, consent and failures

- [x] 2.1 Stamp the Mac pins from `packaging/runtime-manifest.json` into the Swift source in `tools/build_pyz.py`, and extend `tests/test_launcher_manifest.py` to compare the Swift source, `launcher.sh` and `hostos.py`. Verify: `python -m unittest discover -s tests -p "test_launcher_manifest.py"` passes and fails when one pin is changed.
- [x] 2.2 Implement Python discovery and probing in Swift with the `mac-launcher` rules (PATH, usual python.org and Homebrew paths, the private copy, Apple's stub never run without Command Line Tools and recognised by file identity, token and self-reported interpreter path). Put the pure parts in a file the tests can compile on any system that has `swiftc`, and mirror the scenarios as tests. Verify: `python -m unittest discover -s tests -p "test_macapp_python.py"` on a Mac runner; skipped with a clear reason elsewhere.
- [x] 2.3 Implement the consent dialog, the download with progress and Cancel, the per-chip SHA-256 check (including the Rosetta chip check), unpack, trial run, the install lock and the move into place. Verify: the same test file covers a declined install (nothing downloaded), a wrong hash (file deleted, nothing installed) and two installs at once, using the test hook that changes the download address but never the hash.
- [x] 2.4 Implement every failure dialog from `mac-launcher` (blocked download, timeout, damaged download, unreadable archive, removed by security software, low disk space, copy in use, missing tools, macOS older than 13, app error with its exit code), each with a next action that is not "contact someone". Verify: `python -m unittest discover -s tests -p "test_participant_vocabulary.py"` and a new test scanning the dialog texts for forbidden wording.

## 3. Native app: lifecycle

- [x] 3.1 Start the server in its own process group with `--port <free port>`, `--no-browser` and `--python <probed interpreter>`, read the printed URL, open it in the default browser, and show the error dialog with the exit code if the server exits first or the URL does not arrive in time. Verify: the Mac smoke check starts the app against the stand-in Python and a throwaway home and gets a working URL.
- [x] 3.2 Implement Dock behavior: stays in the Dock, menu with "Open Eval Coach in browser" and Quit, Dock click and second open reopen the URL, one instance only, quit when the server exits by itself. Verify: Mac smoke check opens the app twice and checks one server process, then calls the quit endpoint and checks the app exits.
- [x] 3.3 Implement the stop sequence on Quit and logout: SIGINT to the server's group, wait 5 s, SIGTERM, wait 2 s, SIGKILL, then exit and remove the run record. Verify: the Mac smoke check quits an app with a stand-in AI running (`e2e-work/harness/fake_cli.py`) and checks no eval-coach or stand-in process is left, including one that ignores SIGINT and SIGTERM.
- [x] 3.4 Add the run record `~/.eval-coach/run/app.json` and the detached guard script in `Resources/` that stops the recorded group when the app is gone and cleans stale records (matching pid and start time). Verify: the Mac smoke check force-kills the app and checks the server and the stand-in AI end within 10 s, and that a restart works.

## 4. Tests and CI

- [x] 4.1 Extend `tools/build_pyz.py --smoke` with the three levels in design D8 and run it on `macos-15` and `macos-15-intel` in `.github/workflows/ci.yml`. Verify: `python tools\build_pyz.py --smoke` passes on Windows (level 1 only) and the CI jobs on both Mac runners pass.
- [x] 4.2 Add a test that the Mac texts (`packaging/mac-start.txt`, `docs/SETUP.md` Mac section) say right-click Open then Open Anyway, give the `eval-coach.command` fallback, and never say to disable Gatekeeper, use `sudo` or `xattr`. Verify: `python -m unittest discover -s tests -p "test_launcher_mac.py"`.

## 5. Documentation

- [x] 5.1 Rewrite `packaging/mac-start.txt` for the app (open the app, first-open steps in order, fallback `.command` and its Terminal line, quitting stops everything, how to update). Verify: `python -m unittest discover -s tests -p "test_launcher_mac.py"` and `python -m unittest discover -s tests -p "test_participant_vocabulary.py"`.
- [x] 5.2 Update `docs/SETUP.md` (Mac distribution and Gatekeeper sections) and `docs/SPEC.md` (layout, build, Mac launcher) and note the app in `AGENTS.md` status and verification notes. Verify: the doc tests in `tests/` pass: `python -m unittest discover -s tests`.

## 6. Release check (needs a clean Mac of each chip)

- [ ] 6.1 Record a manual check on one Apple Silicon and one Intel Mac, with the zip downloaded through a browser and Gatekeeper on: what the first open takes, declining the Python install downloads nothing, Quit and force-quit leave no process, a folder name with spaces and `&` works, replacing the app keeps progress and the private Python. Verify: the results are written in `openspec/changes/mac-app-launcher/verification.json` through `python tools\verify_receipt.py` or the archive notes, as earlier changes did.
  - **Archive notes (2026-12-02), partly done and left unchecked on purpose.** Done on one Apple Silicon Mac (M4): `Eval Coach.app` from the `mac-zip` workflow artifact, opened by double-click from a thumb drive, worked; Quit left no leftover process; a full run of Part 1 (including "Start this step again") showed no errors. The red "Something went wrong" banner seen once could not be reproduced (issue #29). The CI runs on `macos-15` and `macos-15-intel` for the merge commit also passed the app smoke checks (start, second open, Quit, page Quit, force-quit).
  - **Not done, follow-ups:** an Intel Mac; the zip downloaded through a browser with Gatekeeper on (the thumb drive skips the quarantine flag); declining the Python install (Python was already installed); a folder name with spaces and `&`; replacing the app keeps progress and the private Python.

## Workflow follow-up

- Archive gate: `python tools\verify_receipt.py check --change "mac-app-launcher" --require backend --require backend-embedded --require build`, then run any missing check through `write` as `openspec/config.yaml` says.
- After archive, ask whether to open the branch and pull request (`post-archive-pr`).
