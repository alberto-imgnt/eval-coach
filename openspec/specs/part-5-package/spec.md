# part-5-package Specification

## Purpose

Defines the audit round (one cut, measured and logged), the package built from the kept version, and the relocated rerun that proves someone else can check the work from the folder alone.

## Requirements

### Requirement: The cut is one measured round
The audit round SHALL follow this order: a prediction of one observable effect, the cut, five fresh answers produced with the same input, model and rules, a score, a keep or undo decision, and a new log iteration holding the starting score, hypothesis, change, measured result and reasoning. The prediction SHALL be saved before the cut can be scored and cannot change once an answer is saved. The score SHALL compare every criterion with the kept version, including coverage and NOT CHECKED.

#### Scenario: Prediction first
- **WHEN** the participant tries to score the cut without a saved prediction
- **THEN** the score is refused and says to write the prediction first

#### Scenario: Unchanged score after a cut
- **GIVEN** the cut prompt scores the same as the kept version
- **WHEN** the result is shown
- **THEN** it says a simpler prompt with an unchanged score is a valid result, and does not call it a gain

#### Scenario: A drop is investigated, not fixed in the checker
- **GIVEN** a criterion scores lower after the cut
- **WHEN** the result is shown
- **THEN** it names the criterion and says to investigate or undo the cut, and never offers to change the checker

#### Scenario: Reasoned undo
- **GIVEN** the participant undoes the cut
- **WHEN** the package is built
- **THEN** the attempt stays in the log as undone and the package holds only the version the final audit and score describe

#### Scenario: A green score is not proof
- **WHEN** the round's result is shown
- **THEN** the participant is asked to read one answer against the original need and say what the score does not tell them, and the answer is kept and never blocks

### Requirement: The new log iteration must match the saved results
The audit SHALL check that the new iteration is in `iteration-log.md` with the decision, the starting score, the hypothesis, change, result and reasoning present, and the pass counts and NOT CHECKED items equal to the saved checker results for the exact prompt, test cases, checker and answers used. It SHALL read the log with the existing log reader and SHALL NOT edit it.

#### Scenario: Stale results
- **GIVEN** the prompt changed after the answers were scored
- **WHEN** the log is checked
- **THEN** it says the results are older than the prompt and asks the participant to score again

#### Scenario: Log differs from results
- **WHEN** the log's pass counts differ from the saved results
- **THEN** the check names the criterion and the two counts, and the log file is unchanged

### Requirement: The package is built from the kept version only
The package folder SHALL hold the kept version's prompt, test cases, checker (or the promptfoo config with the local files it reads), the five saved answers, the direction map and the iteration log. A README SHALL be optional, and the way to run the check SHALL be easy to find and state its prerequisites. The app SHALL build it by copying, never by editing the originals, and SHALL never overwrite an existing participant file.

#### Scenario: Only the kept attempt
- **GIVEN** attempts 1 kept and 2 undone
- **WHEN** the package is built
- **THEN** it holds attempt 1's files and none of attempt 2's

#### Scenario: Practice package is an example
- **GIVEN** the Practice task was the starting point
- **WHEN** the package is built
- **THEN** it is marked practice only and the screen says it cannot be a submission

#### Scenario: Missing file
- **WHEN** the package lacks a saved answer the checker reads
- **THEN** the check says, for example, "The checker needs the fifth saved answer. Add it to the package and try again."

### Requirement: The relocated rerun proves the handoff
The app SHALL copy the package to a new temporary folder and run the check there on its own five saved answers, with no AI call, no credentials and no use of the original project folder, then compare the per-criterion results with the log. It SHALL support the Script track (the checker on the saved answers) and the promptfoo track (the same config and local files, offline), SHALL leave the original config unchanged, and SHALL remove the temporary folder afterward.

#### Scenario: Reproduces the log
- **WHEN** the rerun's per-criterion results equal the logged results
- **THEN** the handoff is proven on that track

#### Scenario: Works only in its original folder
- **GIVEN** a checker or config that reads a path outside the package
- **WHEN** the rerun runs from the new folder
- **THEN** it fails and names the file the package was missing

#### Scenario: promptfoo prerequisites
- **GIVEN** the participant uses the promptfoo track
- **WHEN** the package is built
- **THEN** it includes the local files the config reads and states the runtime it needs, and the original config is not changed

#### Scenario: No model or network
- **WHEN** the rerun runs
- **THEN** no AI process is started and no credential is read

### Requirement: Audit progress saves hashes and counts only
`parts.part-5` in `progress.json` SHALL hold the audit attempt, the map hash and the package hash, each with counts and ids only, and SHALL never hold text. A progress reset SHALL keep the participant's Part 5 files and a configuration reset SHALL move them, as for Part 4.

#### Scenario: Reset keeps files
- **WHEN** the participant resets lesson progress
- **THEN** `audit-map.md` and the `part-5\` folder stay in place
