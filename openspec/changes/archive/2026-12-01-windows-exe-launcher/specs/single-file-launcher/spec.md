# Spec Delta

## MODIFIED Requirements

### Requirement: One file starts the app
Everything a participant needs to start eval-coach on Windows SHALL be in one file, `eval-coach.exe` (see `windows-exe-launcher`), with `eval-coach.cmd` kept as a fallback that behaves the same. Double-clicking either SHALL check for Python, then start the app and open it in the browser, with no other file beside it and no earlier step. The Mac equivalent is `eval-coach.command` (see `mac-launcher`). Source: this replaces the Phase 5 plan item "Build `eval-coach.zip` with exactly two files"; GitHub issue #28 adds the `.exe`.

#### Scenario: Python is already installed
- **GIVEN** the participant has a working Python 3.9 or later
- **WHEN** the participant double-clicks `eval-coach.exe` or `eval-coach.cmd`
- **THEN** the app starts and opens in the browser
- **AND** the participant is not asked a question

#### Scenario: The file is alone in its folder
- **GIVEN** `eval-coach.exe` or `eval-coach.cmd` is the only file in its folder
- **WHEN** the participant double-clicks it
- **THEN** the app starts

#### Scenario: Opened straight from the zip
- **GIVEN** the file was opened from inside a zip file, so Windows extracted only that file
- **WHEN** the participant double-clicks it
- **THEN** the app starts
- **AND** no "missing file" message is shown

### Requirement: Replacing the file updates the app
Replacing `eval-coach.exe` or `eval-coach.cmd` with a newer one SHALL be the whole update: the new file SHALL start the newer app, and the private Python and the participant's saved progress and files SHALL be left as they are.

#### Scenario: Newer file, same computer
- **GIVEN** the participant has run an earlier `eval-coach.exe` or `eval-coach.cmd` and has progress saved
- **WHEN** they replace it with a newer one and double-click it
- **THEN** the newer app starts and the saved progress is still there
