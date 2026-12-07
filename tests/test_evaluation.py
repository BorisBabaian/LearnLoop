"""Evaluator branches on synthetic fixtures only; no dev/test data, no real model or LLM."""
import json
from pathlib import Path

import pytest

from test_contracts import request, response
from test_grading_runs import LocalFixture, ProviderFixture
from learnloop import evaluation
from learnloop.data import evaluation_sets as sets
from learnloop.data.prepared import sha256
from learnloop.domain.grading import grade_band_from_scores
from learnloop.evaluation import Campaign, CampaignError, run
from learnloop.grading_service import GradingService
from learnloop.providers.base import ProviderConfig
from learnloop.providers.runner import ProviderRunner
from learnloop.reviews import ReviewStore


def make_fixture(root: Path, targets: list[dict]) -> Path:
    """One synthetic work per target; same text as test_contracts.request() so its quotes are exact."""
    directory = root / 'fixture'; directory.mkdir()
    ids = [f'fx-{i:02d}' for i in range(len(targets))]
    inputs = [request().model_copy(update={'submission_id': sid}).model_dump_json() for sid in ids]
    rows = [json.dumps({'submission_id': sid, 'rubric_scores': scores, 'grade_band': grade_band_from_scores(scores)})
            for sid, scores in zip(ids, targets)]
    files = {'inputs.jsonl': '\n'.join(inputs) + '\n', 'targets.jsonl': '\n'.join(rows) + '\n'}
    for name, content in files.items():
        (directory / name).write_text(content)
    (directory / 'manifest.json').write_text(json.dumps({'name': 'unit', 'kind': 'synthetic_fixture', 'ids': ids,
        'files': {n: sha256(c.encode()) for n, c in files.items()}}))
    return directory


THREES = {'position': 3, 'reasoning': 3, 'evidence': 3}   # LocalFixture suggestion → Merit
LOW = {'position': 1, 'reasoning': 1, 'evidence': 2}      # Not yet


@pytest.fixture(autouse=True)
def no_real_artifacts(monkeypatch):
    monkeypatch.setattr(evaluation, '_local_model_spec', lambda model_id: {'model_id': model_id, 'fixture': True})
    monkeypatch.setattr(evaluation, '_provider_spec', lambda path, allow, diagnose=None: ({'fixture': True}, {'reachable': True}))


def campaign(tmp_path, fixture, modes, name='unit-1', **kwargs):
    return Campaign(name=name, dataset='fixture', modes=modes, fixture_dir=fixture,
                    work_dir=tmp_path / 'work' / name, report_dir=tmp_path / 'report' / name, **kwargs)


def service(tmp_path, provider, name='unit-1', local=True):
    store = ReviewStore(tmp_path / 'work' / name / 'runs.sqlite3'); store.initialize()
    svc = GradingService('fixture-local'); svc.model = LocalFixture() if local else None
    svc.bind(store, provider_runner=ProviderRunner(provider, ProviderConfig(provider='ollama')), run_timeout_seconds=5)
    return svc, store


def outcomes(c):
    return [json.loads(line) for line in (c.work_dir / 'outcomes.jsonl').read_text().splitlines()]


def test_test_dataset_is_refused_without_reading_anything(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, 'read_bytes', lambda self: pytest.fail(f'read {self}'))
    with pytest.raises(sets.EvaluationSetError, match='test set is closed'):
        run(Campaign(name='t', dataset='test', modes=['local_ml'], work_dir=tmp_path / 'w', report_dir=tmp_path / 'r'))
    assert not (tmp_path / 'w').exists()


def test_dry_run_writes_nothing_and_reads_no_records(tmp_path, monkeypatch):
    fixture = make_fixture(tmp_path, [THREES, LOW])
    monkeypatch.setattr(sets, 'load_inputs', lambda *a, **k: pytest.fail('inputs read in dry run'))
    monkeypatch.setattr(sets, 'load_targets', lambda *a, **k: pytest.fail('targets read in dry run'))
    c = campaign(tmp_path, fixture, ['local_ml', 'llm'])
    result = run(c, dry_run=True)
    assert result['spec']['N'] == 2 and result['spec']['modes'] == ['local_ml', 'llm']
    assert not c.work_dir.exists() and not c.report_dir.exists()


