# Proposal

## Why

Participants say `eval-coach.cmd` looks suspicious: most do not know the `.cmd` extension and expect an `.exe`. A script that downloads a runtime and has binary data appended also looks like a dropper to heuristic scanners, and it cannot carry a signature. Issue #28 asks for a plain Windows `.exe` with the same behavior, at no cost and with no IT involvement.

## What Changes

- Ship `eval-coach.exe` as the primary Windows download: a small static Go stub with the existing `eval-coach.pyz` appended, the same one-file shape the `.cmd` has.
- The stub does what `packaging\launcher.cmd` does today: find a working Python 3.9 or later, else use the private copy, else ask consent and download the pinned private Python, check its fixed SHA-256, unpack, try it, put it in place; then run Python on the stub's own file path with `--python <path>` and the participant's arguments.
- The stub downloads, checks and unpacks natively, so it no longer depends on `curl.exe`, `tar.exe` or `certutil.exe`. It does not unpack the app anywhere; Python reads the archive from the `.exe` itself.
- Add an icon, version information and a plain `asInvoker` manifest.
- Keep `eval-coach.cmd` as a fallback, unchanged in behavior. The build produces both files.
- `tools\build_pyz.py` builds the stub (stamping the pinned Python values from `packaging\runtime-manifest.json`), assembles `dist\eval-coach.exe`, and `--smoke` also starts it. The launcher integration test, the launcher manifest test, `docs\SPEC.md`, `docs\SETUP.md`, `README.md` and AGENTS.md rule 13 are updated.
- Release notes for the Windows download record the free steps from the issue: VirusTotal scan, Microsoft Defender false-positive submission, and the published SHA-256.

## Capabilities

### New Capabilities
- `windows-exe-launcher`: the Windows `eval-coach.exe` launcher: what it finds, asks, downloads and checks, how it starts the app from its own file, what it refuses to use, and that it matches the `.cmd`.

### Modified Capabilities
- `single-file-launcher`: "One file starts the app" and "Replacing the file updates the app" name `eval-coach.cmd` as the only Windows file; they now cover `eval-coach.exe` as the primary file and `eval-coach.cmd` as the fallback.

## Impact

- New: `packaging\stub\` (Go source, icon, version info, manifest). Go is a build-time tool only; participants need nothing installed.
- Changed: `tools\build_pyz.py`, `tests\test_integration_setup.py`, `tests\test_launcher_manifest.py`, `docs\SPEC.md`, `docs\SETUP.md`, `README.md`, `AGENTS.md` (rule 13 and Status), the `single-file-launcher` spec.
- Unchanged: `app\` (including the ConPTY modules), `packaging\launcher.cmd`, `packaging\launcher.sh` and the Mac files, the web interface and all participant-facing content.
- Interface: no interface change and none authorized; launcher messages live in the stub, not in `content\*.json` or `web\`, as they do in the `.cmd` today.

## Out of Scope

- Code signing, a paid certificate, Microsoft Store packaging, or any IT-dependent step (internal CA, Group Policy, Intune, allow-listing). Unsigned files still start with no SmartScreen reputation; this change documents that and does not remove it.
- PyInstaller `--onefile`, bat-to-exe converters, IExpress, packers or obfuscators, and hidden PowerShell with encoded or bypass flags.
- Any change to the app, the Mac launcher, the web interface or participant-facing content.
- Packaging and publishing a release, and a pilot with real users; both need the user's go-ahead.
- Removing `eval-coach.cmd`.
