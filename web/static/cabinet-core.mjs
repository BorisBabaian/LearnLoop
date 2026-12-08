// Pure UI transformations. Grading and semantic validation remain server-owned.
export const terminal = run => !!run && ['succeeded','needs_manual_review','failed'].includes(run.state);
export const modes = {local_ml:'Local ML',llm:'LLM',hybrid:'Hybrid',local_ml_fallback:'Local ML fallback',manual:'Manual review'};
export const states = {queued:'Queued',running:'Analyzing',succeeded:'Suggestions ready',needs_manual_review:'Manual review needed',failed:'Analysis failed'};
export const displayEscaped = value => String(value ?? '').replace(/&(?:amp|lt|gt|quot|#x27);/g, match=>({'&amp;':'&','&lt;':'<','&gt;':'>','&quot;':'"','&#x27;':"'"}[match]));
export const primaryScores = run => Object.fromEntries((run?.primary?.criteria ?? []).filter(c=>c.score!==null).map(c=>[c.criterion,c.score]));
export function evidenceSegments(text, evidence = []) {
  const points = Array.from(text); // Python code points, not JS UTF-16 indices.
  const ranges = [];
  for (const e of evidence) {
    if (e.offset_unit !== 'python_code_points') continue;
    for (const span of e.occurrences ?? []) {
      if (span.exact_match !== true || !Number.isInteger(span.start) || !Number.isInteger(span.end) ||
          span.start < 0 || span.end > points.length || span.end <= span.start) continue;
      if (points.slice(span.start, span.end).join('') === e.quote) ranges.push([span.start,span.end]);
    }
  }
  const boundaries = [...new Set([0,points.length,...ranges.flat()])].sort((a,b)=>a-b);
  const segments = [];
  for (const [i,a] of boundaries.slice(0,-1).entries()) {
    const b = boundaries[i+1], highlighted = ranges.some(([s,e])=>s<=a && e>=b);
    // Overlapping/adjacent verified spans form ONE highlighted fragment, not several pieces.
    if (segments.length && segments.at(-1).highlighted === highlighted) segments.at(-1).text += points.slice(a,b).join('');
    else segments.push({text:points.slice(a,b).join(''), highlighted});
  }
  return segments;
}
export function suggestionGroups(run) {
  if (!run) return [];
  const groups=[];
  if (run.primary) groups.push({title:'Suggested grade',kind:'primary',criteria:run.primary.criteria,grade:run.primary.grade_band});
  for (const [mode,component] of Object.entries(run.components ?? {})) {
    const accepted=component.outcome?.accepted_result;
    if (accepted && run.primary && accepted.run_id === run.primary.run_id) continue;
    const criteria = accepted?.criteria ?? component.valid_parts ?? [];
    if (criteria.length) groups.push({title:accepted?.grade_band ? `${modes[mode]} · separate comparison` : `${modes[mode]} · validated parts only`,
      kind:'comparison',criteria,grade:accepted?.grade_band ?? null});
  }
  return groups;
}
// A disagreement only prioritizes human attention; neither model is treated as a judge.
export function criterionComparisons(run) {
  const primary = primaryScores(run), flagged = {};
  if (!run?.primary) return flagged;
  for (const [mode, component] of Object.entries(run.components ?? {})) {
    const accepted = component.outcome?.accepted_result;
    if (accepted?.run_id === run.primary.run_id) continue;
    for (const item of accepted?.criteria ?? component.valid_parts ?? []) {
      if (item.score === null || !Number.isInteger(item.score) || !(item.criterion in primary)) continue;
      if (item.score !== primary[item.criterion]) (flagged[item.criterion] ??= []).push({mode, score:item.score});
    }
  }
  return flagged;
}
export function finalizationProblem(criteria, draft, run, confirmed) {
  if (criteria.some(c=>!Number.isInteger(draft.scores[c.criterion]) || draft.scores[c.criterion]<1 || draft.scores[c.criterion]>4)) return 'Assign a score to every criterion.';
  if (!draft.feedback.trim()) return 'Write your own feedback.';
  const baseline=primaryScores(run);
  if (Object.entries(baseline).some(([c,s])=>draft.scores[c]!==s && !draft.correction_reasons[c]?.trim())) return 'Explain each change to a suggested score.';
  if (!confirmed) return 'Confirm that you checked the scores and wrote the feedback yourself.';
  return null;
}
// A save whose response was lost may already be committed. It counts as saved only when the
// server holds exactly the next revision with exactly the sent content; otherwise it is a
// real conflict and the local input stays untouched.
const canonical = value => JSON.stringify(Object.keys(value ?? {}).sort().map(key => [key, value[key]]));
export function draftCommitted(serverReview, sent) {
  return !!serverReview && serverReview.status === 'draft' && serverReview.revision === sent.expected_revision + 1 &&
    serverReview.feedback === sent.feedback && canonical(serverReview.scores) === canonical(sent.scores) &&
    canonical(serverReview.correction_reasons) === canonical(sent.correction_reasons);
}
// Poll back-off after a failed status request: keep checking, but less often.
export const pollDelay = failures => failures ? Math.min(15000, 2000 * 2 ** (failures - 1)) : 1200;

// Presentation only: source text and evidence offsets stay unchanged.
export const cleanDisplayText = value => String(value ?? '').replace(/\p{Extended_Pictographic}[\uFE0E\uFE0F]?|[\u200D\uFE0E\uFE0F]/gu, '').replace(/;/g, ',');

export function canAcceptAll(run,criteria=[]) {
 const suggestions=run?.primary?.criteria??[];
 return run?.state==='succeeded' && !!run.primary?.grade_band && criteria.length>0 && suggestions.length===criteria.length &&
   new Set(suggestions.map(c=>c.criterion)).size===criteria.length && criteria.every(c=>suggestions.some(s=>s.criterion===c.criterion && Number.isInteger(s.score) && s.score>=1 && s.score<=4));
}
