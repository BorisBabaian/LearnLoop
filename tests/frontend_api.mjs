import test from 'node:test';
import assert from 'node:assert/strict';
import {LearnLoopAPI, renderText} from '../web/static/api.mjs';

test('frontend uses documented backend paths and preserves operation keys', async () => {
  const calls = [];
  const api = new LearnLoopAPI(async (url, init) => {
    calls.push({url, ...init}); return {ok: true, json: async () => ({saved: true})};
  });
  await api.listSubmissions(); await api.createSubmission({input:{}}); await api.getSubmission('sub');
  const command = {idempotency_key:'same-click', requested_mode:'hybrid'};
  await api.startRun('sub', command); await api.startRun('sub', command);
  await api.getRun('run'); await api.startReview('sub',{run_id:'run'}); await api.getReview('review');
  await api.saveDraft('review',{expected_revision:1});
  await api.finalize('review',{idempotency_key:'same-final',expected_revision:2,human_feedback_confirmed:true});
  await api.reviewHistory('review'); await api.submissionHistory('sub'); await api.summary(); await api.reference('review');
  assert.deepEqual(calls.map(x=>[x.method,x.url]), [
    ['GET','/api/submissions?limit=50&offset=0'],['POST','/api/submissions'],['GET','/api/submissions/sub'],
    ['POST','/api/submissions/sub/runs'],['POST','/api/submissions/sub/runs'],['GET','/api/runs/run'],
    ['POST','/api/submissions/sub/reviews'],['GET','/api/reviews/review'],['PUT','/api/reviews/review/draft'],
    ['POST','/api/reviews/review/finalize'],['GET','/api/reviews/review/history'],
    ['GET','/api/submissions/sub/history'],['GET','/api/analytics/summary'],['GET','/api/reviews/review/reference']
  ]);
  assert.equal(calls[3].body,calls[4].body);
  assert.throws(()=>api.startRun('sub',{}),/ключ/);
  assert.throws(()=>api.finalize('review',{}),/ключ/);
});

test('client surfaces safe error and renders text without HTML execution', async () => {
  const api = new LearnLoopAPI(async () => ({ok:false,status:409,json:async()=>({error:{code:'stale_revision',message:'Загрузите ревизию'}})}));
  await assert.rejects(api.getReview('r'), error=>error.code==='stale_revision' && error.status===409);
  const node = {textContent:'', set innerHTML(_) { throw new Error('HTML must not be used'); }};
  renderText(node,'<script>unsafe()</script>');
  assert.equal(node.textContent,'<script>unsafe()</script>');
});
