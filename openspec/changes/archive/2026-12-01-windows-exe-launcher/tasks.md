# Tasks

## 1. Spike: appended zip on an exe

- [x] 1.1 Build a throwaway Go hello stub, append `dist\eval-coach.pyz`, and run `python -B <stub>.exe --no-browser --port 0` to confirm Python starts the app from an `.exe` with a prefix. Verify: the URL line prints and `/api/state` answers. Delete the throwaway files after.

## 2. Stub: Python search and start

- [x] 2.1 Create `packaging\stub\` (Go module, standard library only) with the candidate search and probe (`WindowsApps` skip, token, 10-second limit, process-tree stop, version 3.9+), the private copy check, and the start step (`python -B <own path> --python <py> <args>`, exit code passed on). Verify: `go test ./...` in `packaging\stub`.
- [x] 2.2 Port the messages and the hold-window behavior, including app-error code display and "eval-coach" wording with no file names. Verify: `go test ./...` and a vocabulary check over the stub's strings in `tests\test_participant_vocabulary.py`.

## 3. Stub: consent and private Python install

- [x] 3.1 Add the consent text, the three-try Y/N reader, the free-space check, the native download (timeouts, `EVAL_COACH_PYTHON_URL` test hook), the built-in SHA-256 check, zip unpack with path checks, `_pth` removal, probe-before-place and the rename retry. Verify: `go test ./...` covering hash mismatch, bad answers, zip-slip refusal and a local-file download.
- [x] 3.2 Refuse to run when the stamped values are empty; no environment value changes the required hash. Verify: `go test ./...`.

## 4. Identity resources and build

- [x] 4.1 Add the icon, version information and `asInvoker` manifest, generated into a `.syso` at build time with a pinned `goversioninfo`. Verify: the built exe's properties show product, version and icon; `python tools\build_pyz.py` completes.
- [x] 4.2 Extend `tools\build_pyz.py`: build the stub with `-ldflags -X` stamps from `packaging\runtime-manifest.json` and the app version, assemble `dist\eval-coach.exe` (stub plus `.pyz`), skip with a clear message when `go` is missing, add `--require-exe`, and include the exe in `--smoke`. Verify: `python tools\build_pyz.py --smoke`.

## 5. Tests

- [x] 5.1 Extend `tests\test_integration_setup.py` to run the built `eval-coach.exe` alone in its folder against the real app. Verify: `python -m unittest discover -s tests -p "test_integration_setup.py"`.
- [x] 5.2 Extend `tests\test_launcher_manifest.py` so the stamp (version, URL, hash) in the built exe agrees with the manifest and `hostos.py`. Verify: `python -m unittest discover -s tests -p "test_launcher_manifest.py"`.
- [x] 5.3 Exe scenarios under a scrubbed `PATH` and temporary profile: no Python, real Python, Store placeholder only, private copy present, declined, hash mismatch, path with spaces and `&`. Verify: `python -m unittest discover -s tests -p "test_setup_exe.py"`.

## 6. Docs

- [x] 6.1 Update `docs\SPEC.md`, `docs\SETUP.md` (new Windows stub section, tools-free download), `README.md`, and AGENTS.md rule 13 and Status to name `eval-coach.exe` as primary and `eval-coach.cmd` as fallback. Verify: read-through; `python -m unittest discover -s tests -p "test_participant_vocabulary.py"`.
- [x] 6.2 Write the release note for the Windows download: VirusTotal scan, Defender false-positive submission, published SHA-256, no-Mark-of-the-Web share, and the known SmartScreen and Smart App Control limits. Verify: read-through against the issue.

## 7. Verification

- [x] 7.1 Run both backend suites one after the other, then `python tools\build_pyz.py --smoke`, then `node e2e-work\harness\run-all.js --fresh` writing to a file. Verify: all pass, then record receipts per the archive gate. Real-user pilot and release packaging wait for the user's go-ahead.
