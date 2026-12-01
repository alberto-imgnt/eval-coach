# Spec Delta

## Purpose
Lets a participant on a Mac start eval-coach by opening one app from Finder, and stop everything by quitting it, with no Terminal window and nothing to clean up afterwards.

## ADDED Requirements

### Requirement: One app starts eval-coach on a Mac
The Mac download SHALL be `eval-coach-mac.zip`, holding `Eval Coach.app` and the fallback `eval-coach.command`. Opening `Eval Coach.app` from Finder SHALL check for Python, start the app and open it in the browser, with no Terminal window and no earlier step. The app SHALL run natively on both Apple Silicon and Intel and SHALL be ad-hoc signed. It SHALL carry the same app archive and the same version as `eval-coach.command`. Source: GitHub issue #29.

#### Scenario: Python is already installed
- **GIVEN** the participant has a working Python 3.9 or later
- **WHEN** the participant opens `Eval Coach.app`
- **THEN** eval-coach starts and opens in the browser
- **AND** no Terminal window opens and no question is asked

#### Scenario: Both chips
- **WHEN** the app is opened on an Apple Silicon Mac and on an Intel Mac
- **THEN** it starts on each without Rosetta being needed for the app itself

#### Scenario: The fallback is still there
- **WHEN** the participant unpacks `eval-coach-mac.zip`
- **THEN** `eval-coach.command` is next to `Eval Coach.app` and behaves as `mac-launcher` describes

