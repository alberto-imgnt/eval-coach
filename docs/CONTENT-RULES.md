# Content rules: teaching, activities and wording for every Part

Read `docs/SPEC.md` first; its non-negotiable rules apply. These rules apply to **every Part's course** (Part 1 `part-1-course`, Part 2 `part-2-course`, Part 3 [RUNNING-EVALS-COURSE.md](RUNNING-EVALS-COURSE.md), Part 4 `part-4-course`, and Part 5 (`part-5-course`)). They were first written for Part 3 and moved here when the app became a series of six Parts. The API and storage contract is in `docs/SPEC.md` ("Course and lessons", "Parts", "Part 1", "Part 2"). The OpenSpec specs `mission-lesson-shape`, `method-over-mechanics`, `course-structure`, `participant-vocabulary` and `part-terminology` win over this file for their areas.

Where each Part's own course is described:

| Part | Course | Mission lesson | Specs |
|---|---|---|---|
| 1. Structured prompting | `docs/SPEC.md` "Part 1" | `p1-mission` | `part-1-course`, `part-1-exercise-steps` |
| 2. Defining evaluation criteria | `docs/SPEC.md` "Part 2" | `p2-mission` | `part-2-course`, `part-2-exercise-steps` |
| 3. Running evals and baseline | [RUNNING-EVALS-COURSE.md](RUNNING-EVALS-COURSE.md) | `mission` | `course-structure` |
| 4. Iterating with evaluation-driven development | `docs/SPEC.md` "Part 4 course" | `p4-mission` | `part-4-course`, `part-4-exercise-steps`, `part-4-practice-baseline` |
| 5. Load-bearing audit and packaging | `docs/SPEC.md` "Part 5 course" | `p5-mission` | `part-5-course`, `part-5-audit`, `part-5-package` |
| 6 | live meeting (Series map row only) | | |

Part-specific rules that sit on top of these: Part 1 keeps "discovery before theory" until `p1-frameworks` (no framework is named before it); Part 2 holds the Northwind reference criteria back until the `reference` step. Part 3's rules are in its own file. Part 5 names the Stage 3 rubric only in a short optional note in its last lesson (`p5-handoff`), says the 90% is the rubric's number and mapping is this course's method, and builds on the earlier Parts' words: `p5-load-bearing` on Part 2's rules and Part 3's NOT CHECKED, `p5-map-it` on Part 2's criteria, `p5-cut-and-measure` on Part 4's one change at a time, and `p5-handoff` on Part 4's log and kept version. The only new words are "direction" and "load-bearing".

