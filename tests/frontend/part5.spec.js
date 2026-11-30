// Part 5's steps in the interface, tested against the real app (real_server.py). The Part 5 steps reuse Part 4's panels
// through the step-id registration in attempt-steps.js, and the map, package and handoff steps use the generic step page.
// A test sets up where the participant is through the app's own API (Practice task path, Script track) and writes the
// files the AI would write straight into the project folder, as the Python tests do. Every step is opened and the page
// fails on a console error, a missing key or an external request.
const { test: base, expect } = require('./.tmp/node_modules/@playwright/test');
const fs = require('fs');
const path = require('path');

const TOKEN = 'dev-token';
const PORT = Number(process.env.PART1_TEST_PORT) || 38927;
const CONTROL = `http://127.0.0.1:${PORT + 1}`;
const ROOT = path.join(__dirname, '..', '..');
const CONTENT = path.join(ROOT, 'app', 'eval_coach', 'content');
const CSP_WORDS = /content security policy|refused to|csp/i;

const readJson = (file) => JSON.parse(fs.readFileSync(path.join(CONTENT, file), 'utf8'));
const LESSONS = Object.fromEntries(readJson('part-5-lessons.json').lessons.map((l) => [l.id, l]));
const STEPS = readJson('part-5-steps.json').steps;
const COURSE_IDS = readJson('series.json').parts.find((p) => p.id === 'part-5').ui.course_groups.flatMap((g) => g.items);
const afterRun = (n) => fs.readFileSync(path.join(ROOT, 'tests', 'golden', 'part5-worked', 'after', `run-${n}.txt`), 'utf8');
const MAP = [
  '| # | Direction | Rule | Reason |',
  '| --- | --- | --- | --- |',
  '| 1 | Turn my rough notes into an end-of-week update | C6 | |',
  '| 2 | Read the rough notes carefully before you start | no rule | Repeats the first direction |',
  '| 3 | Send it as a Teams message, not an email | C4 | |',
  '| 4 | Keep it under 150 words | C1 | |',
  '| 5 | Group the work by client, not by day | C2 | |',
  '| 6 | Call out the blocker with a Blocker: label | C3 | |',
  '| 7 | Say what I need with a Need: label | C3 | |',
  '| 8 | Keep the tone factual, not self-promotional | C5 | |',
  '| 9 | End with one line on the plan for next week | no rule | gap: no rule checks the plan line |',
  '',
].join('\n');

const test = base.extend({
  guarded: [
    async ({ page }, use) => {
      const problems = [];
      page.on('console', (msg) => {
        if (CSP_WORDS.test(msg.text()) || msg.type() === 'error') problems.push(`console: ${msg.text()}`);
      });
      page.on('pageerror', (err) => problems.push(`pageerror: ${err.message}`));
      page.on('request', (req) => {
        const url = new URL(req.url());
        if (url.protocol !== 'data:' && url.host !== `127.0.0.1:${PORT}`) problems.push(`external request: ${req.url()}`);
      });
      await use(problems);
      expect(problems, problems.join('\n')).toEqual([]);
    },
    { auto: true },
  ],
});

const headers = { 'X-Eval-Token': TOKEN };

async function control(request, data) {
  const res = await request.post(`${CONTROL}/control/reset`, { data });
  expect(res.ok()).toBeTruthy();
}

async function getState(request, query) {
  const res = await request.get(`/api/state${query || ''}`, { headers });
  expect(res.ok()).toBeTruthy();
  return res.json();
}

async function post(request, route, data) {
  const res = await request.post(route, { headers, data });
  const body = await res.json();
  expect(body.ok, JSON.stringify(body.error || body).slice(0, 300)).toBe(true);
}

const submit = (request, step, data) => post(request, '/api/step/submit', { step, data });
const check = (request, step) => post(request, '/api/step/check', { step });
const stepView = async (request, id) => (await getState(request, `?part=part-5&step=${id}`)).step;
const projectOf = async (request) => (await getState(request)).setup.project_path;

