# Spec Delta

## MODIFIED Requirements

### Requirement: New chat and Quit stop everything the app started
On a Mac, "Open a new AI chat", "Start again", closing the app and Quit SHALL end the AI process and every process it started, and SHALL leave none running. Quitting `Eval Coach.app` from the Dock or with Command-Q SHALL do the same (`mac-app-launcher`). Only one AI process runs at a time (AGENTS.md rule 4). If a process ignores a polite stop, the app SHALL force it to end after a short wait.

#### Scenario: New chat
- **GIVEN** an AI is running with a child process
- **WHEN** the participant starts a new chat
- **THEN** both the AI and its child end before the new one starts

#### Scenario: Quit
- **WHEN** the participant presses Quit
- **THEN** the AI window process tree, any quiet background test and any install the app started are ended
- **AND** the Terminal window that started the launcher can be closed without a warning about running processes

#### Scenario: Quit from the Dock
- **GIVEN** the app was started from `Eval Coach.app`
- **WHEN** the participant quits it from the Dock or with Command-Q
- **THEN** the AI window process tree, any quiet background test and any install the app started are ended

#### Scenario: A process ignores the stop
- **GIVEN** the AI does not end after a polite stop
- **WHEN** the short wait passes
- **THEN** it is ended by force

#### Scenario: A job in a group of its own
- **GIVEN** the AI, or a shell it started, put a program in a process group of its own
- **WHEN** the participant starts a new chat or presses Quit, including after the AI itself has exited
- **THEN** that program ends too
