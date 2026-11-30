# ai-window-connection Specification

## Purpose

Makes sure the interface only tells the participant that the terminal connection dropped when it really did, and that it stops saying so once the connection is back. A deliberate close of the AI window is not a dropped connection.

## Requirements

### Requirement: No reconnect message after a deliberate close
When the AI window ends because the app closed it on purpose (a finished step, a new chat, the participant closing it), the interface SHALL NOT show a "trying to reconnect" message. The two cases SHALL be told apart from the app's own state, never from terminal output. Source: issue #9; AGENTS.md rule 3.

#### Scenario: Practice step passes
- **GIVEN** a practice step passes and the AI window closes by itself
- **WHEN** the participant keeps working on the page
- **THEN** no reconnect message appears

#### Scenario: Participant closes the window
- **WHEN** the participant closes the AI window
- **THEN** no reconnect message appears

#### Scenario: Stream fails after the task finished
- **GIVEN** the hands-on task is finished and no AI is running
- **WHEN** the terminal stream fails repeatedly
- **THEN** the page asks the server for the current state first, and shows no reconnect message when it answers that no AI is running

### Requirement: An unexpected drop still says so, and the message clears
When the terminal connection drops without the app ending it, the interface SHALL show the reconnect message after repeated failures. The message SHALL go away when the connection is back.

#### Scenario: Unexpected drop
- **GIVEN** the terminal connection fails repeatedly with no deliberate close
- **WHEN** the failures continue
- **THEN** the reconnect message appears

#### Scenario: Back again
- **GIVEN** the reconnect message is shown
- **WHEN** the connection is restored
- **THEN** the message is removed