function lessonAnswer(activity) {
  if (activity.type === 'choice') return { option: activity.options.find((o) => o.correct).id };
  if (activity.type === 'order') return { order: activity.items.map((i) => i.id) };
  if (activity.type === 'sort') return { placements: Object.fromEntries(activity.items.map((i) => [i.id, i.bucket])) };
  return { text: Array(activity.min_words).fill('thinking').join(' ') };
}

async function finishLesson(request, id) {
  for (const activity of LESSONS[id].activities) {
    await post(request, '/api/lesson/answer', { lesson: id, activity: activity.id, answer: lessonAnswer(activity) });
  }
  await post(request, '/api/lesson/complete', { lesson: id });
}

// Finishes the Part 5 lessons before `target` one at a time, as each one opens. The steps between them are the caller's.
async function lessonsBefore(request, target) {
  for (;;) {
    const { course } = await getState(request, '?part=part-5');
    let next = null;
    for (const item of course) {
      if (item.id === target) break;
      if (item.kind === 'lesson' && item.status !== 'done') {
        next = item;
        break;
      }
    }
    if (!next || next.status === 'locked') return;
    await finishLesson(request, next.id);
  }
}

const cutDir = (project) => path.join(project, 'part-5', 'practice', 'attempts', '1');
const practiceLog = (project) => path.join(project, 'part-5', 'practice', 'iteration-log.md');

async function reach(request, target) {
  await lessonsBefore(request, target);
  const project = await projectOf(request);
  const done = async (id) => (await stepView(request, id)).status === 'done';
  if (target === 'audit-start') return;
  if (!(await done('audit-start'))) await submit(request, 'audit-start', { action: 'choose', choice: 'practice' });
  if (target === 'audit-map') return lessonsBefore(request, target);
  await lessonsBefore(request, 'audit-map');
  fs.writeFileSync(path.join(project, 'part-5', 'practice', 'audit-map.md'), MAP, 'utf8');
  if (!(await done('audit-map'))) await check(request, 'audit-map');
  if (target === 'audit-hypothesis') return lessonsBefore(request, target);
  await lessonsBefore(request, 'audit-hypothesis');
  if (!(await done('audit-hypothesis'))) await submit(request, 'audit-hypothesis', { action: 'save', text: 'No rule should change.' });
  if (target === 'audit-edit') return;
  if (!(await done('audit-edit'))) {
    const prompt = fs.readFileSync(path.join(cutDir(project), 'prompt.md'), 'utf8');
    await submit(request, 'audit-edit', { action: 'save', prompt: prompt.replace(/- Read the rough notes carefully before you start\.\r?\n/, '') });
  }
  if (target === 'audit-measure') return;
  fs.mkdirSync(path.join(cutDir(project), 'runs'), { recursive: true });
  for (let k = 1; k <= 5; k += 1) fs.writeFileSync(path.join(cutDir(project), 'runs', `run-${k}.txt`), afterRun(k), 'utf8');
  if (!(await done('audit-measure'))) await submit(request, 'audit-measure', { action: 'score' });
  if (target === 'audit-decide') return;
  const decide = await stepView(request, 'audit-decide');
  if (decide.data.decision === 'pending') await submit(request, 'audit-decide', { action: 'decide', choice: 'keep' });
  if (!(await done('audit-decide'))) {
    const attempt = (await stepView(request, 'audit-decide')).data.attempt;
    fs.appendFileSync(practiceLog(project), logEntry(attempt, 1, 'kept', attempt.hypothesis), 'utf8');
    await check(request, 'audit-decide');
  }
  if (target === 'audit-package') {
    await lessonsBefore(request, 'audit-package');
    return;
  }
  await lessonsBefore(request, 'audit-package');
  await check(request, 'audit-package');
  await lessonsBefore(request, 'audit-handoff');
}

function logEntry(attempt, n, decision, hypothesis) {
  const rows = attempt.compare.rules.map((rule) => {
    const cell = rule.after;
    return `| ${rule.id} ${rule.name} | ${cell.passes}/${cell.checked} | ${Math.round((100 * cell.passes) / cell.checked)}% |  |`;
  });
  return [
    '',
    `## Iteration ${attempt.log_entry}: cut`,
    '- Date: 2026-11-27',
    '- Prompt: prompt.md',
    '- Model: sonnet',
    '- Runs: 5',
    `- Overall: ${attempt.compare.after.passes} / ${attempt.compare.after.total}`,
    '- Not checked: 0',
    `- Decision: ${decision}`,
    `- Hypothesis: ${hypothesis}`,
    '',
    '| Criterion | Passed | Rate | Notes |',
    '| --- | --- | --- | --- |',
    ...rows,
    '',
    '- Change: removed one direction',
    '- Result: counted',
    '- Reasoning: nothing was lost',
    '',
  ].join('\n');
}

