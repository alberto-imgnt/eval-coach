# Spec Delta

## MODIFIED Requirements

### Requirement: One file starts the app on a Mac
`eval-coach.command` SHALL remain a complete way to start eval-coach on macOS and SHALL be the fallback to `Eval Coach.app` (`mac-app-launcher`), delivered beside it inside `eval-coach-mac.zip`. Double-clicking it SHALL check for Python, then start the app and open it in the browser, with no other file beside it and no earlier step. Source: GitHub issue #7, mirroring `single-file-launcher`; GitHub issue #29.

#### Scenario: Python is already installed
- **GIVEN** the participant has a working Python 3.9 or later
- **WHEN** the participant double-clicks `eval-coach.command` after unzipping
- **THEN** the app starts and opens in the browser
- **AND** the participant is not asked a question

#### Scenario: The file is alone in its folder
- **GIVEN** `eval-coach.command` is the only file in its folder
- **WHEN** the participant double-clicks it
- **THEN** the app starts

#### Scenario: Opens without being made executable by hand
- **GIVEN** the participant downloaded the zip in a browser and unzipped it by double-clicking
- **WHEN** the participant double-clicks `eval-coach.command`
- **THEN** it opens in Terminal and runs, with no `chmod` step

### Requirement: The Mac download is built, checked and kept in step with Windows
The build SHALL produce `eval-coach.command` and `eval-coach-mac.zip` together with the Windows file, and its smoke check SHALL start the app from each launcher. The zip SHALL keep the executable bit on `eval-coach.command`, and holds `Eval Coach.app` where the build runs on a Mac (`mac-app-launcher`). The launcher's pinned values SHALL come from one manifest that also lists the Mac Node pins.

#### Scenario: Build output
- **WHEN** the build runs
- **THEN** `dist/eval-coach.cmd`, `dist/eval-coach.command` and `dist/eval-coach-mac.zip` exist

#### Scenario: Executable bit survives
- **WHEN** the zip is unpacked by the system unzip tool
- **THEN** `eval-coach.command` is executable
