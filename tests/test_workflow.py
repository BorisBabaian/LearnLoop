"""Synthetic local workflow and failure tests, not the held-out student test set."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
import pytest

from test_contracts import request, response
from test_grading_runs import LocalFixture, ProviderFixture
from learnloop.api import create_app
from learnloop.archive_labels import ArchiveLabelStore
from learnloop.domain.inputs import GradingTarget
from learnloop.domain.workflow import ReviewFinalize
from learnloop.providers.base import ProviderConfig, ProviderResponse
from learnloop.providers.runner import ProviderRunner
from learnloop.domain.contracts import Usage


@pytest.fixture
def app_factory(tmp_path, monkeypatch):
    monkeypatch.setattr('learnloop.grading_service.load_trusted', lambda _: LocalFixture())
    def factory(provider=None, **kwargs):
        provider = provider or ProviderFixture(error='connection_refused')
        return create_app(db_path=tmp_path/'workflow.sqlite3',
                          provider_runner=ProviderRunner(provider, ProviderConfig(provider='ollama')), **kwargs)
    return factory


def prepare(client, mode='llm', suffix=''):
    created = client.post('/api/submissions', json={'input':request().model_dump(mode='json'), 'data_version':'fixture-v1'})
    assert created.status_code == 201
    sid = created.json()['submission_id']
    body = {'idempotency_key':'analysis'+suffix, 'requested_mode':mode}
    started = client.post(f'/api/submissions/{sid}/runs', json=body)
    assert started.status_code in (200,202)
    run_id = started.json()['run_id']
    client.app.state.grading_service.wait(run_id)
    opened = client.post(f'/api/submissions/{sid}/reviews', json={
        'idempotency_key':'session'+suffix, 'reviewer_pseudonym':'teacher_01', 'run_id':run_id})
    assert opened.status_code == 201
    return sid, run_id, opened.json()['review_id']


def draft(revision=0, **updates):
    return {'expected_revision':revision, 'scores':{'position':2,'reasoning':3,'evidence':4},
            'feedback':'Мой собственный отзыв: уточните причинную связь.', 'correction_reasons':{}, **updates}


def final_body(revision=1, key='final-1'):
    return {'expected_revision':revision, 'idempotency_key':key, 'human_feedback_confirmed':True}


def test_draft_restart_manual_finalize_idempotency_history_and_blind_reference(app_factory, tmp_path):
    labels = ArchiveLabelStore(tmp_path/'labels.sqlite3')
    with TestClient(app_factory(labels_path=labels.path)) as client:
        sid, run_id, rid = prepare(client)
        reference = GradingTarget(submission_id='archive-fixture', rubric_scores={'position':4,'reasoning':4,'evidence':4}, grade_band='Distinction')
        labels.put(sid, reference, data_version='PRIVATE_REFERENCE_SENTINEL')
        assert client.get(f'/api/reviews/{rid}/reference').status_code == 409
        for path in ['/api/submissions', f'/api/submissions/{sid}', f'/api/runs/{run_id}',
                     f'/api/reviews/{rid}', f'/api/reviews/{rid}/history', f'/api/submissions/{sid}/history', '/api/analytics/summary']:
            result = client.get(path)
            assert result.status_code == 200 and 'PRIVATE_REFERENCE_SENTINEL' not in result.text
            assert 'rubric_scores' not in result.text
        saved = client.put(f'/api/reviews/{rid}/draft', json=draft()).json()
        assert saved['revision'] == 1 and saved['status'] == 'draft'
        original_text = client.get(f'/api/submissions/{sid}').json()['input']['text']
    with TestClient(app_factory(labels_path=labels.path)) as client:
        assert client.get(f'/api/reviews/{rid}').json() == saved
        assert client.get(f'/api/submissions/{sid}').json()['input']['text'] == original_text
        assert client.put(f'/api/reviews/{rid}/draft', json=draft()).status_code == 409
        assert client.get(f'/api/reviews/{rid}').json() == saved
        before_run = client.get(f'/api/runs/{run_id}').json()
        assert before_run['state'] == 'needs_manual_review' and before_run['primary'] is None
        completed = client.post(f'/api/reviews/{rid}/finalize', json=final_body())
        assert completed.status_code == 200
        body = completed.json()
        assert body['revision'] == 2 and body['grade_band'] == 'Merit' and body['status'] == 'finalized'
        assert body['reviewer_pseudonym'] == 'teacher_01' and body['run_id'] == run_id
        assert client.post(f'/api/reviews/{rid}/finalize', json=final_body()).json() == body
        assert client.post(f'/api/reviews/{rid}/finalize', json=final_body(2,'different-key')).status_code == 409
        assert client.put(f'/api/reviews/{rid}/draft', json=draft(2)).status_code == 409
        assert client.get(f'/api/runs/{run_id}').json() == before_run
        history = client.get(f'/api/reviews/{rid}/history').json()['revisions']
        assert [x['status'] for x in history] == ['draft','draft','finalized']
        assert client.get(f'/api/reviews/{rid}/reference').json()['reference']['data_version'] == 'PRIVATE_REFERENCE_SENTINEL'
        with client.app.state.store.connect() as db:
            assert db.execute("SELECT COUNT(*) FROM events WHERE event_type='review_finalized'").fetchone()[0] == 1
            assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='archive_labels'").fetchone()
        summary = client.get('/api/analytics/summary').json()
        assert summary['finalized_reviews'] == 1 and summary['comparable_reviews'] == 0
        assert summary['correction_rate'] is None and summary['provider_model_fee_usd']['total'] is None


@pytest.mark.parametrize('bad_score', [0,5,True,False,2.0,'3'])
def test_scores_strict_on_server_and_unknown_parameters_rejected(app_factory, bad_score):
    with TestClient(app_factory()) as client:
        sid, _, rid = prepare(client)
        body = draft(); body['scores']['position'] = bad_score
        assert client.put(f'/api/reviews/{rid}/draft', json=body).status_code == 422
        assert client.get(f'/api/reviews/{rid}').json()['revision'] == 0
        for unsafe in ({'provider_url':'http://evil.test'}, {'model_path':'/private/secret'}, {'rubric_scores':{'position':4}}):
            response = client.post(f'/api/submissions/{sid}/runs', json={'idempotency_key':'unsafe','requested_mode':'llm',**unsafe})
            assert response.status_code == 422 and '/private/secret' not in response.text and 'evil.test' not in response.text


@pytest.mark.parametrize('change', ['missing','extra','blank_feedback','no_confirm','bool_as_confirm','stale'])
def test_finalize_validation_preserves_draft(app_factory, change):
    with TestClient(app_factory()) as client:
        _, _, rid = prepare(client)
        body = draft()
        if change == 'missing': body['scores'].pop('position')
        if change == 'extra': body['scores']['language'] = 3
        if change == 'blank_feedback': body['feedback'] = ' \n\t'
        saved = client.put(f'/api/reviews/{rid}/draft', json=body)
        if change == 'extra':
            assert saved.status_code == 422
            return
        final = final_body()
        if change == 'no_confirm': final['human_feedback_confirmed'] = False
        if change == 'bool_as_confirm': final['human_feedback_confirmed'] = 1
        if change == 'stale': final['expected_revision'] = 0
        result = client.post(f'/api/reviews/{rid}/finalize', json=final)
        assert result.status_code == (409 if change == 'stale' else 422)
        assert client.get(f'/api/reviews/{rid}').json() == saved.json()


def test_correction_reasons_and_analytics_denominators(app_factory):
    with TestClient(app_factory()) as client:
        _, _, rid = prepare(client, 'local_ml')  # fixture ML scores all 3.
        body = draft()
        client.put(f'/api/reviews/{rid}/draft', json=body)
        assert client.post(f'/api/reviews/{rid}/finalize', json=final_body()).json()['error']['code'] == 'correction_reason_required'
        body.update(expected_revision=1, correction_reasons={'position':'Позиция не вполне ясна.','evidence':'Примеры достаточно конкретны.'})
        assert client.put(f'/api/reviews/{rid}/draft', json=body).status_code == 200
        assert client.post(f'/api/reviews/{rid}/finalize', json=final_body(2)).status_code == 200
        summary = client.get('/api/analytics/summary').json()
        assert summary['comparable_reviews'] == summary['corrected_reviews'] == 1
        assert summary['correction_rate'] == 1
        assert summary['criterion_corrections']['position'] == {'comparisons':1,'corrections':1}
        assert summary['criterion_corrections']['reasoning'] == {'comparisons':1,'corrections':0}
        assert summary['review_elapsed_seconds']['n'] == 1


def test_duplicate_run_and_concurrent_finalization(app_factory):
    provider = ProviderFixture(error='connection_refused')
    with TestClient(app_factory(provider)) as client:
        sid, run_id, rid = prepare(client)
        duplicate = client.post(f'/api/submissions/{sid}/runs', json={'idempotency_key':'analysis','requested_mode':'llm'})
        assert duplicate.json()['run_id'] == run_id and len(provider.calls) == 1
        assert client.post(f'/api/submissions/{sid}/runs', json={'idempotency_key':'analysis','requested_mode':'hybrid'}).status_code == 409
        client.put(f'/api/reviews/{rid}/draft', json=draft())
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: client.post(f'/api/reviews/{rid}/finalize', json=final_body()), [1,2]))
        assert all(r.status_code == 200 for r in results)
        assert results[0].json() == results[1].json()


def test_finalization_transaction_rolls_back(app_factory, monkeypatch):
    import learnloop.workflow_store as module
    with TestClient(app_factory()) as client:
        _, _, rid = prepare(client)
        saved = client.put(f'/api/reviews/{rid}/draft', json=draft()).json()
        def broken(*args, **kwargs): raise RuntimeError('PRIVATE_SECRET_PATH')
        monkeypatch.setattr(module, 'log_event', broken)
        result = client.post(f'/api/reviews/{rid}/finalize', json=final_body())
        assert result.status_code == 500 and 'PRIVATE_SECRET_PATH' not in result.text
        assert client.get(f'/api/reviews/{rid}').json() == saved
        with client.app.state.store.connect() as db:
            assert db.execute("SELECT COUNT(*) FROM review_revisions WHERE status='finalized' AND review_id=?",(rid,)).fetchone()[0] == 0
            assert db.execute('SELECT COUNT(*) FROM idempotency_receipts WHERE scope=?',('review-finalize:'+rid,)).fetchone()[0] == 0


def test_unknown_ids_and_reference_gate_does_not_read_labels(app_factory):
    class ForbiddenLabels:
        def get(self, _): raise AssertionError('Labels accessed before finalization')
    with TestClient(app_factory()) as client:
        _, _, rid = prepare(client)
        client.app.state.archive_labels = ForbiddenLabels()
        assert client.get(f'/api/reviews/{rid}/reference?role=Director').status_code == 409
        for path in ['/api/submissions/missing','/api/runs/missing','/api/reviews/missing','/api/reviews/missing/reference',
                     '/api/submissions/missing/history','/api/reviews/missing/history']:
            assert client.get(path).status_code == 404
        assert client.put('/api/reviews/missing/draft',json=draft()).status_code == 404
        assert client.post('/api/reviews/missing/finalize',json=final_body()).status_code == 404


def test_raw_provider_output_remains_private(app_factory):
    raw = response(); raw['criteria'][0]['evidence'] = ['PRIVATE_RAW_SECRET<script>alert(1)</script>']
    class Provider:
        def generate(self, value, **kwargs):
            return ProviderResponse(json.dumps(raw), Usage(), {'private_path':'PRIVATE_CONFIG_SECRET'}, request_sent=True,
                                    wire_response='PRIVATE_WIRE_SECRET')
    with TestClient(app_factory(Provider())) as client:
        sid, run_id, rid = prepare(client)
        for path in [f'/api/runs/{run_id}',f'/api/submissions/{sid}',f'/api/reviews/{rid}', '/api/analytics/summary']:
            result = client.get(path)
            assert result.headers['content-type'].startswith('application/json')
            assert 'PRIVATE_' not in result.text
        with client.app.state.store.connect() as db:
            assert 'PRIVATE_RAW_SECRET' in db.execute('SELECT raw_response FROM validation_runs LIMIT 1').fetchone()[0]
            assert db.execute('SELECT COUNT(*) FROM criterion_suggestions').fetchone()[0] == 4  # 2 valid parts x 2 attempts.
            for row in db.execute('SELECT * FROM evidence_spans'):
                assert request().text[row['start']:row['end']] == row['quote']


def test_localhost_guard_and_navigation_is_not_auth(app_factory):
    with TestClient(app_factory()) as client:
        assert client.get('/api/config').json()['role_switch_is_authorization'] is False
        assert client.get('/api/submissions', headers={'host':'evil.example'}).status_code == 403
    with TestClient(app_factory(), client=('198.51.100.10', 12345)) as remote:
        assert remote.get('/api/submissions').status_code == 403


def test_manual_session_without_inference_survives_restart(app_factory, monkeypatch):
    with TestClient(app_factory()) as client:
        def forbidden(*args, **kwargs):
            pytest.fail('Manual review must not start inference')
        monkeypatch.setattr(client.app.state.grading_service, 'start', forbidden)
        sid = client.post('/api/submissions', json={'input':request().model_dump(mode='json')}).json()['submission_id']
        command = {'idempotency_key':'manual-session', 'reviewer_pseudonym':'manual_teacher', 'run_id':None}
        opened = client.post(f'/api/submissions/{sid}/reviews', json=command)
        assert opened.status_code == 201
        session = opened.json(); rid = session['review_id']
        assert session['run_id'] is None
        assert client.post(f'/api/submissions/{sid}/reviews', json=command).json() == session
        bad = client.post(f'/api/submissions/{sid}/reviews', json={**command, 'idempotency_key':'bad', 'run_id':'missing-run'})
        assert bad.status_code == 404
        saved = client.put(f'/api/reviews/{rid}/draft', json=draft()).json()
    with TestClient(app_factory()) as client:
        assert client.get(f'/api/reviews/{rid}').json() == saved
        assert client.put(f'/api/reviews/{rid}/draft', json=draft()).status_code == 409
        finished = client.post(f'/api/reviews/{rid}/finalize', json=final_body())
        assert finished.status_code == 200
        assert finished.json()['grade_band'] == 'Merit'
        assert finished.json()['run_id'] is None
        assert client.post(f'/api/reviews/{rid}/finalize', json=final_body()).json() == finished.json()
        history = client.get(f'/api/submissions/{sid}/history').json()
        assert history['runs'] == [] and len(history['reviews']) == 1
        summary = client.get('/api/analytics/summary').json()
        assert summary['finalized_reviews'] == 1 and summary['comparable_reviews'] == 0
        assert summary['runs_by_mode_and_state'] == []


def test_v6_migration_preserves_existing_review_and_history(app_factory, monkeypatch):
    import learnloop.manual_migration as migration
    real_migration = migration.migrate_manual
    monkeypatch.setattr(migration, 'migrate_manual', lambda *args: None)
    with TestClient(app_factory()) as client:
        sid, run_id, rid = prepare(client)
        client.put(f'/api/reviews/{rid}/draft', json=draft())
        before = client.get(f'/api/reviews/{rid}').json()
        history = client.get(f'/api/submissions/{sid}/history').json()
        with client.app.state.store.connect() as db:
            assert db.execute('PRAGMA user_version').fetchone()[0] == 6
    monkeypatch.setattr(migration, 'migrate_manual', real_migration)
    with TestClient(app_factory()) as client:
        assert client.get(f'/api/reviews/{rid}').json() == before
        assert client.get(f'/api/submissions/{sid}/history').json() == history
        with client.app.state.store.connect() as db:
            assert db.execute('PRAGMA user_version').fetchone()[0] == 7
            assert db.execute('PRAGMA foreign_key_check').fetchall() == []
            assert db.execute('PRAGMA foreign_keys').fetchone()[0] == 1
            assert db.execute('SELECT backup_filename FROM schema_migrations WHERE version=7').fetchone()[0]
        manual = client.post(f'/api/submissions/{sid}/reviews', json={
            'idempotency_key':'manual-after-migration', 'reviewer_pseudonym':'teacher_manual'})
        assert manual.status_code == 201 and manual.json()['run_id'] is None
        assert client.post(f'/api/reviews/{rid}/finalize', json=final_body()).status_code == 200


def test_catalog_status_filters_search_and_latest_review(app_factory):
    with TestClient(app_factory()) as client:
        value=request().model_dump(mode='json');value['submission_id']='ПРОВЕРКА-01'
        sid=client.post('/api/submissions',json={'input':value}).json()['submission_id']
        def listing(status):
            return client.get('/api/submissions',params={'status':status,'search':'проверка','limit':1}).json()
        assert listing('pending')['total']==1
        session=client.post(f'/api/submissions/{sid}/reviews',json={'idempotency_key':'filter-review','reviewer_pseudonym':'filter_teacher'}).json()
        rid=session['review_id']
        assert listing('pending')['total']==0
        assert listing('draft')['items'][0]['review_status']=='draft'
        client.put(f'/api/reviews/{rid}/draft',json=draft())
        assert client.post(f'/api/reviews/{rid}/finalize',json=final_body()).status_code==200
        assert listing('finalized')['total']==1 and listing('draft')['total']==0
        assert client.get('/api/submissions',params={'status':'finalized','offset':1}).json()['items']==[]
        client.post(f'/api/submissions/{sid}/reviews',json={'idempotency_key':'new-filter-review','reviewer_pseudonym':'filter_teacher'})
        assert listing('draft')['total']==1 and listing('finalized')['total']==0
        assert client.get('/api/submissions?status=invalid').status_code==422


def test_filtered_review_analytics_preserves_denominators_and_privacy(app_factory):
    with TestClient(app_factory()) as client:
        sid,_,rid=prepare(client,'local_ml')
        client.put(f'/api/reviews/{rid}/draft',json=draft(correction_reasons={'position':'x','evidence':'y'}))
        assert client.post(f'/api/reviews/{rid}/finalize',json=final_body()).status_code==200
        manual=client.post(f'/api/submissions/{sid}/reviews',json={'idempotency_key':'analytics-manual','reviewer_pseudonym':'manual_teacher'}).json()['review_id']
        client.put(f'/api/reviews/{manual}/draft',json=draft())
        assert client.post(f'/api/reviews/{manual}/finalize',json=final_body()).status_code==200
        result=client.get('/api/analytics/reviews').json()
        assert (result['works'],result['sessions'],result['comparable'],result['corrected'],result['manual'])==(1,2,1,1,1)
        assert result['review_elapsed_seconds']['n']==2
        filtered=client.get('/api/analytics/reviews?reviewer=manual_teacher').json()
        assert filtered['finalized']==1 and filtered['comparable']==0 and filtered['criteria']=={}
        day=client.get(f'/api/reviews/{manual}').json()['updated_at'][:10]
        assert client.get('/api/analytics/reviews',params={'date_from':day,'date_to':day}).json()['sessions']==2
        assert client.get('/api/analytics/reviews?date_to=2000-01-01').json()['sessions']==0
        assert client.get('/api/analytics/reviews?date_from=2026-02-01&date_to=2026-01-01').status_code==422
        assert 'feedback' not in str(result) and 'rubric_scores' not in str(result)
