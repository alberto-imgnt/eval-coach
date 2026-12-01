# Spec Delta

## Purpose

Defines the Windows `eval-coach.exe` launcher: a plain executable that finds or installs Python for the participant and starts the app from itself, with the same behavior and safety checks as the `.cmd` launcher.

## ADDED Requirements

### Requirement: The exe starts the app like the cmd does
Double-clicking `eval-coach.exe`, alone in its folder, SHALL find a working Python 3.9 or later, start the app from the exe file itself and open it in the browser, with the same search order, consent, fixed fingerprint and failure behavior as `single-file-launcher`. Arguments given to the exe SHALL reach the app. Source: GitHub issue #28 ("keep 100% of current functionality").

#### Scenario: Python is already installed
- **GIVEN** the participant has a working Python 3.9 or later
- **WHEN** the participant double-clicks `eval-coach.exe`
- **THEN** the app starts and opens in the browser
- **AND** the participant is not asked a question

#### Scenario: The file is alone in its folder
- **GIVEN** `eval-coach.exe` is the only file in its folder
- **WHEN** the participant double-clicks it
- **THEN** the app starts

#### Scenario: Arguments are passed on
- **WHEN** the exe is started with `--no-browser --port 0`
- **THEN** the app receives those arguments

### Requirement: The exe finds Python the same way
The exe SHALL look first for a working Python 3.9 or later on the computer, then for the private copy from an earlier run, and SHALL ask a question only when neither works. It SHALL NOT run or count the Microsoft Store placeholder. A candidate SHALL be run only with arguments, with no input, and with a time limit, and SHALL count only if it proves it is a real Python 3.9 or later.

#### Scenario: Store placeholder only
- **GIVEN** the only `python` on the computer is the Microsoft Store placeholder
- **WHEN** the exe runs
- **THEN** the placeholder is not opened
- **AND** the exe offers the private copy

#### Scenario: A candidate hangs
- **GIVEN** a `python` on the computer never answers
- **WHEN** the exe probes it
- **THEN** the probe is stopped after its time limit and the next candidate is tried

#### Scenario: Python is too old
- **GIVEN** the only Python found is older than 3.9
- **WHEN** the exe runs
- **THEN** that Python is not used and the exe offers the private copy

### Requirement: The private Python is downloaded and checked without other tools
After the participant says yes, the exe SHALL download the pinned Python, check it, unpack it, run it once, and only then put it in place, using nothing but the exe itself (no `curl`, `tar` or `certutil`). Source: AGENTS.md rule 5, `docs/SETUP.md` Stage 1.

#### Scenario: Participant agrees
- **WHEN** the participant types Y
- **THEN** Python is downloaded, checked, unpacked and tried before it is put in place
- **AND** the app then starts with it

### Requirement: Consent comes before any download
When no working Python is found, the exe SHALL show what it would install, where, the download and installed size, the address and the free disk space, and SHALL say no administrator rights are needed. It SHALL ask again for an unclear answer, up to three times in all; no answer or "no" counts as declining.

#### Scenario: Consent before download
- **GIVEN** no working Python is found
- **WHEN** the exe reaches the install question
- **THEN** it shows what, size, where, address and free space
- **AND** nothing has been downloaded yet

#### Scenario: Participant declines
- **WHEN** the participant types N, or gives no answer, or gives an unclear answer three times
- **THEN** nothing is installed and nothing on the computer changes
- **AND** the exe says to start eval-coach again and answer Y, or install Python from the company's software portal

### Requirement: The download must match its fixed fingerprint
The exe SHALL accept the downloaded Python only if its SHA-256 equals the value built into the exe. A mismatch, an unreadable file or a download that cannot be checked SHALL delete the file, install nothing, and say so. No setting or environment value SHALL change the required fingerprint.

#### Scenario: Altered download
- **WHEN** the downloaded file's fingerprint does not match
- **THEN** the file is deleted and nothing is installed
- **AND** the message says the file failed its safety check and what to do next

#### Scenario: No way to skip the check
- **GIVEN** an environment value names a different fingerprint
- **WHEN** the exe checks a download
- **THEN** the built-in fingerprint is still the one required

### Requirement: The exe never changes the computer beyond the private Python
The exe SHALL write only the private Python folder under the participant's `.eval-coach\runtime` folder and temporary files it removes afterwards. It SHALL NOT change PATH, the registry, other programs or the participant's progress and files, SHALL NOT need administrator rights, and SHALL NOT unpack the app, run PowerShell with hidden, encoded or bypass options, or start any other program than a candidate or private Python.

#### Scenario: Run as a normal user
- **WHEN** the participant is not an administrator
- **THEN** the exe starts without a permission prompt

#### Scenario: Replaced by a newer exe
- **GIVEN** an earlier `eval-coach.exe` has run and progress is saved
- **WHEN** the participant replaces it with a newer one
- **THEN** the newer app starts, and the private Python and progress are as they were

### Requirement: The exe failures and exit behave like the cmd
Every failure SHALL say in plain words what happened and a next action that is not "contact someone", SHALL keep the window open until a key is pressed, and SHALL call the file "eval-coach", never by an extension. When the app stops with a non-zero code, the exe SHALL show the code, say to close the window and start eval-coach again, and exit with that same code. A zero exit SHALL close at once. Source: `single-file-launcher`, `participant-vocabulary`.

#### Scenario: Blocked download
- **WHEN** the Python download fails because the network or a proxy blocks it
- **THEN** the message says nothing was installed
- **AND** it tells the participant to check the connection and start again, or install Python from the company's software portal

#### Scenario: App stops with an error
- **WHEN** the app exits with a non-zero code
- **THEN** the exe shows that code and keeps the window open

#### Scenario: Unusual folder name
- **GIVEN** the exe is in a folder named `My Files & (Old)!`
- **WHEN** the participant double-clicks it
- **THEN** the app starts

### Requirement: The exe carries its identity and no more
`eval-coach.exe` SHALL be a console program with an icon, product and version information, and a manifest that asks for no elevated rights. Its version information SHALL match the app version. The build SHALL NOT use a packer, an obfuscator or an installer wrapper.

#### Scenario: File properties
- **WHEN** the participant opens the file's properties in Windows
- **THEN** the product name, version and icon are present

#### Scenario: No elevation prompt
- **WHEN** the file is started
- **THEN** Windows does not show an administrator prompt because of the file's manifest
