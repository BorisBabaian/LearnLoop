"""baseline-policy-3 mechanics on synthetic rows; no archive, dev or test data."""
import json
import tomllib
from pathlib import Path

import pytest

from test_improvement import AUX, MANIFEST, TRAIN, row
from learnloop.domain.grading import grade_band_from_scores
from learnloop.models import improvement_v3 as v3
from learnloop.models.baseline import fit_weighted

ROOT = Path(__file__).resolve().parents[1]
CONFIG = tomllib.loads((ROOT / 'configs/baseline-v3.toml').read_text())


def test_policy_hashes_are_enforced(tmp_path):
    assert v3.load_policy(ROOT / 'configs/baseline-v3.toml', ROOT / 'docs/training_protocol_v3.md')['reference'] == 'r0_v2_recipe'
    changed = tmp_path / 'c.toml'; changed.write_text((ROOT / 'configs/baseline-v3.toml').read_text() + '\n# edit\n')
    with pytest.raises(ValueError, match='hashed before any fit'):
        v3.load_policy(changed, ROOT / 'docs/training_protocol_v3.md')


@pytest.mark.parametrize('candidate', CONFIG['candidates'], ids=lambda c: c['name'])
def test_every_v3_candidate_gives_strict_scores(candidate):
    model = fit_weighted(v3.weighted(TRAIN, AUX, candidate), CONFIG, candidate)
    prediction = model.predict(TRAIN[3][0])
    assert all(isinstance(s, int) and 1 <= s <= 4 for s in prediction.scores.values())
    assert prediction.grade_band == grade_band_from_scores(prediction.scores)
    assert v3.weighted(TRAIN, AUX, candidate)[0][2] == candidate['an_weight']


def test_run_records_once_and_writes_loadable_v3(tmp_path, monkeypatch):
    dev = [row(700 + i, 1 + i % 4) for i in range(20)]
    manifests = tmp_path / 'm'; manifests.mkdir()
    (manifests / 'train.json').write_text(json.dumps(MANIFEST))
    (manifests / 'dev.json').write_text(json.dumps([{'submission_id': t.submission_id, 'group_id': f'd{i}'} for i, (_, t) in enumerate(dev)]))
    small = CONFIG | {'candidates': CONFIG['candidates'][:2]}
    monkeypatch.setattr(v3, 'load_policy', lambda c, p: small)
    monkeypatch.setattr(v3, 'load_development_data', lambda *a, **k: ({'train': TRAIN, 'dev': dev}, {}))
    monkeypatch.setattr(v3, 'load_auxiliary', lambda *a, **k: (AUX, {'aux_ids_sha256': 'x'}))
    args = dict(prepared_dir=tmp_path, manifest_dir=manifests, local_dir=tmp_path,
                config_path=ROOT / 'configs/baseline-v3.toml', protocol_path=ROOT / 'docs/training_protocol_v3.md',
                report_root=tmp_path / 'r', artifact_root=tmp_path / 'a', progress=lambda _: None)
    record = v3.run(**args)
    assert record['cv_works'] == 60 and record['test_read'] is False and len(record['candidates']) == 2
    assert record['chosen_recipe'] in {'r0_v2_recipe', 'r1_alpha05'}
    from learnloop.models.artifacts import load_trusted
    model = load_trusted('local-ml-v3', trusted_root=tmp_path / 'a')
    assert model.predict(dev[0][0]).status == 'ok'
    with pytest.raises(ValueError, match='never overwritten'):
        v3.run(**args)