### Requirement: Quitting the app stops everything it started
While eval-coach runs, `Eval Coach.app` SHALL stay in the Dock. Quit (Command-Q, or Quit from the Dock icon's menu) SHALL stop the local server, the AI window process tree, any quiet background test and any install the app started, and SHALL then exit, with nothing for the participant to close or clean up. A process that ignores a polite stop SHALL be ended by force after a short wait. When the participant quits from inside eval-coach (the Quit button), the app SHALL exit too and leave the Dock.

#### Scenario: Quit from the Dock
- **GIVEN** eval-coach is running with an AI window open
- **WHEN** the participant quits the app from the Dock or with Command-Q
- **THEN** the server, the AI and every process the AI started have ended
- **AND** the app has left the Dock

#### Scenario: Quit inside eval-coach
- **WHEN** the participant presses Quit in the eval-coach page
- **THEN** the app leaves the Dock and no eval-coach process is left running

#### Scenario: A process ignores the stop
- **GIVEN** a process the app started does not end after a polite stop
- **WHEN** the participant quits the app
- **THEN** it is ended by force and none is left running

### Requirement: Nothing is left running after the app disappears
If `Eval Coach.app` is force-quit, crashes, or the Mac logs the participant out, the server and everything it started SHALL end without any action from the participant, within a few seconds.

#### Scenario: Force quit
- **GIVEN** eval-coach is running
- **WHEN** the participant force-quits the app
- **THEN** the server and the AI process tree end within a few seconds
- **AND** starting the app again works without a "port in use" or "already running" problem

### Requirement: Closing the browser does not quit, and the Dock icon brings it back
Closing the browser tab or window SHALL NOT quit the app or stop the server. Clicking the Dock icon, or opening `Eval Coach.app` again, SHALL bring eval-coach back in the browser. A second open SHALL never start a second server. The app's menu SHALL offer "Open Eval Coach in browser" and Quit.

#### Scenario: Tab closed by mistake
- **GIVEN** eval-coach is running and the participant closed its browser tab
- **WHEN** the participant clicks the Dock icon
- **THEN** eval-coach opens in the browser at the same place, with the same running state

#### Scenario: Opened twice
- **GIVEN** eval-coach is already running
- **WHEN** the participant opens `Eval Coach.app` again from Finder
- **THEN** the existing app comes forward and no second server starts

### Requirement: Questions and failures appear as dialogs
Everything the Mac launcher asks or reports (the private Python install question, a failed or damaged download, low disk space, an unsupported macOS version, the app stopping with an error) SHALL appear in a native dialog, never in Terminal. The install question SHALL say what would be installed, where, its download and installed size, the download address, the free disk space, that no administrator rights are needed and that nothing else changes. It SHALL download only after the participant chooses to install, and declining SHALL install and download nothing. Every failure dialog SHALL say what happened and give a next action that is not "contact someone", and an app error SHALL show its exit code. The rules for finding Python, the fixed SHA-256 per chip, the private copy and the lock against two installs at once are the ones in `mac-launcher`, unchanged.

#### Scenario: Consent before anything downloads
- **GIVEN** no working Python is found
- **WHEN** the app reaches the install question
- **THEN** a dialog shows what, size, where, address and free space
- **AND** nothing has been downloaded yet

#### Scenario: Participant declines
- **WHEN** the participant chooses not to install
- **THEN** nothing is downloaded or installed and the dialog says what to do next
- **AND** the app leaves the Dock

#### Scenario: Altered download
- **WHEN** the downloaded file's SHA-256 does not equal the value built in for this chip
- **THEN** the file is deleted, nothing is installed, and a dialog says the file failed its safety check and what to do next

#### Scenario: The app stops with an error
- **WHEN** the eval-coach server exits with an error
- **THEN** a dialog shows what happened and the exit code, and the app leaves the Dock

### Requirement: The first open is explained honestly, and no protection is turned off
The text that goes with the Mac download (`packaging/mac-start.txt` and `docs/SETUP.md`) SHALL say, in plain words, that macOS may refuse the first open because the app is not from the App Store or an identified developer, and how to allow it once: right-click the app and choose Open; on macOS 15 and later, Open Anyway in System Settings under Privacy & Security. It SHALL NOT promise a warning-free first open, and SHALL NOT tell the participant to turn off Gatekeeper, run `sudo`, or clear attributes with `xattr`. It SHALL give the `eval-coach.command` route and its Terminal line as the fallback.

#### Scenario: First open is refused
- **GIVEN** macOS refuses the first open
- **WHEN** the participant reads the instructions
- **THEN** they find the right-click Open step and then the System Settings route, in that order

#### Scenario: No protection is turned off
- **WHEN** the content tests scan the Mac instructions
- **THEN** none says to disable Gatekeeper, use `sudo`, or use `xattr`

### Requirement: Replacing the app updates it and keeps the participant's work
The app SHALL work from any folder, including one whose name has spaces or `&`. Replacing `Eval Coach.app` with a newer one SHALL be the whole update. The participant's progress, files, settings and the private Python SHALL be kept.

#### Scenario: Odd folder name
- **GIVEN** the app is in a folder named `My Files & Stuff`
- **WHEN** the participant opens it
- **THEN** eval-coach starts

#### Scenario: Update
- **GIVEN** the participant has progress and a private Python from an earlier run
- **WHEN** the participant replaces the app with a newer one and opens it
- **THEN** the progress and the private Python are used as they were and no download is offered

### Requirement: The app is built and checked with the Mac download
The build SHALL produce `Eval Coach.app` and put it in `eval-coach-mac.zip` with `eval-coach.command`, keeping the executable bit and the signature through zip and unzip. The Python pins the app uses SHALL come from the same manifest as the other launchers. The build SHALL stop with a plain message, not a failure, where the app cannot be built (not on a Mac). The smoke check SHALL verify the bundle's shape on every system and, on a Mac, the signature, both chips in the program, and that the app starts the server and stops it again. CI SHALL run it on Apple Silicon and Intel Macs.

#### Scenario: Built on a Mac
- **WHEN** the build runs on a Mac
- **THEN** `dist/eval-coach-mac.zip` holds `Eval Coach.app` (signed, both chips) and `eval-coach.command`

#### Scenario: Not a Mac
- **WHEN** the build runs on a system that cannot build the app
- **THEN** the other files are still built and a message says the app was not built and why

#### Scenario: Signature survives
- **WHEN** the zip is unpacked with the system unzip tool
- **THEN** the app's executable keeps its executable bit and the signature verifies
