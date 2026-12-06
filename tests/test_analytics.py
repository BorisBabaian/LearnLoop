"""Director analytics summary on synthetic fixtures only (no dataset, no held-out test)."""
import json

from fastapi.testclient import TestClient
import pytest

from test_contracts import request, response
from test_grading_runs import LocalFixture, ProviderFixture
from learnloop.api import create_app
from learnloop.catalog_migration import legacy_revision
from learnloop.domain.contracts import Usage
from learnloop.providers.base import ProviderConfig, ProviderResponse
from learnloop.providers.runner import ProviderRunner


class FeeProvider(ProviderFixture):
    """Valid answers; the first call reports a model fee, later calls leave it unknown."""
    def generate(self, value, *, deadline, retry_issues=()):
        self.calls.append(value.to_model_input().model_dump())
        fee = 0.002 if len(self.calls) == 1 else None
        return ProviderResponse(json.dumps(self.payload), Usage(input_tokens=10, output_tokens=20, model_fee_usd=fee),
                                {'provider': 'fixture'}, None, request_sent=True)


@pytest.fixture
def app_factory(tmp_path, monkeypatch):
    monkeypatch.setattr('learnloop.grading_service.load_trusted', lambda _: LocalFixture())
    def factory(provider=None):
        provider = provider or ProviderFixture(error='connection_refused')
        return create_app(db_path=tmp_path/'analytics.sqlite3',
                          provider_runner=ProviderRunner(provider, ProviderConfig(provider='ollama')))
    return factory


def submit(client, version):
    created = client.post('/api/submissions', json={'input': request().model_dump(mode='json'), 'data_version': version})
    assert created.status_code == 201
    return created.json()['submission_id']


def analyse(client, sid, mode):
    started = client.post(f'/api/submissions/{sid}/runs', json={'idempotency_key': 'a-'+sid, 'requested_mode': mode})
    assert started.status_code in (200, 202)
    run_id = started.json()['run_id']
    client.app.state.grading_service.wait(run_id)
    return client.get(f'/api/runs/{run_id}').json()


def open_review(client, sid, run_id):
    opened = client.post(f'/api/submissions/{sid}/reviews',
                         json={'idempotency_key': 's-'+sid, 'reviewer_pseudonym': 'qa_teacher', 'run_id': run_id})
    assert opened.status_code == 201
    return opened.json()['review_id']


def decide(client, rid, scores, reasons=None, finalize=True):
    body = {'expected_revision': 0, 'scores': scores, 'feedback': 'Synthetic QA feedback.',
            'correction_reasons': reasons or {}}
    assert client.put(f'/api/reviews/{rid}/draft', json=body).status_code == 200
    if finalize:
        done = client.post(f'/api/reviews/{rid}/finalize',
                           json={'expected_revision': 1, 'idempotency_key': 'f-'+rid, 'human_feedback_confirmed': True})
        assert done.status_code == 200, done.text


def summary(client):
    result = client.get('/api/analytics/summary')
    assert result.status_code == 200
    return result.json()


ALL_THREE = {'position': 3, 'reasoning': 3, 'evidence': 3}  # LocalFixture suggestion


def test_empty_database_reports_missing_values_as_null_not_zero(app_factory):
    with TestClient(app_factory()) as client:
        s = summary(client)
    assert s['submissions'] == 0 and s['runs_by_mode_and_state'] == [] and s['review_sessions_by_status'] == {}
    assert s['finalized_reviews'] == s['comparable_reviews'] == s['finalized_without_primary'] == 0
    assert s['correction_rate'] is None and s['criterion_corrections'] == {}
    assert s['review_elapsed_seconds'] == {'n': 0, 'median': None,
                                           'definition': s['review_elapsed_seconds']['definition']}
    assert s['inference_elapsed_seconds'] == {'n': 0, 'median': None}
    fee = s['provider_model_fee_usd']
    assert fee['attempts'] == 0 and fee['known_subtotal'] is None and fee['total'] is None
    assert s['legacy_sessions_excluded_from_comparison'] == s['legacy_empty_placeholders'] == 0
    assert s['generated_at']


def test_first_analysis_creates_no_phantom_legacy_session(app_factory):
    with TestClient(app_factory()) as client:
        sid = submit(client, 'v-phantom')
        analyse(client, sid, 'local_ml')
        s = summary(client)
        history = client.get(f'/api/submissions/{sid}/history').json()
        with client.app.state.workflow.reviews.connect() as db:
            sessions = db.execute('SELECT COUNT(*) FROM review_sessions').fetchone()[0]
            v5_drafts = db.execute('SELECT COUNT(*) FROM human_drafts').fetchone()[0]
    assert sessions == 0 and history['reviews'] == []
    assert v5_drafts == 1  # The v5 run snapshot keeps its own draft record unchanged.
    assert s['legacy_sessions_excluded_from_comparison'] == s['legacy_empty_placeholders'] == 0


def test_drafts_only_have_no_finalized_denominators(app_factory):
    with TestClient(app_factory()) as client:
        sid = submit(client, 'v-draft')
        run = analyse(client, sid, 'local_ml')
        decide(client, open_review(client, sid, run['run_id']), ALL_THREE, finalize=False)
        s = summary(client)
    assert s['review_sessions_by_status'] == {'draft': 1}
    assert s['finalized_reviews'] == s['comparable_reviews'] == 0
    assert s['correction_rate'] is None and s['review_elapsed_seconds']['n'] == 0
    assert s['inference_elapsed_seconds']['n'] == 1


