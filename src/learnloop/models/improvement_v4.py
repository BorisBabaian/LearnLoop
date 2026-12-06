"""baseline-policy-4: do pretrained sentence embeddings help? Grouped CV over AN train+dev (432).

Embeddings are precomputed in the isolated environment (data/local/embeddings) for AN
train+dev and the screened auxiliary works only. This module needs numpy/scikit-learn, not
torch. Protocol: docs/training_protocol_v4.md (hash enforced). No test/challenge access.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from learnloop.data.auxiliary import load_auxiliary
from learnloop.data.model_exports import load_development_data
from learnloop.data.prepare import encode
from learnloop.data.prepared import sha256
from learnloop.domain.grading import grade_band_from_scores
from learnloop.models.baseline import OrdinalTextModel
from learnloop.models.improvement import folds_for
from learnloop.models.metrics import score_predictions

PROTOCOL_SHA256 = '6e2b42b972d25a6ec9785a1aac2cb35c1755495646b6ff7e37a830cdac56a36f'
CANDIDATES = ['r0_v2_recipe', 'e1_emb_ridge1', 'e2_emb_ridge10', 'e3_concat', 'e4_mean1', 'e5_mean10']
R0 = {'name': 'r0_v2_recipe', 'word': [1, 2], 'char': [3, 5], 'max_features': 30000, 'alpha': 1.0, 'an_weight': 1.0, 'head': 'ridge'}
SETTINGS = {'seed': 1729, 'folds': 5, 'min_df': 1, 'logreg_C': 4.0, 'max_iter': 1000, 'tol': 0.0001, 'min_cv_gain': 10,
            'auxiliary_courses': ['FN', 'MK', 'PL', 'PM', 'UX']}


def _band(value):
    return np.clip(np.rint(value), 1, 4).astype(int)


def fold_predictions(train_texts, train_emb, labels, test_texts, test_emb):
    """Continuous predictions of every candidate for one criterion/fold."""
    r0 = OrdinalTextModel(R0, SETTINGS)
    x_train = r0.vectorizer.fit_transform(train_texts)
    r0.ridge.fit(x_train, labels)
    x_test = r0.vectorizer.transform(test_texts)
    out = {'r0_v2_recipe': r0.ridge.predict(x_test)}
    for name, alpha in (('e1_emb_ridge1', 1.0), ('e2_emb_ridge10', 10.0)):
        out[name] = Ridge(alpha=alpha).fit(train_emb, labels).predict(test_emb)
    concat = Ridge(alpha=1.0).fit(hstack([x_train, csr_matrix(train_emb)]).tocsr(), labels)
    out['e3_concat'] = concat.predict(hstack([x_test, csr_matrix(test_emb)]).tocsr())
    out['e4_mean1'] = (out['r0_v2_recipe'] + out['e1_emb_ridge1']) / 2
    out['e5_mean10'] = (out['r0_v2_recipe'] + out['e2_emb_ridge10']) / 2
    return out


def run(prepared_dir: Path, manifest_dir: Path, local_dir: Path, protocol_path: Path, embedding_dir: Path,
        report_root: Path, progress=print) -> dict:
    if sha256(protocol_path.read_bytes()) != PROTOCOL_SHA256:
        raise ValueError('Protocol differs from the version hashed before any embedding.')
    output = report_root / 'selection.json'
    if output.exists():
        raise ValueError('baseline-policy-4 already ran; never overwritten.')
    meta = json.loads((embedding_dir / 'bge_small.meta.json').read_text())
    matrix = np.load(embedding_dir / 'bge_small.npy')
    if sha256((embedding_dir / 'bge_small.npy').read_bytes()) != meta['embeddings_sha256']:
        raise ValueError('Embedding file changed.')
    index = {sid: i for i, sid in enumerate(json.loads((embedding_dir / 'bge_small.ids.json').read_text()))}
    data, provenance = load_development_data(manifest_dir, local_dir)
    rows = data['train'] + data['dev']
    manifest = json.loads((manifest_dir / 'train.json').read_bytes()) + json.loads((manifest_dir / 'dev.json').read_bytes())
    fold_of = folds_for(manifest, SETTINGS['folds'], SETTINGS['seed'])
    aux, aux_provenance = load_auxiliary(prepared_dir, manifest_dir, SETTINGS['auxiliary_courses'])
    aux_rows = [(v, t) for v, t, _ in aux]
    if any(t.submission_id not in index for _, t in rows + aux_rows):
        raise ValueError('Embeddings missing for some training works.')
    scores = {name: [dict() for _ in rows] for name in CANDIDATES}
    criteria = sorted({c for _, t in rows + aux_rows for c in t.rubric_scores})
    with threadpool_limits(limits=1):
        for fold in range(SETTINGS['folds']):
            for criterion in criteria:
                fit = [(v, t) for v, t in rows if fold_of[t.submission_id] != fold] + aux_rows
                fit = [(v.text, index[t.submission_id], float(t.rubric_scores[criterion])) for v, t in fit if criterion in t.rubric_scores]
                held = [(i, v.text, index[t.submission_id]) for i, (v, t) in enumerate(rows)
                        if fold_of[t.submission_id] == fold and criterion in t.rubric_scores]
                if not held:
                    continue
                texts, idx, labels = zip(*fit)
                positions, held_texts, held_idx = zip(*held)
                predictions = fold_predictions(list(texts), matrix[list(idx)], np.array(labels), list(held_texts), matrix[list(held_idx)])
                for name, values in predictions.items():
                    for position, value in zip(positions, _band(values)):
                        scores[name][position][criterion] = int(value)
            progress(f'fold {fold + 1}/{SETTINGS["folds"]} done')
    results = []
    for name in CANDIDATES:
        predicted = [SimpleNamespace(status='ok', scores=s, grade_band=grade_band_from_scores(s)) for s in scores[name]]
        metrics = score_predictions(rows, predicted)
        results.append({'name': name, 'cv_metrics': metrics})
        progress(f"{name:16s} CV {metrics['band_matches']}/{metrics['works']} = {metrics['band_accuracy_all']:.1%}"
                 f"  criteria {metrics['criterion_accuracy_all']:.1%}")
    order = {n: i for i, n in enumerate(CANDIDATES)}
    best = max(results, key=lambda r: (r['cv_metrics']['band_matches'], r['cv_metrics']['criterion_accuracy_all'], -order[r['name']]))
    reference = results[0]
    gain = best['cv_metrics']['band_matches'] - reference['cv_metrics']['band_matches']
    record = {'stage': 'cv', 'policy': 'baseline-policy-4', 'protocol_sha256': PROTOCOL_SHA256,
              'finished_at': datetime.now(timezone.utc).isoformat(), 'encoder': meta, 'provenance': provenance,
              'auxiliary': aux_provenance, 'cv_works': len(rows), 'test_read': False,
              'fold_assignment_sha256': sha256(json.dumps(fold_of, sort_keys=True).encode()),
              'candidates': results, 'best': best['name'], 'gain_over_reference': gain,
              'decision': 'embedding_recipe_qualifies' if gain >= SETTINGS['min_cv_gain'] and best is not reference
                          else 'stopped_no_qualifying_gain'}
    report_root.mkdir(parents=True, exist_ok=True)
    with output.open('x') as handle:
        handle.write(encode(record))
    return record
