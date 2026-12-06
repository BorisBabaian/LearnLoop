"""baseline-policy-2: grouped-CV selection on AN train, one dev confirmation, optional v2 artifact.

Stage `select` reads AN train (+ screened auxiliary courses) only; dev and test are not
opened. Stage `confirm` requires the frozen selection, scores the single winner on dev
once, applies the pre-registered promotion rule and writes `local-ml-v2` only if it passes.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import pickle
import platform
import random
import time
import tomllib

from learnloop.data.auxiliary import load_auxiliary
from learnloop.data.model_exports import load_development_data
from learnloop.data.prepare import encode
from learnloop.data.prepared import sha256
from learnloop.models.artifacts import runtime_versions, validate_run_id
from learnloop.models.baseline import fit_baseline
from learnloop.models.metrics import score_predictions

FIXED = {'version': 'baseline-policy-2', 'seed': 1729, 'folds': 5, 'max_iter': 1000, 'tol': 0.0001,
         'max_features': 30000, 'min_df': 1, 'logreg_C': 4.0, 'ridge_alpha': 1.0, 'promotion_min_dev_matches': 66,
         'reference': 'word12-logreg-an', 'auxiliary_courses': ['FN', 'MK', 'PL', 'PM', 'UX'],
         'candidates': ['word12-logreg-an', 'word12-logreg-an_aux', 'word12-ridge-an', 'word12-ridge-an_aux',
                        'word12_char35-logreg-an', 'word12_char35-logreg-an_aux',
                        'word12_char35-ridge-an', 'word12_char35-ridge-an_aux']}


def load_policy(path: Path) -> dict:
    config = tomllib.loads(path.read_text())
    if config != FIXED:
        raise ValueError('baseline-policy-2 is fixed by docs/training_protocol_v2.md; changes need a new policy.')
    return config


def _write_new(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as handle:  # Never overwrite a recorded stage.
        handle.write(encode(payload))


def folds_for(manifest: list[dict], k: int, seed: int) -> dict[str, int]:
    groups = sorted({row['group_id'] for row in manifest})
    random.Random(seed).shuffle(groups)
    fold_of_group = {g: i % k for i, g in enumerate(groups)}
    return {row['submission_id']: fold_of_group[row['group_id']] for row in manifest}


def _training_rows(rows, aux, data_level):
    return rows + ([(v, t) for v, t, _ in aux] if data_level == 'an_aux' else [])


def cross_validate(name, train, fold_of, aux, config):
    predictions = [None] * len(train)
    for fold in range(config['folds']):
        fit_rows = [r for r in train if fold_of[r[1].submission_id] != fold]
        model = fit_baseline(_training_rows(fit_rows, aux, name.split('-')[2]), config, name)
        for i, (value, target) in enumerate(train):
            if fold_of[target.submission_id] == fold:
                predictions[i] = model.predict(value)
    return score_predictions(train, predictions)


def select(prepared_dir: Path, manifest_dir: Path, local_dir: Path, config_path: Path, protocol_path: Path,
           report_root: Path) -> dict:
    output = report_root / 'selection.json'
    if output.exists():
        raise ValueError('Selection already recorded; it is never rerun or overwritten.')
    config = load_policy(config_path)
    data, provenance = load_development_data(manifest_dir, local_dir, parts=('train',))  # dev/test not opened
    train = data['train']
    manifest = json.loads((manifest_dir / 'train.json').read_bytes())
    fold_of = folds_for(manifest, config['folds'], config['seed'])
    aux, aux_provenance = load_auxiliary(prepared_dir, manifest_dir, config['auxiliary_courses'])
    started = datetime.now(timezone.utc).isoformat()
    results = []
    for name in config['candidates']:
        clock = time.perf_counter()
        metrics = cross_validate(name, train, fold_of, aux, config)
        results.append({'name': name, 'cv_metrics': metrics, 'seconds': time.perf_counter() - clock})
    order = {n: i for i, n in enumerate(config['candidates'])}
    winner = max(results, key=lambda r: (r['cv_metrics']['band_matches'], r['cv_metrics']['criterion_accuracy_all'], -order[r['name']]))
    record = {'stage': 'select', 'policy': config['version'], 'started_at': started,
              'finished_at': datetime.now(timezone.utc).isoformat(), 'config_sha256': sha256(config_path.read_bytes()),
              'protocol_sha256': sha256(protocol_path.read_bytes()), 'train_provenance': provenance,
              'auxiliary': aux_provenance, 'folds': config['folds'],
              'fold_assignment_sha256': sha256(json.dumps(fold_of, sort_keys=True).encode()),
              'dev_read': False, 'test_read': False, 'candidates': results, 'winner': winner['name'],
              'reference': config['reference'], 'runtime_versions': runtime_versions()}
    _write_new(output, record)
    return record


def confirm(prepared_dir: Path, manifest_dir: Path, local_dir: Path, config_path: Path, protocol_path: Path,
            report_root: Path, artifact_root: Path, run_id: str = 'local-ml-v2', reference_model=None) -> dict:
    validate_run_id(run_id)
    output = report_root / 'confirmation.json'
    if output.exists():
        raise ValueError('Confirmation already recorded; dev is scored once.')
    config = load_policy(config_path)
    selection = json.loads((report_root / 'selection.json').read_text())
    if selection['config_sha256'] != sha256(config_path.read_bytes()) or selection['protocol_sha256'] != sha256(protocol_path.read_bytes()):
        raise ValueError('Policy or protocol changed after selection; refusing to confirm.')
    winner = selection['winner']
    base = {'stage': 'confirm', 'policy': config['version'], 'winner': winner, 'test_read': False,
            'selection_sha256': sha256((report_root / 'selection.json').read_bytes()),
            'promotion_rule': f"dev band matches >= {config['promotion_min_dev_matches']}/114 and all criteria supported"}
    if winner == config['reference']:
        record = base | {'dev_read': False, 'decision': 'stopped_reference_won_cv', 'promoted': False}
        _write_new(output, record)
        return record
    data, provenance = load_development_data(manifest_dir, local_dir)
    aux, aux_provenance = load_auxiliary(prepared_dir, manifest_dir, config['auxiliary_courses'])
    if aux_provenance['aux_ids_sha256'] != selection['auxiliary']['aux_ids_sha256']:
        raise ValueError('Auxiliary data differs from selection; refusing to confirm.')
    clock = time.perf_counter()
    model = fit_baseline(_training_rows(data['train'], aux, winner.split('-')[2]), config, winner)
    seconds = time.perf_counter() - clock
    dev = data['dev']
    candidate_metrics = score_predictions(dev, [model.predict(v) for v, _ in dev])
    if reference_model is None:
        from learnloop.models.artifacts import load_trusted
        reference_model = load_trusted('local-ml-v1')
    reference_metrics = score_predictions(dev, [reference_model.predict(v) for v, _ in dev])
    supported = all(info.get('unsupported_reason') is None for info in model.support.values())
    promoted = candidate_metrics['band_matches'] >= config['promotion_min_dev_matches'] and supported
    record = base | {'dev_read': True, 'provenance': provenance, 'dev_metrics': candidate_metrics,
                     'reference_local_ml_v1_dev_metrics': reference_metrics, 'all_criteria_supported': supported,
                     'training_seconds': seconds, 'promoted': promoted,
                     'decision': 'promoted_to_' + run_id if promoted else 'kept_local_ml_v1'}
    _write_new(output, record)
    if promoted:
        dummy = fit_baseline(data['train'], config, None)
        _write_artifact(artifact_root, run_id, {'selected': model, 'dummy': dummy}, config, config_path, protocol_path,
                        provenance | {'auxiliary': aux_provenance}, winner, candidate_metrics)
    return record


def _write_artifact(root, run_id, models, config, config_path, protocol_path, provenance, winner, dev_metrics):
    destination = root / run_id
    if destination.exists():
        raise ValueError('Artifact exists; preserve it.')
    blobs = {name: pickle.dumps(model, protocol=5) for name, model in models.items()}
    metadata = {'schema_version': 1, 'run_id': run_id, 'created_utc': datetime.now(timezone.utc).isoformat(),
                'config': config, 'config_sha256': sha256(config_path.read_bytes()),
                'training_protocol_sha256': sha256(protocol_path.read_bytes()), 'provenance': provenance,
                'runtime_versions': runtime_versions(), 'selected': winner,
                'platform': {'system': platform.system(), 'machine': platform.machine(), 'numeric_threads': 1},
                'criterion_training': models['selected'].support, 'dev_metrics': dev_metrics,
                'model_sha256': {n: sha256(b) for n, b in blobs.items()},
                'artifact_bytes': {n: len(b) for n, b in blobs.items()}, 'test_scoring_performed': False}
    destination.mkdir(parents=True)
    for name, blob in blobs.items():
        (destination / f'{name}.pkl').write_bytes(blob)
    (destination / 'metadata.json').write_text(encode(metadata))
    (destination / 'config.toml').write_bytes(config_path.read_bytes())
    (destination / 'training_protocol.md').write_bytes(protocol_path.read_bytes())
    registry_path = root / 'registry.json'
    registry = json.loads(registry_path.read_text()) if registry_path.exists() else {}
    if run_id in registry:
        raise ValueError('Registry already has this run id.')
    registry[run_id] = {'metadata_sha256': sha256((destination / 'metadata.json').read_bytes())}
    temporary = root / '.registry.tmp'
    temporary.write_text(encode(registry))
    temporary.replace(registry_path)