def test_full_campaign_hybrid_llm_primary_metrics_and_target_order(tmp_path, monkeypatch):
    fixture = make_fixture(tmp_path, [THREES, LOW, THREES])
    c = campaign(tmp_path, fixture, ['hybrid', 'local_ml'])
    provider = ProviderFixture()
    svc, store = service(tmp_path, provider)
    real_targets = sets.load_targets
    def targets_after_outcomes(*args, **kwargs):
        assert len(outcomes(c)) == 6, 'targets must be read only after every outcome'
        return real_targets(*args, **kwargs)
    monkeypatch.setattr(sets, 'load_targets', targets_after_outcomes)
    try:
        result = run(c, service=svc, store=store, progress=lambda _: None)
    finally:
        svc.close()
    local, hybrid = result['modes']['local_ml'], result['modes']['hybrid']
    assert c.modes == ['local_ml', 'hybrid']  # Canonical registered order.
    assert (local['N'], local['V'], local['C']) == (3, 3, 2)
    assert local['gate'] == {'threshold': 0.66, 'required_matches': 2, 'achieved': True}
    assert local['evidence_audit'] == 'not_applicable_local_ml' and local['model_fee_usd']['applicable'] is False
    assert hybrid['effective_modes'] == {'hybrid': 3} and hybrid['N'] == 3
    assert hybrid['llm_attempts']['total'] == 3 and hybrid['evidence_audit']['nonverbatim_quotes'] == 0
    assert hybrid['evidence_audit']['zero_fabrication_gate'] is True
    assert hybrid['model_fee_usd']['total'] is None and hybrid['model_fee_usd']['unknown_attempts'] == 3
    for name in ('metrics.json', 'metrics.csv', 'report.md', 'campaign_spec.json'):
        assert (c.report_dir / name).is_file()
    assert (c.work_dir / 'scored_outcomes.csv').is_file()
    shared = (c.report_dir / 'metrics.json').read_text() + (c.report_dir / 'report.md').read_text()
    assert request().text[:20] not in shared  # No essay text in shareable reports.
    for call in provider.calls + svc.model.calls:
        assert not {'rubric_scores', 'grade_band', 'feedback', 'submission_id'} & set(json.dumps(call).split('"'))


def test_failures_stay_in_denominator_and_fallback_is_explicit(tmp_path):
    fixture = make_fixture(tmp_path, [THREES, THREES])
    c = campaign(tmp_path, fixture, ['llm', 'hybrid'])
    svc, store = service(tmp_path, ProviderFixture(error='connection_refused'))
    try:
        result = run(c, service=svc, store=store, progress=lambda _: None)
    finally:
        svc.close()
    llm, hybrid = result['modes']['llm'], result['modes']['hybrid']
    assert (llm['N'], llm['V'], llm['C']) == (2, 0, 0) and llm['primary_agreement_C_over_N'] == 0
    assert llm['valid_only_agreement_C_over_V'] is None
    assert list(llm['failure_taxonomy']) == ['manual:llm_incomplete_or_invalid:connection_refused']
    assert all(x['valid_pairs'] == 0 and x['mae_valid'] is None for x in llm['criteria'].values())
    assert llm['evidence_audit']['attempts_without_response'] == 2 and llm['evidence_audit']['zero_fabrication_gate'] is None
    assert hybrid['effective_modes'] == {'local_ml_fallback': 2} and (hybrid['V'], hybrid['C']) == (2, 2)


def test_fabricated_quote_retry_and_partial_primary_are_counted(tmp_path):
    raw = response(); raw['criteria'][0]['evidence'].append('FABRICATED_QUOTE_XYZ')
    fixture = make_fixture(tmp_path, [THREES])
    c = campaign(tmp_path, fixture, ['llm'])
    svc, store = service(tmp_path, ProviderFixture(raw))
    try:
        result = run(c, service=svc, store=store, progress=lambda _: None)
    finally:
        svc.close()
    llm = result['modes']['llm']
    assert llm['llm_attempts']['total'] == 2 and llm['llm_attempts']['retries'] == 1
    audit = llm['evidence_audit']
    assert audit['nonverbatim_quotes'] == 2 and audit['attempts_with_nonverbatim_quotes'] == 2
    assert audit['works_with_nonverbatim_quotes'] == 1 and audit['zero_fabrication_gate'] is False
    assert llm['V'] == 0 and llm['N'] == 1
    leaked = (c.report_dir / 'metrics.json').read_text() + (c.work_dir / 'outcomes.jsonl').read_text()
    assert 'FABRICATED_QUOTE_XYZ' not in leaked  # Raw output stays in the private audit DB only.

    abstain = response(); abstain['criteria'][0].update(score=None, status='abstain', evidence=[], short_rationale='')
    other = tmp_path / 'p'; other.mkdir()
    c2 = campaign(other, make_fixture(other, [THREES]), ['llm'], name='partial')
    svc, store = service(other, ProviderFixture(abstain), name='partial')
    try:
        partial = run(c2, service=svc, store=store, progress=lambda _: None)['modes']['llm']
    finally:
        svc.close()
    assert partial['V'] == 0 and partial['C'] == 0 and partial['N'] == 1
    assert any(k.startswith(('partial_primary', 'manual')) for k in partial['failure_taxonomy'])
    assert sum(x['valid_pairs'] for x in partial['criteria'].values()) < 3


