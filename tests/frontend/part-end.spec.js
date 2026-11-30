// The end of a Part in the interface (change end-of-part-navigation), tested against the real app (real_server.py):
// the two next actions on the last required page and on the closing page, and the cases where only Return shows.
const { test: base, expect } = require('./.tmp/node_modules/@playwright/test');

const TOKEN = 'dev-token';
const PORT = Number(process.env.PART1_TEST_PORT) || 38927;
const CONTROL = `http://127.0.0.1:${PORT + 1}`;
const CSP_WORDS = /content security policy|refused to|csp/i;
const LIVE_LINE = 'Part 6 is a live meeting, so there is nothing to open next.';

const test = base.extend({
  guarded: [
    async ({ page }, use) => {
      const problems = [];
      page.on('console', (msg) => {
        if (CSP_WORDS.test(msg.text())) problems.push(`console: ${msg.text()}`);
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

async function control(request, route, data) {
  const res = await request.post(`${CONTROL}${route}`, { data: data || {} });
  expect(res.ok()).toBeTruthy();
}

async function openMap(page, request, body) {
  await control(request, '/control/reset', { scenario: 'ready', ...body });
  await page.goto(`/?t=${TOKEN}`);
  await expect(page.locator('#step-heading')).toHaveText('Evaluated systems');
}

async function finishPart1(page) {
  await page.locator('#own-before').fill('Write my weekly report.');
  await page.locator('#own-after').fill('Role: analyst\nTask: write my weekly report');
  await page.locator('#own-labels').fill('RTCC');
  await page.locator('#part-save').click();
  await expect(page.locator('#part-save-status')).toHaveText('Your work is saved.');
}

// Opens Part 2 on its last step and passes it, so Part 2 is Done.
async function finishPart2(page) {
  await page.locator('#series-open-part-2').click();
  await expect(page.locator('#step-heading')).toHaveText('Compare with an example');
  const ids = await page.locator('.ref-card').evaluateAll((els) => els.map((e) => e.id.replace('ref-', '')));
  for (const id of ids) await page.locator(`#ref-${id}-choices label.radio-card`).nth(0).click();
  await page.locator('#check-work').click();
  await expect(page.locator('.check-head')).toContainText('Passed');
}

const focusedId = (page) => page.evaluate(() => document.activeElement && document.activeElement.id);

// Rewrites the state the page is told about (in a state read or in the answer to an action), so a case the real
// course cannot reach on its own can be shown. The terminal stream is left alone.
async function patchState(page, change) {
  await page.route(
    (url) => url.pathname.startsWith('/api/') && !url.pathname.startsWith('/api/terminal/stream'),
    async (route) => {
      const response = await route.fetch();
      let json;
      try {
        json = await response.json();
      } catch {
        await route.fulfill({ response });
        return;
      }
      const state = json && json.state ? json.state : json;
      if (state && state.series) change(state);
      await route.fulfill({ response, json });
    },
  );
}

async function patchNextPart(page, changes) {
  await patchState(page, (state) => {
    const at = state.series.parts.findIndex((p) => p.state === 'done');
    if (at >= 0) Object.assign(state.series.parts[at + 1], changes);
  });
}

test('the last step of Part 1 offers Start Part 2 and Return, with Start again set apart after them', async ({ page, request }) => {
  await openMap(page, request, { part1_reach: 'own' });
  await page.locator('#series-open-part-1').click();
  await expect(page.locator('#step-heading')).toHaveText('Use it on your own work');
  await expect(page.locator('#part-end')).toHaveCount(0);
  await finishPart1(page);

  const start = page.locator('#part-end-start');
  await expect(start).toHaveText('Start Part 2: Defining evaluation criteria');
  await expect(start).toHaveClass(/btn-primary/);
  await expect(page.locator('#part-end-return')).toHaveText('Return to Series Map');
  await expect(page.locator('#part-end-line')).toHaveCount(0);
  const restart = page.locator('#step-restart');
  await expect(restart).toHaveClass(/btn-quiet/);
  await expect(restart).not.toHaveClass(/btn-primary/);
  const order = await page.evaluate(() => {
    const a = document.querySelector('#part-end');
    const b = document.querySelector('#step-restart');
    return a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? 'after' : 'before';
  });
  expect(order).toBe('after');
});

test('Return shows the map with progress unchanged, and Start opens Part 2; keyboard focus lands on the heading', async ({ page, request }) => {
  await openMap(page, request, { part1_reach: 'own' });
  await page.locator('#series-open-part-1').click();
  await finishPart1(page);

  await page.locator('#part-end-return').focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('#series-list')).toBeVisible();
  await expect.poll(() => focusedId(page)).toBe('step-heading');
  await expect(page.locator('#series-part-1')).toContainText('Done');
  await expect(page.locator('#series-part-1 .series-count')).toHaveText('9 of 9 done');

  await page.locator('#series-open-part-1').click();
  await expect(page.locator('#step-heading')).toHaveText('You have finished Part 1');
  await expect(page.locator('#part-end-start')).toHaveText('Start Part 2: Defining evaluation criteria');
  await page.locator('#part-end-start').focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('#series-list')).toHaveCount(0);
  await expect(page.locator('.brand-sub')).toHaveText('Part 2 · Defining evaluation criteria');
  await expect(page.locator('#step-heading')).toHaveText('Your mission');
  await expect.poll(() => focusedId(page)).toBe('step-heading');
});

test('with demo access on, Part 2 can be finished before Part 1 and its end still offers Start Part 3', async ({ page, request }) => {
  await openMap(page, request, { part1_reach: 'own', reach2: 'reference' });
  await finishPart2(page);
  await expect(page.locator('#part-end-start')).toHaveText('Start Part 3: Running evals and baseline');
  await expect(page.locator('#part-end-return')).toBeVisible();
  await page.locator('#part-end-start').click();
  await expect(page.locator('.brand-sub')).toHaveText('Part 3 · Running evals and baseline');
  await expect.poll(() => focusedId(page)).toBe('step-heading');
});

test('the end of a Part whose next Part is locked offers only Return and opens nothing', async ({ page, request }) => {
  await openMap(page, request, { part1_reach: 'own', reach2: 'reference' });
  await patchNextPart(page, { state: 'locked' });
  await finishPart2(page);
  await expect(page.locator('#part-end-return')).toBeVisible();
  await expect(page.locator('#part-end-start')).toHaveCount(0);
  await expect(page.locator('#part-end-line')).toHaveCount(0);
});

test('Part 3 has its own closing page with the same two actions', async ({ page, request }) => {
  await openMap(page, request, { part1_reach: 'own', reach2: 'reference' });
  await patchState(page, (state) => {
    const part = state.series.parts[2];
    if (state.course && state.course_text && String(state.course_text.brand_sub).startsWith('Part 3')) {
      state.course = state.course.map((item) => ({ ...item, status: 'done' }));
      state.step = null;
      state.current_step = null;
      state.current_item = null;
      part.state = 'done';
    }
  });
  await page.locator('#series-open-part-3').click();
  await expect(page.locator('#step-heading')).toHaveText('You have finished Part 3');
  await expect(page.locator('#part-end-start')).toHaveText('Start Part 4: Iterating with evaluation-driven development');
  await expect(page.locator('#part-end-return')).toHaveText('Return to Series Map');
  await expect(page.locator('.finished-page')).toContainText('baseline score');
});

test('a Part followed by a live meeting offers only Return and one plain line', async ({ page, request }) => {
  await openMap(page, request, { part1_reach: 'own', reach2: 'reference' });
  await patchState(page, (state) => {
    const parts = state.series.parts;
    const at = parts.findIndex((p) => p.state === 'done');
    // Part 2 stands in for Part 5 here: the Part after it is shown as the live meeting.
    if (at >= 0) parts[at + 1] = { n: 6, id: 'part-6', title: 'Your own task', kind: 'live', outcome: parts[at + 1].outcome };
  });
  await finishPart2(page);
  await expect(page.locator('#part-end-return')).toBeVisible();
  await expect(page.locator('#part-end-start')).toHaveCount(0);
  await expect(page.locator('#part-end-line')).toHaveText(LIVE_LINE);
});
