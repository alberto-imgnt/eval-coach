# part-5-audit Specification

## Purpose

Defines how Part 5 decides whether the participant's kept version can be audited, how the direction map is read, and how the load-bearing share and the audit outcome are reported, so the audit rests on evidence the app has checked from files.

## Requirements

### Requirement: The audit starts from the kept version
Part 5 SHALL start from the version Part 4 kept (the last attempt whose decision is `kept`, or Iteration 0 if none), never from the latest attempt. It SHALL read it from the saved Part 4 manifest and the files under `part-4\attempts\<n>\`, or under `part-4\practice\` when the starting point was the Practice baseline. Source: `docs/SPEC.md` "Evidence handoff".

#### Scenario: Undone second edit
- **GIVEN** attempts 1 and 2 where 1 is kept and 2 is undone
- **WHEN** the audit starts
- **THEN** it starts from attempt 1, the log still shows attempt 2 as undone, and the package will hold attempt 1's files only

#### Scenario: Kept version is Iteration 0
- **GIVEN** Part 4 has no kept attempt
- **WHEN** the audit starts
- **THEN** it starts from Part 3's baseline files, which are read and never edited

### Requirement: Unusable evidence is refused with a named reason
Before the audit starts the app SHALL recompute the hashes from the files and refuse a set that fails any of `prompt_changed`, `rules_changed`, `checker_changed`, `answers_changed` (not five files, or different bytes), `results_missing`, `log_mismatch` or `coverage_changed`. It SHALL say which one in plain words and never repair or overwrite a file.

#### Scenario: One reason per failing code
- **WHEN** a kept attempt's prompt, rules, checker or answers no longer match the saved hashes, its results are missing, its log entry differs from its saved results, or its criterion set differs from Iteration 0
- **THEN** the audit does not start and the message names that reason in plain words

#### Scenario: Four answers instead of five
- **GIVEN** a kept attempt has four saved answers
- **WHEN** the audit tries to start
- **THEN** it is refused as `answers_changed` and the participant's files are unchanged

#### Scenario: Changed criteria are flagged, not counted as a gain
- **GIVEN** the kept attempt has a different set of rules than Iteration 0
- **WHEN** the audit tries to start
- **THEN** it is refused as `coverage_changed` and no gain is claimed

#### Scenario: Log differs from saved results
- **GIVEN** the log entry for the kept attempt does not equal its saved results
- **WHEN** the audit tries to start
- **THEN** it is refused as `log_mismatch`

### Requirement: The Practice task path is offered when evidence is unusable
When Part 4 was skipped, has no kept evidence, or the evidence is refused, the app SHALL offer the Practice task path, labelled practice only. The participant's own files SHALL be neither read for the audit nor written on that path.

#### Scenario: Part 4 skipped
- **GIVEN** Part 4 was skipped or has no kept evidence
- **WHEN** the participant opens Part 5
- **THEN** the Practice task path is offered, labelled practice only, and the participant's own files are neither read for the audit nor written

### Requirement: The direction map is a project file the app reads
The participant SHALL list the prompt's directions in `audit-map.md` in the project folder, one row per direction with the rule it serves, or "no rule" with a recorded reason. A direction is one instruction to the AI; task input and background facts are not directions, and one direction serving two rules is one row. The app SHALL read the file, SHALL NOT edit it, and SHALL NOT count directions itself.

#### Scenario: Map matches the criteria
- **WHEN** every row names a rule id that exists in the test cases, or "no rule" with a reason
- **THEN** the map is accepted

#### Scenario: Unknown rule id
- **WHEN** a row names a rule that is not in the test cases
- **THEN** the check names the row and says the rule is not one of the participant's rules

#### Scenario: Row with neither rule nor reason
- **WHEN** a row has no rule and no reason
- **THEN** the check says how many rows still need a decision, for example "9 of 10 directions have a rule. One still needs a decision."

#### Scenario: Empty map
- **WHEN** `audit-map.md` is missing or has no rows
- **THEN** the check says what the file is and where to save it, and changes nothing

### Requirement: The load-bearing share is exact and never rounded up
The app SHALL compute the load-bearing share as the number of directions that serve at least one rule over the number of directions, with whole-number arithmetic (`mapped * 100 >= 90 * total`). It SHALL show the exact fraction and whether it meets 90%. 8 of 9 SHALL show as not meeting the criterion. Source: the Stage 3 "The Prompt" card; `docs/SPEC.md` "Evidence handoff".

#### Scenario: 8 of 9
- **GIVEN** a map with 8 of 9 directions mapped
- **WHEN** the share is shown
- **THEN** it reads 8 of 9 and says it does not meet 90%

#### Scenario: 9 of 10
- **GIVEN** a map with 9 of 10 directions mapped
- **WHEN** the share is shown
- **THEN** it reads 9 of 10 and says it meets 90%

#### Scenario: Zero directions
- **WHEN** the map has no directions
- **THEN** no share is shown and the criterion is not met

### Requirement: A requirement no rule checks is flagged
A row for a real requirement that no rule checks SHALL be marked a coverage gap: flagged, not counted as load-bearing, never deleted by the app and never given an invented rule link. A direction that is known filler SHALL still be removed by the participant's cut.

#### Scenario: Coverage gap kept visible
- **GIVEN** a row says the requirement is real and no rule checks it
- **WHEN** the map is checked
- **THEN** it is listed as a coverage gap, it does not count toward the share, and the participant's file is unchanged

### Requirement: Two outcomes are reported separately
The app SHALL report "audit complete" and "meets the criterion" as two separate results and never as one pass or fail. Audit complete SHALL mean every direction is mapped or has a recorded reason, the new log iteration matches the saved checker results for the exact prompt, test cases, checker and answers used, and the package reruns from another folder. The app SHALL NOT require 90% to finish and SHALL NOT judge the participant's reasoning.

#### Scenario: Complete but below the criterion
- **GIVEN** the evidence checks pass and the share is 8 of 9
- **WHEN** the audit is finished
- **THEN** it reports audit complete and does not report that the criterion is met

#### Scenario: Meets the criterion but not complete
- **GIVEN** the share is 10 of 10 and the package has not been rerun
- **WHEN** the result is read
- **THEN** it reports the criterion as met and the audit as not complete

### Requirement: A lean prompt is not forced to cut
When the participant's own map has no unmapped row and no filler, the participant SHALL defend what they kept, and the required cut, prediction and rerun SHALL run on the Practice task in its own folder, kept apart from the participant's files. Source: issue #14.

#### Scenario: Already lean
- **GIVEN** every direction of the participant's prompt serves a rule
- **WHEN** the participant reaches the cut
- **THEN** they are not asked to cut anything from their own prompt, and the cut practice runs on the Practice task

### Requirement: The audit never leaves its evidence boundary
The audit SHALL decide only by reading files and running the checker directly. It SHALL NOT parse terminal output, call a model, edit a participant file, or store prompt, answer, map or log text in `progress.json`. Source: `AGENTS.md` non-negotiable rules 2 and 3 and "Sensitive items".

#### Scenario: Only hashes and counts are saved
- **WHEN** the audit saves its progress and `progress.json` is read
- **THEN** it holds hashes, counts and ids only

#### Scenario: Participant files unchanged
- **WHEN** any audit check runs
- **THEN** the participant's prompt, test cases, checker, answers, map and log have the same bytes as before