async function openPart5(page, request, demo) {
  await control(request, { scenario: 'ready', demo });
  await page.goto(`/?t=${TOKEN}`);
  await expect(page.locator('#step-heading')).toHaveText('Evaluated systems');
}

async function openStep(page, id) {
  await page.locator('#series-open-part-5').click();
  const title = STEPS[id].title;
  const current = page.locator('#step-heading');
  if ((await current.textContent()) !== title) await page.locator('.course-item', { hasText: title }).first().click();
  await expect(current).toHaveText(title);
}

test.describe('the Series row', () => {
  test('Part 5 is a course with a state, a count and an open control, and no Part is coming soon', async ({ page, request }) => {
    await openPart5(page, request, true);
    const row = page.locator('#series-part-5');
    await expect(row).toHaveClass(/k-course/);
    await expect(row).not.toContainText('Coming soon');
    await expect(page.locator('.series-row.k-soon')).toHaveCount(0);
    await expect(row.locator('.series-state')).toHaveText('Not started');
    await expect(row.locator('.series-action')).toHaveText('Start');
    await finishLesson(request, 'p5-mission');
    await page.reload();
    await expect(row.locator('.series-state')).toHaveText('In progress');
    await expect(row.locator('.series-count')).toHaveText(`1 of ${COURSE_IDS.length} done`);
    await expect(row.locator('.series-action')).toHaveText('Continue');
    await expect(page.locator('#series-part-6')).toContainText('Live meeting');
  });

  test('Part 5 stays locked until Part 4 is done or skipped', async ({ page, request }) => {
    await openPart5(page, request, false);
    await expect(page.locator('#series-open-part-5')).toHaveAttribute('aria-disabled', 'true');
    for (const part of ['part-1', 'part-2', 'part-3', 'part-4']) await post(request, '/api/part/skip', { part, confirm: true });
    await page.reload();
    await expect(page.locator('#series-open-part-5')).not.toHaveAttribute('aria-disabled', 'true');
  });
});

test.describe('every Part 5 step opens', () => {
  const PANELS = {
    'audit-start': '#p4-start-choices',
    'audit-hypothesis': '#p4-hypothesis',
    'audit-edit': '#p4-prompt',
    'audit-measure': '#p4-score',
    'audit-decide': '#p4-pending-note, #p4-decision-note',
  };

  for (const id of Object.keys(STEPS)) {
    test(`${id} shows its goal, its instructions and ${PANELS[id] ? 'the existing panel' : 'the generic page'}`, async ({ page, request }) => {
      await openPart5(page, request, true);
      await reach(request, id);
      await page.reload();
      await openStep(page, id);
      await expect(page.locator('#step-heading')).toHaveText(STEPS[id].title);
      await expect(page.locator('body')).toContainText(STEPS[id].goal);
      if (PANELS[id]) {
        await expect(page.locator(PANELS[id])).toHaveCount(1);
      } else {
        await expect(page.locator('#check-work')).toHaveCount(1);
      }
    });
  }

  test('the handoff step reports two separate results after the package is checked', async ({ page, request }) => {
    await openPart5(page, request, true);
    await reach(request, 'audit-handoff');
    await page.reload();
    await openStep(page, 'audit-handoff');
    await page.locator('#check-work').click();
    await expect(page.locator('body')).toContainText('The audit is complete');
    expect((await stepView(request, 'audit-handoff')).status).toBe('done');
    // Part 6 is a live meeting: only Return shows, with one plain line.
    await expect(page.locator('#part-end-return')).toHaveText('Return to Series Map');
    await expect(page.locator('#part-end-start')).toHaveCount(0);
    await expect(page.locator('#part-end-line')).toHaveText('Part 6 is a live meeting, so there is nothing to open next.');
  });
});
