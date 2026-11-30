// Shared form and display helpers used by the step views.

import { h } from './dom.js';

export const VERDICTS = { P: 'PASS', F: 'FAIL', NC: 'NOT CHECKED' };

// The optional live-mode step, while it is on offer (promptfoo track, after the baseline step).
export function optionalLive(state) {
  return ((state && state.optional_steps) || []).find((i) => i.id === 'live' && i.status === 'optional') || null;
}

export function verdictTag(v) {
  const label = VERDICTS[v];
  if (!label) return h('span', { class: 'verdict v-none' }, 'none');
  return h('span', { class: `verdict v-${v}` }, label);
}

// ---- locked items ---------------------------------------------------------
// A locked lesson, step or Part is greyed, shows a lock icon and the word "Locked", and cannot be opened. The control
// stays focusable (aria-disabled), so the tooltip text can be read on keyboard focus as well as on hover.

export function lockTipId(kind, id) {
  return `lock-tip-${kind}-${id}`;
}

// The lock icon: drawn by the stylesheet, with its own accessible name.
export function lockIcon(ctx) {
  return h('span', { class: 'lock-icon', role: 'img', 'aria-label': ctx.text.locked_icon_label });
}

// The tooltip text, a sibling of the locked control. Shown on hover and keyboard focus by the stylesheet.
export function lockTip(ctx, tipId) {
  return h('span', { class: 'lock-tip', id: tipId, role: 'tooltip' }, ctx.text.locked_tip);
}

// The props that make a button a locked one: not activatable, still focusable, described by the tooltip.
export function lockedProps(ctx, tipId) {
  return {
    'aria-disabled': 'true',
    'aria-describedby': tipId,
    title: ctx.text.locked_tip,
    onClick: (event) => event.preventDefault(),
  };
}

// ---- the end of a Part ------------------------------------------------------
// Once a Part is Done, its last required page and its closing page offer the way back to the Series map and the way
// into the next Part. Everything comes from the series state the page already has, so demo access and locks are the
// server's own.

function endWords(template, vars) {
  return String(template || '').replace(/\{(\w+)\}/g, (m, k) => (vars[k] !== undefined ? vars[k] : m));
}

// True when the viewed course item is the last required one of a Part that is Done.
export function isPartEndItem(ctx, kind, id) {
  const { state } = ctx;
  const parts = state && state.series ? state.series.parts : null;
  const part = parts ? parts.find((p) => p.id === ctx.partId) : null;
  if (!part || part.state !== 'done') return false;
  const last = (state.course || [])[(state.course || []).length - 1];
  return Boolean(last && last.kind === kind && last.id === id);
}

export function renderPartEnd(ctx) {
  const series = ctx.state && ctx.state.series;
  if (!series) return null;
  const at = series.parts.findIndex((p) => p.id === ctx.partId);
  if (at < 0 || series.parts[at].state !== 'done') return null;
  const words = series.ui;
  const next = series.parts[at + 1] || null;
  const startable = Boolean(next && next.kind === 'course' && next.state && next.state !== 'locked');
  let line = null;
  if (next && !next.state && next.kind === 'live') line = endWords(words.end_live, { n: next.n, title: next.title });
  else if (next && !next.state && next.kind !== 'course') line = endWords(words.end_soon, { n: next.n, title: next.title });
  return h(
    'div',
    { class: 'part-end', id: 'part-end', key: 'part-end' },
    h(
      'div',
      { class: 'row' },
      startable
        ? actionButton(ctx, {
            label: endWords(words.end_start, { n: next.n, title: next.title }),
            id: 'part-end-start',
            kind: 'primary',
            onClick: () => ctx.actions.openPart(next.id),
          })
        : null,
      actionButton(ctx, { label: words.end_return, id: 'part-end-return', onClick: () => ctx.actions.backToSeries() }),
    ),
    line ? h('p', { class: 'hint', id: 'part-end-line' }, line) : null,
  );
}

// A button that stays focusable while busy or unavailable (aria-disabled), so
// keyboard users do not lose their place when its state changes.
export function actionButton(ctx, { label, busyKey, busyLabel, onClick, kind, disabled, id }) {
  const busy = Boolean(busyKey && ctx.busy(busyKey));
  const off = busy || Boolean(disabled);
  return h(
    'button',
    {
      type: 'button',
      id,
      class: `btn${kind ? ` btn-${kind}` : ''}`,
      'aria-disabled': off ? 'true' : null,
      'aria-busy': busy ? 'true' : null,
      onClick: () => {
        if (!off) onClick();
      },
    },
    busy ? busyLabel || 'Working…' : label,
  );
}

