# Proposal

## Why

When a participant finishes a Part, the app gives them no way forward. On the last step of Part 1 or Part 2 the only control is "Start this step again", which is destructive. The Part's closing page has words only, and Part 3 falls back to a generic "You have finished the course" page with no buttons. The way back to the Series map is a small link at the top. Participants who finish a Part should see two clear next actions.

A related fault sits in the same area: after the AI window closes on purpose (for example when a practice step passes and the window closes by itself), the page can still show "The terminal connection dropped. Trying to reconnect…". That message should appear only when the connection really dropped.

Source: GitHub issue #9.

## What Changes

- **End of a Part.** Once a Part's state is Done, the page of its last required item and the Part's closing page each show two buttons:
  - **Return to Series Map**.
  - **Start Part N: <title>** (primary), which opens the first item of the next Part. For example, "Start Part 2: Defining evaluation criteria".
- **Next Part cannot be opened.** When the next Part has no content to open (Part 5 to Part 6, a live meeting), only "Return to Series Map" shows, with one plain line about what comes next. The same applies when the next Part is locked. The "Start Part N" state follows the server's own Part state, so it follows demo access too (see Demo access below).
- **One closing page for every Part.** Part 3, and any Part with no `finished_*` words of its own, gets the same closing page and buttons. The words come from content, not code.
- **"Start this step again"** stays on Parts 1 and 2 but becomes secondary and visually separate from the two navigation buttons.
- **Keyboard and screen reader.** After "Return to Series Map" or "Start Part N" is used, focus moves to the new page's heading, as `backToSeries` and `openPart` already do.
- **Demo access.** The end-of-Part buttons use the Part state the server already computes (which treats demo access as "everything is open"). There is no second flag and nothing new is stored. A Part shown as live or coming soon keeps its own display.
- **AI window closed on purpose.** The "Trying to reconnect…" message appears only for an unexpected drop of the terminal connection. The first task reproduces the fault in a Playwright test, because the code does not yet show why a deliberate close can trigger it. The notice also clears once the connection is back. The distinction is made from the app's own state (a step passed, a deliberate close, a stream that actually failed), never from terminal output (AGENTS.md rule 3).

### Authorization (AGENTS.md rule 11)

The issue's author (the user) authorizes interface changes for this change, limited to:

- new end-of-Part buttons and line on the last required item's page and on the Part closing page, and the placement of "Start this step again";
- the terminal connection notice in the app shell;
- the participant-facing words these need, in `content/series.json` and `content/lesson-ui.json`.

No other layout, styling or copy changes are authorized.

### Out of scope

- Opening Part 6, which stays a live meeting with no content. No change to the Series map rows, locking rules, skip rules or progress storage.
- Changing what "Start this step again" does or which Parts offer it.
- New Part content or a new Part-level finished screen beyond the shared one.
- A "Quit" or "Next Part" shortcut anywhere else. Optional rounds (Part 4 round 3) keep their present entry points.
- Any change to how terminal output is read or how the AI window is started or stopped.

## Capabilities

### New Capabilities
- `part-end-navigation`: what a participant sees and can do at the end of a Part (the two navigation buttons, the shared closing page, demo access, the cases where the next Part cannot be opened, focus and screen-reader behavior).
- `ai-window-connection`: when the interface may tell the participant that the terminal connection dropped, and that it stops saying so once it is back.

### Modified Capabilities
- `step-restart`: on a finished step that also shows the end-of-Part buttons, "Start this step again" is secondary and visually separate.

## Impact

- `app/eval_coach/web/js/views.js`, `app.js` and `terminal.js`, plus a little CSS in `web/` for the secondary and separate styling.
- `app/eval_coach/content/series.json` and `content/lesson-ui.json` (words only). The words follow `tests/test_participant_vocabulary.py`.
- `app/eval_coach/engine.py` only if the page needs the closing item or next Part data that the state does not already carry (decided in design).
- Tests: `tests/frontend/` (Playwright), plus a backend content or state test if the state changes.
- Docs: `docs/SPEC.md` (the series and step pages sections).
