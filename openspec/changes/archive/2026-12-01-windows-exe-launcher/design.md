# Design

## Context

`dist\eval-coach.cmd` is `packaging\launcher.cmd` (batch, 480 lines) followed by the `.pyz`; it runs Python on its own path (`python -B <file> --python <py> %*`) and Python reads the zip behind the script text. Pinned Python values live in `packaging\runtime-manifest.json` and are stamped in by `tools\build_pyz.py`; `tests\test_launcher_manifest.py` checks they agree. See proposal.md for why an `.exe` is wanted and for what is out of scope. The behavior to match is in `openspec/specs/single-file-launcher` and the new `windows-exe-launcher` delta.

## Goals / Non-Goals

**Goals:**
- An `.exe` that is behavior-equivalent to the `.cmd`, built reproducibly from the repo with free tools.
- No dependency on `curl`, `tar`, `certutil` or PowerShell at run time.

**Non-Goals:**
- Signing, a Store package, or a SmartScreen reputation fix.
- Sharing code between the stub and the `.cmd`; the `.cmd` stays as it is.
- Changing how the app finds its own archive or handles `--python`.

## Decisions

1. **Go, standard library only, in `packaging\stub\`.** One static console binary, no cgo, no third-party modules. The issue proposes Go; the standard library covers HTTP, SHA-256, zip and process control. Alternatives: C/C++ (needs a Visual Studio or MinGW toolchain and hand-written HTTP and zip), Rust (heavier toolchain). Go is build-time only; participants install nothing. AGENTS.md rule 1 governs the app at run time and does not cover the launcher, as with `launcher.cmd` and `launcher.sh`.

2. **Append the `.pyz` to the stub, run Python on the exe path.** `dist\eval-coach.exe` is stub bytes plus `.pyz` bytes; the stub runs `python -B <its own path> --python <py> <args>`. Python's zipimport corrects for a prefix of any length, and the `.cmd` already relies on this. Nothing is unpacked to `%TEMP%`. A smoke test starts the real exe to prove it. Alternative: embed with `go:embed` and extract at start. Rejected: it writes an app copy to disk (a scanner and cleanup concern) and the issue forbids it.

3. **Port the probe exactly.** Candidates come from `PATH` for `python`, `python3`, then `py -3` (skipping any path containing `\Microsoft\WindowsApps\`), then the private copy. Each runs with arguments only, empty stdin, an empty working folder and a 10-second limit, and must print a per-run random token and its own path, with version 3.9 or later. A hung candidate's process tree is ended with the Windows job-object API, replacing the `.cmd`'s PowerShell and `taskkill` step. Go's `exec.LookPath` is not used, because it also searches the current folder.

4. **Native download, check and unpack.** `net/http` with a connect timeout and an overall limit, redirects followed, certificate checking on, revocation not required (as `--ssl-no-revoke` in the `.cmd`, for company proxies). SHA-256 is computed while saving; the zip is unpacked with `archive/zip` into `python.new`, with paths checked so no entry leaves that folder. `python313._pth` is deleted as in the `.cmd`, the new copy is probed, then the old `python` folder is removed and `python.new` renamed with the same retry for security software. This removes the missing-tools failure.

5. **Pinned values stamped at build time.** `tools\build_pyz.py` passes the manifest's Python version, URL and SHA-256 and the app version to `go build` as `-ldflags "-X ..."`. `packaging\stub\` holds a default of empty strings, and the stub refuses to run if they are empty. The hash cannot be changed by any environment value. `EVAL_COACH_PYTHON_URL` stays as a test hook that changes only where the file comes from.

6. **Messages in the stub, same wording.** The failure texts, the consent text and the "Press any key" hold are ported from `launcher.cmd`, with the drop of the tools-missing text. They are not in `content\*.json` (the `.cmd` has the same arrangement), so no interface change. `tests` scan the Go source's message strings for the banned file names and words, as the vocabulary test does for the `.cmd`.

7. **Identity resources.** `goversioninfo` (build-time, run through `go run` at a pinned version) generates a `.syso` from an icon, version info and an `asInvoker` manifest. Console subsystem, no `-H windowsgui`, so the window and Ctrl+C work as today. No UPX or other packer. If `go` is missing, `build_pyz.py` builds the `.cmd` and the Mac files as before and says the `.exe` was skipped; a release build requires it (`--require-exe`).

8. **Tests.** Go unit tests cover the answer reader, hash check, zip-slip refusal and candidate filtering. Python tests keep the integration pattern: `tests\test_integration_setup.py` also runs the built exe alone in its folder; `tests\test_launcher_manifest.py` checks the stub stamp matches the manifest; the existing `.cmd` tests are unchanged. The exe's Python-search and install paths are tested with the same scrubbed `PATH` and temporary profile approach the `.cmd` tests use.

## Files and storage touched

| Location | Touched by | Kept or cleared |
|---|---|---|
| `%USERPROFILE%\.eval-coach\runtime\python` | stub installs after consent | kept; same folder the `.cmd` uses, so the two share it |
| `%USERPROFILE%\.eval-coach\runtime\python.new`, `python-embed-<version>.zip` | stub, during install | cleared on success and on every failure |
| `%TEMP%\ec-setup-*` probe folder | stub | cleared before launch and on failure |
| `.learning\progress.json`, project files | never touched | kept |
| `dist\eval-coach.exe` | build | generated, never hand-edited |
| `packaging\stub\*` | source | tracked |

## Risks / Trade-offs

- [Heuristic scanners still flag an unsigned exe with appended data] → Free steps in proposal.md and the release note (VirusTotal, Defender submission, published SHA-256, a share without Mark of the Web); `.cmd` stays as a fallback.
- [Smart App Control or SmartScreen blocks an unsigned file] → Documented, not fixable here; the build can later take a certificate as a setting.
- [Two launchers can drift] → One manifest feeds both; the shared scenarios are tested against each.
- [Go toolchain becomes a build requirement] → The build skips the exe with a clear message when `go` is absent; a release requires it.
- [Antivirus holds the new Python files, as with the `.cmd`] → Same retry and message as the `.cmd`.
- [A prefixed exe shifts zip offsets] → Verified by the smoke test and the integration test before release.

## Migration Plan

Build produces both files. The `.exe` becomes the primary download and `.cmd` the fallback in `README.md` and `docs\SETUP.md`. Rollback is publishing the `.cmd` only; nothing in the app or in participants' folders depends on which file started it. A real-user pilot and packaging a release wait for the user's go-ahead.

## Open Questions

- Native Go download and unpack instead of `curl`/`tar`/`certutil` (assumed: yes, as in decision 4).
- Which app version string goes in the file properties (assumed: `app\eval_coach\__init__.py` `__version__`, with a fixed fourth number of 0).
- Icon artwork (assumed: a simple placeholder icon made for this change; the user may supply a final one).
- Whether to run a VirusTotal check from the build (assumed: no, manual at release time, and the proposal's release note lists it).
