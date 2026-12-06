"""baseline-policy-2 mechanics on synthetic rows; no archive, dev or test data."""
import json
from pathlib import Path

import pytest

from learnloop.domain.grading import grade_band_from_scores
from learnloop.domain.inputs import GradingInput, GradingTarget
from learnloop.models import improvement
from learnloop.models.baseline import RoundedRegressor, fit_baseline

ROOT = Path(__file__).resolve().parents[1]
CONFIG = improvement.load_policy(ROOT / 'configs/baseline-v2.toml')
WORDS = {1: 'vague unclear nothing', 2: 'some claim weak', 3: 'clear claim data', 4: 'precise interval evidence caveat'}


def row(i, level):
    value = GradingInput.model_validate({'text': f'{WORDS[level]} essay {i}', 'assignment': {'title': 'T', 'prompt': 'P'},
        'rubric': [{'criterion': c, 'name': c, 'levels': [{'band': b, 'label': 'L', 'descriptor': 'D'} for b in range(1, 5)]}
                   for c in ('position', 'reasoning', 'evidence')]})
    scores = {'position': level, 'reasoning': level, 'evidence': level}
    return value, GradingTarget(submission_id=f'S{i:03d}', rubric_scores=scores, grade_band=grade_band_from_scores(scores))


TRAIN = [row(i, 1 + i % 4) for i in range(40)]
AUX = [(*row(100 + i, 1 + i % 4), 'FN') for i in range(20)]
MANIFEST = [{'submission_id': t.submission_id, 'group_id': f'g{i // 2}'} for i, (_, t) in enumerate(TRAIN)]


def test_policy_is_fixed_and_v1_reference_is_first():
    assert CONFIG['candidates'][0] == CONFIG['reference'] == 'word12-logreg-an'
    assert len(CONFIG['candidates']) == 8 and CONFIG['promotion_min_dev_matches'] == 66


def test_folds_keep_groups_together_and_are_deterministic():
    folds = improvement.folds_for(MANIFEST, 5, 1729)
    assert folds == improvement.folds_for(MANIFEST, 5, 1729)
    by_group = {}
    for entry in MANIFEST:
        by_group.setdefault(entry['group_id'], set()).add(folds[entry['submission_id']])
    assert all(len(v) == 1 for v in by_group.values()) and set(folds.values()) == set(range(5))


@pytest.mark.parametrize('name', CONFIG['candidates'])
def test_every_candidate_cross_validates_with_strict_integer_scores(name):
    metrics = improvement.cross_validate(name, TRAIN, improvement.folds_for(MANIFEST, 5, 1729), AUX, CONFIG)
    assert metrics['works'] == 40 and metrics['valid_works'] == 40
    model = fit_baseline(improvement._training_rows(TRAIN, AUX, name.split('-')[2]), CONFIG, name)
    prediction = model.predict(TRAIN[0][0])
    assert all(isinstance(s, int) and 1 <= s <= 4 for s in prediction.scores.values())
    assert prediction.grade_band == grade_band_from_scores(prediction.scores)


def test_rounded_regressor_clips_to_bands():
    class Fixed:
        def fit(self, texts, labels): return self
        def predict(self, texts): return [-3.2, 1.49, 2.5, 9.0]
    assert RoundedRegressor(Fixed()).predict(['a'] * 4).tolist() == [1, 1, 2, 4]


def test_select_never_reads_dev_and_records_once(tmp_path, monkeypatch):
    seen = {}
    def fake_dev_loader(manifest_dir, local_dir, parts=('train', 'dev')):
        seen['parts'] = parts
        return {'train': TRAIN}, {'hashes': {}}
    monkeypatch.setattr(improvement, 'load_development_data', fake_dev_loader)
    monkeypatch.setattr(improvement, 'load_auxiliary', lambda *a, **k: (AUX, {'aux_ids_sha256': 'x'}))
    manifest_dir = tmp_path / 'm'; manifest_dir.mkdir()
    (manifest_dir / 'train.json').write_text(json.dumps(MANIFEST))
    args = dict(prepared_dir=tmp_path, manifest_dir=manifest_dir, local_dir=tmp_path,
                config_path=ROOT / 'configs/baseline-v2.toml', protocol_path=ROOT / 'docs/training_protocol_v2.md',
                report_root=tmp_path / 'r')
    record = improvement.select(**args)
    assert seen['parts'] == ('train',) and record['dev_read'] is False and record['test_read'] is False
    assert record['winner'] in CONFIG['candidates'] and len(record['candidates']) == 8
    with pytest.raises(ValueError, match='never rerun'):
        improvement.select(**args)