def test_manual_decisions_without_primary_and_failed_attempt_accounting(app_factory):
    with TestClient(app_factory()) as client:  # Provider refuses every connection.
        sid = submit(client, 'v-manual')
        run = analyse(client, sid, 'llm')
        assert run['effective_mode'] == 'manual' and run['primary'] is None
        decide(client, open_review(client, sid, run['run_id']), {'position': 2, 'reasoning': 2, 'evidence': 1})
        s = summary(client)
    assert s['finalized_reviews'] == 1 and s['comparable_reviews'] == 0 and s['finalized_without_primary'] == 1
    assert s['correction_rate'] is None and s['criterion_corrections'] == {}
    fee = s['provider_model_fee_usd']
    # ProviderFixture responses keep the default retryable=False: one failed attempt; fee unknown.
    assert fee['attempts'] == 1 and fee['retry_attempts'] == 0
    assert fee['attempts_without_accepted_result'] == 1 and fee['attempt_error_codes'] == {'connection_refused': 1}
    assert fee['unknown_attempts'] == 1 and fee['known_subtotal'] is None and fee['total'] is None


def test_rejected_answer_retry_counts_both_attempts(app_factory):
    raw = response(); raw['criteria'][0]['evidence'].append('FABRICATED_QUOTE')
    with TestClient(app_factory(ProviderFixture(raw))) as client:
        run = analyse(client, submit(client, 'v-retry'), 'llm')
        assert run['primary'] is None and len(run['attempts']) == 2
        fee = summary(client)['provider_model_fee_usd']
    assert fee['attempts'] == 2 and fee['retry_attempts'] == 1
    assert fee['attempts_without_accepted_result'] == 2 and fee['attempt_error_codes'] == {'validation_rejected': 2}


def test_mixed_modes_fallback_and_per_criterion_corrections(app_factory):
    with TestClient(app_factory()) as client:
        a, b, c = (submit(client, v) for v in ('v-a', 'v-b', 'v-c'))
        run_a, run_b, run_c = analyse(client, a, 'local_ml'), analyse(client, b, 'hybrid'), analyse(client, c, 'llm')
        assert (run_b['effective_mode'], run_c['effective_mode']) == ('local_ml_fallback', 'manual')
        decide(client, open_review(client, a, run_a['run_id']), ALL_THREE | {'position': 2}, {'position': 'Unclear thesis.'})
        decide(client, open_review(client, b, run_b['run_id']), ALL_THREE | {'evidence': 4}, {'evidence': 'Specific data.'})
        decide(client, open_review(client, c, run_c['run_id']), ALL_THREE)
        s = summary(client)
    effective = {(r['requested_mode'], r['effective_mode']): r['count'] for r in s['runs_by_mode_and_state']}
    assert effective == {('local_ml', 'local_ml'): 1, ('hybrid', 'local_ml_fallback'): 1, ('llm', 'manual'): 1}
    assert s['finalized_reviews'] == 3 and s['comparable_reviews'] == 2 and s['finalized_without_primary'] == 1
    assert s['corrected_reviews'] == 2 and s['correction_rate'] == 1
    assert s['criterion_corrections'] == {'evidence': {'comparisons': 2, 'corrections': 1},
                                          'position': {'comparisons': 2, 'corrections': 1},
                                          'reasoning': {'comparisons': 2, 'corrections': 0}}
    assert s['review_elapsed_seconds']['n'] == 3 and s['review_elapsed_seconds']['median'] >= 0


def test_legacy_human_draft_excluded_and_old_empty_placeholder_reported_separately(app_factory):
    with TestClient(app_factory()) as client:
        sid, other = submit(client, 'v-legacy'), submit(client, 'v-placeholder')
        analyse(client, sid, 'local_ml')
        with client.app.state.workflow.reviews.connect() as db:
            anchor, other_anchor = (db.execute('SELECT anchor_review_id FROM submissions WHERE submission_id=?', (x,)).fetchone()[0]
                                    for x in (sid, other))
            # A database written before the fix may already hold an empty mirrored placeholder.
            legacy_revision(db, other_anchor, 'drafts', 1, '2026-12-01T00:00:00+00:00', {}, '')
        saved = client.put(f'/v1/reviews/{anchor}/draft',
                           json={'expected_revision': 1, 'scores': {'position': 2}, 'feedback': 'v1 human draft'})
        assert saved.status_code == 200
        s = summary(client)
    assert s['legacy_sessions_excluded_from_comparison'] == 1 and s['legacy_empty_placeholders'] == 1
    assert s['finalized_reviews'] == 0 and s['review_sessions_by_status'] == {}


def test_known_fee_subtotal_never_becomes_total_while_any_fee_is_unknown(app_factory):
    with TestClient(app_factory(FeeProvider())) as client:
        for version in ('v-fee-1', 'v-fee-2'):
            run = analyse(client, submit(client, version), 'llm')
            assert run['effective_mode'] == 'llm'
        fee = summary(client)['provider_model_fee_usd']
    assert fee['attempts'] == 2 and fee['known_attempts'] == 1 and fee['unknown_attempts'] == 1
    assert fee['known_subtotal'] == pytest.approx(0.002) and fee['total'] is None
    assert fee['retry_attempts'] == fee['attempts_without_accepted_result'] == 0 and fee['attempt_error_codes'] == {}