def test_resume_continues_missing_without_regenerating(tmp_path, monkeypatch):
    fixture = make_fixture(tmp_path, [THREES, LOW, THREES, LOW])
    c = campaign(tmp_path, fixture, ['local_ml', 'llm'])
    provider = ProviderFixture()
    svc, store = service(tmp_path, provider)
    reads = []
    real_targets = sets.load_targets
    monkeypatch.setattr(sets, 'load_targets', lambda *a, **k: reads.append(1) or real_targets(*a, **k))
    seen = []
    def crash_after_three(message):
        seen.append(message)
        if len(seen) == 3: raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        run(c, service=svc, store=store, progress=crash_after_three)
    first = outcomes(c)
    assert len(first) == 3 and not reads and not c.report_dir.exists()
    with pytest.raises(CampaignError, match='--resume'):
        run(c, service=svc, store=store, progress=lambda _: None)
    result = run(c, service=svc, store=store, resume=True, progress=lambda _: None)
    svc.close()
    final = outcomes(c)
    assert final[:3] == first and len(final) == 8 and len(reads) == 1
    assert len(provider.calls) == 4  # Each LLM work generated once.
    assert result['modes']['local_ml']['N'] == result['modes']['llm']['N'] == 4
    with pytest.raises(CampaignError, match='already scored'):
        run(c, resume=True)


def test_resume_after_restart_reuses_original_persisted_run(tmp_path):
    fixture = make_fixture(tmp_path, [THREES])
    c = campaign(tmp_path, fixture, ['local_ml'])
    svc, store = service(tmp_path, ProviderFixture())
    value = sets.load_inputs('fixture', ['fx-00'], fixture_dir=fixture)['fx-00']
    from learnloop.domain.contracts import GradingInput
    from learnloop.domain.runs import RunRequest
    original = svc.start(RunRequest(input=GradingInput.model_validate(value.model_dump() | {
        'request_id': evaluation.request_id(c.name, 'local_ml', 'fx-00')}), requested_mode='local_ml'))
    svc.wait(original.run_id)
    # The spec exists (as if frozen before a crash), but the outcome line was never written.
    c.work_dir.mkdir(parents=True, exist_ok=True)
    (c.work_dir / 'campaign_spec.json').write_text(json.dumps(evaluation.build_spec(c)))
    result = run(c, service=svc, store=store, resume=True, progress=lambda _: None)
    svc.close()
    assert outcomes(c)[0]['run_id'] == original.run_id and len(svc.model.calls) == 1
    assert result['modes']['local_ml']['N'] == 1


def test_spec_drift_and_checksum_mismatch_are_refused(tmp_path):
    fixture = make_fixture(tmp_path, [THREES, LOW])
    c = campaign(tmp_path, fixture, ['local_ml'])
    svc, store = service(tmp_path, ProviderFixture())
    with pytest.raises(KeyboardInterrupt):
        run(c, service=svc, store=store, progress=lambda _: (_ for _ in ()).throw(KeyboardInterrupt))
    changed = campaign(tmp_path, fixture, ['local_ml'], limit=1)
    with pytest.raises(CampaignError, match='Frozen spec differs'):
        run(changed, service=svc, store=store, resume=True)
    svc.close()
    with pytest.raises(CampaignError, match='Nothing to resume'):
        run(campaign(tmp_path, fixture, ['local_ml'], name='never-started'), resume=True)
    (fixture / 'inputs.jsonl').write_text((fixture / 'inputs.jsonl').read_text().replace('fx-01', 'fx-99'))
    fresh = campaign(tmp_path, fixture, ['local_ml'], name='tampered')
    with pytest.raises(sets.EvaluationSetError, match='checksum'):
        run(fresh)
    assert not fresh.work_dir.exists()  # Refused before anything was frozen.


