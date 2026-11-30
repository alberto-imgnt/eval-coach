# part-end-navigation Specification

## Purpose

Gives a participant who has finished a Part two clear next actions, going back to the Series map or starting the next Part, so the end of a Part is never a dead end. It works the same in every Part with content.

## Requirements

### Requirement: A finished Part offers two next actions
When a Part's state is Done, the page of its last required lesson or step and the Part's closing page SHALL each show two buttons: "Return to Series Map" and "Start Part N: <title>", with the next Part's number and name taken from the series content. "Start Part N" SHALL be the primary button. Optional steps SHALL NOT count as the last required item. Source: issue #9.

#### Scenario: Last step of Part 1
- **GIVEN** the participant has finished every required item of Part 1
- **WHEN** they look at the last required step
- **THEN** it shows "Return to Series Map" and "Start Part 2: Defining evaluation criteria", with Start as the primary button

#### Scenario: Closing page
- **GIVEN** a Part's state is Done and no step is selected
- **WHEN** its closing page is shown
- **THEN** it shows the same two buttons

#### Scenario: Not shown before the Part is done
- **GIVEN** a Part has a required item that is not done or skipped
- **WHEN** the participant looks at any of its pages
- **THEN** neither end-of-Part button is shown

#### Scenario: Optional round
- **GIVEN** Part 4's required items are done and its optional round is not started
- **WHEN** the participant looks at the last required item of Part 4
- **THEN** both buttons are shown, and the optional round is still offered where it is today

### Requirement: Start opens the next Part and Return opens the Series map
"Start Part N" SHALL open the next Part at its current item, as selecting that Part on the Series map does. "Return to Series Map" SHALL show the Series map and SHALL NOT change progress, lock or unlock an item, or stop a running AI window. After either button is used, keyboard focus SHALL move to the heading of the page that opens.

#### Scenario: Start the next Part
- **GIVEN** Part 1 is done and Part 2 is open
- **WHEN** the participant selects "Start Part 2: Defining evaluation criteria"
- **THEN** Part 2 opens on its first item and focus is on that page's heading

#### Scenario: Return to the map
- **WHEN** the participant selects "Return to Series Map"
- **THEN** the Series map is shown, progress is unchanged, and focus is on the map's heading

### Requirement: Only Return shows when the next Part cannot be opened
When the next Part has no content to open (a live meeting, or coming soon) or is locked, the page SHALL show only "Return to Series Map". For a Part that has no content to open, it SHALL add one plain line saying what comes next, taken from the series content. After the last Part with content, no "Start" button SHALL appear.

#### Scenario: Part 5 to Part 6
- **GIVEN** Part 5 is done
- **WHEN** the participant looks at the end of Part 5
- **THEN** only "Return to Series Map" is shown, with a plain line that Part 6 is a live meeting
- **AND** the line names no person, place, contact, link or schedule

#### Scenario: Next Part locked
- **GIVEN** the next Part is locked
- **WHEN** the participant looks at the end of the Part
- **THEN** only "Return to Series Map" is shown and nothing is opened

### Requirement: Demo access follows the Series map
While demo access is on, "Start Part N" SHALL be shown and SHALL work whenever the next Part has content, even if the earlier items were not finished or setup has not passed. It SHALL use the same lock state as the Series map and the lesson list, SHALL NOT use a second setting, and SHALL NOT store anything. Parts that are a live meeting or coming soon keep their own display. Source: `course-locking`, `demo-access`.

#### Scenario: Demo access on
- **GIVEN** demo access is on and the next Part would otherwise be locked
- **WHEN** the participant looks at the end of a Part
- **THEN** "Start Part N" is shown and opens that Part's first item

#### Scenario: Demo access off
- **GIVEN** demo access is off and the next Part is locked
- **WHEN** the participant looks at the end of a Part
- **THEN** only "Return to Series Map" is shown

#### Scenario: Demo access ends
- **WHEN** the app is restarted
- **THEN** demo access is off and nothing about it was saved

### Requirement: Every Part with content shares one closing page
A Part with content SHALL show the same closing page structure, including a Part that has no closing words of its own (Part 3). The page SHALL give a plain title and body from content, the two next actions, and the existing note about the optional live mode where it applies. Words SHALL come from `content/*.json`, say "Part", never session, and follow `participant-vocabulary`. Source: AGENTS.md rules 10 and 11.

#### Scenario: Part 3 end
- **GIVEN** every required item of Part 3 is done
- **WHEN** the participant reaches its end
- **THEN** the closing page shows a title and body, "Return to Series Map" and "Start Part 4: Iterating with evaluation-driven development"

#### Scenario: Words checked
- **WHEN** the content tests scan the new words
- **THEN** none uses "session" or a presenter, room or contact wording
