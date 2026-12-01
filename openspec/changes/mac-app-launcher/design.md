# Design

## Context

Windows participants get `eval-coach.exe`, a Go stub followed by the app archive (`windows-exe-launcher`). On a Mac the start is `eval-coach.command`, a bash script that opens Terminal (`mac-launcher`, `mac-runtime`). This change adds a native `Eval Coach.app` whose lifecycle is that of a Mac app: it sits in the Dock while eval-coach runs, and Quit takes care of everything. The Python app, the web UI and all participant-facing content stay as they are (AGENTS.md rules 1, 3 and 11).

The server already offers what the launcher needs: `--port`, `--home`, `--no-browser`, `--python` (`app/eval_coach/__main__.py`), `/api/quit` and an orderly shutdown on SIGINT (`engine.shutdown()` in the `KeyboardInterrupt` path). It does not clean up on SIGTERM, which matters below.

## Goals / Non-Goals

**Goals:** open from Finder with no Terminal; Dock presence; Quit stops the server and every process tree it started; no orphans after a crash or force-quit; native consent and failure dialogs with the same rules as `mac-launcher`; replace-to-update; build, sign and verify in CI on both chips.

**Non-Goals:** paid signing or notarization, DMG or pkg, any change to the Python app, `web/` or content, removing `eval-coach.command`.

## Decisions

### D1. A Swift AppKit app, not Go or a shell script
A Dock icon with a working Quit, a menu, a Dock-click reopen event and one-instance behavior all come from an AppKit event loop. Go could only reach those through cgo, and a shell script as the bundle executable gives no Dock lifecycle. Swift (`swiftc`, no Xcode project) also gives `NSAlert` for the consent and failure dialogs. The cost is that the app builds only on macOS. The build already needs `codesign` there, so this adds no new limit. Alternative considered: Go stub plus `osascript` dialogs. Rejected because Quit behavior would be indirect and `osascript` dialogs cannot show progress.

### D2. Bundle layout

```
Eval Coach.app/Contents/
  Info.plist                 LSMinimumSystemVersion 13.0, LSUIElement absent (Dock icon), bundle id
  MacOS/eval-coach           universal (arm64 + x86_64), one executable
  Resources/eval-coach.pyz   the same archive as eval-coach.command carries
  Resources/AppIcon.icns
  _CodeSignature/            ad-hoc signature
```

Built with `swiftc -target arm64-apple-macos13.0` and `-target x86_64-apple-macos13.0`, joined with `lipo -create`, then `codesign --force --sign - --deep`. arm64 code must carry at least an ad-hoc signature to run at all. macOS 13 is the supported floor (`mac-runtime`).

### D3. Python search, consent and install: same rules, ported
The search order, the rule that Apple's `/usr/bin/python3` is never run without Command Line Tools (recognised by file identity), the probe contract (exit 0, per-run token, version 3.9+, the interpreter's self-reported path), the fixed SHA-256 per chip, the Rosetta chip check, the install into `~/.eval-coach/runtime` and the lock against two installs at once are unchanged from `mac-launcher`. They are re-implemented in Swift. To prevent drift, `packaging/runtime-manifest.json` stays the only source of the pins; `tools/build_pyz.py` stamps them into the Swift source the way it stamps `launcher.sh`, and `tests/test_launcher_manifest.py` is extended to compare all three. A shared behavior test list (the scenarios in `mac-launcher`) is run against both the shell launcher and the Swift app's pure functions where they can run off a Mac (see D8).

Consent and failures use `NSAlert`. The consent text carries the same facts as the Terminal text: what, where, download and installed size, address, free space, no administrator rights, nothing else changes. Download progress shows in a small progress window with Cancel. Declining or cancelling installs and downloads nothing and the app exits.

### D4. Starting the server
The app picks nothing itself except a free local port to pass as `--port`; it starts the interpreter the probe reported, with `Resources/eval-coach.pyz`, `--no-browser`, `--python <that interpreter>` and `--home` left to the default. It reads the one URL line the server prints on its own stdout to learn the access URL with its token, and then opens that URL in the default browser. That read is only to get the address; nothing is decided from any terminal or AI output (AGENTS.md rule 3). If the URL line does not arrive within a timeout, or the server exits first, the app shows the failure dialog with the exit code.

### D5. Lifecycle: Dock, reopen, one instance, Quit
- The app stays in the Dock after the browser opens. Menu: "Open Eval Coach in browser", Quit.
- `applicationShouldHandleReopen` (Dock click) and a second open of the app (LaunchServices activates the running instance, because the bundle is a single-instance app) open the stored URL again. No second server starts.
- Closing the browser tab does nothing to the app.
- Quit (Cmd-Q, Dock menu, or logout) runs one stop sequence: send SIGINT to the server's process group, which makes the app's own orderly shutdown end the AI window tree, quiet tests and installs (`mac-runtime`); wait about 5 seconds; send SIGTERM to the group; wait about 2 seconds; SIGKILL the group; then exit. SIGINT is used first because the server cleans up on it and not on SIGTERM.
- When the server exits on its own (the participant pressed Quit in the page, which calls `/api/quit`), the app notices the child's exit, runs the same sweep of the group to catch strays, and quits itself. A non-zero exit shows the error dialog first.

