import {reviewers,reviewerName} from './reviewers.mjs';
import {revisionChanges} from './review-history.mjs';
import {fetchAvailability} from './readiness.mjs';
import {gradeLabel,reviewStatusLabel,criterionLabel} from './labels.mjs';
import {mountSubmissionForm} from './new-submission.mjs';
import {LearnLoopAPI, operationKey} from './api.mjs';
import {cleanDisplayText,terminal,states,displayEscaped,canAcceptAll,primaryScores,evidenceSegments,suggestionGroups,finalizationProblem,draftCommitted,pollDelay} from './cabinet-core.mjs';

const api = new LearnLoopAPI();
const $ = id => document.getElementById(id);
const node = (tag,text,className) => {const e=document.createElement(tag); if(text!==undefined)e.textContent=cleanDisplayText(text); if(className)e.className=className; return e;};
const state={availability:null,checkingAvailability:false,items:[],total:0,submission:null,run:null,review:null,dirty:false,busy:false,epoch:0,timer:null,conflict:false,pollFailures:0,stashFailed:false,focusAfter:null};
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
// A start-analysis request whose answer never arrived (reload, timeout, network drop).
function pendingRun(submissionId){
  for(const mode of ['local_ml']){const scope='run:'+submissionId+':'+mode;if(pending.get(scope)??storage.get('operation:'+scope))return mode;}
  return null;
}
function notice(message,error=false,reveal=true){
  const box=$('notice');box.hidden=!message;box.textContent=message;box.className=error?'error':'';
  box.setAttribute('role',error?'alert':'status');box.setAttribute('aria-live',error?'assertive':'polite');
  // An error after a click far below must not stay off-screen (instant: no motion, works in background tabs).
  if(reveal&&error&&message){const r=box.getBoundingClientRect();if(r.top<0||r.bottom>innerHeight)box.scrollIntoView({block:'start'});}
}
// Errors of review-form actions are also shown next to the buttons the teacher just used.
function formError(message){$('form-error').hidden=!message;$('form-error').textContent=message;}
function time(value){return value?new Date(value).toLocaleString('en-GB'):'—';}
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
  state.stashFailed=!storage.put('draft:'+state.review.review_id,draftValue());
  if(state.stashFailed) notice('Browser storage is unavailable or full. Save your draft to the server.',true);
}
function leaveAllowed(){return !state.dirty || confirm('You have unsaved edits. A local copy will remain in this tab. Open another record?');}
function url(){
  const p=new URLSearchParams(); if(state.submission)p.set('submission',state.submission.submission_id);
  if(state.review)p.set('review',state.review.review_id);else if(state.run)p.set('run',state.run.run_id);
  history.replaceState(null,'','/?'+p.toString());
  if(state.submission)storage.put('last-workspace',p.toString());
}
async function action(work,inForm=false){
  if(state.busy)return;state.busy=true;controls();formError('');
  try{await work();}catch(e){
    if(['stale_revision','already_finalized','revision_conflict'].includes(e.code)){state.conflict=true;stash();}
    else if(e.uncertain)stash();
    const message=e.message || 'Could not complete the action. Your input is retained in this tab.';
    if(inForm&&!$('review-form').hidden){formError(message);notice(message,true,false);}else notice(message,true);
  }finally{state.busy=false;controls();
    // Focus moves only after controls are enabled again (disabled fields cannot take focus).
    const target=state.focusAfter?.();state.focusAfter=null;target?.focus();}
}
function controls(){
  const editable=state.review?.status==='draft' && state.review?.origin==='native';
  for(const id of ['analyze','start-review','manual-review','open-catalog','refresh-list','load-more','reload-review']) $(id).disabled=state.busy;
  $('analyze').disabled=state.busy || state.checkingAvailability || !state.availability?.ready || !state.submission || (!!state.run&&!terminal(state.run));
  $('start-review').disabled=state.busy || !state.run;
  $('accept-scores').disabled=state.busy || !canAcceptAll(state.run,state.submission?.input.criteria);
  $('reviewer').disabled=state.busy;
  $('review-start').hidden=!!state.review;
  $('review-form').hidden=!state.review;
  for(const field of $('review-form').querySelectorAll('input,textarea,select,button')) field.disabled=state.busy || (!editable && !field.hasAttribute('data-reading'));
  $('reload-review').disabled=state.busy;
  $('copy-scores').hidden=!state.run?.primary || !editable;
  $('human-confirm').disabled=state.busy || !editable || state.conflict;
  $('finalize').disabled=state.busy || !editable || state.conflict;
  $('save-draft').disabled=state.busy || !editable || state.conflict;
  $('conflict').hidden=!state.conflict;
  if(state.review){
    $('review-state').textContent=editable?'Draft':state.review.status==='finalized'?'Finalized':'Historical record';
    $('save-state').textContent=state.busy?'Saving…':state.dirty?(state.stashFailed?'Unsaved changes · no local copy, save to the server':'Unsaved changes · local copy retained'):`Saved to server · version ${state.review.revision}`;
  }
}
async function checkAvailability(){
  if(state.checkingAvailability)return;
  state.checkingAvailability=true;controls();
  $('check-availability').disabled=true;
  $('availability-message').textContent='Checking availability…';
  try{state.availability=await fetchAvailability();
    $('availability-message').textContent=state.availability.message;
    $('check-availability').hidden=state.availability.ready;
  }finally{state.checkingAvailability=false;$('check-availability').disabled=false;controls();}
}
$('check-availability').onclick=checkAvailability;
function drawList(){
  $('list-count').textContent=`Works found: ${state.total}`;
  $('submission-list').replaceChildren();
  const items=state.items;
  for(const item of items){
    const b=node('button',undefined,'work-item'+(item.submission_id===state.submission?.submission_id?' active':''));
    b.append(node('strong',item.source_submission_id),node('span',({pending:'Awaiting review',draft:'Draft',finalized:'Reviewed'}[item.review_status]??'Awaiting review')));
    b.onclick=()=>{if(!state.busy&&leaveAllowed()) action(async()=>{await openSubmission(item.submission_id);
      // On a phone the work opens below the catalog: bring it into view.
      if(matchMedia('(max-width:650px)').matches)$('workspace').scrollIntoView({block:'start'});});};
    if(item.submission_id===state.submission?.submission_id)b.setAttribute('aria-current','true');
    $('submission-list').append(b);
  }
  if(!items.length)$('submission-list').append(node('p',state.total?'No work found.':'No matching work. Change the filters or add a submission.','muted'));
  $('load-more').hidden=state.items.length>=state.total;
  drawCatalog();
}
function drawCatalog(){
  const filter=$('work-filter').value;
  $('open-catalog').textContent=$('work-filter').selectedOptions[0].textContent;
  $('catalog-count').textContent=`Works found: ${state.total}`;
  for(const button of $('catalog-dialog').querySelectorAll('[data-status]'))button.setAttribute('aria-pressed',String(button.dataset.status===filter));
  const results=$('catalog-results');results.replaceChildren();
  for(const item of state.items){
    const button=node('button',undefined,'work-item');button.type='button';
    button.append(node('strong',item.source_submission_id),node('span',({pending:'Awaiting review',draft:'Draft',finalized:'Reviewed'}[item.review_status]??'Awaiting review')));
    button.onclick=()=>{if(state.busy||!leaveAllowed())return;action(async()=>{await openSubmission(item.submission_id);$('catalog-dialog').close();$('workspace').scrollIntoView({block:'start'});});};
    results.append(button);
  }
  if(!state.items.length)results.append(node('p','No work matches these filters yet.','muted'));
  $('catalog-more').hidden=state.items.length>=state.total;
}
$('open-catalog').onclick=()=>{if(state.busy)return;$('catalog-search').value=$('search').value;drawCatalog();$('catalog-dialog').showModal();};
$('close-catalog').onclick=()=>{$('catalog-dialog').close();};
$('catalog-more').onclick=()=>action(()=>loadList(true));
for(const button of $('catalog-dialog').querySelectorAll('[data-status]'))button.onclick=()=>{
  $('work-filter').value=button.dataset.status;$('work-filter').onchange();
};
$('catalog-search').oninput=()=>{$('search').value=$('catalog-search').value;$('search').oninput();};
let catalogRequest=0;
async function loadList(more=false,reset=false){
  const request=++catalogRequest;
  // A refresh keeps every page already loaded, so the open work does not drop out of the list.
  const result=await api.listSubmissions(more||reset?50:Math.min(200,Math.max(50,state.items.length)),more?state.items.length:0,$('work-filter').value,$('search').value.trim());
  if(request!==catalogRequest)return;
  state.items=more?[...state.items,...result.items]:result.items;state.total=result.total;drawList();
}
let activeEvidenceKey=null;
const evidenceKey=evidence=>JSON.stringify(evidence);
function syncQuoteButtons(){
  for(const button of document.querySelectorAll('[data-evidence-key]'))button.setAttribute('aria-pressed',String(button.dataset.evidenceKey===activeEvidenceKey));
}
function toggleHighlight(evidence,label){
  highlight(evidenceKey(evidence)===activeEvidenceKey?[]:evidence,label);
}
function highlight(evidence=[],label='Quote'){
  $('essay').replaceChildren();let marked=0;
  for(const segment of evidenceSegments(state.submission.input.text,evidence)){
    const e=node(segment.highlighted?'mark':'span',segment.text);$('essay').append(e);if(segment.highlighted)marked++;
  }
  activeEvidenceKey=marked?evidenceKey(evidence):null;
  $('highlight-note').hidden=!marked;
  $('highlight-note').textContent=marked?`${label} · matches: ${marked}. Click the quote again to clear the highlight.`:'';
  syncQuoteButtons();
  if(marked)$('essay').querySelector('mark').scrollIntoView({block:'nearest',behavior:'smooth'});
}
function drawSubmission(){
  $('welcome').hidden=true;$('workspace').hidden=false;
  const s=state.submission;$('work-title').textContent=s.source_submission_id;
  $('work-meta').textContent=`Assignment ${s.input.assignment_id}`;
  $('assignment-text').textContent=s.input.prompt;$('rubric-version').textContent=`Rubric: ${s.input.rubric_version}`;
  highlight();drawList();drawRun();drawEditor();url();
}
async function openSubmission(id,reviewId=null,runId=null){
  const submission=await api.getSubmission(id), historyData=await api.submissionHistory(id);
  let review=reviewId?await api.getReview(reviewId):null;
  if(!review && !runId){const own=historyData.reviews.filter(r=>r.origin==='native');if(own.length)review=await api.getReview(own.at(-1).review_id);}
  if(review && review.submission_id!==id)throw new Error('This review belongs to another submission.');
  const chosen=review ? review.run_id : (runId ?? historyData.runs.at(-1)?.run_id);
  const run=chosen?await api.getRun(chosen):null;
  if(run && run.submission_id!==id)throw new Error('This analysis belongs to another submission.');
  clearTimeout(state.timer);state.epoch++;Object.assign(state,{submission,review,run,dirty:false,conflict:false});
  $('history-panel').hidden=true;notice('');drawSubmission();if(run&&!terminal(run))poll(state.epoch);
  const unanswered=pendingRun(id);
  if(unanswered)notice('No response received yet. Click Get suggested scores to retry the same request.');
}
function drawRun(){
  const run=state.run, box=$('run-status');box.replaceChildren();box.className='run-status';
  if(!run){box.textContent=state.review?'Manual review':'Work saved. Get suggested scores or start a manual review.';}
  else{
    box.append(node('strong',states[run.state]),node('span',time(run.created_at)));
    if(run.state==='needs_manual_review'||run.state==='failed')box.classList.add('warning');
    if(!run.primary&&terminal(run)){
      const timedOut=(run.warnings??[]).some(w=>w.includes('timeout'));
      box.append(node('div',timedOut?'Grading took too long. Retry or review the work manually.':'Could not obtain complete scores. Review manually or retry the analysis.','meta'));
    }
    if(!terminal(run)){const refresh=node('button','Check status','text-button');refresh.onclick=()=>poll(state.epoch);box.append(refresh);}
  }
  drawSuggestions();controls();
}
function drawSuggestions(){
  const run=state.run;
  const slots=[...$('score-fields').querySelectorAll('[data-suggestion-for]')];
  for(const slot of slots)slot.replaceChildren();
  $('suggestions').replaceChildren();
  const groups=suggestionGroups(run).filter(g=>g.kind==='primary');
  if(!groups.length)$('suggestions').append(node('p',run&&!terminal(run)?'Suggestions will appear after analysis. You can already start a manual review.':'No validated suggestions yet. The rubric is available in the review form.','empty-note'));
  for(const group of groups){
    $('suggestions').append(node('p',`${group.title}${group.grade?' · '+gradeLabel(group.grade):' · no overall grade calculated'}`,'empty-note'));
    for(const c of group.criteria){
      const slot=state.review?slots.find(x=>x.dataset.suggestionFor===c.criterion):null;
      const card=node('div',undefined,'criterion'), head=node('div',undefined,'criterion-title');
      if(slot)card.append(node('small',group.title));
      const criterion=state.submission.input.criteria.find(x=>x.criterion===c.criterion);
      const title=node(c.evidence.length?'button':'span',criterion?.name??c.criterion);
      if(c.evidence.length){title.type='button';title.dataset.reading='';title.dataset.evidenceKey=evidenceKey(c.evidence);title.onclick=()=>toggleHighlight(c.evidence,`Criterion: ${criterion?.name??c.criterion}`);}
      head.append(title,node('span',c.score===null?'No score':`${c.score} / 4`,'score-badge'));card.append(head);
      if(c.short_rationale)card.append(node('p',displayEscaped(c.short_rationale)));
      if(!c.evidence.length)card.append(node('p',c.evidence_status==='unavailable_in_local_ml'?'Evidence quotes are unavailable for this score.':'No quotes provided. The reviewer must assess whether the reasoning is sufficient.','muted'));
      for(const quote of c.evidence){const b=node('button',`«${quote.quote}»`,'quote-button');b.type='button';b.dataset.reading='';b.dataset.evidenceKey=evidenceKey([quote]);b.onclick=()=>toggleHighlight([quote],criterion?.name??c.criterion);card.append(b);}
      if(c.evidence.length)card.append(node('small','The quote matches the source text. You must assess whether it supports the score.'));
      if(criterion && Number.isInteger(c.score)){
        const descriptor=criterion.descriptors.find(x=>x.band===c.score)?.descriptor;
        if(descriptor)card.append(node('p',`Rubric for ${c.score}/4: ${descriptor}`,'score-descriptor'));
      }
      if(criterion&&!slot)card.append(rubricDetails(criterion));(slot??$('suggestions')).append(card);
    }
  }
  syncQuoteButtons();
  for(const slot of slots)if(!slot.childElementCount)slot.append(node('p',state.run?'No validated suggestion for this criterion. Use the rubric to assign a score.':'Manual review — you assign the score.','muted'));
}
function rubricDetails(c){const d=node('details',undefined,'rubric');d.append(node('summary','Rubric descriptors'));const list=node('ol');for(const level of [...c.descriptors].sort((a,b)=>a.band-b.band))list.append(node('li',level.descriptor));d.append(list);return d;}
function drawEditor(){
  $('score-fields').replaceChildren();$('feedback').value='';$('human-confirm').checked=false;$('final-band').hidden=true;
  if(!state.review){drawSuggestions();controls();return;}
  const r=state.review;let draft={scores:r.scores,feedback:r.feedback,correction_reasons:r.correction_reasons};
  const scratch=storage.get('draft:'+r.review_id);
  if(scratch && r.status==='draft' && r.origin==='native'){
    draft=scratch;state.dirty=true;state.conflict=scratch.expected_revision!==r.revision;
    notice(state.conflict?'Local edits restored, but the server version has changed. Compare before saving.':'Unsaved edits restored from this tab.');
  }
  $('review-meta').textContent=`${reviewerName(r.reviewer_pseudonym)} · ${time(r.created_at)}`;
  for(const [index,c] of state.submission.input.criteria.entries()){
    const row=node('div',undefined,'score-row'),line=node('div',undefined,'score-line');
    row.append(node('h4',c.name,'review-criterion-title'));
    const slot=node('div',undefined,'criterion-suggestions');slot.dataset.suggestionFor=c.criterion;row.append(slot);
    const label=node('label','Your score · '+c.name);label.htmlFor='score-'+index;const select=node('select');select.id=label.htmlFor;select.dataset.criterion=c.criterion;
    const empty=node('option','—');empty.value='';select.append(empty);for(let n=1;n<=4;n++){const option=node('option',String(n));option.value=String(n);select.append(option);}
    select.value=String(draft.scores[c.criterion]??'');select.onchange=changed;line.append(label,select);row.append(line,rubricDetails(c));
    const whyLabel=node('label','Reason for changing the score','reason');whyLabel.htmlFor='reason-'+index;
    const why=node('input');why.id=whyLabel.htmlFor;why.dataset.reason=c.criterion;why.maxLength=2000;why.placeholder='Required when changing a suggested score';why.value=draft.correction_reasons[c.criterion]??'';why.oninput=changed;
    row.append(whyLabel,why);$('score-fields').append(row);
  }
  $('feedback').value=draft.feedback;
  if(r.status==='finalized'){$('final-band').hidden=false;$('final-band').textContent=`Final grade: ${gradeLabel(r.grade_band)}. Version ${r.revision}.`;$('human-confirm').checked=r.human_feedback_confirmed;}
  drawSuggestions();controls();
}
async function poll(epoch){
  clearTimeout(state.timer);if(!state.run||epoch!==state.epoch)return;
  const id=state.run.run_id;
  try{const run=await api.getRun(id);if(epoch!==state.epoch||id!==state.run?.run_id)return;
    if(state.pollFailures){state.pollFailures=0;notice('Connection restored. Analysis status updated.');}
    // Unchanged status: keep the DOM (and keyboard focus) as it is.
    if(JSON.stringify(run)!==JSON.stringify(state.run)){state.run=run;drawRun();}
    if(!terminal(run))state.timer=setTimeout(()=>poll(epoch),pollDelay(0));
  }catch{if(epoch!==state.epoch)return;state.pollFailures++;
    const delay=pollDelay(state.pollFailures);
    notice(`Could not retrieve analysis status. Your input is retained. Checking again in ${Math.round(delay/1000)} seconds, or click Check status.`,true);
    state.timer=setTimeout(()=>poll(epoch),delay);}
}
async function saveDraft(keepConfirmation=false){
  if(!state.review||state.review.status!=='draft')throw new Error('Open an editable review first.');
  const sent=draftValue();let saved;
  try{saved=await api.saveDraft(state.review.review_id,sent);}
  catch(e){
    if(e.code!=='stale_revision')throw e;
    // A retry after a lost response: accept only an exact match of the next revision.
    const server=await api.getReview(state.review.review_id);
    if(!draftCommitted(server,sent))throw e;
    saved=server;
  }
  state.review=saved;state.dirty=false;state.conflict=false;state.stashFailed=false;storage.remove('draft:'+saved.review_id);
  // Finalization saves first; the teacher just confirmed exactly this content, so a lost
  // finalize response must not silently clear the confirmation before the retry.
  if(!keepConfirmation)$('human-confirm').checked=false;controls();return saved;
}
async function historyView(){
  const data=await api.submissionHistory(state.submission.submission_id);$('history-content').replaceChildren();
  for(const run of data.runs.slice(-1)){
    const row=node('div',undefined,'history-row');row.append(node('strong',`Latest analysis · ${states[run.state]}`),node('p',time(run.created_at),'muted'));
    const open=node('button','View suggestion','secondary');open.onclick=()=>{if(!state.busy&&leaveAllowed())action(()=>openSubmission(state.submission.submission_id,null,run.run_id));};row.append(open);$('history-content').append(row);
  }
  for(const review of [...data.reviews].reverse()){
    const row=node('div',undefined,'history-row');row.append(node('strong',`${reviewerName(review.reviewer_pseudonym)} · ${review.status==='finalized'?'Finalized':'Draft'} · version ${review.revision}`),node('p',time(review.updated_at),'muted'));
    const open=node('button','View decision','secondary');open.onclick=()=>{if(!state.busy&&leaveAllowed())action(()=>openSubmission(state.submission.submission_id,review.review_id));};row.append(open);
    const revisions=node('button','Version history','text-button');revisions.onclick=()=>action(async()=>{
      const h=await api.reviewHistory(review.review_id);revisions.remove();
      const ordered=[...h.revisions].sort((a,b)=>a.revision-b.revision);
      for(let index=ordered.length-1;index>=0;index--){
        const r=ordered[index],previous=ordered[index-1],changes=revisionChanges(previous,r);
        const detail=node('details',undefined,'revision-detail');detail.open=index===ordered.length-1;
        detail.append(node('summary',`Version ${r.revision} · ${reviewStatusLabel(r.status)} · ${time(r.saved_at)}`));
        detail.append(node('p',previous?`Changes since version ${previous.revision}`:'Review started','muted'));
        for(const change of changes){
          const label=change.field==='scores'?`Score · ${criterionLabel(change.criterion)}`:change.field==='correction_reasons'?`Reason · ${criterionLabel(change.criterion)}`:change.field==='feedback'?'Feedback':'Status';
          const block=node('div',undefined,'revision-change');block.append(node('strong',label));
          const format=value=>value===null||value===''?'Not set':change.field==='status'?reviewStatusLabel(value):String(value);
          block.append(node('p',`Before: ${format(change.before)}`,'revision-before'),node('p',`After: ${format(change.after)}`,'revision-after'));detail.append(block);
        }
        if(!changes.length)detail.append(node('p','Scores, feedback and status are unchanged.'));
        if(r.grade_band)detail.append(node('p',`Overall grade: ${gradeLabel(r.grade_band)}`));
        const snapshot=node('details');snapshot.append(node('summary','Full decision for this version'),node('p',Object.entries(r.scores).map(([k,v])=>`${criterionLabel(k)}: ${v}`).join(' · ')||'No scores assigned'),node('p',r.feedback||'No feedback provided'));
        if(Object.keys(r.correction_reasons).length)snapshot.append(node('p','Reasons: '+Object.entries(r.correction_reasons).map(([k,v])=>`${criterionLabel(k)}: ${v}`).join(', ')));
        detail.append(snapshot);row.append(detail);
      }
    });row.append(revisions);$('history-content').append(row);
  }
  if(!data.runs.length&&!data.reviews.length)$('history-content').append(node('p','This work has no history yet.'));
  $('history-panel').hidden=false;$('history-panel').scrollIntoView({behavior:'smooth',block:'start'});
}
let searchTimer;
$('search').oninput=()=>{clearTimeout(searchTimer);++catalogRequest;searchTimer=setTimeout(()=>loadList(false,true).catch(e=>notice(e.message,true)),250);};
$('work-filter').onchange=()=>{clearTimeout(searchTimer);loadList(false,true).catch(e=>notice(e.message,true));};
$('refresh-list').onclick=()=>action(()=>loadList());$('load-more').onclick=()=>action(()=>loadList(true));
$('feedback').oninput=changed;
$('reviewer').replaceChildren(...reviewers.map(r=>new Option(r.name,r.id)));
$('reviewer').value=reviewers.some(r=>r.id===storage.get('selected-reviewer'))?storage.get('selected-reviewer'):reviewers[0].id;
$('analyze').onclick=()=>action(async()=>{
  await checkAvailability();
  if(!state.availability?.ready)throw new Error(state.availability?.message??'Checking availability.');
  if(state.dirty)await saveDraft();
  const scope='run:'+state.submission.submission_id+':local_ml';
  const command=operation(scope,{requested_mode:'local_ml'});
  let run;
  // A definite 4xx answer means nothing was created: drop the key. A timeout/network drop keeps it.
  try{run=await api.startRun(state.submission.submission_id,command);}catch(e){if(e.status>=400&&e.status<500)completed(scope);throw e;}
  completed(scope);
  clearTimeout(state.timer);state.epoch++;Object.assign(state,{run,review:null,dirty:false,conflict:false});
  drawRun();drawEditor();url();notice('Analysis started. You can begin reviewing the work now.');
  if(!terminal(run))poll(state.epoch);await loadList();
});
function startReview(manual=false,acceptAll=false){return action(async()=>{
  if(acceptAll&&!canAcceptAll(state.run,state.submission?.input.criteria))throw new Error('Complete valid suggestions are required to accept all scores.');
  const pseudonym=$('reviewer').value;
  if(!reviewers.some(r=>r.id===pseudonym))throw new Error('Choose a reviewer.');
  storage.put('selected-reviewer',pseudonym);
  const selectedRun=manual?null:state.run.run_id;
  const scope='review:'+(selectedRun??('manual:'+state.submission.submission_id));
  const command=operation(scope,{run_id:selectedRun,reviewer_pseudonym:pseudonym});
  try{state.review=await api.startReview(state.submission.submission_id,command);}catch(e){if(e.status===422)completed(scope);throw e;}
  completed(scope);if(manual){clearTimeout(state.timer);state.epoch++;state.run=null;drawRun();}state.dirty=false;state.conflict=false;drawEditor();url();notice('Review session opened.');
  // The clicked button is now hidden: move keyboard focus to the first decision field.
  if(acceptAll){
    const scores=primaryScores(state.run);
    for(const field of $('score-fields').querySelectorAll('select[data-criterion]'))field.value=String(scores[field.dataset.criterion]);
    changed();await saveDraft();notice('All suggested scores accepted. Write your feedback, then finalize the review.');
  }
  state.focusAfter=()=>acceptAll?$('feedback'):$('score-fields').querySelector('select');await loadList();
});}
$('accept-scores').onclick=()=>startReview(false,true);
$('start-review').onclick=()=>startReview(false);
$('manual-review').onclick=()=>startReview(true);
$('copy-scores').onclick=()=>{if(state.busy)return;const scores=primaryScores(state.run);for(const field of $('score-fields').querySelectorAll('select'))field.value=String(scores[field.dataset.criterion]??'');changed();};
$('save-draft').onclick=()=>action(async()=>{await saveDraft();notice('Draft saved. It will remain available after restarting the application.');},true);
$('reload-review').onclick=()=>{if(!confirm('Replace local input with the server version? Copy any edits you want to keep first.'))return;action(async()=>{
  const review=await api.getReview(state.review.review_id);storage.remove('draft:'+review.review_id);state.review=review;state.dirty=false;state.conflict=false;drawEditor();notice('Server version loaded.');
});};
$('review-form').onsubmit=event=>{event.preventDefault();action(async()=>{
  const confirmed=$('human-confirm').checked;
  const problem=finalizationProblem(state.submission.input.criteria,draftValue(),state.run,confirmed);if(problem)throw new Error(problem);
  if(state.dirty)await saveDraft(true);
  const scope='final:'+state.review.review_id+':'+state.review.revision;
  const command=operation(scope,{expected_revision:state.review.revision,human_feedback_confirmed:confirmed});
  state.review=await api.finalize(state.review.review_id,command);completed(scope);storage.remove('draft:'+state.review.review_id);state.dirty=false;
  drawEditor();notice('Decision finalized and saved in history.');await loadList();
},true);};
$('open-history').onclick=()=>action(historyView);$('close-history').onclick=()=>{$('history-panel').hidden=true;};
window.addEventListener('beforeunload',event=>{stash();if(state.dirty||state.busy){event.preventDefault();event.returnValue='';}});
document.querySelector('.brand').onclick=event=>{if(!leaveAllowed())event.preventDefault();};
await checkAvailability();
await action(async()=>{await loadList();let p=new URLSearchParams(location.search);
  const restoring=!['submission','review','run'].some(key=>p.has(key));
  if(restoring){const saved=storage.get('last-workspace');if(typeof saved==='string')p=new URLSearchParams(saved);}
  let submission=p.get('submission');
  // A shared link may carry only a review or run ID; resolve its work on the server.
  if(!submission&&p.get('review'))submission=(await api.getReview(p.get('review'))).submission_id;
  else if(!submission&&p.get('run'))submission=(await api.getRun(p.get('run'))).submission_id;
  if(submission){
    try{await openSubmission(submission,p.get('review'),p.get('run'));}
    catch(e){if(restoring&&e.status===404){storage.remove('last-workspace');notice('The previous review is unavailable. Select work from the list.');}else throw e;}
  }});

mountSubmissionForm({api,canOpen:()=>!state.busy&&leaveAllowed(),onCreated:async s=>{await action(async()=>{await loadList();await openSubmission(s.submission_id);notice('Work saved. You can now get suggested scores.');});}});
