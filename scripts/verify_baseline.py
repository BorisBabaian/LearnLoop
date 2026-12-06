"""Compare two completed runs and exercise fresh-text inference without data access.

Run from the repository root with its .venv. Does not train or score held-out data.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

from sklearn.pipeline import Pipeline

from learnloop.domain.inputs import InferenceRecord, GradingInput
from learnloop.models.artifacts import load_trusted


def learned_state(model):
    state = {'candidate': model.candidate, 'features': model.feature_schema, 'support': model.support, 'criteria': {}}
    for criterion, estimator in sorted(model.models.items()):
        if isinstance(estimator, Pipeline):
            vectorizer, classifier = estimator['tfidf'], estimator['classifier']
            values = {'vocabulary': {k: int(v) for k, v in vectorizer.vocabulary_.items()}, 'idf': vectorizer.idf_.tolist(),
                      'classes': classifier.classes_.tolist(), 'coef': classifier.coef_.tolist(),
                      'intercept': classifier.intercept_.tolist(), 'n_iter': classifier.n_iter_.tolist()}
        else:
            values = {'classes': estimator.classes_.tolist(), 'class_prior': estimator.class_prior_.tolist(),
                      'strategy': estimator.strategy}
        state['criteria'][criterion] = values
    return json.dumps(state, sort_keys=True, ensure_ascii=False).encode()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--first', default='local-ml-v1')
    parser.add_argument('--second', default='local-ml-v1-repeat')
    args = parser.parse_args()
    reports = Path('reports/baseline')
    a = json.loads((reports / f'{args.first}.json').read_text())
    b = json.loads((reports / f'{args.second}.json').read_text())
    equal_fields = ['selected', 'dev_prediction_sha256', 'provenance', 'config', 'runtime_versions', 'code_sha256']
    checks = {field: a[field] == b[field] for field in equal_fields}
    checks['all_attempt_dev_metrics'] = [x['dev_metrics'] for x in a['attempts']] == [x['dev_metrics'] for x in b['attempts']]
    assert all(checks.values()), checks
    # Only a development input is used to obtain an existing assignment/rubric.
    template = InferenceRecord.model_validate_json(Path('data/local/evaluation/split-v1/dev.inputs.jsonl').read_text().splitlines()[0]).input
    new_texts = [
        'A new analysis: compare retention in randomly assigned cohorts rather than assuming correlation proves causation. The treatment retained 72 of 100 learners and the control retained 61 of 100. The estimated difference is 11 percentage points, but the sample is small and uncertainty must be reported. Check assignment balance and missing observations before recommending rollout.',
        'Fresh short submission: the dashboard looks impressive, so I believe the intervention certainly works. No comparison group or calculation is provided.',
        'Новый текст для проверки запуска: сначала определим метрику удержания и контрольную группу. Сравнение средних без учёта состава выборок не доказывает причинный эффект. Нужны данные о пропусках и доверительный интервал. Это новый пример, а не работа с известным ID.',
    ]
    values = [GradingInput.model_validate(template.model_dump() | {'text': text}) for text in new_texts]
    # Audit at the interpreter file-open boundary: model load and inference must work
    # with ALL dataset access denied, including targets and any ID lookup store.
    def no_data_access(event, arguments):
        if event == 'open' and isinstance(arguments[0], (str, bytes)):
            name = str(arguments[0])
            if '/data/' in name or name.startswith('data/'):
                raise AssertionError('Dataset access during model inference: ' + name)
    sys.addaudithook(no_data_access)
    learned, loads = {}, {}
    for kind in ('dummy', 'selected'):
        start = time.perf_counter()
        first = load_trusted(args.first, kind=kind)
        loads[kind] = (time.perf_counter() - start) * 1000
        second = load_trusted(args.second, kind=kind)
        state_a, state_b = learned_state(first), learned_state(second)
        assert state_a == state_b, f'Learned state differs for {kind}'
        learned[kind] = hashlib.sha256(state_a).hexdigest()
        assert [first.predict(v) for v in values] == [second.predict(v) for v in values]
    predictions = [first.predict(v).model_dump() for v in values]  # selected is the last kind
    assert all(p['status'] == 'ok' and not p['evidence'] and p['evidence_status'] == 'unavailable_in_local_ml' for p in predictions)
    report = {
        'runs': [args.first, args.second], 'checks': checks,
        'learned_state_identical': True, 'learned_state_sha256': learned,
        'serialized_bytes_identical': a['model_sha256'] == b['model_sha256'],
        'serialization_note': 'Serialization bytes are not a canonical learned-state representation. Registry checks each artifact against its own hash; coefficients, vocabulary, IDF, classes, priors and predictions match exactly.',
        'artifact_load_ms': loads, 'load_scope': 'one load per kind in this verification process; imports excluded, not a cold-start distribution',
        'new_text_inference': [{'text_sha256': hashlib.sha256(v.text.encode()).hexdigest(), 'prediction': p} for v, p in zip(values, predictions, strict=True)],
        'dataset_access_denied_during_load_and_inference': True,
        'test_scoring_performed': False,
    }
    (reports/'reproducibility.json').write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)+'\n')
    print('Exact learned-state, all dev metrics/predictions and three new-text predictions match.')
    print('Serialized bytes identical:', report['serialized_bytes_identical'])
    print('Artifact load milliseconds:', loads)
    print('No dataset access during trusted loading and novel-text inference. No test scoring.')


if __name__ == '__main__':
    main()
