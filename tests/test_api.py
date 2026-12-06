import json
from threading import Event

from fastapi.testclient import TestClient
import pytest

from test_baseline import value, rows
from learnloop.api import create_app
from learnloop.models.baseline import fit_baseline, LocalBaseline, LocalPrediction
from learnloop.reviews import DecisionInput, ReviewStore


@pytest.fixture
def model(monkeypatch):
    model = fit_baseline(rows(), {})  # A labelled synthetic test fixture, never real test data.
    monkeypatch.setattr('learnloop.grading_service.load_trusted', lambda _: model)
    return model


def decision(scores=None, revision=0):
    return {'scores': scores or {'position': 2, 'reasoning': 3, 'evidence': 3},
            'feedback': 'Teacher-authored: explain the comparison group.', 'expected_revision': revision}


def test_grade_then_teacher_decisions_survive_restart(tmp_path, model):
    db = tmp_path/'reviews.sqlite3'
    with TestClient(create_app(db_path=db)) as client:
        response = client.post('/grade', json=value('new analysis never in the training fixture').model_dump())
        assert response.status_code == 200
        record = response.json()
        assert record['prediction']['evidence'] == []
        assert record['prediction']['evidence_status'] == 'unavailable_in_local_ml'
        assert record['manual_review_required'] and record['status'] == 'awaiting_review'
        assert not record['decisions']
        original = record['prediction']
        rid = record['review_id']
        result = client.post(f'/reviews/{rid}/decision', json=decision())
        assert result.status_code == 200
        updated = result.json()
        assert updated['prediction'] == original
        assert updated['decisions'][0]['grade_band'] == 'Merit'
        assert updated['decisions'][0]['feedback'] == decision()['feedback']
        assert not updated['manual_review_required']
        assert client.post(f'/reviews/{rid}/decision', json=decision()).status_code == 409
        corrected = client.post(f'/reviews/{rid}/decision', json=decision({'position': 4, 'reasoning': 4, 'evidence': 4}, 1)).json()
        assert len(corrected['decisions']) == 2 and corrected['revision'] == 2
        assert corrected['decisions'][1]['grade_band'] == 'Distinction'
        assert corrected['prediction'] == original
    with TestClient(create_app(db_path=db)) as client:
        stored = client.get(f'/reviews/{rid}').json()
        assert stored == corrected


@pytest.mark.parametrize('bad', ['blank', 'target', 'rubric', 'malformed'])
def test_invalid_input_never_echoes_or_saves_essay(tmp_path, model, bad):
    db = tmp_path/'reviews.sqlite3'
    payload = value('PRIVATE STUDENT ESSAY').model_dump()
    if bad == 'blank': payload['text'] = '   '
    if bad == 'target': payload['rubric_scores'] = {'position': 4}
    if bad == 'rubric': payload['rubric'][0]['levels'].pop()
    with TestClient(create_app(db_path=db)) as client:
        response = client.post('/grade', content='{"private":' if bad == 'malformed' else json.dumps(payload), headers={'Content-Type': 'application/json'})
        assert response.status_code == 422
        assert response.json()['error']['code'] == 'invalid_input'
        assert 'PRIVATE STUDENT ESSAY' not in response.text
        with client.app.state.store.connect() as conn:
            assert conn.execute('SELECT COUNT(*) FROM reviews').fetchone()[0] == 0


