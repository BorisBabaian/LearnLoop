"""One fixed count-model comparison: train grouped CV, then reused dev once."""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
import joblib
from threadpoolctl import threadpool_limits
from learnloop.data.model_exports import load_development_data, load_dev_inputs, load_dev_targets
from learnloop.models.artifacts import runtime_versions
from learnloop.models.counting import CANDIDATES, fit_count_baseline, predict_many
from learnloop.models.improvement import folds_for
from learnloop.models.metrics import score_predictions

PUBLIC = Path('reports/local_ml_v6_fixed')
PRIVATE = Path('artifacts/local_ml/experimental-v6')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write('\n')


def main():
    data, provenance = load_development_data(Path('data/manifests/split-v1'), Path('data/local/evaluation/split-v1'), parts=('train',))
    rows = data['train']
    folds = folds_for(json.loads(Path('data/manifests/split-v1/train.json').read_text()), 5, 1729)
    sources = ['docs/training_protocol_v6.md', 'scripts/train_counts_v6.py', 'src/learnloop/models/counting.py',
               'src/learnloop/models/structural.py', 'src/learnloop/models/baseline.py',
               'src/learnloop/domain/grading.py', 'src/learnloop/data/model_exports.py']
    spec = {'created_at': datetime.now(timezone.utc).isoformat(), 'candidates': list(CANDIDATES),
            'sources': {p: sha(p) for p in sources}, 'runtime': runtime_versions(), 'train_provenance': provenance,
            'folds': folds, 'seed': 1729, 'test_access': False, 'dev_fit': False,
            'pre_dev_compatibility_fix': 'f_regression requires numpy y in installed sklearn; no recipe changes',
            'failed_run_manifest_sha256': sha('reports/local_ml_v6/manifest.json')}
    save(PUBLIC/'manifest.json', spec)
    results = {}
    with threadpool_limits(limits=1):
        for candidate in CANDIDATES:
            start = time.perf_counter()
            predictions = [None] * len(rows)
            for fold in range(5):
                train = [r for r in rows if folds[r[1].submission_id] != fold]
                ix = [i for i, r in enumerate(rows) if folds[r[1].submission_id] == fold]
                model = fit_count_baseline(train, candidate)
                for i, prediction in zip(ix, predict_many(model, [rows[i][0] for i in ix]), strict=True):
                    predictions[i] = prediction
            results[candidate] = score_predictions(rows, predictions) | {'seconds': time.perf_counter()-start}
            save(PUBLIC/(candidate+'-cv.json'), results[candidate])
            print(candidate, results[candidate]['band_matches'], '/', len(rows), flush=True)
        winner = min(CANDIDATES, key=lambda c: (-results[c]['band_matches'], -results[c]['criterion_accuracy_all'], CANDIDATES.index(c)))
        save(PUBLIC/'selection.json', {'winner': winner, 'selected_on': 'train_grouped_CV', 'results': results, 'dev_read': False})
        start = time.perf_counter()
        model = fit_count_baseline(rows, winner)
        train_seconds = time.perf_counter()-start
        dev, _, input_hashes = load_dev_inputs()
        ids = list(dev)
        start = time.perf_counter()
        predictions = predict_many(model, [dev[s].input for s in ids])
        prediction_seconds = time.perf_counter()-start
        save(Path('data/local/counts-v6/predictions.json'), {'ids': ids, 'predictions': [p.model_dump() for p in predictions], 'targets_read': False})
        targets, target_hashes = load_dev_targets()
        metrics = score_predictions([(dev[s].input, targets[s]) for s in ids], predictions)
        PRIVATE.mkdir(parents=True, exist_ok=True)
        artifact = PRIVATE/'model.joblib'
        if artifact.exists():
            raise ValueError('Preserve existing artifact')
        joblib.dump(model, artifact)
        result = {'winner': winner, 'dev_metrics': metrics, 'development_gate_met': metrics['band_matches'] >= 76 and metrics['valid_works'] == 114,
                  'dev_is_reused': True, 'test_access': False, 'promoted': False, 'training_seconds': train_seconds,
                  'prediction_seconds_114_batch': prediction_seconds, 'artifact_bytes': artifact.stat().st_size,
                  'artifact_sha256': sha(artifact), 'input_hashes': input_hashes, 'target_hashes': target_hashes}
        save(PRIVATE/'metadata.json', spec | {'selection': winner, 'support': model.support, 'result': result})
        save(PUBLIC/'dev_results.json', result)
        print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