def test_confirm_stops_without_dev_when_reference_wins(tmp_path, monkeypatch):
    report = tmp_path / 'r'; report.mkdir()
    config, protocol = ROOT / 'configs/baseline-v2.toml', ROOT / 'docs/training_protocol_v2.md'
    from learnloop.data.prepared import sha256
    (report / 'selection.json').write_text(json.dumps({'winner': 'word12-logreg-an', 'config_sha256': sha256(config.read_bytes()),
                                                       'protocol_sha256': sha256(protocol.read_bytes())}))
    monkeypatch.setattr(improvement, 'load_development_data', lambda *a, **k: pytest.fail('dev must not be read'))
    record = improvement.confirm(tmp_path, tmp_path, tmp_path, config, protocol, report, tmp_path / 'a')
    assert record['decision'] == 'stopped_reference_won_cv' and record['dev_read'] is False


def test_confirm_promotes_only_at_the_preregistered_threshold(tmp_path, monkeypatch):
    report = tmp_path / 'r'; report.mkdir()
    config, protocol = ROOT / 'configs/baseline-v2.toml', ROOT / 'docs/training_protocol_v2.md'
    from learnloop.data.prepared import sha256
    (report / 'selection.json').write_text(json.dumps({'winner': 'word12-ridge-an_aux', 'auxiliary': {'aux_ids_sha256': 'x'},
        'config_sha256': sha256(config.read_bytes()), 'protocol_sha256': sha256(protocol.read_bytes())}))
    dev = [row(500 + i, 1 + i % 4) for i in range(20)]
    monkeypatch.setattr(improvement, 'load_development_data', lambda *a, **k: ({'train': TRAIN, 'dev': dev}, {}))
    monkeypatch.setattr(improvement, 'load_auxiliary', lambda *a, **k: (AUX, {'aux_ids_sha256': 'x'}))
    reference = fit_baseline(TRAIN, CONFIG, None)
    record = improvement.confirm(tmp_path, tmp_path, tmp_path, config, protocol, report, tmp_path / 'a',
                                 reference_model=reference)
    assert record['dev_read'] is True and record['dev_metrics']['works'] == 20
    assert record['promoted'] is False  # 20 dev works can never reach 66 matches.
    assert record['decision'] == 'kept_local_ml_v1' and not (tmp_path / 'a').exists()
    with pytest.raises(ValueError, match='scored once'):
        improvement.confirm(tmp_path, tmp_path, tmp_path, config, protocol, report, tmp_path / 'a', reference_model=reference)


def test_promoted_artifact_loads_through_trusted_loader(tmp_path, monkeypatch):
    report = tmp_path / 'r'; report.mkdir()
    config, protocol = ROOT / 'configs/baseline-v2.toml', ROOT / 'docs/training_protocol_v2.md'
    from learnloop.data.prepared import sha256
    (report / 'selection.json').write_text(json.dumps({'winner': 'word12_char35-ridge-an_aux', 'auxiliary': {'aux_ids_sha256': 'x'},
        'config_sha256': sha256(config.read_bytes()), 'protocol_sha256': sha256(protocol.read_bytes())}))
    dev = [row(500 + i, 1 + i % 4) for i in range(20)]
    monkeypatch.setattr(improvement, 'load_policy', lambda path: CONFIG | {'promotion_min_dev_matches': 1})
    monkeypatch.setattr(improvement, 'load_development_data', lambda *a, **k: ({'train': TRAIN, 'dev': dev}, {}))
    monkeypatch.setattr(improvement, 'load_auxiliary', lambda *a, **k: (AUX, {'aux_ids_sha256': 'x'}))
    artifacts = tmp_path / 'a'
    record = improvement.confirm(tmp_path, tmp_path, tmp_path, config, protocol, report, artifacts,
                                 reference_model=fit_baseline(TRAIN, CONFIG, None))
    assert record['promoted'] is True and record['decision'] == 'promoted_to_local-ml-v2'
    from learnloop.models.artifacts import load_trusted
    model = load_trusted('local-ml-v2', trusted_root=artifacts)
    assert model.candidate == 'word12_char35-ridge-an_aux'
    assert model.predict(dev[0][0]).status == 'ok'
