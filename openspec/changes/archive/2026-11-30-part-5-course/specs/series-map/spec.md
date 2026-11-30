## MODIFIED Requirements

### Requirement: Parts without content show Coming soon
A Part with no content SHALL show its number, name, a one-line outcome and a "Coming soon" label. Its row SHALL have no expand control, SHALL NOT be a link or button, and SHALL NOT open anything or change any state when selected. After Part 5 is built no Part uses this label; it stays available for a Part added without content.

#### Scenario: Coming-soon row
- **GIVEN** a Part has no content
- **WHEN** the participant looks at its row
- **THEN** it shows the Part's number, name, outcome and the label "Coming soon"
- **AND** it has no expand icon

#### Scenario: Selecting a coming-soon row
- **WHEN** the participant clicks or presses a key on a coming-soon row
- **THEN** nothing opens and the Series map stays as it was

#### Scenario: Part 1 is no longer coming soon
- **WHEN** the participant looks at the row for Part 1
- **THEN** it shows a state, a count and an open control, and no "Coming soon" label

#### Scenario: Part 2 is no longer coming soon
- **WHEN** the participant looks at the row for Part 2
- **THEN** it shows a state, a count and an open control, and no "Coming soon" label

#### Scenario: Part 5 is no longer coming soon
- **WHEN** the participant looks at the row for Part 5
- **THEN** it shows a state, a count and an open control, and no "Coming soon" label
