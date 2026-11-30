// Stand-in end-to-end stages for Part 5 (the load-bearing audit and the package), on the stand-in CLI only.
//
// `part5` works the main stand-in app after Part 4: the participant's own kept version is refused for the reason the app
// names when Part 4 left it with a different set of rules (the optional third round did), and the Practice task is chosen.
// `part5-practice` works a second app whose Part 4 was never done. Both then work the whole Practice flow: the direction map,
// one cut with a prediction first, five fresh answers through five AI windows, keep, the log, the package and its rerun from
// another folder. Expected counts come from an independent run of a checker, never from the app. The harness types only the
// participant's paste and decides nothing from what is on the screen.
const L = require('./lib');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

module.exports = function part5Stages(h, p4) {
  const { state, PROJECT, HOME, APP, KIT, PROGRESS, check, must, endStage, requireStandIn, get, post, getState, courseMap, lessonDef,
    expectStepActive, spawnApp, sha256, readText, readJson, exists, hasText, sleep, viewLesson, lessonOf, actView, answer, correctAnswer,
    wrongAnswer, LOCK_MESSAGE } = h;
  const { p4Step, p4Submit, p4Ok, p4Refused, p4Session, p4Collect, p4Counts, p4Total, p4Fraction, p4ParticipantWrites, p4ScanProgress,
    linkPf, unlinkPf, completeSimply, lf, fmt, P4_RUNS, P4_MEASURE_LINE } = p4;

  const P5_STEPS = JSON.parse(readText(path.join(APP, 'content', 'part-5-steps.json'))).steps;
  const P5_AUDIT = JSON.parse(readText(path.join(APP, 'content', 'part-5-audit.json')));
  const PART5_ORDER = ['p5-mission', 'audit-start', 'p5-load-bearing', 'p5-map-it', 'audit-map', 'p5-cut-and-measure', 'p5-worked-example',
    'audit-hypothesis', 'audit-edit', 'audit-measure', 'audit-decide', 'p5-handoff', 'audit-package', 'audit-handoff'];
  const PART5_TMP = path.join(L.WORK, 'part5-tmp');
  const REDUNDANT = '- Read the rough notes carefully before you start.';
  const MAP = [
    '| # | Direction | Rule | Reason |', '| --- | --- | --- | --- |',
    '| 1 | Turn my rough notes into an end-of-week update | C6 | |',
    '| 2 | Read the rough notes carefully before you start | no rule | Repeats the first direction |',
    '| 3 | Send it as a Teams message, not an email | C4 | |',
    '| 4 | Keep it under 150 words | C1 | |',
    '| 5 | Group the work by client, not by day | C2 | |',
    '| 6 | Call out the blocker with a Blocker: label | C3 | |',
    '| 7 | Say what I need with a Need: label | C3 | |',
    '| 8 | Keep the tone factual, not self-promotional | C5 | |',
    '| 9 | End with one line on the plan for next week | no rule | gap: no rule checks the plan line |', '',
  ].join('\n');
  const STARTER = `${P5_AUDIT.map.starter.join('\n')}\n`;
  const HYPOTHESIS = 'No rule should change, because the removed line repeats the first direction.';

  const p5Ctx = (project, home) => {
    const base = path.join(project, 'part-5', 'practice');
    return {
      project, home, practice: true, base, rel: 'part-5/practice', logRel: 'part-5/practice/iteration-log.md',
      attempt: (n) => path.join(base, 'attempts', String(n)), log: path.join(base, 'iteration-log.md'),
      startPrompt: path.join(base, 'prompt-v0.md'), blind: path.join(home, 'part5', 'blind'),
      progress: path.join(project, '.learning', 'progress.json'), hypothesisStep: 'audit-hypothesis', editStep: 'audit-edit',
      package: path.join(base, 'package'), map: path.join(base, 'audit-map.md'),
    };
  };
  const p5Step = (id) => p4Step(id);
  const check_ = async (step) => post('/api/step/check', { step });
  const status = async (id) => courseMap(await getState())[id];

  // The worked example's answer stays out of every response until the prediction is placed right.
  async function workedExample() {
    const lessonId = 'p5-worked-example';
    const act = lessonDef(lessonId).activities.find((a) => a.id === 'we-predict');
    const fragments = act.reveal.split('\n').map((l) => l.trim()).filter((l) => l.length >= 40);
    const leaked = (text) => fragments.filter((f) => text.includes(f) || text.includes(JSON.stringify(f).slice(1, -1)));
    check('part 5 worked example: the reveal has enough long lines to scan for', fragments.length >= 6, String(fragments.length));
    check('part 5 worked example: the leak scan finds the reveal when shown, and nothing otherwise', leaked(`a ${act.reveal} b`).length === fragments.length && leaked('nothing of it').length === 0);
    const wholePart = async () => (await get('/api/state?part=part-5')).text;
    let r = await viewLesson(lessonId);
    check('part 5 worked example: nothing of the worked answer is in the lesson before the prediction', leaked(r.text).length === 0 && leaked(await wholePart()).length === 0, leaked(r.text)[0]);
    const almost = correctAnswer(act);
    const last = act.items[act.items.length - 1];
    almost.placements[last.id] = act.buckets.find((b) => b.id !== last.bucket).id;
    r = await answer(lessonId, 'we-predict', almost);
    const view = actView(r.json.result.lesson, 'we-predict');
    check('part 5 worked example: one wrong placement is not passed and shows feedback for that one item only', r.ok && r.json.result.passed === false && view.result.feedback.length === 1 && view.result.feedback[0].item === last.id, JSON.stringify(view.result));
    check('part 5 worked example: still nothing of the answer anywhere', leaked(r.text).length === 0 && leaked(await wholePart()).length === 0);
    const wrong = await answer(lessonId, 'we-predict', wrongAnswer(act));
    check('part 5 worked example: an all-wrong prediction still reveals nothing', wrong.ok && wrong.json.result.passed === false && leaked(wrong.text).length === 0);
    r = await answer(lessonId, 'we-predict', correctAnswer(act));
    check('part 5 worked example: the passing response returns the worked answer', r.ok && r.json.result.passed === true && actView(r.json.result.lesson, 'we-predict').reveal === act.reveal);
    check('part 5 worked example: the reveal is not saved in progress.json', leaked(readText(PROGRESS)).length === 0);
  }

  // The whole Practice flow, in the project and home of the app that is running.
  async function practiceFlow(label, ctx, own) {
    const files = {};
    const walk = (dir, rel) => {
      for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
        if (rel === '' && ['.learning', 'part-5'].includes(e.name)) continue;
        const r = rel ? `${rel}/${e.name}` : e.name;
        if (e.isDirectory()) walk(path.join(dir, e.name), r); else files[r] = sha256(path.join(dir, e.name));
      }
    };
    walk(ctx.project, '');
    const snapshot = () => Object.fromEntries(Object.keys(files).map((rel) => [rel, exists(path.join(ctx.project, rel)) ? sha256(path.join(ctx.project, rel)) : null]));
    check(`${label}: the participant's own project holds files to protect`, Object.keys(files).length >= 3, Object.keys(files).join(','));

    let s = await getState();
    check(`${label}: the course lists its fourteen items in order`, JSON.stringify(s.course.map((c) => c.id)) === JSON.stringify(PART5_ORDER), JSON.stringify(s.course.map((c) => c.id)));
    const row = (await get('/api/state')).json.series.parts.find((p) => p.id === 'part-5');
    check(`${label}: the Series map row is a course, not coming soon`, row.kind === 'course' && row.total === 14, JSON.stringify(row));
    const early = await get('/api/state?step=audit-map');
    check(`${label}: a step further on is refused with the lock message`, early.status === 400 && early.code === 'step_locked' && early.message === LOCK_MESSAGE, `${early.status} ${early.code}`);
    await completeSimply('p5-mission');

    // The starting point and its evidence gate.
    await expectStepActive('audit-start');
    const start = (await p5Step('audit-start')).data;
    check(`${label}: nothing is chosen, the Practice task is labelled practice only and the project is untouched`, start.chosen === null && start.fixed === false && /practice only/i.test(start.practice_only) && !exists(path.join(ctx.project, 'part-5')), JSON.stringify(start.choices));
    const ownChoice = start.choices.find((c) => c.id === 'own');
    await own.expectRefusal(label, ownChoice);
    p4Refused(`${label}: the kept version is refused`, await p4Submit('audit-start', { action: 'choose', choice: 'own' }), 'evidence_refused', 'Nothing in your project was changed');
    check(`${label}: the refusal created and changed nothing`, !exists(path.join(ctx.project, 'part-5')) && !exists(path.join(ctx.project, 'audit-map.md')) && JSON.stringify(snapshot()) === JSON.stringify(files));
    p4Refused(`${label}: a choice that is not offered`, await p4Submit('audit-start', { action: 'choose', choice: 'maybe' }), 'bad_input');
    await p4Ok(`${label}: the Practice task`, 'audit-start', { action: 'choose', choice: 'practice' });
    const copied = ['prompt-v0.md', 'test-cases.md', P5_CHECKER(), 'iteration-log.md', 'audit-map.md', ...P4_RUNS.map((k) => `runs/run-${k}.txt`)];
    check(`${label}: the Practice files were copied into part-5\\practice, the five answers byte for byte`, copied.every((f) => exists(path.join(ctx.base, f))) && P4_RUNS.every((k) => sha256(path.join(ctx.base, 'runs', `run-${k}.txt`)) === sha256(path.join(KIT, 'part5', 'practice', `sample-run-${k}.txt`))));
    check(`${label}: the starter map is in the Practice folder and none was made in the participant's project`, readText(ctx.map) === STARTER && !exists(path.join(ctx.project, 'audit-map.md')));
    const results = readJson(path.join(ctx.base, 'results.json'));
    check(`${label}: Iteration 0 was scored once, 27 of 30`, results.overall.passes === 27 && results.overall.total === 30, JSON.stringify(results.overall));
    check(`${label}: the choice is saved as practice and none of the participant's files changed`, readJson(ctx.progress).parts['part-5'].start === 'practice' && JSON.stringify(snapshot()) === JSON.stringify(files));
    p4Refused(`${label}: the choice can still change before the cut, but a bad one is refused`, await p4Submit('audit-start', { action: 'choose', choice: 'own' }), 'evidence_refused');

    // The two lessons and the direction map.
    await completeSimply('p5-load-bearing');
    await completeSimply('p5-map-it');
    await expectStepActive('audit-map');
    await check_('audit-map');
    let map = await p5Step('audit-map');
    check(`${label}: a map with no directions does not finish the step and says what the file is`, map.status === 'active' && map.last_check.items.some((i) => !i.ok && /no directions yet/.test(i.detail)), JSON.stringify(map.last_check));
    fs.writeFileSync(ctx.map, MAP.replace('| 9 | End with one line on the plan for next week | no rule | gap: no rule checks the plan line |', '| 9 | End with one line on the plan for next week | | |'));
    await check_('audit-map');
    map = await p5Step('audit-map');
    check(`${label}: a row with neither a rule nor a reason is counted in words`, map.status === 'active' && map.last_check.items.some((i) => !i.ok && i.detail.includes('7 of 9 directions have a rule. One still needs a decision.')), JSON.stringify(map.last_check));
    const mapBefore = MAP;
    fs.writeFileSync(ctx.map, mapBefore);
    await check_('audit-map');
    map = await p5Step('audit-map');
    check(`${label}: a complete map finishes the step below 90%, with the exact share`, map.status === 'done' && /7 of 9 directions serve a rule \(77%\)/.test(map.data.share) && /does not meet the 90% mark/.test(map.data.share), JSON.stringify(map.data));
    check(`${label}: the app never edited the map`, readText(ctx.map) === mapBefore);
    check(`${label}: the cut stays on the participant's own start (not lean)`, readJson(ctx.progress).parts['part-5'].cut_on === 'own');

    await completeSimply('p5-cut-and-measure');
    await workedExample();
    await completeSimply('p5-worked-example');

    // The cut: a prediction first, one removed direction, five fresh answers, keep, and the log.
    await expectStepActive('audit-hypothesis');
    const dir = ctx.attempt(1);
    p4Refused(`${label}: the edit step is locked until a prediction is saved`, await p4Submit('audit-edit', { action: 'save', prompt: 'x' }), 'step_locked');
    p4Refused(`${label}: a blank prediction`, await p4Submit('audit-hypothesis', { action: 'save', text: '   ' }), 'hypothesis_blank');
    await p4Ok(`${label}: prediction`, 'audit-hypothesis', { action: 'save', text: HYPOTHESIS });
    check(`${label}: the prediction file holds the participant's words and the cut started from the Practice prompt, byte for byte`, readText(path.join(dir, 'hypothesis.md')).trim() === HYPOTHESIS && sha256(path.join(dir, 'prompt.md')) === sha256(ctx.startPrompt));
    const startText = readText(ctx.startPrompt);
    await p4Ok(`${label}: an unchanged prompt`, 'audit-edit', { action: 'save', prompt: startText });
    check(`${label}: an unchanged prompt does not finish the edit step`, (await status('audit-edit')) === 'active');
    const cutPrompt = `${lf(startText).replace(`${REDUNDANT}\n`, '').replace(/\s+$/, '')}\n<!-- stand-in answers: cut -->\n`;
    check(`${label}: the harness's edit really removed the repeated direction`, !cutPrompt.includes(REDUNDANT));
    await p4Ok(`${label}: the cut prompt`, 'audit-edit', { action: 'save', prompt: cutPrompt });
    check(`${label}: the edit step is done and the Practice prompt is untouched`, (await status('audit-edit')) === 'done' && sha256(ctx.startPrompt) === sha256(ctx.startPrompt) && lf(readText(ctx.startPrompt)) === lf(startText));
    const m0 = await p5Step('audit-measure');
    check(`${label}: the measure step shows the line to paste with no answer saved`, m0.cli.line === P4_MEASURE_LINE && m0.data.runs.every((r) => !r.done) && m0.data.can_score === false, JSON.stringify(m0.cli));
    p4Refused(`${label}: scoring without five answers`, await p4Submit('audit-measure', { action: 'score' }), 'answers_missing');
    await p4Collect(ctx, 'audit-measure', 1, 'cut');
    await p4Ok(`${label}: score`, 'audit-measure', { action: 'score' });
    const after = p4Counts(dir);
    const scored = await p5Step('audit-measure');
    const rules = scored.data.attempt.compare.rules.map((r) => [r.id, r.before && r.before.passes, r.after && r.after.passes]);
    check(`${label}: every rule's count equals an independent run, before and after`, JSON.stringify(rules.map((r) => [r[0], r[2]])) === JSON.stringify(after.map((c) => [c.id, c.passes])) && rules.every((r) => r[1] === r[2]), JSON.stringify(rules));
    check(`${label}: the score is 27 of 30 both times, so the cut is a simpler prompt with an unchanged score`, p4Total(after).passes === 27 && scored.data.attempt.notes.unchanged === true && /valid result/.test(scored.data.attempt.five_answers.next_step) && /A green score is not proof/.test(scored.data.attempt.five_answers.next_step), JSON.stringify(scored.data.attempt.five_answers));
    check(`${label}: the 95% target is not shown, because it is not a Part 5 gate`, !/95%/.test(scored.data.attempt.five_answers.text));
    check(`${label}: the measure step is done and no window is open`, scored.status === 'done' && (await getState()).terminal.running === false);

    const d0 = await p5Step('audit-decide');
    check(`${label}: no line to paste before the decision`, d0.cli === null && d0.data.can_decide === true);
    p4Refused(`${label}: opening the log window before a decision`, await post('/api/step/start', { step: 'audit-decide' }), 'not_decided');
    await p4Ok(`${label}: keep`, 'audit-decide', { action: 'decide', choice: 'keep' });
    const decided = await p5Step('audit-decide');
    const entry = readJson(ctx.progress).parts['part-5'].attempts[0].log_entry;
    check(`${label}: kept, not a gain, with the unchanged-score words`, decided.data.attempt.evidence.gain === false && decided.data.attempt.evidence.verdict === P5_AUDIT.round.evidence.unchanged, JSON.stringify(decided.data.attempt.evidence));
    const template = (L.PF ? P5_STEPS['audit-decide'].tracks.promptfoo : P5_STEPS['audit-decide']).line_template;
    const line = fmt(template, { n: 1, base: ctx.rel, log: ctx.logRel, model: L.MODEL, entry });
    check(`${label}: the line to paste names the cut's files, the model and the Practice log`, decided.cli.line === line, decided.cli.line);
    const was = sha256(ctx.log);
    await p4Session('audit-decide', `${label} log`, async (ev) => ev.filter((e) => e.event === 'approved').length >= 1 && sha256(ctx.log) !== was, line, ctx.project, { folderName: 'the project folder', ends: false });
    const logText = lf(readText(ctx.log));
    check(`${label}: the AI appended an Iteration ${entry} entry after Iteration 0, with the saved prediction word for word`, logText.startsWith(lf(readText(path.join(KIT, 'part5', 'practice', 'iteration-log.md'))).replace(/\s+$/, '')) && new RegExp(`^## Iteration ${entry}: `, 'm').test(logText) && logText.includes(`- Hypothesis: ${HYPOTHESIS}`), logText.slice(-300));
    const words = { change: 'Removed the repeated direction (harness).', result: 'Every rule kept its count (harness).', reasoning: 'The rules cannot see any loss (harness).' };
    p4ParticipantWrites(ctx.log, entry, 'kept', words);
    const logHash = sha256(ctx.log);
    await check_('audit-decide');
    check(`${label}: a log that matches the app's own count passes, the app left the log alone and the window closed`, (await status('audit-decide')) === 'done' && sha256(ctx.log) === logHash && (await getState()).terminal.running === false);
    check(`${label}: the participant's own log was never read or changed`, JSON.stringify(snapshot()) === JSON.stringify(files));

    // The package and its rerun from another folder.
    await completeSimply('p5-handoff');
    await expectStepActive('audit-package');
    check(`${label}: no package exists before Check my work`, !exists(ctx.package));
    const cutBefore = P4_RUNS.map((k) => sha256(path.join(dir, 'runs', `run-${k}.txt`))).concat(sha256(path.join(dir, 'prompt.md')));
    await check_('audit-package');
    const pkg = await p5Step('audit-package');
    check(`${label}: the package was built from the kept cut and the step is done`, pkg.status === 'done' && exists(path.join(ctx.package, 'HOW-TO-RUN.txt')) && lf(readText(path.join(ctx.package, 'prompt.md'))) === lf(cutPrompt) && !readText(path.join(ctx.package, 'prompt.md')).includes(REDUNDANT), JSON.stringify(pkg.last_check));
    check(`${label}: the package holds the check, the map, the log and the five answers`, [P5_CHECKER(), 'test-cases.md', 'audit-map.md', 'iteration-log.md', ...P4_RUNS.map((k) => `runs/run-${k}.txt`)].every((f) => exists(path.join(ctx.package, f))));
    check(`${label}: the Practice package says it is practice only and cannot be submitted`, /cannot be submitted/.test(readText(path.join(ctx.package, 'HOW-TO-RUN.txt'))) && pkg.data.practice_only === true);
    check(`${label}: nothing original changed while the package was built`, JSON.stringify(P4_RUNS.map((k) => sha256(path.join(dir, 'runs', `run-${k}.txt`))).concat(sha256(path.join(dir, 'prompt.md')))) === JSON.stringify(cutBefore));

    const tmpBefore = fs.readdirSync(os.tmpdir()).filter((n) => n.startsWith('ec5-'));
    await expectStepActive('audit-handoff');
    await check_('audit-handoff');
    const handoff = await p5Step('audit-handoff');
    check(`${label}: the package reproduced the log from another folder and the audit is complete`, handoff.status === 'done' && handoff.data.outcome.complete === true && /results match your log/.test(handoff.data.rerun), JSON.stringify(handoff.last_check));
    check(`${label}: the two results are separate: complete, and the criterion is not met at 7 of 9`, handoff.data.outcome.meets === false && /Does not meet the criterion/.test(handoff.data.outcome.meets_text) && /two separate results/.test(handoff.data.outcome.separate_text), JSON.stringify(handoff.data.outcome));
    check(`${label}: the temporary folder of the rerun was removed`, fs.readdirSync(os.tmpdir()).filter((n) => n.startsWith('ec5-')).length === tmpBefore.length);
    const saved = readJson(ctx.progress).parts['part-5'];
    check(`${label}: the saved rerun holds counts and a hash only`, saved.rerun && saved.rerun.ok === true && saved.rerun.matches === true && /^[0-9a-f]{64}$/.test(saved.rerun.package_hash) && /^[0-9a-f]{64}$/.test(saved.package_hash), JSON.stringify(saved.rerun));
    const progressText = readText(ctx.progress);
    const needles = [HYPOTHESIS, cutPrompt, ...Object.values(words), MAP].flatMap((s) => (s.length >= 25 && !s.includes('\n') ? [s] : s.split(/\r?\n/).map((l) => l.trim()).filter((l) => l.length >= 25)));
    check(`${label}: progress.json holds no prediction, prompt, map or log text`, !needles.find((n) => progressText.includes(n) || progressText.includes(JSON.stringify(n).slice(1, -1))));
    check(`${label}: each saved cut holds ids, hashes, counts and a decision only`, saved.attempts.every((a) => Object.keys(a).sort().join() === 'decision,hashes,hypothesis_hash,known_good,log_entry,model,n,parent,results'), JSON.stringify(saved.attempts.map((a) => Object.keys(a))));
    check(`${label}: progress.json holds no map or prompt text and the Part 5 block has the documented keys`, !readText(ctx.progress).includes('Repeats the first direction') && ['attempts', 'start', 'origin', 'map_hash', 'package_hash', 'rerun', 'cut_on'].every((k) => k in saved), Object.keys(saved).join(','));
    const final = (await get('/api/state')).json.series.parts.find((p) => p.id === 'part-5');
    check(`${label}: the Part now shows 14 of 14 done`, final.state === 'done' && final.done === 14, JSON.stringify(final));
    check(`${label}: no violations`, state.violations.length === 0, state.violations.join(' | '));
  }

  const P5_CHECKER = () => (L.PF ? 'promptfooconfig.yaml' : 'check.py');

  // ---- the main stand-in app, after Part 4 ------------------------------------------------------------------------
  async function stagePart5() {
    requireStandIn();
    const progress = exists(PROGRESS) ? readJson(PROGRESS) : null;
    const part4 = progress && progress.parts && progress.parts['part-4'];
    if (!state.port || !L.pidAlive(state.serverPid) || !part4 || !part4.attempts || part4.attempts.length < 2) {
      const error = new Error('part5 needs the earlier stages first, with the app running: run-all.js runs them all, and part5 follows part4-practice');
      error.stack = undefined;
      throw error;
    }
    h.setActivePart('part-5');
    try {
      const ctx = p5Ctx(PROJECT, HOME);
      await practiceFlow('part 5', ctx, {
        expectRefusal: (label, choice) => {
          const kept = [...part4.attempts].reverse().find((a) => a.decision === 'kept');
          check(`${label}: Part 4's kept version is unavailable with the plain reason the app names (its set of rules changed in round 3)`, kept && choice.available === false && choice.reason.includes(P5_AUDIT.start.reasons.coverage_changed) && choice.reason.includes(P5_AUDIT.start.never_repairs), JSON.stringify(choice));
        },
      });
    } finally {
      h.setActivePart(null);
    }
    endStage('part5');
  }

  // ---- a second app whose Part 4 was never done -------------------------------------------------------------------
  async function stagePart5Practice() {
    requireStandIn();
    const home = path.join(PART5_TMP, 'home');
    const project = path.join(PART5_TMP, 'project');
    unlinkPf(home);
    fs.rmSync(PART5_TMP, { recursive: true, force: true });
    fs.mkdirSync(home, { recursive: true });
    fs.copyFileSync(path.join(HOME, 'preflight.json'), path.join(home, 'preflight.json'));
    if (L.PF) linkPf(home);
    const app = await spawnApp(home, { keepLocked: true, log: 'server-part5.out' });
    h.setTarget({ port: app.port, token: app.token });
    h.setActivePart('part-5');
    try {
      const locked = await viewLesson('p5-mission');
      check('part 5 practice: before demo access, with Parts 1 to 4 untouched, Part 5 is refused with the lock message', locked.status === 400 && locked.code === 'lesson_locked' && locked.message === LOCK_MESSAGE, `${locked.status} ${locked.code}`);
      await L.unlockDemo(app.port, app.token);
      const setup = await post('/api/setup', { project_path: project, cli_command: L.CLI_COMMAND, starter: 'northwind' });
      must('part 5 practice: the second app set up its project', setup.ok, setup.text.slice(0, 200));
      fs.writeFileSync(path.join(project, 'iteration-log.md'), 'My own notes, not a log. Nothing here starts with an iteration heading.\n');
      await practiceFlow('part 5 practice', p5Ctx(project, home), {
        expectRefusal: async (label, choice) => {
          check(`${label}: with Part 4 unfinished the kept version is unavailable, with its reason`, choice.available === false && choice.reason.includes(P5_AUDIT.start.reasons.no_baseline), JSON.stringify(choice));
        },
      });
    } finally {
      h.setActivePart(null);
      h.setTarget(null);
      try { execFileSync('taskkill', ['/PID', String(app.pid), '/T', '/F'], { stdio: 'ignore' }); } catch { /* gone */ }
      await sleep(500);
      unlinkPf(home);
      fs.rmSync(PART5_TMP, { recursive: true, force: true });
      try { fs.unlinkSync(path.join(L.WORK, 'server-part5.out')); } catch { /* absent */ }
    }
    check('part 5 practice: the temp folder is removed', !exists(PART5_TMP));
    endStage('part5-practice');
  }

  return { part5: stagePart5, 'part5-practice': stagePart5Practice };
};
