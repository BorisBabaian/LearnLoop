from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
import html
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from test_baseline import value, rows
from learnloop.api import create_app
from learnloop.domain.contracts import (
    CriterionSuggestion, GradingInput, OverallResult, SemanticAudit, Usage, from_legacy,
)
from learnloop.domain.schemas import export_schemas
from learnloop.domain.validation import RunContext, validate_response
from learnloop.models.baseline import fit_baseline
from learnloop.reviews import ReviewStore

ESSAY = '😀 «Довод»\nКириллица: "пример".\n«Довод» и <script>alert("x")</script>.'


def request():
    return from_legacy(value(ESSAY), 'new-request-1')


def response():
    return {'criteria': [{'criterion': c.criterion, 'score': 3, 'short_rationale': 'Requires human semantic audit.',
                         'evidence': ['«Довод»'], 'status': 'scored', 'warnings': []} for c in request().criteria]}


def context(mode='llm'):
    now = datetime.now(timezone.utc)
    return RunContext('new-run-1', mode, mode, 'validation_only', 'fixture', 'fixture', now, now, 0.0, Usage())


def check(payload, mode='llm'):
    raw = json.dumps(payload, ensure_ascii=False)
    audit = validate_response(request(), raw, context(mode))
    assert audit.raw_response == raw
    return audit.outcome


@pytest.mark.parametrize('bad_score', [0, 5, True, False, 2.0, '3', None])
def test_score_types_and_range(bad_score):
    raw = response()
    raw['criteria'][0]['score'] = bad_score
    outcome = check(raw)
    assert outcome.validation_status == 'rejected' and outcome.accepted_result is None


@pytest.mark.parametrize('kind', ['missing', 'extra', 'duplicate'])
def test_exact_criterion_membership(kind):
    raw = response()
    if kind == 'missing': raw['criteria'].pop()
    if kind == 'extra': raw['criteria'].append(raw['criteria'][0] | {'criterion': 'language'})
    if kind == 'duplicate': raw['criteria'].append(deepcopy(raw['criteria'][0]))
    outcome = check(raw)
    assert outcome.accepted_result is None
    assert kind + '_criterion' in [i.code for i in outcome.issues]


@pytest.mark.parametrize('quote', ['Analyse the claim', 'выдуманный довод', '', '   ', '«Довод»\r\n'])
def test_quotes_from_prompt_fabricated_blank_or_normalized_are_rejected(quote):
    raw = response()
    raw['criteria'][0]['evidence'] = [quote]
    outcome = check(raw)
    assert outcome.validation_status == 'rejected' and outcome.accepted_result is None


def test_multiple_occurrences_unicode_and_safe_segments():
    raw = response()
    raw['criteria'][0]['evidence'].append('<script>alert("x")</script>')
    raw['criteria'][0]['short_rationale'] = '<img src=x onerror=alert(1)>'
    raw['criteria'][0]['warnings'] = ['<script>bad</script>']
    result = check(raw).accepted_result
    assert result.grade_band == 'Merit'
    first = result.criteria[0]
    quote = first.evidence[0]
    assert quote.ambiguous and len(quote.occurrences) == 2
    assert quote.occurrences[0].start == 2  # Emoji counts as ONE Python code point.
    assert len(ESSAY[:2].encode('utf-16-le')) // 2 == 3  # Not a JS index.
    for evidence in first.evidence:
        for span in evidence.occurrences:
            assert ESSAY[span.start:span.end] == evidence.quote and span.exact_match
    assert ''.join(html.unescape(s.escaped_text) for s in first.segments) == ESSAY
    assert all('<script>' not in s.escaped_text for s in first.segments)
    assert '<img' not in first.short_rationale
    assert '<script>' not in first.warnings[0]
    assert '\n' in ''.join(s.escaped_text for s in first.segments)


def test_abstain_without_evidence_and_scored_without_evidence():
    raw = response()
    raw['criteria'][0].update(score=None, status='abstain', evidence=[], short_rationale='Insufficient evidence')
    result = check(raw)
    assert result.validation_status == 'needs_review'
    assert result.accepted_result.grade_band is None
    assert result.accepted_result.criteria[0].score is None
    raw['criteria'][0]['score'] = 1
    assert check(raw).accepted_result is None
    raw['criteria'][0].update(score=1, status='scored')
    assert 'missing_evidence_use_abstain' in [i.code for i in check(raw).issues]
    for c in raw['criteria']:
        c.update(evidence=[], short_rationale='')
    local = check(raw, 'local_ml')
    assert local.accepted_result and all(c.evidence_status == 'unavailable_in_local_ml' for c in local.accepted_result.criteria)


