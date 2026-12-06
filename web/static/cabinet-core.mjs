// Pure UI transformations. Grading and semantic validation remain server-owned.
export const terminal = run => !!run && ['succeeded','needs_manual_review','failed'].includes(run.state);
export const modes = {local_ml:'Локальная ML',llm:'LLM',hybrid:'Гибрид',local_ml_fallback:'Локальная ML — резервный режим',manual:'Ручная проверка'};
export const states = {queued:'В очереди',running:'Анализ выполняется',succeeded:'Подсказки готовы',needs_manual_review:'Нужна ручная проверка',failed:'Анализ не завершён'};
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
  return boundaries.slice(0,-1).map((a,i)=>({text:points.slice(a,boundaries[i+1]).join(''),
    highlighted:ranges.some(([s,e])=>s<=a && e>=boundaries[i+1])}));
}
export function suggestionGroups(run) {
  if (!run) return [];
  const groups=[];
  if (run.primary) groups.push({title:'Основная подсказка',kind:'primary',criteria:run.primary.criteria,grade:run.primary.grade_band});
  for (const [mode,component] of Object.entries(run.components ?? {})) {
    const accepted=component.outcome?.accepted_result;
    if (accepted && run.primary && accepted.run_id === run.primary.run_id) continue;
    const criteria = accepted?.criteria ?? component.valid_parts ?? [];
    if (criteria.length) groups.push({title:accepted?.grade_band ? `${modes[mode]} · отдельное сравнение` : `${modes[mode]} · только проверенные части`,
      kind:'comparison',criteria,grade:accepted?.grade_band ?? null});
  }
  return groups;
}
export function finalizationProblem(criteria, draft, run, confirmed) {
  if (criteria.some(c=>!Number.isInteger(draft.scores[c.criterion]) || draft.scores[c.criterion]<1 || draft.scores[c.criterion]>4)) return 'Выставьте баллы по каждому критерию.';
  if (!draft.feedback.trim()) return 'Напишите собственный feedback.';
  const baseline=primaryScores(run);
  if (Object.entries(baseline).some(([c,s])=>draft.scores[c]!==s && !draft.correction_reasons[c]?.trim())) return 'Укажите причины изменённых баллов.';
  if (!confirmed) return 'Подтвердите проверку баллов и авторство feedback.';
  return null;
}
