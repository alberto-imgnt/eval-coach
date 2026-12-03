# diagnostic-logging Specification

## Purpose

Gives the app a local, bounded diagnostic record so a reported problem can be investigated, without sending anything anywhere and without recording participant work, answer keys or terminal text.

## Requirements

### Requirement: The app keeps a local diagnostic log
While running, the app SHALL append one JSON object per line to `logs\eval-coach.log` inside its storage folder, in UTF-8. Each record SHALL have a UTC time, a level, an event name, a message, a run id, an optional request id and a set of attributes. The log SHALL NOT be reachable through any web address the app serves.

#### Scenario: Records are written
- **WHEN** the app starts and a step is started
- **THEN** `logs\eval-coach.log` contains one line per event, each a valid JSON object with the fields above

#### Scenario: Log is not served
- **WHEN** a browser requests any path that names the log file
- **THEN** the app answers not found and returns no log content

### Requirement: The log is size-bounded
The log SHALL rotate at about 1 MB and keep at most 5 files, so it never grows without limit.

#### Scenario: Rotation
- **WHEN** the log passes its size limit
- **THEN** it rolls to a numbered file, files beyond the fifth are removed, and logging continues without error

### Requirement: Start-up and shut-down are recorded
At start-up the app SHALL record its version, operating system, Python version, Node version when a private Node exists, the home folder with the user profile path masked, the port, and the chosen AI tool and model when set. At shut-down it SHALL record that it stopped.

#### Scenario: Start-up record
- **WHEN** the app starts
- **THEN** the first record of the run names those facts and none of them contains the user's profile folder name

### Requirement: Sensitive text is never logged
Before writing, the app SHALL redact access tokens, the per-run session token, API-key-like values, the user profile path and email addresses, and SHALL replace control characters in every logged value so one event stays on one line. Nothing derived from terminal output (AGENTS.md rule 3), participant file contents, prompts, test cases, answers, answer keys or sealed storage SHALL be logged.

#### Scenario: Secrets are redacted
- **WHEN** an error message that contains a token, an email address and the profile path is logged
- **THEN** the stored record shows a redaction marker in place of each

#### Scenario: Injection is neutralized
- **WHEN** a logged value contains a newline followed by text that looks like a JSON record
- **THEN** the file still has exactly one line for that event

#### Scenario: Participant work stays out
- **WHEN** a participant writes distinctive text in a prompt and answers, locks a prediction and runs a checker
- **THEN** that text and the answer keys appear nowhere in any log file

### Requirement: Failures leave a record
A request that fails with an internal error SHALL log the error with its traceback, the request id and the route, and still return the same response as before. An exception that was previously ignored in setup, model discovery, the AI window or attempt handling SHALL log a warning or the exception, and the surrounding behavior SHALL NOT change.

#### Scenario: Internal error
- **WHEN** a request handler raises an unexpected exception
- **THEN** the participant sees the same error response as before and the log holds a record with the traceback

#### Scenario: Uncaught error
- **WHEN** an exception escapes a thread or the main program
- **THEN** it is written to the log before the process ends

### Requirement: Course activity is recorded as events only
The app SHALL record step transitions and refused gates, checker runs (exit code and duration, never output), resets and restarts, setup jobs (command name, status, duration) and AI window start and exit (tool, model, exit code, duration), each as an event with attributes. Exit codes and durations SHALL come from process state, not from terminal text.

#### Scenario: Checker run
- **WHEN** a checker runs
- **THEN** one record names the step, the exit code and the duration and contains no checker output

#### Scenario: AI window lifecycle
- **WHEN** an AI window starts and later exits
- **THEN** the log has a start record and an exit record with the same window identifier, the tool, the model and the exit code

### Requirement: Launchers record their own start-up errors
The Windows and Mac launchers SHALL write what they print to standard error during start-up to `logs\launcher.log` in the storage folder, creating the folder when needed, so a failure before the app runs is not lost on a double-click launch.

#### Scenario: Launcher fails before the app starts
- **WHEN** a launcher cannot start the app and prints an error
- **THEN** the same text is in `logs\launcher.log`

### Requirement: Logging never blocks the app
If the log cannot be created or written, the app SHALL continue to work normally and SHALL NOT show an error to the participant.

#### Scenario: Unwritable folder
- **WHEN** the logs folder cannot be created
- **THEN** the app starts and the course works as usual with no diagnostic log
