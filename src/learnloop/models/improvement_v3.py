"""baseline-policy-3: grouped CV over AN train+dev (432), then refit local-ml-v3 on train+dev+aux.

Protocol docs/training_protocol_v3.md and configs/baseline-v3.toml were hashed before any
fit; the hashes below are checked so a changed policy cannot reuse this run. Test and
challenge data are never read.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time
import tomllib

from learnloop.data.auxiliary import load_auxiliary
from learnloop.data.model_exports import load_development_data
from learnloop.data.prepare import encode
from learnloop.data.prepared import sha256
from learnloop.models.artifacts import runtime_versions, validate_run_id
from learnloop.models.baseline import fit_baseline, fit_weighted
from learnloop.models.improvement import _write_artifact, folds_for
from learnloop.models.metrics import score_predictions

POLICY_SHA256 = '7b20744fb1b5c05867c31c71efacfcd77074f6b5363c8daf25e1a92cc005e3a1'
PROTOCOL_SHA256 = '695d1d784b497ed22f05a9a29419ea795057228157027b725e070978dbb50111'


def load_policy(config_path: Path, protocol_path: Path) -> dict:
    if sha256(config_path.read_bytes()) != POLICY_SHA256 or sha256(protocol_path.read_bytes()) != PROTOCOL_SHA256:
        raise ValueError('baseline-policy-3 config/protocol differ from the versions hashed before any fit.')
    return tomllib.loads(config_path.read_text())


def weighted(an_rows, aux, candidate):
    return [(v, t, candidate['an_weight']) for v, t in an_rows] + [(v, t, 1.0) for v, t, _ in aux]


def cross_validate(candidate, rows, fold_of, aux, config):
    predictions = [None] * len(rows)
    for fold in range(config['folds']):
        model = fit_weighted(weighted([r for r in rows if fold_of[r[1].submission_id] != fold], aux, candidate), config, candidate)
        for i, (value, target) in enumerate(rows):
            if fold_of[target.submission_id] == fold:
                predictions[i] = model.predict(value)
    return score_predictions(rows, predictions)


def run(prepared_dir: Path, manifest_dir: Path, local_dir: Path, config_path: Path, protocol_path: Path,
        report_root: Path, artifact_root: Path, run_id: str = 'local-ml-v3', progress=print) -> dict:
    validate_run_id(run_id)
    output = report_root / 'selection.json'
    if output.exists() or (artifact_root / run_id).exists():
        raise ValueError('baseline-policy-3 already ran; results and artifacts are never overwritten.')
    config = load_policy(config_path, protocol_path)
    data, provenance = load_development_data(manifest_dir, local_dir)  # train + dev only
    rows = data['train'] + data['dev']
    manifest = json.loads((manifest_dir / 'train.json').read_bytes()) + json.loads((manifest_dir / 'dev.json').read_bytes())
    fold_of = folds_for(manifest, config['folds'], config['seed'])
    aux, aux_provenance = load_auxiliary(prepared_dir, manifest_dir, config['auxiliary_courses'])
    started, results = datetime.now(timezone.utc).isoformat(), []
    for candidate in config['candidates']:
        clock = time.perf_counter()
        metrics = cross_validate(candidate, rows, fold_of, aux, config)
        results.append({'name': candidate['name'], 'candidate': candidate, 'cv_metrics': metrics,
                        'seconds': time.perf_counter() - clock})
        progress(f"{candidate['name']:24s} CV {metrics['band_matches']}/{metrics['works']} = {metrics['band_accuracy_all']:.1%}"
                 f"  criteria {metrics['criterion_accuracy_all']:.1%}")
    order = {c['name']: i for i, c in enumerate(config['candidates'])}
    best = max(results, key=lambda r: (r['cv_metrics']['band_matches'], r['cv_metrics']['criterion_accuracy_all'], -order[r['name']]))
    reference = next(r for r in results if r['name'] == config['reference'])
    gain = best['cv_metrics']['band_matches'] - reference['cv_metrics']['band_matches']
    chosen = best if gain >= config['min_cv_gain'] else reference
    record = {'stage': 'select_and_refit', 'policy': config['version'], 'started_at': started,
              'finished_at': datetime.now(timezone.utc).isoformat(), 'config_sha256': POLICY_SHA256,
              'protocol_sha256': PROTOCOL_SHA256, 'provenance': provenance, 'auxiliary': aux_provenance,
              'cv_works': len(rows), 'fold_assignment_sha256': sha256(json.dumps(fold_of, sort_keys=True).encode()),
              'test_read': False, 'candidates': results, 'best': best['name'], 'gain_over_reference': gain,
              'chosen_recipe': chosen['name'], 'decision': ('winner_beat_reference_by_margin' if chosen is best and best is not reference
                                                             else 'reference_recipe_kept'),
              'final_training': 'AN train + dev + auxiliary; no dev score exists for the refitted model',
              'runtime_versions': runtime_versions()}
    report_root.mkdir(parents=True, exist_ok=True)
    with output.open('x') as handle:
        handle.write(encode(record))
    final = fit_weighted(weighted(rows, aux, chosen['candidate']), config, chosen['candidate'])
    dummy = fit_baseline(rows, config, None)
    _write_artifact(artifact_root, run_id, {'selected': final, 'dummy': dummy}, config, config_path, protocol_path,
                    provenance | {'auxiliary': aux_provenance, 'cv_estimate': chosen['cv_metrics'],
                                  'note': 'Dev is training data for this model; development estimate is grouped CV over 432.'},
                    chosen['name'], None)
    return record
