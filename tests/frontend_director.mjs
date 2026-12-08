import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {ratio, median, duration, runRows, criterionRows, sessionCounts, feeView, NO_DATA} from '../web/static/director-core.mjs';

test('Shares always carry numerator/denominator; empty denominator is No data, not 0%', () => {
  assert.deepEqual(ratio(1, 4), {text: '25.0%', fraction: '1 / 4', share: 0.25});
  assert.deepEqual(ratio(0, 3), {text: '0.0%', fraction: '0 / 3', share: 0});
  for (const [n, d] of [[0, 0], [null, null], [undefined, 0]]) {
    assert.equal(ratio(n, d).text, NO_DATA); assert.equal(ratio(n, d).share, null);
  }
});

test('Medians with n = 0 show No data; durations are readable', () => {
  assert.deepEqual(median({n: 0, median: null}), {text: NO_DATA, n: 0});
  assert.deepEqual(median(undefined), {text: NO_DATA, n: 0});
  assert.equal(median({n: 3, median: 0.0915}).text, '92 ms');
  assert.equal(duration(30.33), '30.3 s');
  assert.equal(duration(125), '2 min 5 s');
  assert.equal(duration(null), NO_DATA);
});

test('Run rows keep requested and effective modes apart and flag fallback/manual', () => {
  const rows = runRows([
    {requested_mode: 'local_ml', effective_mode: 'local_ml', state: 'succeeded', count: 1},
    {requested_mode: 'hybrid', effective_mode: 'local_ml_fallback', state: 'needs_manual_review', count: 2},
    {requested_mode: 'llm', effective_mode: null, state: 'running', count: 1}]);
  assert.deepEqual(rows[0], {requested: 'Hybrid (LLM + ML)', effective: 'Local ML fallback',
    state: 'Needs manual review', count: 2, changed: true});
  assert.equal(rows.find(r => r.requested === 'Local ML').changed, false);
  assert.equal(rows.find(r => r.requested === 'LLM').effective, 'Not finished');
  assert.deepEqual(runRows([]), []);
});

test('Criteria sorted by correction share with explicit counts', () => {
  const rows = criterionRows({reasoning: {comparisons: 2, corrections: 0}, evidence: {comparisons: 2, corrections: 1},
                              position: {comparisons: 4, corrections: 2}});
  assert.deepEqual(rows.map(r => r.name), ['position', 'evidence', 'reasoning']);
  assert.equal(rows[0].fraction, '2 / 4'); assert.equal(rows[2].text, '0.0%');
  assert.deepEqual(criterionRows({}), []);
});

test('Session counts default to zero and keep unexpected statuses visible', () => {
  assert.deepEqual(sessionCounts({review_sessions_by_status: {}}), {draft: 0, finalized: 0, other: []});
  assert.deepEqual(sessionCounts({review_sessions_by_status: {draft: 2, finalized: 1, archived: 1}}).other, [['archived', 1]]);
});

test('Fees: unknown never becomes zero, total only when every attempt is known', () => {
  const none = feeView({attempts: 0, known_attempts: 0, unknown_attempts: 0, known_subtotal: null, total: null});
  assert.equal(none.headline, NO_DATA); assert.match(none.note, /not a zero operating cost/);
  const partial = feeView({attempts: 2, known_attempts: 1, unknown_attempts: 1, known_subtotal: 0.002, total: null,
                           retry_attempts: 1, attempts_without_accepted_result: 1, attempt_error_codes: {validation_rejected: 1}});
  assert.equal(partial.headline, 'Unknown'); assert.match(partial.note, /1 of 2 attempts have no recorded fee; known part \$0\.0020/);
  assert.deepEqual(partial.codes, ['validation_rejected: 1']);
  const all = feeView({attempts: 1, known_attempts: 1, unknown_attempts: 0, known_subtotal: 0.25, total: 0.25});
  assert.equal(all.headline, '$0.25'); assert.match(all.note, /Not total operating cost/);
});

test('Director script renders text only and never requests labels, feedback or raw output', () => {
  const script = readFileSync(new URL('../web/static/director.mjs', import.meta.url), 'utf8');
  assert.equal(/innerHTML|insertAdjacentHTML|outerHTML/.test(script), false);
  assert.equal(/\.reference\(|reviewHistory|getReview|raw_response|feedback/.test(script), false);
  assert.match(script, /analytics\/reviews/);
});