@pytest.mark.parametrize('field', ['offsets', 'traceback', 'grade_band', 'api_key'])
def test_unknown_response_fields_rejected_without_echo(field):
    raw = response() | {field: 'SECRET_PAYLOAD'}
    outcome = check(raw)
    assert outcome.accepted_result is None
    assert 'SECRET_PAYLOAD' not in outcome.model_dump_json()


def test_inconsistent_overall_label_and_injected_targets():
    result = check(response()).accepted_result
    bad = result.model_dump() | {'grade_band': 'Distinction'}
    with pytest.raises(ValidationError):
        OverallResult.model_validate(bad)
    for field in ('rubric_scores', 'grade_band', 'feedback', 'instructor_id'):
        with pytest.raises(ValidationError):
            GradingInput.model_validate(request().model_dump() | {field: 'forbidden'})


def test_input_immutable_hash_bound_and_model_allowlist():
    req = request()
    with pytest.raises(ValidationError):
        req.text = 'changed'
    with pytest.raises(ValidationError):
        req.criteria[0].descriptors[0].band = 4
    for bad in (req.model_dump() | {'text': 'changed'}, req.model_dump() | {'rubric_hash': '0'*64}):
        with pytest.raises(ValidationError):
            GradingInput.model_validate(bad)
    payload = req.to_model_input().model_dump()
    assert set(payload) == {'text', 'assignment', 'rubric'}
    assert req.request_id not in json.dumps(payload) and req.submission_id not in json.dumps(payload)


def test_raw_json_duplicate_key_not_silently_overwritten():
    audit = validate_response(request(), '{"criteria":[],"criteria":[]}', context())
    assert audit.outcome.accepted_result is None and audit.raw_response.count('criteria') == 2


def test_schema_export_is_fixed_and_contains_strict_constraints(tmp_path):
    destination, created = export_schemas(tmp_path)
    assert created
    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in destination.iterdir()}
    assert not export_schemas(tmp_path)[1]
    assert before == {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in destination.iterdir()}
    suggestion = json.loads((destination/'CriterionSuggestion.schema.json').read_text())
    assert suggestion['additionalProperties'] is False
    assert suggestion['properties']['score']['anyOf'][0]['type'] == 'integer'
    assert suggestion['allOf'][0]['then']['properties']['score']['type'] == 'null'
    (destination/'CriterionSuggestion.schema.json').write_text('{}')
    with pytest.raises(ValueError, match='new contract version'):
        export_schemas(tmp_path)


def comparable(outcome):
    result = deepcopy(outcome)
    result.pop('run_id')
    if result['accepted_result']:
        for field in ('run_id', 'timestamps', 'latency'):
            result['accepted_result'].pop(field)
    return result


