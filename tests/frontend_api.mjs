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

test('a hung request hits the deadline; writes report an unknown outcome, reads do not', async () => {
  const hang = async (url, init) => new Promise((_, reject) =>
    init.signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError'))));
  const api = new LearnLoopAPI(hang, {timeoutMs: 20});
  await assert.rejects(api.saveDraft('r', {expected_revision: 1}),
    e => e.code === 'timeout' && e.uncertain === true && e.status === 0 && /Исход действия неизвестен/.test(e.message));
  await assert.rejects(api.getRun('run'), e => e.code === 'timeout' && e.uncertain === false);
});

test('the deadline also covers a response body that never finishes', async () => {
  const slowBody = async (url, init) => ({ok: true, status: 200, json: () => new Promise((_, reject) =>
    init.signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError'))))});
  const api = new LearnLoopAPI(slowBody, {timeoutMs: 20});
  await assert.rejects(api.startRun('sub', {idempotency_key: 'k'}), e => e.code === 'timeout' && e.uncertain === true);
});

test('a dropped connection is a network error with the same retry guidance', async () => {
  const api = new LearnLoopAPI(async () => { throw new TypeError('Failed to fetch'); });
  await assert.rejects(api.finalize('r', {idempotency_key: 'k', expected_revision: 2, human_feedback_confirmed: true}),
    e => e.code === 'network' && e.uncertain === true && /тот же ключ/.test(e.message));
  await assert.rejects(api.listSubmissions(), e => e.code === 'network' && e.uncertain === false);
});
