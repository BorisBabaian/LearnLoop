import {LearnLoopAPI, operationKey} from './api.mjs';
import {terminal,modes,states,displayEscaped,primaryScores,evidenceSegments,suggestionGroups,finalizationProblem} from './cabinet-core.mjs';

const api = new LearnLoopAPI();
const $ = id => document.getElementById(id);
const node = (tag,text,className) => {const e=document.createElement(tag); if(text!==undefined)e.textContent=text; if(className)e.className=className; return e;};
const state={items:[],total:0,submission:null,run:null,review:null,dirty:false,busy:false,epoch:0,timer:null,conflict:false};
const storage={
  get(key){try{return JSON.parse(sessionStorage.getItem('learnloop:'+key));}catch{return null;}},
  put(key,value){try{sessionStorage.setItem('learnloop:'+key,JSON.stringify(value));return true;}catch{return false;}},
  remove(key){try{sessionStorage.removeItem('learnloop:'+key);}catch{}}
};
const pending=new Map();
function operation(scope,body){
  let value=pending.get(scope) ?? storage.get('operation:'+scope);
  if (!value) {value={...body,idempotency_key:operationKey()};pending.set(scope,value);storage.put('operation:'+scope,value);}
  // The key and original request travel together across ambiguous transport failures.
  return value;
}
function completed(scope){pending.delete(scope);storage.remove('operation:'+scope);}
function notice(message,error=false){$('notice').hidden=!message;$('notice').textContent=message;$('notice').className=error?'error':'';}
function time(value){return value?new Date(value).toLocaleString('ru-RU'):'—';}
function changed(){
  state.dirty=true;$('human-confirm').checked=false;stash();controls();
}
function draftValue(){
  const scores={},correction_reasons={};
  for(const field of $('score-fields').querySelectorAll('select[data-criterion]')) if(field.value) scores[field.dataset.criterion]=Number(field.value);
  for(const field of $('score-fields').querySelectorAll('input[data-reason]')) if(field.value.trim()) correction_reasons[field.dataset.reason]=field.value;
  return {expected_revision:state.review.revision,scores,feedback:$('feedback').value,correction_reasons};
}
function stash(){
  if (!state.review || !state.dirty) return;
  if(!storage.put('draft:'+state.review.review_id,draftValue())) notice('Не удалось сохранить копию ввода в этой вкладке. Сохраните черновик на сервере.',true);
}
function leaveAllowed(){return !state.dirty || confirm('Есть несохранённые правки. Копия останется в этой вкладке. Перейти к другой записи?');}
function url(){
  const p=new URLSearchParams(); if(state.submission)p.set('submission',state.submission.submission_id);
  if(state.review)p.set('review',state.review.review_id);else if(state.run)p.set('run',state.run.run_id);
  history.replaceState(null,'','/?'+p.toString());
}
async function action(work){
  if(state.busy)return;state.busy=true;controls();
  try{await work();}catch(e){
    if(['stale_revision','already_finalized','revision_conflict'].includes(e.code)){state.conflict=true;stash();}
    notice(e.message || 'Не удалось выполнить действие. Ввод сохранён в этой вкладке.',true);
  }finally{state.busy=false;controls();}
}
function controls(){
  const editable=state.review?.status==='draft' && state.review?.origin==='native';
  for(const id of ['analyze','start-review','add-example','refresh-list','load-more','reload-review']) $(id).disabled=state.busy;
  $('analyze').disabled=state.busy || !state.submission || (!!state.run&&!terminal(state.run));
  $('mode').disabled=state.busy || (!!state.run&&!terminal(state.run));
  $('start-review').disabled=state.busy || !state.run;
  $('reviewer').disabled=state.busy;
  $('review-start').hidden=!!state.review;
  $('review-form').hidden=!state.review;
  for(const field of $('review-form').querySelectorAll('input,textarea,select,button')) field.disabled=state.busy || !editable;
  $('reload-review').disabled=state.busy;
  $('copy-scores').hidden=!state.run?.primary || !editable;
  $('human-confirm').disabled=state.busy || !editable || state.conflict;
  $('finalize').disabled=state.busy || !editable || state.conflict;
  $('save-draft').disabled=state.busy || !editable || state.conflict;
  $('conflict').hidden=!state.conflict;
  if(state.review){
    $('review-state').textContent=editable?'Черновик':state.review.status==='finalized'?'Утверждено':'Историческая запись';
    $('save-state').textContent=state.busy?'Сохраняем действие…':state.dirty?'Есть несохранённые изменения · копия в этой вкладке':`Сохранено на сервере · ревизия ${state.review.revision}`;
  }
}
function drawList(){
  $('list-count').textContent=`Работ в каталоге: ${state.total}`;
  const query=$('search').value.trim().toLowerCase();$('submission-list').replaceChildren();
  const items=state.items.filter(x=>x.source_submission_id.toLowerCase().includes(query));
  for(const item of items){
    const b=node('button',undefined,'work-item'+(item.submission_id===state.submission?.submission_id?' active':''));
    b.append(node('strong',item.source_submission_id),node('span',`Анализов: ${item.run_count} · Проверок: ${item.review_count}`));
    b.onclick=()=>{if(!state.busy&&leaveAllowed()) action(()=>openSubmission(item.submission_id));};
    if(item.submission_id===state.submission?.submission_id)b.setAttribute('aria-current','true');
    $('submission-list').append(b);
  }
  if(!items.length)$('submission-list').append(node('p',state.total?'В загруженных работах совпадений нет.':'Пока нет работ. Добавьте учебный пример или загрузите работы через API.','muted'));
  $('load-more').hidden=state.items.length>=state.total;
}
async function loadList(more=false){
  const result=await api.listSubmissions(50,more?state.items.length:0);
  state.items=more?[...state.items,...result.items]:result.items;state.total=result.total;drawList();
}
function highlight(evidence=[],label='Цитаты из подсказок можно выделить в тексте.'){
  $('essay').replaceChildren();let marked=0;
  for(const segment of evidenceSegments(state.submission.input.text,evidence)){
    const e=node(segment.highlighted?'mark':'span',segment.text);$('essay').append(e);if(segment.highlighted)marked++;
  }
  $('highlight-note').textContent=evidence.length?`${label} · выделено фрагментов: ${marked}. Все повторные вхождения сохранены.`:label;
  if(marked)$('essay').querySelector('mark').scrollIntoView({block:'nearest',behavior:'smooth'});
}
function drawSubmission(){
  $('welcome').hidden=true;$('workspace').hidden=false;
  if(state.run){$('mode').value=state.run.requested_mode;$('mode').onchange();}
  const s=state.submission;$('work-title').textContent=s.source_submission_id;
  $('work-meta').textContent=`Задание ${s.input.assignment_id} · ${s.data_version}`;
  $('assignment-text').textContent=s.input.prompt;$('rubric-version').textContent=`Рубрика: ${s.input.rubric_version}`;
  highlight();drawList();drawRun();drawEditor();url();
}
async function openSubmission(id,reviewId=null,runId=null){
  const submission=await api.getSubmission(id), historyData=await api.submissionHistory(id);
  let review=reviewId?await api.getReview(reviewId):null;
  if(!review && !runId){const own=historyData.reviews.filter(r=>r.origin==='native');if(own.length)review=await api.getReview(own.at(-1).review_id);}
  if(review && review.submission_id!==id)throw new Error('Сессия относится к другой работе.');
  const chosen=review?.run_id ?? runId ?? historyData.runs.at(-1)?.run_id;
  const run=chosen?await api.getRun(chosen):null;
  if(run && run.submission_id!==id)throw new Error('Запуск относится к другой работе.');
  clearTimeout(state.timer);state.epoch++;Object.assign(state,{submission,review,run,dirty:false,conflict:false});
  $('history-panel').hidden=true;notice('');drawSubmission();if(run&&!terminal(run))poll(state.epoch);
}
function drawRun(){
  const run=state.run, box=$('run-status');box.replaceChildren();box.className='run-status';
  if(!run){box.textContent='Работа сохранена. Запустите анализ, чтобы открыть сессию проверки.';}
  else{
    box.append(node('strong',states[run.state]),node('span',`Запрошено: ${modes[run.requested_mode]} · Результат: ${run.effective_mode?modes[run.effective_mode]:'ожидается'}`));
    if(run.state==='needs_manual_review'||run.state==='failed'||run.disagreement)box.classList.add('warning');
    if(run.effective_mode==='local_ml_fallback')box.append(node('div','LLM не дала полного результата. Основная подсказка получена локальной ML.','meta'));
    if(run.disagreement)box.append(node('div','Модели расходятся. Это сигнал для проверки, а не доказанная ошибка одной из моделей.','meta'));
    if(!run.primary&&terminal(run))box.append(node('div','Полной подсказки нет. Вы можете выставить все баллы и написать отзыв вручную.','meta'));
    box.append(node('small',`Запуск ${run.run_id} · ${time(run.created_at)}`,'meta'));
    const issues=[...new Set(Object.values(run.components??{}).flatMap(c=>(c.outcome?.issues??[]).map(x=>x.code)))];
    if(issues.length){const detail=node('details');detail.append(node('summary','Причины / диагностика'),node('p',issues.join(', ')));box.append(detail);}
    if(!terminal(run)){const refresh=node('button','Проверить статус','text-button');refresh.onclick=()=>poll(state.epoch);box.append(refresh);}
  }
  $('suggestions').replaceChildren();
  const groups=suggestionGroups(run);
  if(!groups.length)$('suggestions').append(node('p',run&&!terminal(run)?'Подсказки появятся после анализа. Вы уже можете начать ручную проверку.':'Пока нет проверенных подсказок. Рубрика доступна в форме решения.','empty-note'));
  for(const group of groups){
    $('suggestions').append(node('p',`${group.title}${group.grade?' · '+group.grade:' · итоговая категория не рассчитана'}`,'empty-note'));
    for(const c of group.criteria){
      const card=node('div',undefined,'criterion'), head=node('div',undefined,'criterion-title');
      const criterion=state.submission.input.criteria.find(x=>x.criterion===c.criterion);
      const title=node('button',criterion?.name??c.criterion);title.onclick=()=>highlight(c.evidence,`Критерий: ${criterion?.name??c.criterion}`);
      head.append(title,node('span',c.score===null?'Нет оценки':`${c.score} / 4`,'score-badge'));card.append(head);
      if(c.short_rationale)card.append(node('p',displayEscaped(c.short_rationale)));
      if(!c.evidence.length)card.append(node('p',c.evidence_status==='unavailable_in_local_ml'?'Локальная ML не предоставляет цитаты.':'Цитаты отсутствуют; смысловую достаточность проверяет преподаватель.','muted'));
      for(const quote of c.evidence){const b=node('button',`«${quote.quote}»`,'quote-button');b.onclick=()=>highlight([quote],criterion?.name??c.criterion);card.append(b);}
      if(c.evidence.length)card.append(node('small','Совпадение цитаты с текстом подтверждено; обоснованность балла проверяете вы.'));
      if(criterion)card.append(rubricDetails(criterion));$('suggestions').append(card);
    }
  }
  controls();
}
function rubricDetails(c){const d=node('details',undefined,'rubric');d.append(node('summary','Дескрипторы рубрики'));const list=node('ol');for(const level of [...c.descriptors].sort((a,b)=>a.band-b.band))list.append(node('li',level.descriptor));d.append(list);return d;}
function drawEditor(){
  $('score-fields').replaceChildren();$('feedback').value='';$('human-confirm').checked=false;$('final-band').hidden=true;
  if(!state.review){controls();return;}
  const r=state.review;let draft={scores:r.scores,feedback:r.feedback,correction_reasons:r.correction_reasons};
  const scratch=storage.get('draft:'+r.review_id);
  if(scratch && r.status==='draft' && r.origin==='native'){
    draft=scratch;state.dirty=true;state.conflict=scratch.expected_revision!==r.revision;
    notice(state.conflict?'Восстановлены локальные правки, но серверная ревизия изменилась. Сравните их перед сохранением.':'Восстановлены несохранённые правки из этой вкладки.');
  }
  $('review-meta').textContent=`${r.reviewer_pseudonym} · ${time(r.created_at)} · запуск ${r.run_id??'неизвестен (история)'}`;
  for(const [index,c] of state.submission.input.criteria.entries()){
    const row=node('div',undefined,'score-row'),line=node('div',undefined,'score-line');
    const label=node('label',c.name);label.htmlFor='score-'+index;const select=node('select');select.id=label.htmlFor;select.dataset.criterion=c.criterion;
    const empty=node('option','—');empty.value='';select.append(empty);for(let n=1;n<=4;n++){const option=node('option',String(n));option.value=String(n);select.append(option);}
    select.value=String(draft.scores[c.criterion]??'');select.onchange=changed;line.append(label,select);row.append(line,rubricDetails(c));
    const whyLabel=node('label','Причина изменения балла','reason');whyLabel.htmlFor='reason-'+index;
    const why=node('input');why.id=whyLabel.htmlFor;why.dataset.reason=c.criterion;why.maxLength=2000;why.placeholder='Нужна, если балл отличается от основной подсказки';why.value=draft.correction_reasons[c.criterion]??'';why.oninput=changed;
    row.append(whyLabel,why);$('score-fields').append(row);
  }
  $('feedback').value=draft.feedback;
  if(r.status==='finalized'){$('final-band').hidden=false;$('final-band').textContent=`Решение утверждено: ${r.grade_band}. Ревизия ${r.revision}.`;$('human-confirm').checked=r.human_feedback_confirmed;}
  controls();
}
async function poll(epoch){
  clearTimeout(state.timer);if(!state.run||epoch!==state.epoch)return;
  const id=state.run.run_id;
  try{const run=await api.getRun(id);if(epoch!==state.epoch||id!==state.run?.run_id)return;state.run=run;drawRun();
    if(!terminal(run))state.timer=setTimeout(()=>poll(epoch),1200);
  }catch{if(epoch===state.epoch)notice('Не удалось получить статус. Ввод не потерян. Нажмите «Проверить статус» после восстановления связи.',true);}
}
async function saveDraft(){
  if(!state.review||state.review.status!=='draft')throw new Error('Откройте редактируемую сессию.');
  const saved=await api.saveDraft(state.review.review_id,draftValue());
  state.review=saved;state.dirty=false;state.conflict=false;storage.remove('draft:'+saved.review_id);
  $('human-confirm').checked=false;controls();return saved;
}
async function historyView(){
  const data=await api.submissionHistory(state.submission.submission_id);$('history-content').replaceChildren();
  for(const run of [...data.runs].reverse()){
    const row=node('div',undefined,'history-row');row.append(node('strong',`${modes[run.requested_mode]} · ${states[run.state]}`),node('p',`${time(run.created_at)} · ${run.run_id}`,'muted'));
    const open=node('button','Открыть подсказку','secondary');open.onclick=()=>{if(!state.busy&&leaveAllowed())action(()=>openSubmission(state.submission.submission_id,null,run.run_id));};row.append(open);$('history-content').append(row);
  }
  for(const review of [...data.reviews].reverse()){
    const row=node('div',undefined,'history-row');row.append(node('strong',`${review.reviewer_pseudonym} · ${review.status==='finalized'?'Утверждено':'Черновик'} · ревизия ${review.revision}`),node('p',time(review.updated_at),'muted'));
    const open=node('button','Открыть решение','secondary');open.onclick=()=>{if(!state.busy&&leaveAllowed())action(()=>openSubmission(state.submission.submission_id,review.review_id));};row.append(open);
    const revisions=node('button','Показать ревизии','text-button');revisions.onclick=()=>action(async()=>{
      const h=await api.reviewHistory(review.review_id);revisions.remove();
      for(const r of h.revisions){const detail=node('details');detail.append(node('summary',`Ревизия ${r.revision} · ${r.status} · ${time(r.saved_at)}`),node('p',Object.entries(r.scores).map(([k,v])=>`${k}: ${v}`).join(' · ')||'Баллы не заданы'),node('p',r.feedback||'Отзыв не задан'));
        if(Object.keys(r.correction_reasons).length)detail.append(node('p','Причины: '+Object.entries(r.correction_reasons).map(([k,v])=>`${k}: ${v}`).join('; ')));row.append(detail);}
    });row.append(revisions);$('history-content').append(row);
  }
  if(!data.runs.length&&!data.reviews.length)$('history-content').append(node('p','У этой работы пока нет истории.'));
  $('history-panel').hidden=false;$('history-panel').scrollIntoView({behavior:'smooth',block:'start'});
}
$('search').oninput=drawList;
$('refresh-list').onclick=()=>action(()=>loadList());$('load-more').onclick=()=>action(()=>loadList(true));
$('mode').onchange=()=>{$('mode-help').textContent={local_ml:'Локальная модель предлагает баллы без цитат.',llm:'LLM предлагает баллы и дословные цитаты. Нужен локальный провайдер.',hybrid:'LLM — основная подсказка, ML — независимое сравнение.'}[$('mode').value];};
$('clear-highlight').onclick=()=>highlight();$('feedback').oninput=changed;
$('reviewer').value=storage.get('reviewer')??'';
$('add-example').onclick=()=>{if(!leaveAllowed())return;action(async()=>{
  const response=await fetch('/static/synthetic-example.json');if(!response.ok)throw new Error('Учебный пример недоступен.');
  const input=await response.json();const s=await api.createSubmission({input,data_version:'synthetic-ui-example-v1'});await loadList();await openSubmission(s.submission_id);notice('Добавлен синтетический учебный пример. Его результаты не являются оценкой качества модели.');
});};
$('analyze').onclick=()=>action(async()=>{
  if(state.dirty)await saveDraft();
  const scope='run:'+state.submission.submission_id+':'+$('mode').value;
  const command=operation(scope,{requested_mode:$('mode').value});
  const run=await api.startRun(state.submission.submission_id,command);completed(scope);
  clearTimeout(state.timer);state.epoch++;Object.assign(state,{run,review:null,dirty:false,conflict:false});
  drawRun();drawEditor();url();notice('Запуск сохранён. Можно начать проверку и работать над своим решением.');
  if(!terminal(run))poll(state.epoch);await loadList();
});
$('start-review').onclick=()=>action(async()=>{
  const pseudonym=$('reviewer').value.trim();if(!pseudonym)throw new Error('Укажите псевдоним преподавателя.');
  const scope='review:'+state.run.run_id;
  const command=operation(scope,{run_id:state.run.run_id,reviewer_pseudonym:pseudonym});
  try{state.review=await api.startReview(state.submission.submission_id,command);}catch(e){if(e.status===422)completed(scope);throw e;}
  completed(scope);storage.put('reviewer',command.reviewer_pseudonym);state.dirty=false;state.conflict=false;drawEditor();url();notice('Сессия проверки открыта.');await loadList();
});
$('copy-scores').onclick=()=>{if(state.busy)return;const scores=primaryScores(state.run);for(const field of $('score-fields').querySelectorAll('select'))field.value=String(scores[field.dataset.criterion]??'');changed();};
$('save-draft').onclick=()=>action(async()=>{await saveDraft();notice('Черновик сохранён. Его можно открыть после перезапуска приложения.');});
$('reload-review').onclick=()=>{if(!confirm('Загрузить серверную ревизию вместо локального ввода? Сначала скопируйте правки, которые хотите сохранить.'))return;action(async()=>{
  const review=await api.getReview(state.review.review_id);storage.remove('draft:'+review.review_id);state.review=review;state.dirty=false;state.conflict=false;drawEditor();notice('Загружена серверная ревизия.');
});};
$('review-form').onsubmit=event=>{event.preventDefault();action(async()=>{
  const confirmed=$('human-confirm').checked;
  const problem=finalizationProblem(state.submission.input.criteria,draftValue(),state.run,confirmed);if(problem)throw new Error(problem);
  if(state.dirty)await saveDraft();
  const scope='final:'+state.review.review_id+':'+state.review.revision;
  const command=operation(scope,{expected_revision:state.review.revision,human_feedback_confirmed:confirmed});
  state.review=await api.finalize(state.review.review_id,command);completed(scope);storage.remove('draft:'+state.review.review_id);state.dirty=false;
  drawEditor();notice('Решение утверждено и сохранено в истории.');await loadList();
});};
$('open-history').onclick=()=>action(historyView);$('close-history').onclick=()=>{$('history-panel').hidden=true;};
window.addEventListener('beforeunload',event=>{stash();if(state.dirty||state.busy){event.preventDefault();event.returnValue='';}});
document.querySelector('.brand').onclick=event=>{if(!leaveAllowed())event.preventDefault();};
await action(async()=>{await loadList();const p=new URLSearchParams(location.search);if(p.get('submission'))await openSubmission(p.get('submission'),p.get('review'),p.get('run'));});
