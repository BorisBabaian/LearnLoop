from copy import deepcopy
import json
from pathlib import Path
import pickle

import numpy as np
import pytest
from pydantic import ValidationError
from sklearn.pipeline import Pipeline

from test_splitting import prepared, pack, freeze_args
from learnloop.data.model_exports import load_development_data
from learnloop.data.splitting import freeze_split
from learnloop.domain.grading import grade_band_from_scores
from learnloop.domain.inputs import GradingInput, GradingTarget
from learnloop.models.artifacts import load_trusted
from learnloop.models.baseline import fit_baseline, LocalBaseline, LocalPrediction
from learnloop.models.metrics import score_predictions
from learnloop.models.training import load_config, train_experiment

ROOT = Path(__file__).resolve().parents[1]


def value(text, criteria=('position', 'reasoning', 'evidence')):
    return GradingInput.model_validate({'text': text, 'assignment': {'title': 'A', 'prompt': 'Analyse the claim'},
        'rubric': [{'criterion': c, 'name': c, 'levels': [{'band': i, 'label': str(i), 'descriptor': f'Level {i}'} for i in range(1, 5)]} for c in criteria]})


def rows():
    result = []
    for i, (text, scores) in enumerate([
        ('weak unsupported assertion', [1, 1, 1]), ('strong detailed supported evidence', [4, 4, 4]),
        ('weak vague claim', [1, 1, 1]), ('strong supported argument', [4, 4, 4]),
    ]):
        v = value(text)
        y = dict(zip([c.criterion for c in v.rubric], scores))
        result.append((v, GradingTarget(submission_id=f'S{i}', rubric_scores=y, grade_band=grade_band_from_scores(y))))
    return result


def test_criterion_subset_and_no_missing_target_zero():
    training = rows()
    v = value('very independent explanation', ('position', 'reasoning', 'independent_thinking'))
    y = {'position': 4, 'reasoning': 4, 'independent_thinking': 2}
    training.append((v, GradingTarget(submission_id='extra', rubric_scores=y, grade_band=grade_band_from_scores(y))))
    config = load_config(ROOT / 'configs/baseline.toml')
    model = fit_baseline(training, config, config['candidates'][0])
    assert model.support['evidence']['examples'] == 4
    assert model.support['independent_thinking']['examples'] == 1
    assert model.support['independent_thinking']['classes'] == [2]
    assert model.support['independent_thinking']['fallback'] == 'single_class'
    assert model.predict(v).scores['independent_thinking'] == 2
    result = model.predict(value('new unseen analysis', ('position', 'evidence', 'language')))
    assert set(result.scores) == {'position', 'evidence'}
    assert result.unsupported_criteria == ['language']
    assert result.status == 'unsupported_criterion' and result.grade_band is None
    assert result.manual_review_required and result.evidence == []
    assert result.evidence_status == 'unavailable_in_local_ml'
    with pytest.raises(TypeError):
        model.predict('S0')


def test_vocab_idf_train_only_new_text_inference_and_repeat():
    config = load_config(ROOT / 'configs/baseline.toml')
    a = fit_baseline(rows(), config, config['candidates'][0])
    b = fit_baseline(rows(), config, config['candidates'][0])
    before = {c: (deepcopy(m['tfidf'].vocabulary_), m['tfidf'].idf_.copy()) for c, m in a.models.items()}
    new = value('devonlysentinel never seen fresh counterargument')
    assert a.predict(new) == b.predict(new)
    for c, m in a.models.items():
        vocab, idf = before[c]
        assert 'devonlysentinel' not in m['tfidf'].vocabulary_
        assert vocab == m['tfidf'].vocabulary_
        np.testing.assert_array_equal(idf, m['tfidf'].idf_)
        np.testing.assert_array_equal(m['classifier'].coef_, b.models[c]['classifier'].coef_)
    assert pickle.dumps(a, protocol=5) == pickle.dumps(b, protocol=5)


