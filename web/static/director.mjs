// Director view: renders GET /api/analytics/summary with text nodes only.
import {LearnLoopAPI} from './api.mjs';
import {NO_DATA, ratio, median, sumCounts, runRows, criterionRows, sessionCounts, feeView} from './director-core.mjs';

const api = new LearnLoopAPI();
const $ = id => document.getElementById(id);
let lastGenerated = null; // Time of the snapshot currently on screen.
const text = (id, value) => { $(id).textContent = String(value ?? ''); };
const cell = (value, className) => { const td = document.createElement('td'); td.textContent = String(value); if (className) td.className = className; return td; };

function notice(message, error = false) {
  $('notice').hidden = !message; $('notice').textContent = message ?? ''; $('notice').className = error ? 'error' : '';
}

function emptyRow(body, columns, message) {
  const tr = document.createElement('tr'); const td = cell(message, 'empty-cell'); td.colSpan = columns;
  tr.append(td); body.replaceChildren(tr);
}

function renderRuns(summary) {
  const rows = runRows(summary.runs_by_mode_and_state);
  const body = $('runs-body');
  text('runs-total', `${sumCounts(summary.runs_by_mode_and_state)} runs`);
  if (!rows.length) return emptyRow(body, 4, 'No analysis runs yet.');
  body.replaceChildren(...rows.map(row => {
    const tr = document.createElement('tr');
    tr.append(cell(row.requested), cell(row.effective, row.changed ? 'changed' : ''), cell(row.state), cell(row.count, 'num'));
    return tr;
  }));
}

function renderCorrections(summary) {
  text('f-finalized', summary.finalized_reviews);
  text('f-comparable', summary.comparable_reviews);
  text('f-noprimary', summary.finalized_without_primary ?? NO_DATA);
  text('f-corrected', summary.corrected_reviews);
  const legacy = summary.legacy_sessions_excluded_from_comparison;
  const placeholders = summary.legacy_empty_placeholders ?? 0;
  text('f-legacy', placeholders ? `${legacy} (plus ${placeholders} empty placeholder${placeholders === 1 ? '' : 's'}, not human work)` : legacy);
  const rows = criterionRows(summary.criterion_corrections);
  const body = $('criteria-body');
  if (!rows.length) return emptyRow(body, 4, 'No comparable finalized reviews yet.');
  body.replaceChildren(...rows.map(row => {
    const tr = document.createElement('tr');
    const th = document.createElement('th'); th.scope = 'row'; th.textContent = row.name;
    const barCell = cell('', 'bar-col'); const track = document.createElement('div'); track.className = 'bar';
    const fill = document.createElement('div'); fill.className = 'bar-fill';
    fill.style.width = `${Math.round((row.share ?? 0) * 100)}%`; // CSSOM, not an inline style attribute.
    track.setAttribute('aria-hidden', 'true'); track.append(fill); barCell.append(track);
    tr.append(th, cell(row.fraction, 'num'), cell(row.text, 'num'), barCell);
    return tr;
  }));
}

function render(summary) {
  const generated = summary.generated_at ? new Date(summary.generated_at).toLocaleString('en-GB') : 'unknown time';
  text('snapshot', `Snapshot of the current database · generated ${generated}`);
  lastGenerated = generated;
  text('t-submissions', summary.submissions);
  text('t-runs', sumCounts(summary.runs_by_mode_and_state));
  const sessions = sessionCounts(summary);
  text('t-sessions', sessions.draft + sessions.finalized + sessions.other.reduce((n, [, c]) => n + c, 0));
  text('t-sessions-sub', `${sessions.draft} draft · ${sessions.finalized} finalized` +
    sessions.other.map(([k, c]) => ` · ${c} ${k}`).join(''));
  const rate = ratio(summary.corrected_reviews, summary.comparable_reviews);
  text('t-rate', rate.text);
  text('t-rate-sub', `${rate.fraction} comparable finalized reviews corrected`);
  renderRuns(summary);
  renderCorrections(summary);
  const review = median(summary.review_elapsed_seconds), inference = median(summary.inference_elapsed_seconds);
  text('time-review', `${review.text} (n = ${review.n} finalized reviews)`);
  text('time-inference', `${inference.text} (n = ${inference.n} completed runs)`);
  if (summary.review_elapsed_seconds?.definition) text('time-definition',
    `Review elapsed: ${summary.review_elapsed_seconds.definition}. Inference time is measured separately per run; neither is evidence of time saved.`);
  const fee = feeView(summary.provider_model_fee_usd);
  text('fee-headline', fee.headline); text('fee-note', fee.note);
  text('fee-attempts', fee.attempts); text('fee-known', `${fee.known} / ${fee.unknown}`);
  text('fee-subtotal', fee.subtotal); text('fee-retries', fee.retries); text('fee-rejected', fee.rejected);
  text('fee-codes', fee.codes.length ? fee.codes.join(', ') : 'None');
}

async function load() {
  const button = $('refresh'); button.disabled = true; notice('');
  try { render(await api.summary()); }
  catch (error) { notice(`Could not load the summary: ${error.message}`, true); text('snapshot', lastGenerated ? `Refresh failed · still showing the snapshot generated ${lastGenerated}` : 'Summary unavailable.'); }
  finally { button.disabled = false; }
}

$('refresh').addEventListener('click', load);
load();