def test_campaign_name_and_modes_are_validated(tmp_path):
    with pytest.raises(CampaignError):
        Campaign(name='../escape', dataset='fixture', modes=['local_ml'])
    with pytest.raises(CampaignError):
        Campaign(name='ok', dataset='fixture', modes=['replay'])
    with pytest.raises(CampaignError):
        Campaign(name='ok', dataset='fixture', modes=['llm', 'llm'])


REGISTRATION = Path(__file__).resolve().parents[1] / 'configs/test_campaign_v1.json'


def test_test_door_requires_the_exact_preregistered_file(tmp_path, monkeypatch):
    with pytest.raises(sets.EvaluationSetError, match='closed'):
        sets.load_registration(None)
    tampered = tmp_path / 'reg.json'
    tampered.write_text(REGISTRATION.read_text().replace('"threshold": 0.66', '"threshold": 0.5'))
    with pytest.raises(sets.EvaluationSetError, match='not one of the authorized'):
        sets.load_registration(tampered)
    with pytest.raises(sets.EvaluationSetError, match='completed and closed'):
        sets.load_registration(REGISTRATION)
    # Exercise historical registration validation with synthetic access only.
    monkeypatch.setattr(sets, 'CLOSED_TEST_REGISTRATION_SHA256', frozenset())
    registration = sets.load_registration(REGISTRATION)
    assert registration['N'] == 107 and registration['required_matches'] == 71
    assert registration['campaigns']['test-local-ml-v3']['role'] == 'primary'


def test_test_campaign_must_match_registration(tmp_path, monkeypatch):
    monkeypatch.setattr(sets, 'CLOSED_TEST_REGISTRATION_SHA256', frozenset())
    base = dict(dataset='test', test_registration=REGISTRATION, work_dir=tmp_path / 'w', report_dir=tmp_path / 'r')
    for name, modes, model in (('other-name', ['local_ml'], 'local-ml-v3'), ('test-local-ml-v3', ['llm'], 'local-ml-v3'),
                               ('test-local-ml-v3', ['local_ml'], 'local-ml-v2')):
        with pytest.raises(CampaignError, match='match the test registration'):
            run(Campaign(name=name, modes=modes, model_id=model, **base), dry_run=True)
    with pytest.raises(sets.EvaluationSetError, match='no subset'):
        run(Campaign(name='test-local-ml-v3', modes=['local_ml'], model_id='local-ml-v3', limit=5, **base), dry_run=True)
    assert not (tmp_path / 'w').exists()


@pytest.mark.parametrize("registration_file,model_id,campaign_name", [
    ("test_campaign_v1.json", "local-ml-v3", "test-local-ml-v3"),
    ("test_campaign_v8.json", "local-ml-v8", "test-local-ml-v8"),
])
def test_completed_campaign_refuses_alternate_directories_before_dataset_read(
        tmp_path, monkeypatch, registration_file, model_id, campaign_name):
    def forbidden(*args, **kwargs):
        pytest.fail('A closed test campaign must not inspect dataset membership or records')
    monkeypatch.setattr(sets, 'describe', forbidden)
    monkeypatch.setattr(sets, 'load_inputs', forbidden)
    monkeypatch.setattr(sets, 'load_targets', forbidden)
    campaign = Campaign(name=campaign_name, dataset='test', modes=['local_ml'],
                        model_id=model_id, test_registration=REGISTRATION.parent / registration_file,
                        work_dir=tmp_path/'fresh-work', report_dir=tmp_path/'fresh-report')
    for dry_run in (True, False):
        with pytest.raises(sets.EvaluationSetError, match='completed and closed'):
            run(campaign, dry_run=dry_run)
    assert not campaign.work_dir.exists() and not campaign.report_dir.exists()


def test_refitted_model_cannot_report_dev_as_unseen_quality(tmp_path, monkeypatch):
    import learnloop.evaluation as evaluation
    monkeypatch.setattr(sets, 'describe', lambda *a, **k: {'dataset': 'dev', 'ids': ['synthetic-only']})
    monkeypatch.setattr(evaluation, '_local_model_spec', lambda _: {'dev_used_for_training': True})
    monkeypatch.setattr(sets, 'load_inputs', lambda *a, **k: pytest.fail('must refuse before inputs'))
    monkeypatch.setattr(sets, 'load_targets', lambda *a, **k: pytest.fail('must refuse before targets'))
    with pytest.raises(CampaignError, match='trained on dev'):
        run(Campaign(name='bad-dev', dataset='dev', modes=['local_ml'],
                     work_dir=tmp_path/'work', report_dir=tmp_path/'report'))
    assert not (tmp_path/'work').exists()