def test_missing_output_denominators_and_evidence_contract():
    training = rows()
    predictions = [LocalBaseline({}, {}, 'missing').predict(v) for v, _ in training]
    metric = score_predictions(training, predictions)
    assert metric['works'] == 4 and metric['valid_works'] == 0
    assert metric['band_accuracy_all'] == 0 and metric['band_accuracy_valid'] is None
    assert metric['criteria']['evidence']['opportunities'] == 4
    assert metric['criteria']['evidence']['mae_valid'] is None
    with pytest.raises(ValidationError):
        predictions[0].model_validate(predictions[0].model_dump() | {'evidence': ['invented']})


def test_empty_vocabulary_is_unsupported():
    training = [(value('!!!'), target) for _, target in rows()]
    config = load_config(ROOT / 'configs/baseline.toml')
    model = fit_baseline(training, config, config['candidates'][0])
    assert not model.models
    assert all(x['unsupported_reason'] == 'empty_vocabulary' for x in model.support.values())
    assert model.predict(value('new work')).status == 'unsupported_criterion'


@pytest.mark.parametrize('scores,band', [([1, 2, 2], 'Not yet'), ([1, 2, 3], 'Pass'),
    ([2, 3, 3], 'Merit'), ([3, 3, 4], 'Merit'), ([3, 4, 4], 'Distinction'),
    ([1, 2, 2, 2], 'Pass'), ([2, 2, 3, 3], 'Merit'), ([3, 3, 3, 4, 4], 'Distinction')])
def test_mean_without_rounding_3_4_5(scores, band):
    assert grade_band_from_scores({str(i): x for i, x in enumerate(scores)}) == band


def test_no_test_access_and_trusted_artifact_guards(tmp_path, prepared, monkeypatch):
    args = freeze_args(tmp_path, prepared)
    freeze_split(*args)
    manifest, local = args[2]/'split-v1', args[3]/'split-v1'
    original = Path.read_bytes
    accessed = []
    def guarded(path):
        assert not path.name.startswith(('test.', 'challenge.'))
        assert path.name != 'records.jsonl'
        accessed.append(path.name)
        return original(path)
    monkeypatch.setattr(Path, 'read_bytes', guarded)
    data, _ = load_development_data(manifest, local)
    assert data['train'] and data['dev']
    artifacts, reports = tmp_path/'artifacts', tmp_path/'reports-model'
    report = train_experiment(manifest, local, ROOT/'configs/baseline.toml', ROOT/'docs/training_protocol.md', artifacts, reports, 'fixture')
    assert len(report['attempts']) == 4
    model = load_trusted('fixture', trusted_root=artifacts)
    assert model.predict(value('brand new text')).evidence == []
    with pytest.raises(ValueError, match='Run exists'):
        train_experiment(manifest, local, ROOT/'configs/baseline.toml', ROOT/'docs/training_protocol.md', artifacts, reports, 'fixture')
    with pytest.raises(ValueError, match='Invalid artifact'):
        load_trusted('../fixture', trusted_root=artifacts)
    def forbidden(*args, **kwargs):
        pytest.fail('must not deserialize tampered bytes')
    monkeypatch.setattr(pickle, 'loads', forbidden)
    model_file = artifacts/'fixture/selected.pkl'
    model_file.write_bytes(b'hostile pickle')
    with pytest.raises(ValueError, match='checksum'):
        load_trusted('fixture', trusted_root=artifacts)
    metadata = artifacts/'fixture/metadata.json'
    metadata.write_text('{}')
    with pytest.raises(ValueError, match='metadata checksum'):
        load_trusted('fixture', trusted_root=artifacts)
    assert set(accessed) >= {'train.inputs.jsonl', 'dev.targets.jsonl'}


def test_changed_search_rejected(tmp_path):
    config = tmp_path/'changed.toml'
    config.write_text((ROOT/'configs/baseline.toml').read_text().replace('seed = 1729', 'seed = 42'))
    with pytest.raises(ValueError, match='Changed search'):
        load_config(config)
