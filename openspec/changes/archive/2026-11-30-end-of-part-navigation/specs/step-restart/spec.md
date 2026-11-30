# Spec Delta

## MODIFIED Requirements

### Requirement: The control and its words are accessible and plain
The control and its dialog SHALL be reachable by keyboard, follow the design tokens in both themes, announce their outcome to a screen reader, and get every word from `content/*.json` following `participant-vocabulary`. The restart control SHALL NOT share a name with the control that starts a new AI chat. Where a finished step also shows the end-of-Part buttons (`part-end-navigation`), the restart control SHALL be secondary and visually separate from them, and SHALL come after them. Source: `docs/DESIGN.md`; AGENTS.md rule 10.

#### Scenario: Keyboard
- **WHEN** the participant tabs to the control and presses Enter
- **THEN** the dialog opens with the keep-everything action focused

#### Scenario: Result announced
- **WHEN** a restart finishes
- **THEN** a screen reader announces the result message

#### Scenario: Next to the end-of-Part buttons
- **GIVEN** the last required step of Part 1 is done
- **WHEN** the participant looks at the step
- **THEN** "Return to Series Map" and "Start Part 2: ..." come first, and "Start this step again" is secondary and set apart from them