// The Sonnet / Haiku choice in the head of every AI window. One stored value, so every view shows the same one.
// It is hidden when the chosen AI has no model options, and a change applies the next time the AI starts.
export function modelToggle(ctx) {
  const model = ctx.state.ai_model;
  if (!model || !model.available) return null;
  const chosen = ctx.local('model-choice') || model.preference;
  return h(
    'div',
    { class: 'term-model', key: 'model', role: 'radiogroup', 'aria-label': model.text.toggle_label },
    h('span', { class: 'hint', 'aria-hidden': 'true' }, model.text.toggle_label),
    h(
      'div',
      { class: 'seg' },
      model.options.map((option) =>
        h(
          'label',
          { class: 'seg-opt', key: option.id },
          h('input', {
            type: 'radio',
            name: 'ai-model',
            value: option.id,
            checked: chosen === option.id,
            'aria-describedby': 'ai-model-note',
            onChange: () => ctx.actions.setModel(option.id),
          }),
          h('span', null, option.label),
        ),
      ),
    ),
    h('span', { class: 'hint', id: 'ai-model-note' }, model.text.applies_next),
  );
}

export function textField(ctx, opts) {
  const { id, label, hint, draftKey, value, saveStep, multiline, rows, disabled, placeholder, mono } = opts;
  const current = ctx.draft(draftKey, value === null || value === undefined ? '' : value);
  const props = {
    id,
    disabled,
    placeholder,
    value: current,
    class: mono ? 'input mono' : 'input',
    'aria-describedby': hint ? `${id}-hint` : null,
    autocomplete: 'off',
    spellcheck: mono ? 'false' : null,
    onInput: (e) => {
      ctx.setDraft(draftKey, e.target.value);
      if (saveStep) ctx.queueSave(saveStep);
      ctx.rerender();
    },
    onBlur: saveStep ? () => ctx.flushSave(saveStep) : null,
  };
  const control = multiline ? h('textarea', { ...props, rows: rows || 3 }) : h('input', { ...props, type: 'text' });
  return h(
    'div',
    { class: 'field', key: `field-${id}` },
    h('label', { for: id, class: 'field-label' }, label),
    hint ? h('p', { class: 'hint', id: `${id}-hint` }, hint) : null,
    control,
  );
}

export function section(key, title, ...children) {
  return h('section', { key, class: 'block' }, title ? h('h2', null, title) : null, ...children);
}

export function runSummary(rows) {
  const count = { P: 0, F: 0, NC: 0 };
  for (const row of rows || []) if (count[row.verdict] !== undefined) count[row.verdict] += 1;
  return `${count.P} PASS, ${count.F} FAIL, ${count.NC} NOT CHECKED`;
}

export function runErrorBox(result) {
  if (!result || result.ok) return null;
  return h(
    'div',
    { class: 'callout callout-bad', key: 'run-error' },
    h('strong', null, 'The checker could not finish. '),
    result.error || 'It stopped with an unexpected error.',
    result.exit_code !== null && result.exit_code !== undefined ? ` (exit code ${result.exit_code})` : null,
  );
}

export function rawOutput(result) {
  if (!result || !result.raw) return null;
  return h(
    'details',
    { class: 'raw', key: 'raw' },
    h('summary', null, 'Show the checker’s full text output'),
    h('pre', { class: 'mono-block' }, result.raw),
  );
}

export function resultTables(result) {
  if (!result) return null;
  const { files } = result;
  return h(
    'div',
    { class: 'results', key: 'results' },
    runErrorBox(result),
    result.ok && result.exit_code === 1
      ? h('p', { class: 'hint' }, 'Exit code 1 is normal. It only means at least one check failed.')
      : result.ok && result.exit_code
        ? h('p', { class: 'hint' }, 'A non-zero exit code is normal here. It only means at least one check failed.')
        : null,
    (files || []).map((f) =>
      h(
        'div',
        { class: 'result-file', key: `file-${f.file}` },
        h('h3', null, f.file),
        h('p', { class: 'hint' }, runSummary(f.rows)),
        h(
          'div',
          { class: 'table-scroll' },
          h(
            'table',
            { class: 'grid' },
            h(
              'thead',
              null,
              h('tr', null, h('th', { scope: 'col' }, 'Criterion'), h('th', { scope: 'col' }, 'Result'), h('th', { scope: 'col' }, 'What the checker said')),
            ),
            h(
              'tbody',
              null,
              (f.rows || []).map((r) =>
                h(
                  'tr',
                  { key: r.id },
                  h('td', null, h('span', { class: 'crit-id' }, r.id), ' ', r.name),
                  h('td', null, verdictTag(r.verdict)),
                  h('td', null, r.reason),
                ),
              ),
            ),
          ),
        ),
      ),
    ),
    rawOutput(result),
  );
}