@pytest.mark.parametrize('failure', ['missing', 'broken', 'invalid_output', 'unsupported'])
def test_model_failures_preserve_input_and_allow_manual(tmp_path, monkeypatch, model, failure):
    if failure == 'missing':
        def loader(_): raise FileNotFoundError('/private/path/secret')
        monkeypatch.setattr('learnloop.grading_service.load_trusted', loader)
    elif failure == 'broken':
        def broken(_): raise RuntimeError('PRIVATE ESSAY')
        model.predict = broken
    elif failure == 'invalid_output':
        # Valid in isolation but inconsistent with the requested rubric.
        model.predict = lambda _: LocalPrediction(status='ok', scores={'language': 4}, grade_band='Distinction')
    else:
        model.models.pop('evidence')
    with TestClient(create_app(db_path=tmp_path/'reviews.sqlite3')) as client:
        payload = value('new input to preserve').model_dump()
        response = client.post('/grade', json=payload)
        assert response.status_code == (200 if failure == 'unsupported' else 503)
        assert '/private/path' not in response.text and 'PRIVATE ESSAY' not in response.text
        rid = response.json()['review_id']
        record = client.get(f'/reviews/{rid}').json()
        assert record['input'] == payload and record['manual_review_required']
        if failure == 'unsupported':
            assert record['prediction']['status'] == 'unsupported_criterion'
            assert record['prediction']['grade_band'] is None
        else:
            assert record['prediction'] is None
            assert record['error']['code'] in ('model_unavailable', 'inference_failed', 'invalid_model_output')
        result = client.post(f'/reviews/{rid}/decision', json=decision())
        assert result.status_code == 200 and result.json()['status'] == 'reviewed'
        manual = client.post('/reviews/manual', json=payload)
        assert manual.status_code == 201 and manual.json()['model_id'] is None


def test_timeout_busy_and_late_result_cannot_overwrite_teacher(tmp_path, model):
    entered, finish = Event(), Event()
    predict = model.predict
    def slow(v):
        entered.set()
        finish.wait(timeout=2)
        return predict(v)
    model.predict = slow
    try:
        with TestClient(create_app(db_path=tmp_path/'reviews.sqlite3', timeout_seconds=0.01)) as client:
            result = client.post('/grade', json=value('work').model_dump())
            assert entered.is_set() and result.status_code == 504
            rid = result.json()['review_id']
            busy = client.post('/grade', json=value('second work').model_dump())
            assert busy.status_code == 503 and busy.json()['error']['code'] == 'model_busy'
            assert client.post(f'/reviews/{rid}/decision', json=decision()).status_code == 200
            finish.set()
            client.app.state.grading_service.pool.shutdown(wait=True)
            saved = client.get(f'/reviews/{rid}').json()
            assert saved['status'] == 'reviewed' and saved['prediction'] is None
            assert saved['error']['code'] == 'model_timeout'
    finally:
        finish.set()


@pytest.mark.parametrize('change', ['missing', 'extra', 'bool', 'range', 'grade_band'])
def test_bad_teacher_scores_do_not_overwrite(tmp_path, model, change):
    with TestClient(create_app(db_path=tmp_path/'reviews.sqlite3')) as client:
        rid = client.post('/reviews/manual', json=value('work').model_dump()).json()['review_id']
        body = decision()
        if change == 'missing': body['scores'].pop('position')
        if change == 'extra': body['scores']['language'] = 2
        if change == 'bool': body['scores']['position'] = True
        if change == 'range': body['scores']['position'] = 5
        if change == 'grade_band': body['grade_band'] = 'Distinction'
        assert client.post(f'/reviews/{rid}/decision', json=body).status_code == 422
        assert client.get(f'/reviews/{rid}').json()['revision'] == 0
        assert client.get('/reviews/unknown').status_code == 404


def test_storage_unavailable_is_explicit(tmp_path, model):
    blocked = tmp_path/'file'
    blocked.write_text('not a directory')
    with TestClient(create_app(db_path=blocked/'reviews.sqlite3')) as client:
        assert not client.get('/health').json()['manual_review_ready']
        result = client.post('/grade', json=value('work').model_dump())
        assert result.status_code == 503
        assert not result.json()['saved']


def test_restart_recovers_interrupted_work(tmp_path):
    store = ReviewStore(tmp_path/'reviews.sqlite3')
    store.initialize()
    rid = store.create(value('Interrupted original work'), 'local-ml-v1')
    store.initialize()
    record = store.get(rid)
    assert record['error']['code'] == 'processing_interrupted'
    assert record['status'] == 'awaiting_review'
    assert store.decide(rid, DecisionInput.model_validate(decision()))['status'] == 'reviewed'
