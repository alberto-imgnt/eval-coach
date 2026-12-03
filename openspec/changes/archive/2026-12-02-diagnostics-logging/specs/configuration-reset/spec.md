# Spec Delta

## ADDED Requirements

### Requirement: Reset keeps the diagnostic logs
Neither Reset lesson progress nor Reset app configuration SHALL move, delete or clear the `logs` folder in the storage folder, and the confirmation dialogs' lists SHALL NOT change.

#### Scenario: Logs survive a reset
- **WHEN** the participant confirms Reset app configuration
- **THEN** the files in `logs` are still there afterwards and the reset backup does not contain them
