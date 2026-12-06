"""Synthetic orchestration scenarios, never the held-out student test set."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import sqlite3
from threading import Event
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from test_contracts import request, response, context
from test_api import decision
from learnloop.api import create_app
from learnloop.domain.contracts import Usage
from learnloop.domain.grading import grade_band_from_scores
from learnloop.domain.runs import RunRequest, DraftInput, TERMINAL
from learnloop.domain.validation import valid_parts
from learnloop.grading_service import GradingService
from learnloop.models.baseline import LocalPrediction
from learnloop.providers.base import ProviderConfig, ProviderResponse
from learnloop.providers.runner import ProviderRunner
from learnloop.reviews import ReviewStore, DecisionInput
from learnloop.run_store import IdempotencyConflict, RunStore


class LocalFixture:
    def __init__(self, scores=None):
        self.scores = scores or {'position': 3, 'reasoning': 3, 'evidence': 3}
        self.calls = []

    def predict(self, value):
        self.calls.append(value.model_dump())
        return LocalPrediction(status='ok', scores=self.scores, grade_band=grade_band_from_scores(self.scores))


class ProviderFixture:
    def __init__(self, payload=None, error=None, entered=None, release=None, inspect=None):
        self.payload = response() if payload is None else payload
        self.error, self.entered, self.release, self.inspect = error, entered, release, inspect
        self.calls = []

    def generate(self, value, *, deadline, retry_issues=()):
        self.calls.append(value.to_model_input().model_dump())
        if self.inspect: self.inspect(value)
        if self.entered: self.entered.set()
        if self.release: self.release.wait(timeout=5)
        return ProviderResponse(None if self.error else json.dumps(self.payload), Usage(input_tokens=10, output_tokens=20),
                                {'provider': 'fixture'}, self.error, request_sent=True)


def setup(tmp_path, *, provider=None, local=True, timeout=1):
    store = ReviewStore(tmp_path/'runs.sqlite3'); store.initialize()
    ml = LocalFixture() if local else None
    provider = provider or ProviderFixture()
    service = GradingService('fixture-local')
    service.model = ml
    service.bind(store, provider_runner=ProviderRunner(provider, ProviderConfig(provider='ollama')),
                 run_timeout_seconds=timeout)
    return service, store, provider, ml


def run(service, mode='hybrid', **kwargs):
    return service.wait(service.start(RunRequest(input=request(), requested_mode=mode, **kwargs)).run_id)


def test_normal_hybrid_same_allowlist_and_draft_saved_before_provider(tmp_path):
    service, store, provider, ml = setup(tmp_path)
    def inspect(value):
        with store.connect() as db:
            assert db.execute('SELECT COUNT(*) FROM human_drafts').fetchone()[0] == 1
            snapshot = json.loads(db.execute('SELECT snapshot_json FROM grading_runs').fetchone()[0])
            assert snapshot['draft']['feedback'] == 'Private human draft'
    provider.inspect = inspect
    try:
        result = run(service, draft=DraftInput(feedback='Private human draft'))
        assert result.state == 'succeeded' and result.effective_mode == result.requested_mode == 'hybrid'
        assert result.primary.effective_mode == 'llm' and result.manual_review_required
        assert provider.calls == ml.calls == [request().to_model_input().model_dump()]
        assert 'Private human draft' not in json.dumps(provider.calls)
        local = result.components['local_ml'].outcome.accepted_result
        assert all(c.evidence == [] and c.evidence_status == 'unavailable_in_local_ml' for c in local.criteria)
        assert all(c.evidence for c in result.primary.criteria)
        assert store.get(result.review_id)['decisions'] == []
    finally: service.close()


@pytest.mark.parametrize('scores', [dict(position=1, reasoning=4, evidence=4), dict(position=2, reasoning=2, evidence=2)])
def test_disagreement_delta_or_band_no_voting(tmp_path, scores):
    service, _, _, ml = setup(tmp_path); ml.scores = scores
    try:
        result = run(service)
        assert result.disagreement and result.state == 'needs_manual_review'
        assert result.primary.grade_band == 'Merit'  # LLM retained, never average/vote.
        assert result.primary.criteria[0].score == 3
        assert 'model_disagreement_not_proven_error' in result.warnings
    finally: service.close()


@pytest.mark.parametrize('mode', ['llm', 'hybrid'])
@pytest.mark.parametrize('failure', ['quote', 'missing', 'abstain', 'invalid_score'])
def test_invalid_or_partial_llm_keeps_good_parts_without_partial_aggregate(tmp_path, mode, failure):
    raw = response()
    if failure == 'quote': raw['criteria'][0]['evidence'].append('FABRICATED_SECRET')
    elif failure == 'missing': raw['criteria'].pop(0)
    elif failure == 'abstain': raw['criteria'][0].update(score=None, status='abstain', evidence=[])
    else: raw['criteria'][0]['score'] = True
    service, store, provider, ml = setup(tmp_path, provider=ProviderFixture(raw))
    try:
        result = run(service, mode)
        assert result.state == 'needs_manual_review'
        component = result.components['llm']
        assert len(component.valid_parts) == 2
        assert not component.outcome.accepted_result or component.outcome.accepted_result.grade_band is None
        assert 'FABRICATED_SECRET' not in result.model_dump_json()
        if mode == 'hybrid':
            assert result.effective_mode == 'local_ml_fallback'
            assert result.primary.effective_mode == 'local_ml'
            assert 'llm_unavailable_local_ml_fallback' in result.warnings
        else:
            assert result.effective_mode == 'manual' and result.primary is None and not ml.calls
        assert len(provider.calls) == (1 if failure == 'abstain' else 2)
        with store.connect() as db:
            audits = db.execute('SELECT * FROM validation_runs WHERE parent_run_id=? AND response_format=?',
                                (result.run_id, 'criterion_suggestions_v1')).fetchall()
            assert len(audits) == len(provider.calls)
            if failure == 'quote':
                assert all('FABRICATED_SECRET' in a['raw_response'] and a['accepted_result_json'] is None for a in audits)
    finally: service.close()


@pytest.mark.parametrize('mode,local,effective', [('hybrid',True,'local_ml_fallback'), ('hybrid',False,'manual'), ('llm',True,'manual')])
def test_provider_unavailable_and_both_methods_unavailable(tmp_path, mode, local, effective):
    service, _, provider, ml = setup(tmp_path, provider=ProviderFixture(error='connection_refused'), local=local)
    try:
        result = run(service, mode)
        assert result.effective_mode == effective and result.state == 'needs_manual_review'
        assert bool(result.primary) == (effective == 'local_ml_fallback')
        if mode == 'llm': assert not ml.calls
    finally: service.close()


def test_local_only_never_initializes_provider(tmp_path):
    store = ReviewStore(tmp_path/'local.sqlite3'); store.initialize()
    def forbidden(): raise AssertionError('Local ML must not initialize LLM')
    service = GradingService('fixture'); service.model = LocalFixture()
    service.bind(store, provider_factory=forbidden)
    try:
        result = run(service, 'local_ml')
        assert result.state == 'succeeded' and result.effective_mode == 'local_ml'
        assert service.runs._provider is None
    finally: service.close()


def test_missing_ml_does_not_invent_hybrid_comparison(tmp_path):
    service, _, _, _ = setup(tmp_path, local=False)
    try:
        result = run(service)
        assert result.effective_mode == 'llm' and result.primary.effective_mode == 'llm'
        assert 'ml_comparison_unavailable' in result.warnings and not result.disagreement
    finally: service.close()


def test_scheduler_failure_is_saved_and_manual(tmp_path):
    service, store, provider, ml = setup(tmp_path)
    service.runs.pool.shutdown()
    try:
        result = run(service)
        assert result.state == 'failed' and result.effective_mode == 'manual' and result.primary is None
        assert 'scheduling_failed' in result.warnings
        assert store.get_contract_input(result.review_id) == request()
        assert not ml.calls and not provider.calls
    finally: service.close()


def test_model_input_mutation_cannot_poison_other_model(tmp_path):
    service, _, provider, ml = setup(tmp_path)
    original_predict = ml.predict
    def mutating_predict(value):
        result = original_predict(value)
        value.rubric.clear()
        return result
    ml.predict = mutating_predict
    try:
        result = run(service)
        assert result.state == 'succeeded'
        assert provider.calls[0] == request().to_model_input().model_dump()
    finally: service.close()


def test_timeout_double_click_busy_and_late_result_cannot_overwrite_human(tmp_path):
    entered, release = Event(), Event()
    provider = ProviderFixture(entered=entered, release=release)
    service, store, _, _ = setup(tmp_path, provider=provider, timeout=0.15)
    try:
        payload = RunRequest(input=request(), requested_mode='hybrid', draft=DraftInput(feedback='Before call'))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(service.start, [payload, payload]))
        assert results[0].run_id == results[1].run_id and entered.wait(1)
        first = service.wait(results[0].run_id)
        assert first.state == 'needs_manual_review' and 'run_timeout' in first.warnings
        assert first.effective_mode == 'local_ml_fallback'
        run_store = service.runs.store
        before = run_store.snapshot(first.run_id)
        assert run_store.save_draft(first.review_id, DraftInput(feedback='Edited while waiting', expected_revision=1))['revision'] == 2
        store.decide(first.review_id, DecisionInput.model_validate(decision()))
        different = payload.model_copy(update={'input': request().model_copy(update={'request_id':'different'})})
        busy = service.start(different)
        assert 'service_busy' in busy.warnings and busy.primary is None
        release.set(); service.runs.pool.shutdown(wait=True)
        assert run_store.get(first.run_id) == first
        assert run_store.snapshot(first.run_id) == before
        assert store.get(first.review_id)['decisions'][0]['feedback'] == decision()['feedback']
        assert len(provider.calls) == 1
        assert run_store.get_draft(first.review_id)['feedback'] == 'Edited while waiting'
        assert service.start(payload).run_id == first.run_id
    finally: release.set(); service.close()


def test_rerun_history_and_decisions_survive_restart_with_mode_export(tmp_path):
    service, store, provider, _ = setup(tmp_path, provider=ProviderFixture(error='connection_refused'))
    first = run(service, draft=DraftInput(feedback='Draft'))
    first_snapshot = service.runs.store.snapshot(first.run_id)
    store.decide(first.review_id, DecisionInput.model_validate(decision()))
    second_request = RunRequest(input=request().model_copy(update={'request_id':'explicit-rerun'}),
                                requested_mode='local_ml', review_id=first.review_id)
    second = service.wait(service.start(second_request).run_id)
    assert second.run_id != first.run_id and len(service.runs.store.history(first.review_id)) == 2
    assert service.runs.store.snapshot(first.run_id) == first_snapshot
    service.close(); store.initialize()
    fresh = RunStore(store)
    assert fresh.get(first.run_id) == first and fresh.get(second.run_id) == second
    assert store.get(first.review_id)['revision'] == 1
    rows = list(fresh.evaluation_rows())
    assert [(r['requested_mode'], r['effective_mode']) for r in rows] == [('hybrid','local_ml_fallback'),('local_ml','local_ml')]
    with store.connect() as db:
        events = [json.loads(r[0]) for r in db.execute("SELECT details_json FROM run_events WHERE state IN ('succeeded','needs_manual_review') ORDER BY event_id")]
        assert events[0]['requested_mode'] == 'hybrid' and events[0]['effective_mode'] == 'local_ml_fallback'
        with pytest.raises(sqlite3.IntegrityError, match='immutable'):
            db.execute('UPDATE grading_runs SET snapshot_json=? WHERE run_id=?', ('{}',first.run_id))


@pytest.mark.parametrize('running', [False, True])
def test_restart_recovers_queued_run_without_provider_replay(tmp_path, running):
    service, store, provider, _ = setup(tmp_path)
    payload = RunRequest(input=request(), requested_mode='hybrid', draft=DraftInput(feedback='Survives'))
    run_id, _ = service.runs.store.create(payload, {})
    if running: service.runs.store.mark_running(run_id)
    store.initialize()
    recovered = service.runs.store.get(run_id)
    assert recovered.state == 'needs_manual_review' and recovered.effective_mode == 'manual'
    assert service.runs.store.get_draft(recovered.review_id)['feedback'] == 'Survives'
    assert service.start(payload).run_id == run_id and not provider.calls
    service.close()


def test_idempotency_conflict_does_not_change_snapshot(tmp_path):
    service, _, provider, _ = setup(tmp_path)
    try:
        first = run(service)
        before = service.runs.store.snapshot(first.run_id)
        with pytest.raises(IdempotencyConflict): run(service, 'llm')
        assert service.runs.store.snapshot(first.run_id) == before and len(provider.calls) == 1
    finally: service.close()


def test_partial_salvage_does_not_accept_duplicate_or_mixed_invalid_quotes():
    raw = response()
    raw['criteria'].append(deepcopy(raw['criteria'][0]))
    parts = valid_parts(request(), json.dumps(raw), context())
    assert {c.criterion for c in parts} == {'reasoning','evidence'}
    raw = response(); raw['criteria'][0]['evidence'].append('not in text')
    assert {c.criterion for c in valid_parts(request(), json.dumps(raw), context())} == {'reasoning','evidence'}


def test_new_http_routes_and_mode_persistence(tmp_path, monkeypatch):
    monkeypatch.setattr('learnloop.grading_service.load_trusted', lambda _: LocalFixture())
    provider = ProviderFixture(error='connection_refused')
    app = create_app(db_path=tmp_path/'http.sqlite3', provider_runner=ProviderRunner(provider, ProviderConfig(provider='ollama')))
    with TestClient(app) as client:
        body = RunRequest(input=request(), requested_mode='hybrid').model_dump(mode='json')
        started = client.post('/v1/runs', json=body)
        assert started.status_code in (200,202)
        run_id = started.json()['run_id']
        final = app.state.grading_service.wait(run_id)
        saved = client.get('/v1/runs/'+run_id).json()
        assert saved == final.model_dump(mode='json')
        assert saved['requested_mode'] == 'hybrid' and saved['effective_mode'] == 'local_ml_fallback'
        assert client.post('/v1/runs', json=body).json()['run_id'] == run_id and len(provider.calls) == 1
        body['requested_mode'] = 'llm'
        assert client.post('/v1/runs', json=body).status_code == 409
        rid = saved['review_id']
        assert client.get(f'/v1/reviews/{rid}/draft').json()['revision'] == 1
        assert client.put(f'/v1/reviews/{rid}/draft', json={'feedback':'manual', 'expected_revision':1}).status_code == 200
        assert client.put(f'/v1/reviews/{rid}/draft', json={'feedback':'stale', 'expected_revision':1}).status_code == 409
        assert client.put(f'/v1/reviews/{rid}/draft', json={'scores':{'language':3}, 'expected_revision':2}).status_code == 422
        assert client.get(f'/v1/reviews/{rid}/draft').json()['revision'] == 2
        assert client.get('/v1/run-evaluation').json()['rows'][0]['effective_mode'] == 'local_ml_fallback'
        events = client.get('/v1/runs/'+run_id+'/events').json()
        assert [e['state'] for e in events] == ['queued','running','needs_manual_review']
        assert events[-1]['requested_mode'] == 'hybrid' and events[-1]['effective_mode'] == 'local_ml_fallback'
        assert client.get(f'/v1/reviews/{rid}/runs').json()[0]['run_id'] == run_id
        assert 'raw_response' not in json.dumps(saved)


def test_http_local_mode_works_without_provider_configuration(tmp_path, monkeypatch):
    monkeypatch.setattr('learnloop.grading_service.load_trusted', lambda _: LocalFixture())
    monkeypatch.setenv('LEARNLOOP_PROVIDER_CONFIG', str(tmp_path/'does-not-exist.toml'))
    app = create_app(db_path=tmp_path/'local-api.sqlite3')
    with TestClient(app) as client:
        assert client.post('/v1/grade', json=request().model_dump(mode='json')).status_code == 200
        assert app.state.grading_service.runs._provider is None


def test_service_schema_export_preserves_original_contract(tmp_path):
    from learnloop.domain.schemas import export_schemas, export_run_schemas
    old, _ = export_schemas(tmp_path)
    before = {p.name:p.read_bytes() for p in old.iterdir()}
    new, created = export_run_schemas(tmp_path)
    assert created and new.name == '1.1.0'
    assert not export_run_schemas(tmp_path)[1]
    assert {p.name:p.read_bytes() for p in old.iterdir()} == before


def test_finish_cannot_misreport_requested_mode(tmp_path):
    from learnloop.run_store import now
    service, _, _, _ = setup(tmp_path)
    try:
        run_id, _ = service.runs.store.create(RunRequest(input=request(), requested_mode='hybrid'), {})
        original = service.runs.store.get(run_id)
        forged = original.model_copy(update={'requested_mode':'llm', 'state':'needs_manual_review',
                                              'effective_mode':'manual', 'completed_at':now()})
        with pytest.raises(ValueError, match='metadata'):
            service.runs.store.finish(forged)
        assert service.runs.store.get(run_id) == original
    finally: service.close()