## Teaching rules
- Mission first. Every lesson ties to its Part's mission and gives one tangible win, and can be finished in one sitting.
- Knowledge comes first and is kept easy. Practice comes next, with a tight feedback loop, and is meant to be hard.
- **Every answer option in a question has the same number of words.** This is a content rule enforced by a test.
- Answer order is shuffled. A participant's order is stable across reloads.
- Every lesson after the mission opens with `**In the method.**` (one line that names the link of the method the lesson covers: ask clearly, know what you need, turn it into rules, score the result, improve, keep a record), then `**The idea.**` (the transferable concept, in plain words), then any short labelled passages. Lessons keep this course's own mechanics (roles, blind folder, number of runs, file layout) to one short passage labelled `**How this course does it.**` that comes after the idea and says other approaches exist; the full procedure is explained in the step that does it.
- Every Part's mission lesson has the same shape: one page, no activities, four passages in this order: `The goal`, `Why it matters to you`, `What you will do` and `What you leave with`, each specific to its Part (spec `mission-lesson-shape`). The series framing ("AI sounds sure of itself…", the three reasons, the method) appears once, as a passage before "The goal" in Part 1's mission only. No mission shows a map of the Parts; the Series map is the only place that lists them. A mission body is at most 450 words.
- No question ever blocks Continue (decision 2026-11-10, replacing an earlier rule that quizzes cannot be skipped). Only the exercises do: the demo, and the output an AI-window exercise must save. Each lesson body says so in plain words ("It is for you, so answer it or move on"). A passed question still creates a learning record, and every lesson's `retrieval` items still come back in the review queue, so retrieval and spacing are kept without gating.
- A short check follows every hands-on exercise, and each step has one question on its own page after the step is done (`step_checks` in the Part's lessons file, shown under the heading "Quick check"). Step questions are never a gate.
- Every lesson cites its sources and names one primary source to read. A lesson with no citations is teaching from memory.
- Claims come from the source materials. Do not add facts from general knowledge. Any external citation must be a page that was actually opened and read.
- Learning records hold only what the participant demonstrated. Viewing a page creates no record.
- Real-world judgment becomes written reflection, because the app has no community channel.
- The short form of each idea goes in the reference, not only in a lesson.
- Content is ranked tier 1 core knowledge, tier 2 context, tier 3 certification (see "Learning priorities" below). The series intent and the Stage 3 task are kept in local reference notes (not in the repository); the specs `series-intent-framing`, `method-over-mechanics` and `learning-priority-order` carry what the content needs from them.

## Content files: `content/lessons.json` and `content/part-<n>-lessons.json`
Part 3's lessons are in `content/lessons.json`; every other Part keeps its own in `content/part-<n>-lessons.json`. All use one schema and one validator (`lessons.validate_course`), checked against that Part's lesson and step ids.
```json
{
  "version": 1,
  "mission": "<mission text>",
  "placement": [
    {"id": "p-rules", "lesson": "several-runs", "prompt": "...", "options": [
      {"id": "a", "text": "...", "correct": true, "feedback": "..."},
      {"id": "b", "text": "...", "correct": false, "feedback": "..."}
    ]}
  ],
  "lessons": [{
    "id": "several-runs",
    "title": "...",
    "win": "One sentence: what the participant can do after this lesson.",
    "minutes": 4,
    "skippable": true,
    "body": "Markdown. Short. Rendered with the app's existing safe markdown renderer.",
    "activities": [ ... ],
    "retrieval": [ ... at least 2 items, choice shape only, different from the activities ... ],
    "sources": [{"label": "...", "ref": "kit:skills/build-eval-script/SKILL.md"}],
    "primary_source": {"label": "...", "ref": "kit:...", "why": "One sentence on why to read it."},
    "related": {"lessons": ["..."], "glossary": ["..."]}
  }]
}
```
`ref` is either `kit:<path inside app/eval_coach/kit>` (the app opens the bundled file in a read-only viewer) or an `https://` URL. Participants cannot see the source session plans, so never cite them to them: use `kit:` files, or plain teaching statements backed by a kit file. Knowledge-only lessons may be `skippable`; practice lessons and AI-window lessons never are. A Part's mission is the one lesson allowed to have no activities or retrieval.

### Activity types
| `type` | Fields | Pass when |
|---|---|---|
| `choice` | `id, prompt, options[{id,text,correct,feedback}]` with exactly one correct option | The correct option is chosen |
| `order` | `id, prompt, items[{id,text}]` listed in the correct order, `feedback_right`, `feedback_wrong` | The submitted order matches |
| `sort` | `id, prompt, buckets[{id,label}], items[{id,text,bucket,feedback}]` | Every item is in its bucket |
| `rule_lab` | `id, prompt, samples[{id,label,text}], cases[{sample,rule,expected}]`, `rules[{id,label,kind,params}]` | The participant predicted every case correctly |
| `reflection` | `id, prompt, min_words` | At least `min_words` words saved |
| `cli_compare` | `id, runs, line, files, question` | `runs` non-empty outputs saved and `question` (a choice) passed |
| `cli_demo` | `id, line, files, run_args` | `check.py` exists, the scan passes, and two app-run checks gave identical verdicts |
| `cli_practice` | `id, line, folder_label, files[{name,source}], question` | The AI saved `output.txt` in the practice folder and `question` (a choice) passed |

`rule_lab` rule kinds are a fixed list implemented in Python: `word_count_under {limit}`, `all_present {terms}`, `none_present {terms}`, `all_labels {labels}`. No activity type blocks Continue except `cli_demo` and the saved output of `cli_compare` and `cli_practice` (see the teaching rules above and `SPEC.md`). The app never executes participant-supplied code. The lab shows the verdict, the reason, and a "Run again" button so the participant sees the same verdict twice. It also has a "Try your own text" box, introduced by a line that says it is optional, unscored practice. Each rule may carry an `explain` sentence; the lab lists every rule with it above the cases so predictions follow stated rules.

### Grading
- Correct answers, buckets, expected verdicts and order stay on the server until the activity is answered. No API response may contain them earlier.
- A wrong choice shows only that option's feedback, not the right answer. Retry is unlimited. Record whether the first attempt passed.
- Word-count parity counts whitespace-separated tokens. All options in a `choice`, placement or retrieval item must match.

## Placement
Shown inside a Part's mission, at most 6 questions, in `choice` shape. A correct answer offers to skip that question's `skippable` lesson; the participant accepts or declines. A wrong answer changes nothing. Practice steps and non-skippable lessons are never skipped. A placement pass creates a learning record with source `placement`. No Part has placement questions today (`placement` is empty); the engine feature stays.

## Review queue
One queue serves every Part (a sitting mixes lessons from all of them).
- Every completed lesson schedules each of its `retrieval` items, first due 1 day after completion.
- Correct moves the item through 1, 3 and 7 days, then retires it. Wrong moves it back to 1 day.
- At most 5 items per sitting, mixed so consecutive items come from different lessons when possible. A sitting is fixed once chosen; items still due wait for the next time the app opens.
- Shown when the app reopens and items are due. The participant can postpone it, and it never blocks the course. It also works after the course is finished.
- The clock is injected so tests can control it.

## State and routes
Specified in `SPEC.md`: the `lessons` block in `progress.json`, the migration of older progress, the `State` fields (`course`, `current_item`, `review`, `course_text`, `series`), and the routes under `/api/lesson`, `/api/placement`, `/api/kit` and `/api/review`. Engine tests that are not about lessons construct the engine with no lessons, so the existing step tests keep working without changes to their flow.

## Reference
`content/glossary.json`: `{"terms":[{"term","kind","meaning","lesson"}]}`, covering the series glossary, reworded to drop "today" and any live-session wording. Every term has a `kind`: `idea` (a general idea, tool-neutral) or `course` (a term for how this course does it, whose meaning begins "In this course,"). An in-app glossary panel is reachable from every screen and, like the printable reference, shows two groups: "Ideas" and "In this course". The printable one-page reference is a separate page (`web/reference.html`); it opens with the method in one line, then "How this course works" and what this course's checker says (PASS, FAIL, NOT CHECKED), the glossary in its two groups and the principles, and it must fit one page when printed.

## Content quality rules
- Plain language for non-technical readers. Short paragraphs.
- Never mention a presenter, facilitator, room, breakout, chat waterfall, handout, neighbor or clock. Say "Script track" and "promptfoo track", not Room A and Room B. Say "Part", never "session".
- Copilot Chat in Teams is never suggested. The ready-made example is called the "Practice task" (the other starter is "My own task") and is never a submission option; "Northwind" stays only inside the example's own text.
- Say "your AI" or "AI window", never a bare "CLI" (vendor names such as GitHub Copilot CLI stay). The five groups of what a prompt needs are "categories", not "kinds".
- Lessons must not give away what is wrong with a participant's own fixture. In Part 3, `trust` must not reveal Northwind's answer key.

## Learning priorities
Every content, activity and pilot decision is ranked by this hierarchy (set by the user, 2026-11-10; the order restated 2026-11-14):

| Tier | Priority | What a participant can do at the end |
|---|---|---|
| 1 | **Core knowledge (top)** | Understand evaluation concepts and run an evaluation, and explain both to a technical and to a non-technical audience |
| 2 | **Context (secondary)** | Describe the end-to-end workflow and where an evaluation fits in the broader process |
| 3 | **Certification (tertiary)** | See how the work they produced lines up with the Stage 3 certification requirements |

Rules for using the hierarchy:
- When two tasks compete for time or screen space, the higher tier wins.
- Certification content never replaces, delays or gates tier 1 or tier 2 content. It never blocks Continue.
- The app teaches and shows alignment. It never certifies, never scores a submission and never gives submission steps.
- "Explain it" is part of tier 1: knowing the concept and running it is not enough unless the participant can also say it in plain words to a non-technical reader.

**Reading of "priority order".** The order is tier 1 core knowledge > tier 2 context > tier 3 certification. A tier 1 idea is placed, worded and sized before a tier 2 or tier 3 item, and a lower-tier item is the one that is shortened or cut. The order ranks content; it does not make lower tiers optional to the point of omission, so each tier still gets its place, in proportion (for example a Stage 3 note is short and optional, a mission is at most 450 words and a lesson at most 300).

## Evidence wording and the three thresholds
Set by OpenSpec change `curriculum-handoffs-stage3-alignment` (issue #16). Every lesson, step, glossary entry and later Part follows it.

- **Three phrases for a result.** An **observation** is one comparison (Part 1's two prompts, one run of Part 3), which can suggest and never prove. A **measured gain on these rules** is a higher score on the same rules. **No measured gain on these rules** is an equal or lower score. Participant text never says "did not help", "no benefit" or "did better" about a result, and never says to "pick your best answer" as the known-good output (a scan in `tests/test_learning_priorities.py` enforces both lists).
- **A total can hide a worse rule.** Read each rule, not only the total. A rule that moves to NOT CHECKED is lost coverage, not a gain. A simpler prompt at the same score can be worth keeping.
- **A known-good answer is chosen from the written requirements before its score is seen.** If the checker scores it under 95%, investigate the checker or the requirements; never loosen a rule to make it pass.
- **Three thresholds, never merged.** (1) The *known-good check* (Part 4): a known-good answer scores 95% or more. (2) The *five-answer overall score* (Part 4): a coaching target, never a gate. (3) The *load-bearing audit* (Part 5): audit complete is one result, and meeting the 90% criterion (exact fraction, never rounded) is another. The full contract, with the attempt manifest and the kept pointer, is in `docs/SPEC.md` "Evidence handoff (contract for Parts 4 and 5)".
- **Iteration 0 is not one of the two documented rounds.** The program asks for at least two documented iterations. This course has the participant log two rounds after Iteration 0, which meets that either way, and says it is a course convention.

## Stage 3 traceability map
Checked on 2026-11-24 against the certification program's "What We Examine" page, from a screenshot the user supplied. The program's wording is paraphrased here, not quoted, and the page governs if it differs. The page does not mention five answers, Iteration 0, `check.py` or a coaching target, so those stay course conventions. This map is for maintainers: no participant text carries its row labels, and Stage 3 is named only in `baseline-why`'s optional note.

| Artifact | What the program asks (paraphrased) | Exercise (Part, step) | Evidence it produces | Status |
|---|---|---|---|---|
| Prompt | A markdown file with the practitioner's prompt, using structured prompting (RTCC or similar) | Part 1 `rewrite`, `own` | `part-1\prompt-framework.md` and `part-1\own-after.md`; carried into Part 3's `prompt-v0.md` by `inputs` | Examiner requirement |
| Prompt | Deliberate instruction design | Part 1 `rewrite`; Part 5 audit | The labelled prompt; the audit map (Part 5 `audit-map`) | Examiner requirement |
| Prompt | At least 90% of instructions are load-bearing, each serving at least one criterion | Part 5 audit | The audit map with the exact fraction (Part 5 `audit-map`) | Examiner requirement |
| Prompt | No dead weight or filler | Part 5 cut | The cut prompt and its log entry (Part 5 `audit-decide`) | Examiner requirement |
| Evaluations | Scripts, promptfoo YAML or documented test cases | Part 2 `test-file`; Part 3 `build` | `part-2\test-cases.md`; `check.py` or `promptfooconfig.yaml` | Examiner requirement (the Script and promptfoo tracks are the course's two options) |
| Evaluations | At least 3 distinct criteria, not variations of one check | Part 2 `draft`, `test-file` | The worksheet and a test cases file that passes the blocking checks | Examiner requirement |
| Evaluations | Substantive quality checks, not window dressing | Part 2 `thresholds`; Part 3 `fixtures`, `predict`, `run`, `fix` | Thresholds, two fixtures, locked predictions and the run compared with them | Examiner requirement |
| Evaluations | Capable of 95% or more when the prompt performs well | Part 4 known-good check | A known-good answer and its per-rule score (Part 4 `known-good`) | Examiner requirement. The figure is about what a good answer can score, not a target for every answer |
| Evaluations | Runs on mid-tier models or lower | Sonnet or Haiku choice; Part 3 `generate` | The recorded model (`models_used`) and the model named in the log | Examiner requirement |
| Evaluations | Clear pass or fail thresholds or scoring rubrics | Part 2 `thresholds` | The threshold column of the test cases | Examiner requirement |
| Log | At least 2 documented iterations | Part 4 | Iteration entries in `iteration-log.md` | The program says 2 or more iterations. Two rounds after Iteration 0 is a course convention that meets it either way |
| Log | Each iteration has baseline scores, hypothesis, change, measured results and reasoning | Part 3 `baseline`; Part 4 | `iteration-log.md`, read by the log parser | Examiner requirement |
| Log | Evidence of the red, green, refactor cycle | Part 4 | Log entries that show a failing check, a fix and a cleanup (Part 4 `decide`) | Examiner requirement |
| Log | Chronological progression with cause and effect | Part 4; Part 5 audit entry | Entries in order, each with its reasoning (Part 4 `decide`; Part 5 `audit-decide`) | Examiner requirement |
| Package | A ZIP with the three artifacts; a README is optional | Part 5 package | The package built from the kept version (Part 5 `audit-package`) | Examiner requirement |
| (none) | Five saved answers per version, the Script track's `check.py`, Iteration 0 numbering, the 95% five-answer coaching target, the attempt manifest | Parts 3 to 5 | `runs\`, `check.py`, `iteration-log.md`, `progress.json` `parts.part-4` | Course convention |

## Pilot plan
Recorded only. Running it with learners, and any real-AI run, each need the user's separate approval.

- **Task.** One task the participant has not seen in the course, with a short set of rough notes and five written requirements, so nothing in the course text answers it.
- **What is observed.** Three abilities, each seen in the participant's own files and not in a quiz: (1) they write a structured prompt and requirements for the unseen task; (2) they run the course's loop on it (five answers, the checker, the per-rule results, a baseline) and read the results rule by rule; (3) they explain the baseline to a non-technical reader in their own words.
- **One rerun by a second person.** A second person takes the participant's files only (no app, no original folder) and reruns the check on the saved answers, and gets the same per-rule results.
- **Recorded.** What each person could and could not do, and where they stopped; no scores and no certification claim.