### D6. No orphans after a crash or force-quit
The server runs in its own process group (`posix_spawn` with `POSIX_SPAWN_SETSID` or `setpgid`), so one signal reaches it and everything not in a group of its own. The app records the server's pid and group id in `~/.eval-coach/run/app.json`. A tiny guard process, started by the app as a detached `/bin/sh` one-liner and not by the Python app, polls the app's pid; when the app is gone it runs the same SIGINT, wait, SIGTERM, wait, SIGKILL sequence on the recorded group and removes the record, then exits. When the guard itself starts, it also does this for a stale record whose app pid is dead and whose pid-and-start-time match (so a reused pid is never signalled). The guard is the only thing that covers `kill -9` of the app. It is part of the signed bundle's `Resources/` as a plain script, so Gatekeeper treats it as part of the app.

Processes the AI or a shell put in a group of their own are the server's job (`mac-runtime`, "A job in a group of its own"), reached by SIGINT, because the server notes those groups itself. The sweep after the server has gone only reaches the server's own group; this is a known limit, listed under Risks.

### D7. First open and Gatekeeper
No paid signing. The app is ad-hoc signed only so Apple Silicon will run it. A browser download of the zip is quarantined, so the first open is refused. Instructions say right-click Open, then Open Anyway on macOS 15 and later, and never promise a warning-free open, never say to disable Gatekeeper, use `sudo` or `xattr`. `tests/test_launcher_mac.py`'s scan of the Mac texts is extended to the new text.

### D8. Build, tests and CI
`tools/build_pyz.py` gains a macOS-only step: build both slices, `lipo`, assemble the bundle, `codesign`, and build `eval-coach-mac.zip` with `ditto -c -k --keepParent` so modes, the signature and symlinks survive (Python's `zipfile` is kept for `eval-coach.command` alone; the zip is then rebuilt to hold both, or the two are joined by `ditto`). Elsewhere the step prints that the app was not built and why, as the Go step does without Go, and everything else still builds.

`--smoke` runs three levels:
1. Anywhere: the Swift source stamping, the plist keys, the file list the build expects, the Mac text scans, the manifest comparison.
2. On a Mac: `codesign --verify --deep --strict`, `lipo -archs` equals arm64 and x86_64, unzip with the system tool and check the executable bit.
3. On a Mac: start the app with a test hook (environment variable naming the stand-in Python and a throwaway home, which changes where things live and never a hash), wait for the server, call the app's quit path, and check no eval-coach process is left; then force-kill a second run and check the guard cleans up.

CI already has `macos-15` and `macos-15-intel`; the smoke check is the same step on both.

### D9. Files and storage touched
| Location | Written by | Kept or cleared |
|---|---|---|
| `Eval Coach.app` (wherever the participant puts it) | participant | replaced on update |
| `~/.eval-coach/runtime/python` | the app, after consent | kept on update and quit |
| `~/.eval-coach/runtime/install.lock` | the app during an install | removed when the install ends or its holder is gone |
| `~/.eval-coach/run/app.json` | the app (server pid, group id, start time, app pid) | removed on every clean stop and by the guard |
| `~/.eval-coach/` progress, projects, settings | the Python app, unchanged | kept |
| a temporary download folder | the app during an install | removed after success, failure or decline |
| `dist/eval-coach-mac.zip`, `dist/Eval Coach.app` | the build | generated, never hand-edited |

No storage key in `progress.json` changes.

## Risks / Trade-offs

- **Unsigned first open.** Right-click Open is a speed bump we state plainly; a clean-Mac check of the real first open is a release check, not automation.
- **A crashed app and a group that left its own group.** The guard reaches the server's group and what the server recorded before it died; a program that was already in a group of its own and whose parent also died is not reachable. Rare, and the same limit the shell launcher has.
- **Two code bases for Python discovery.** Shell and Swift can drift. Mitigated by one manifest, shared scenarios and the manifest test; a future change may retire the shell logic once the app is proven.
- **Swift only builds on macOS.** Development on Windows can only run the level-1 checks; levels 2 and 3 run in CI.
- **Runner labels.** `macos-15-intel` may be retired; that does not block a release (as `add-mac-support` D10).

## Migration Plan
Ship the zip with the app and `eval-coach.command` together. Participants who have the old zip keep working; replacing the app or the `.command` is the whole update, and progress and the private Python are untouched. Roll back by shipping the previous zip.

## Open Questions
1. **App name and bundle id.** Assumed: `Eval Coach.app`, bundle id `com.improving.eval-coach`. Confirm the id.
2. **Icon.** Assumed: reuse the Windows icon art converted to `.icns`. Confirm there is art to reuse.
3. **Quit grace period.** Assumed: 5 seconds after SIGINT, 2 seconds after SIGTERM, then SIGKILL. Confirm.
4. **Stop on logout or sleep.** Assumed: logout and shutdown quit the app (and so stop everything); sleep does not. Confirm.
5. **Zip tooling.** Assumed: `ditto` on the Mac to keep the signature and modes, with the build refusing to publish a zip whose unpacked app fails `codesign --verify`. Confirm no other release path (for example a Windows-built zip) is wanted.
6. **Retiring the shell launcher's duplicate logic** is left for a later change. Confirm it is out of scope here.