def test_cli_web_common_validator_audit_storage_and_human_form(tmp_path, monkeypatch):
    monkeypatch.setattr('learnloop.grading_service.load_trusted', lambda _: fit_baseline(rows(), {}))
    input_path, raw_path = tmp_path/'input.json', tmp_path/'raw.json'
    input_path.write_bytes(request().model_dump_json().encode())
    raw_text = json.dumps(response(), ensure_ascii=False, indent=2).replace('\n', '\r\n')
    raw_path.write_bytes(raw_text.encode())
    db = tmp_path/'cli.sqlite3'
    cli = subprocess.run([sys.executable, '-m', 'learnloop', 'validate-response', '--input', str(input_path),
                          '--response', str(raw_path), '--db', str(db)], capture_output=True, text=True)
    assert cli.returncode == 0, cli.stderr
    cli_outcome = json.loads(cli.stdout)['outcome']
    with TestClient(create_app(db_path=tmp_path/'web.sqlite3')) as client:
        web = client.post('/v1/validate', json={'input':request().model_dump(mode='json'), 'raw_response':raw_text})
        assert web.status_code == 200 and web.headers['x-content-type-options'] == 'nosniff'
        assert comparable(web.json()['outcome']) == comparable(cli_outcome)
        assert 'raw_response' not in web.json()
        run_id = web.json()['outcome']['run_id']
        form = {'run_id':run_id,'reviewer':'synthetic-test-reviewer','audited_at':datetime.now(timezone.utc).isoformat(),
                'criterion':'position','judgment':'not_assessable','reviewed_full_essay':True,
                'absence_claim_checked':True,'notes':'Synthetic form test, not an actual quality audit.'}
        assert client.post('/v1/semantic-audits', json=form).status_code == 201
        form['reviewed_full_essay'] = False
        assert client.post('/v1/semantic-audits', json=form).status_code == 422
        bad_response = response()
        bad_response['criteria'][0]['evidence'] = ['FABRICATED_SECRET']
        bad_raw = json.dumps(bad_response)
        bad = client.post('/v1/validate', json={'input':request().model_dump(mode='json'), 'raw_response':bad_raw}).json()
        assert bad['outcome']['accepted_result'] is None
        assert 'FABRICATED_SECRET' not in json.dumps(bad)
        with client.app.state.store.connect() as conn:
            record = conn.execute('SELECT * FROM validation_runs WHERE run_id=?', (bad['outcome']['run_id'],)).fetchone()
            assert record['raw_response'] == bad_raw and record['accepted_result_json'] is None
            assert 'quote_not_in_essay' in record['issues_json']
            metadata = json.loads(record['run_context_json'])
            assert metadata['usage']['model_fee_usd'] is None
            assert metadata['execution'] == 'validation_only' and metadata['completed_at']
        # Real local adapter also passes the same validator and stores unmodified raw.
        local = client.post('/v1/grade', json=request().model_dump(mode='json'))
        assert local.status_code == 200
        assert local.json()['outcome']['accepted_result']['effective_mode'] == 'local_ml'
        assert local.json()['outcome']['accepted_result']['execution'] == 'inference'
    with sqlite3.connect(db) as conn:
        assert conn.execute('SELECT raw_response FROM validation_runs').fetchone()[0] == raw_text


def test_v1_database_migration_retains_original_rows(tmp_path):
    path = tmp_path/'v1.sqlite3'
    with sqlite3.connect(path) as db:
        db.executescript('CREATE TABLE reviews (review_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, input_json TEXT NOT NULL, model_id TEXT, prediction_json TEXT, error_json TEXT, status TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0); PRAGMA user_version=1;')
        db.execute('INSERT INTO reviews (review_id,created_at,input_json,status) VALUES (?,?,?,?)', ('old','2026',value('original work').model_dump_json(),'awaiting_review'))
    store = ReviewStore(path)
    store.initialize()
    assert store.get('old')['input']['text'] == 'original work'
    with store.connect() as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 6


def test_runtime_does_not_echo_tracebacks_secrets_or_extra_field_names(tmp_path, monkeypatch):
    monkeypatch.setattr('learnloop.grading_service.load_trusted', lambda _: fit_baseline(rows(), {}))
    with TestClient(create_app(db_path=tmp_path/'review.sqlite3')) as client:
        bad = request().model_dump(mode='json') | {'SECRET_UNKNOWN_KEY': '<script>SECRET_VALUE</script>'}
        response = client.post('/v1/grade', json=bad)
        assert response.status_code == 422 and 'SECRET' not in response.text
        def broken(*args, **kwargs):
            raise RuntimeError('SECRET <script> traceback path')
        monkeypatch.setattr(client.app.state.store, 'get', broken)
        response = client.get('/reviews/anything')
        assert response.status_code == 500
        assert 'SECRET' not in response.text and 'traceback' not in response.text and '<script>' not in response.text


def test_legacy_inconsistent_label_is_rejected_without_repair():
    raw = json.dumps({'mode':'local_ml','status':'ok','scores':{'position':3,'reasoning':3,'evidence':3},
                     'grade_band':'Distinction','unsupported_criteria':[], 'manual_review_required':True,
                     'evidence':[],'evidence_status':'unavailable_in_local_ml'})
    audit = validate_response(request(), raw, context('local_ml'), response_format='local_prediction_v0')
    assert audit.raw_response == raw and audit.outcome.accepted_result is None


def test_provider_offsets_are_forbidden_and_matching_can_overlap():
    raw = response()
    raw['criteria'][0]['evidence'] = [{'quote':'«Довод»','start':2,'end':9}]
    assert check(raw).accepted_result is None
    from learnloop.domain.validation import occurrences
    assert [(s.start, s.end) for s in occurrences('aaaa', 'aa')] == [(0,2),(1,3),(2,4)]
