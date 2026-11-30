# part-5-course Specification

## Purpose

Defines the Part 5 course a participant sees: how it teaches load-bearing instructions from what Parts 1 to 4 already taught, how the Practice task and its worked example are revealed, and how the Part ends.

## Requirements

### Requirement: Part 5 is a course on the Series map
Part 5 SHALL be a registered course with its own mission, lessons, steps, saved progress and glossary terms, opened from the Series map under the same locking and skipping rules as Parts 1 to 4. Its ids SHALL be unique across Parts. Source: `part-registry`, `course-locking`.

#### Scenario: Part 5 opens in order
- **GIVEN** Part 4 is done or skipped
- **WHEN** the participant opens Part 5
- **THEN** the mission lesson opens first and later items stay locked until the earlier one is done or skipped

#### Scenario: Other Parts unchanged
- **WHEN** Part 5 is switched on
- **THEN** the lessons, steps, statuses and saved progress of Parts 1 to 4 are as before

### Requirement: Part 5 builds on what Parts 1 to 4 taught
The lessons SHALL use the series' own words (rule, NOT CHECKED, coverage, Iteration 0, kept version, log) and add only "direction" and "load-bearing", each defined once in the glossary. They SHALL separate the questions "Which rule does this serve?" and "What would be lost without it?", and contrast a useful direction, a redundant one and a requirement no rule checks.

#### Scenario: Claims are grounded
- **WHEN** a lesson makes a claim about load-bearing instructions
- **THEN** it cites a bundled `kit:` file, and says the 90% threshold is the Stage 3 rubric's and that mapping each direction to a rule is this course's way of teaching it

#### Scenario: Two questions kept apart
- **WHEN** the participant reads the mapping lesson
- **THEN** it names both questions and does not treat a link to a rule as proof the direction is needed

#### Scenario: Threshold is not permission
- **WHEN** the participant reads about the 90% threshold
- **THEN** the text says it is a threshold, not permission to keep known filler

#### Scenario: Plain vocabulary
- **WHEN** the content tests run
- **THEN** no Part 5 text uses session, presenter, facilitator, handout, "contact someone" or a bare "CLI", and it says Practice task and My own task

### Requirement: The worked answer waits for the prediction
The Practice task SHALL have one redundant direction and one real requirement that no rule checks. The participant SHALL choose what to cut and predict the effect first. The worked mapping, the rerun scores for every criterion and the new log entry SHALL be revealed only after the prediction is locked, and the Practice task SHALL be an example, never a submission option.

#### Scenario: Early reveal refused
- **WHEN** the worked answer is requested before the prediction is passed
- **THEN** it is not returned and no part of it is in the lesson

#### Scenario: Both cases shown after the prediction
- **WHEN** the prediction is locked
- **THEN** the reveal shows the redundant direction cut, the requirement no rule checks flagged and not hidden, and the scores for every criterion

### Requirement: The Part ends by pointing to Part 6
The last step SHALL say what the participant now holds (a leaner prompt they can defend, a log entry showing what the cut did to the scores, and a folder someone else can check without asking where anything is), that the app does not certify the work, and that Part 6 is where they choose My own task. Stage 3 orientation SHALL appear only in the last lesson, SHALL be optional and SHALL give no submission steps. Source: `learning-priority-order`.

#### Scenario: Finished screen
- **WHEN** Part 5 is Done
- **THEN** the screen names the log and the package, says the app does not certify the work, and points to Part 6

#### Scenario: Orientation never gates
- **WHEN** the participant reaches the Stage 3 note
- **THEN** it is marked optional and does not block Continue

### Requirement: Existing panels serve the Part 5 steps
The audit-round steps SHALL reuse the existing Part 4 panels through registration of their step ids, and the map, package and rerun steps SHALL use the generic step page and "Check my work". No other interface component, style, element id or interface copy SHALL change. Source: `AGENTS.md` rule 11 and the authorization in this change's proposal.

#### Scenario: Steps render
- **WHEN** each Part 5 step is opened in the interface tests
- **THEN** it shows its goal, instructions and, where it has one, the existing panel, and no console error

#### Scenario: Nothing else changed
- **WHEN** the change is reviewed
- **THEN** the only `web/` edit is the step-id registration in `attempt-steps.js`
