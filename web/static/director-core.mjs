// Pure display transforms for the Director view. Every number comes from
// GET /api/analytics/summary; nothing here computes a new metric or a grade.
export const modeLabels = {
  local_ml: 'Local ML', llm: 'LLM', hybrid: 'Hybrid (LLM + ML)',
  local_ml_fallback: 'Local ML fallback', manual: 'Manual (no model suggestion)'
};
export const stateLabels = {
  queued: 'Queued', running: 'Running', succeeded: 'Succeeded',
  needs_manual_review: 'Needs manual review', failed: 'Failed'
};
export const NO_DATA = 'No data';

export const label = (labels, value) => value === null || value === undefined ? 'Not finished' : (labels[value] ?? String(value));

// Share with its own numerator/denominator. An empty denominator is "No data", never 0%.
export function ratio(numerator, denominator) {
  if (!Number.isInteger(numerator) || !Number.isInteger(denominator) || denominator <= 0)
    return {text: NO_DATA, fraction: `${numerator ?? 0} / ${denominator ?? 0}`, share: null};
  const share = numerator / denominator;
  return {text: `${(share * 100).toFixed(1)}%`, fraction: `${numerator} / ${denominator}`, share};
}

export function duration(seconds) {
  if (typeof seconds !== 'number' || !Number.isFinite(seconds)) return NO_DATA;
  if (seconds < 1) return `${Math.round(seconds * 1000)} ms`;
  if (seconds < 60) return `${seconds.toFixed(1)} s`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ${Math.round(seconds % 60)} s`;
  return `${Math.floor(seconds / 3600)} h ${Math.round((seconds % 3600) / 60)} min`;
}

export function median(stat) {
  const n = stat?.n ?? 0;
  return {text: n > 0 ? duration(stat.median) : NO_DATA, n};
}

export const usd = value => typeof value === 'number' && Number.isFinite(value)
  ? `$${value.toFixed(value !== 0 && value < 0.01 ? 4 : 2)}` : null;

export function sumCounts(rows = []) { return rows.reduce((total, row) => total + (row.count ?? 0), 0); }

export function runRows(rows = []) {
  return [...rows].sort((a, b) => b.count - a.count || String(a.requested_mode).localeCompare(String(b.requested_mode))
    || String(a.effective_mode).localeCompare(String(b.effective_mode)) || String(a.state).localeCompare(String(b.state)))
    .map(row => ({requested: label(modeLabels, row.requested_mode), effective: label(modeLabels, row.effective_mode),
      state: label(stateLabels, row.state), count: row.count,
      changed: row.effective_mode !== null && row.effective_mode !== row.requested_mode}));
}

// Highest correction share first; criteria without comparisons cannot appear (server omits them).
export function criterionRows(criteria = {}) {
  return Object.entries(criteria).map(([name, c]) => ({name, ...ratio(c.corrections, c.comparisons),
      corrections: c.corrections, comparisons: c.comparisons}))
    .sort((a, b) => (b.share ?? -1) - (a.share ?? -1) || b.comparisons - a.comparisons || a.name.localeCompare(b.name));
}

export function sessionCounts(summary) {
  const byStatus = summary?.review_sessions_by_status ?? {};
  return {draft: byStatus.draft ?? 0, finalized: byStatus.finalized ?? 0,
          other: Object.entries(byStatus).filter(([k]) => !['draft', 'finalized'].includes(k))};
}

// Model fee: the total exists only when every attempt has a known fee.
export function feeView(fee = {}) {
  const attempts = fee.attempts ?? 0;
  const total = usd(fee.total);
  const subtotal = usd(fee.known_subtotal);
  let headline, note;
  if (attempts === 0) {
    headline = NO_DATA;
    note = 'No external-model attempts are recorded. Local ML runs record no model fee; that is not a zero operating cost.';
  } else if (total !== null) {
    headline = total;
    note = `Recorded model fees for all ${attempts} attempts. Not total operating cost.`;
  } else {
    headline = 'Unknown';
    note = `${fee.unknown_attempts ?? 0} of ${attempts} attempts have no recorded fee` +
      (subtotal ? `; known part ${subtotal} covers ${fee.known_attempts} attempts.` : '.') +
      ' Unknown is not treated as zero.';
  }
  const codes = Object.entries(fee.attempt_error_codes ?? {}).map(([code, n]) => `${code}: ${n}`);
  return {headline, note, attempts, known: fee.known_attempts ?? 0, unknown: fee.unknown_attempts ?? 0,
          subtotal: subtotal ?? NO_DATA, retries: fee.retry_attempts ?? 0,
          rejected: fee.attempts_without_accepted_result ?? 0, codes};
}
