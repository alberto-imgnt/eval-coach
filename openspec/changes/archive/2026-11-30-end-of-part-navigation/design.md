# Design

## Context

See proposal.md for why. What exists today:

- `app.js` `nextStepOf` returns the next course item that is not locked. The last required item has none, so `renderFlowSection` and `renderCheckSection` in `views.js` end with only `renderRestart` ("Start this step again", Parts 1, 2, 4, 5 where offered; never Part 3).
- Optional steps (Part 4 round 3, promptfoo live mode) are not in `state.course`; they arrive separately in `optional_steps` and open only after every required item is done. So the last item of `state.course` is the Part's last required item. It is a step in Parts 1, 2, 3 and 5 and a lesson (`p4-keep-and-log`) in Part 4.
- `state.series.parts[]` carries `n`, `id`, `title`, `kind` (`course`, `live`) and, for Parts with content, `state` (`locked`, `skipped`, `not_started`, `in_progress`, `done`). The server computes `state` through `_part_open`, which returns True while demo access is on. `openPart(id)` already refuses a Part whose state is `locked` or whose kind is not `course`. `backToSeries()` already flushes saves and focuses the heading.
- `renderFinished` shows the closing page. It is reached only when no item is selected. Part 3 has no `ui.finished_*` in `series.json`, so it uses the generic words in `lesson-ui.json`.
- The "trying to reconnect" notice is raised in `startTerminal` (`app.js`) when `onConnection(false)` has fired three times in a row. `onConnection` follows the EventSource stream in `terminal.js`, not the AI process. A deliberate close ends the process (`terminal.stop()` / `_finish_run`), not the stream, so the cause of the report is not yet known. The notice, once added to `app.notices`, is never removed when the stream recovers.

## Goals / Non-Goals

**Goals:**
- One shared end-of-Part block, rendered from data the page already has, used by the last required item's page (step or lesson) and by the closing page.
- Demo access, locking and the "next Part cannot be opened" cases follow the server's Part state with no second source of truth.
- Fix the reconnect notice with a test that fails first.

**Non-Goals:**
- No new API route, no `progress.json` change, no change to locking, skipping or restart behavior.
- No change to how the AI window is started, stopped or read.

## Decisions

### 1. Derive the end of a Part on the page, not on the server
`isPartEnd(ctx, item)` is true when the viewed Part's state is `done` and the viewed item is the last entry of `state.course`. The next Part is `series.parts` after the current one. Alternative: a new `part_end` object in the engine's state. Rejected: everything needed is already in the state, and a server field would be a second place that decides what "done" means. If the Part's `ui` needs the next Part's words, they come from `series.json`, which the page already receives.

A Skipped Part opens read-only at its first lesson and never shows the block (its state is `skipped`, not `done`).

### 2. Cases for the next Part
| Next Part | Shows |
|---|---|
| `kind: course`, `state` not `locked` | Start (primary) and Return |
| `kind: course`, `state: locked` | Return only |
| `kind: live` (or any Part without content) | Return only, plus one line from `series.json` |
| none (after the last Part) | Return only |

Alternative: always show Start and let `openPart` refuse. Rejected: a button that does nothing breaks "no dead ends". Setup not finished is not a separate case: finishing the last item needs setup, and with demo access on the issue wants Start to work either way. `openPart` does not check setup, and the opened Part already shows its read-only preview and setup banner.

### 3. Demo access
No new check. In demo mode the server already reports the next Part's state as open (`_part_open`). The block reads that state, so the Series map, the lesson list and the end-of-Part buttons agree. One decision to confirm: with demo access on, a Part's state may be `in_progress` while the participant stands on its last item. The block still shows only when the viewed Part is `done`, so a demo user who jumps to the last step of an unfinished Part sees no end buttons. The issue's wording ("shown whenever the next Part has content, even if the participant has not finished the earlier steps") is read as "regardless of the lock on the next Part", not "regardless of this Part's state". This is the first open question.

### 4. One component, three places
A single `renderPartEnd(ctx)` in `views.js` returns the two buttons (or Return plus the line), used by `renderFlowSection`, `renderCheckSection`, the lesson page in `lessons.js` for the last required lesson, and `renderFinished`. Order on a finished step: Continue (if any), the end block, then `renderRestart`. Restart keeps its existing button class but moves into its own row with a small separator and the quiet button style, so it reads as secondary. No new CSS file; a few rules in `styles.css`, following `docs/DESIGN.md` tokens in both themes.

### 5. Words and focus
New keys in `content/series.json` `ui` (labels `Return to Series Map` and `Start Part {n}: {title}`, the live-Part line, and a closing title and body for Part 3, replacing the generic "You have finished the course" for Part 3 only) and kept in content. The live-Part line is taken from the Part 6 row's existing outcome words, so it adds no new pointer to people or places. Both buttons call existing actions, so the heading focus and the screen-reader announcement are the same as for `backToSeries()` and `openPart()`.

### 6. Reconnect notice: reproduce first
Task 1 writes a Playwright test with the stand-in that passes a practice step, lets the AI window close, and asserts no reconnect notice. What it shows decides the fix:
- If the stream really errors on a deliberate close (for example a short server-side stream restart), fix the cause so the stream stays open.
- If the stream stays open and the notice comes from another path, fix that path.
- Whatever the cause, clear the notice when `onConnection(true)` fires, and key it so it is removed rather than left behind.

Any "deliberate close" signal comes from state the app already has (`terminal.running`, `owner`, the step's done status), never from terminal output.

## Files and storage touched

- Edited: `web/js/views.js`, `web/js/app.js`, `web/js/terminal.js` (if the cause is there), `web/js/lessons.js` (end block on the last required lesson), `web/styles.css`, `content/series.json`, `content/lesson-ui.json` (only if a generic word is retired for Part 3), `docs/SPEC.md`, tests.
- Storage: none. Nothing is added to `progress.json`, the sealed store or any participant file. Demo access stays in memory only.

## Risks / Trade-offs

- [The reconnect cause is not known] → The repro test comes first and the fix is chosen from what it shows. If it cannot be reproduced with the stand-in, the notice still clears on recovery and the case is reported to the user rather than guessed at.
- [Closing page words for Part 3 change from the generic text] → Only the Part 3 `ui` gets its own words; `lesson-ui.json`'s generic page stays for any Part without them.
- [A last required lesson (Part 4) has a different page shell than a step] → The shared `renderPartEnd` is used in both, and the Playwright cases cover a step end (Part 1) and a lesson end (Part 4).

## Open Questions

1. With demo access on, should the end buttons show on the last item of a Part that is not Done? Assumed default: no. They show only when the viewed Part is Done, and demo access removes the next Part's lock.
2. Wording for the Part 6 line. Assumed default: "Part 6 is a live meeting, so there is nothing to open next." using only words already allowed for the Part 6 row.
3. Should the end block also appear on a read-only view of an earlier finished item? Assumed default: only on the last required item and on the closing page.
