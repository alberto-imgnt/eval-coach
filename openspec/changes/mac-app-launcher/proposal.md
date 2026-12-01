# Proposal

## Why

Windows participants start eval-coach from a plain `eval-coach.exe` (GitHub issue #28). Mac participants still get `eval-coach-mac.zip` holding `eval-coach.command`, which opens a Terminal window and looks like a script. Closing that window is also the only way to stop the app. The goal is a Mac start that feels like any other Mac app: open it from Finder, and when the participant quits it, everything the app started is taken care of for them. Source: GitHub issue #29.

## What Changes

- Ship one `Eval Coach.app` inside the Mac zip. It holds the existing `eval-coach.pyz` as a bundle resource and a small native launcher built for both Apple Silicon and Intel, ad-hoc signed.
- The app stays in the Dock while eval-coach runs. Quit (Cmd-Q or Dock, Quit) stops the local server, the participant's AI window process tree and anything else the app started, with nothing left for the participant to close or clean up.
- Closing the browser tab does not quit the app. Clicking the Dock icon again reopens the tab; a second open of the app never starts a second server.
- If the app is force-quit or crashes, the server and its children end by themselves.
- The Python search, the consent to install a private Python, the fixed SHA-256 per chip and every failure message from `mac-launcher` appear as native dialogs, with no Terminal window.
- `eval-coach.command` stays inside `eval-coach-mac.zip` as the fallback, as `eval-coach.cmd` is on Windows.
- `tools/build_pyz.py` builds and signs the app on a Mac, checks its shape, and `--smoke` covers it. CI runs it on `macos-15` and `macos-15-intel`.
- The Mac start instructions (`packaging/mac-start.txt`, `docs/SETUP.md`) describe the app and its first open.

No paid signing: no Apple Developer Program, no Developer ID, no notarization. A manual first open (right-click Open, or Open Anyway in System Settings) stays acceptable. The text never promises a warning-free first open and never tells participants to turn off Gatekeeper.

## Capabilities

### New Capabilities
- `mac-app-launcher`: the native `Eval Coach.app` on a Mac: bundle shape and signing, starting and finding Python with native dialogs, Dock and Quit lifecycle, single instance, no orphan processes, update by replacing the app, and its build and release checks.

### Modified Capabilities
- `mac-launcher`: `eval-coach.command` is described as the fallback to the app, and the "one file" and build requirements name the app as the primary Mac start.
- `mac-runtime`: the Quit requirement also covers quitting the app from the Dock or with Cmd-Q.

## Impact

- New: `packaging/macapp/` (Swift source, `Info.plist`, icon), tests for the bundle and build checks, a macOS CI step.
- Changed: `tools/build_pyz.py` (macOS-only build, sign and zip step; skipped with a message elsewhere, as the Go step is without Go), `packaging/runtime-manifest.json` consumers (the app reads the same Mac pins), `packaging/mac-start.txt`, `docs/SETUP.md`, `docs/SPEC.md`, `.github/workflows/ci.yml`.
- Unchanged: the Python app, the web UI, every participant-facing content file, and `packaging/launcher.sh` behavior.

## Out of Scope

- Paid signing or notarization, a `.pkg`, a DMG, the Mac App Store.
- Any change to the app's Python code, the web UI (`web/`, `content/lesson-ui.json`, step `ui` blocks) or participant-facing content. No interface authorization is requested or needed; the server's existing `--no-browser`, `--port`, `--python` and `/api/quit` are used as they are.
- Removing `eval-coach.command`.
- Real-Mac release checks that need a clean Mac of each chip are recorded as a manual release check, not automated.
