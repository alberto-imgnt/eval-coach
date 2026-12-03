# support-bundle Specification

## Purpose

Lets a participant gather a safe, reviewable diagnostic report and share it by hand, so a reported problem can be investigated without the app sending anything and without exposing their work.

## Requirements

### Requirement: Settings offers a Help section
Settings SHALL have a Help section with "Export diagnostic report", "Open logs folder" and a log detail choice (normal or detailed). The detail choice SHALL default to normal and SHALL be remembered between runs. All words SHALL come from the app's content files and follow the plain-language rules.

#### Scenario: Help section is shown
- **WHEN** the participant opens Settings
- **THEN** the Help section shows the three items in plain language

#### Scenario: Detail choice
- **WHEN** the participant chooses detailed
- **THEN** later records include more detail, and the choice is still detailed after the app restarts

### Requirement: The report is previewed before saving
Export SHALL first show every file that would go into the report, with its size, and SHALL save nothing until the participant confirms. Cancelling SHALL leave no file behind.

#### Scenario: Preview then save
- **WHEN** the participant chooses Export diagnostic report and confirms
- **THEN** a zip file is saved and the participant is told where

#### Scenario: Cancel
- **WHEN** the participant cancels the preview
- **THEN** no zip file is created

### Requirement: The report has a fixed, safe content
The report SHALL contain the diagnostic logs, `environment.json` (app version, operating system, Python and Node versions, masked paths, chosen tool and model), a step-state summary of step ids and statuses, and `MANIFEST.txt` listing every file. It SHALL NOT contain participant project files, prompts, test cases, answers, answer keys or sealed storage, credentials, CLI settings, or the access token.

#### Scenario: Contents
- **WHEN** a report is saved
- **THEN** it holds only those items and `MANIFEST.txt` names each file

#### Scenario: Participant work is excluded
- **WHEN** the participant has written distinctive text in prompts, test cases and answers
- **THEN** that text appears nowhere in the zip

### Requirement: Sharing is manual
The app SHALL NOT send, upload or attach the report anywhere. The participant SHALL be told the report stays on the computer until they choose to share it.

#### Scenario: No network use
- **WHEN** a report is exported
- **THEN** the app makes no network request other than to its own local address

### Requirement: A command-line report works when the app cannot start
Running the app with `--diagnostics` SHALL write the same report without starting the server or opening a browser, print where it was saved, and exit.

#### Scenario: Command-line export
- **WHEN** the participant runs the app with `--diagnostics`
- **THEN** a report with the same contents and manifest is saved and the path is printed

### Requirement: The logs folder can be opened
"Open logs folder" SHALL open the logs folder in the system file browser, creating it first when it does not exist, and SHALL show a plain message if it cannot be opened.

#### Scenario: Open
- **WHEN** the participant chooses Open logs folder
- **THEN** the folder opens
