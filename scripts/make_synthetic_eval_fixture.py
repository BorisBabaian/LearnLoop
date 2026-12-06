"""Write the authored synthetic evaluation fixture (software testing only, not quality data).

Texts and targets are invented for this repository; they are not archive works or labels.
Usage: python scripts/make_synthetic_eval_fixture.py  (refuses to overwrite)
"""
import json
from pathlib import Path

from learnloop.data.prepared import sha256
from learnloop.domain.contracts import GradingInput, rubric_hash, text_hash
from learnloop.domain.grading import grade_band_from_scores
from learnloop.domain.inputs import GradingTarget

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'examples/evaluation/synthetic-v1'
TEMPLATE = json.loads((ROOT / 'web/static/synthetic-example.json').read_text())

WORKS = [  # (id suffix, text, authored scores position/reasoning/evidence)
    ('01', 'Group A kept 72 of 100 users and group B kept 61 of 100. A looks better, but the 11-point gap '
           'could be noise; with 100 users per group I would check a confidence interval before deciding.', (4, 4, 3)),
    ('02', 'A is better because 72 is more than 61. We should launch A for everyone now.', (3, 1, 2)),
    ('03', 'Retention is important for every product. Many companies measure it every month.', (1, 1, 1)),
    ('04', 'I think A wins. The groups were random, so the difference is probably caused by the change, '
           'although one week of data may not show long-term retention.', (3, 3, 2)),
    ('05', 'Both groups had 100 users: 72 returned in A and 61 in B. Random assignment supports a causal reading, '
           'but the sample is small and the interval for the difference is wide, so the claim must stay cautious.', (4, 4, 4)),
    ('06', 'B is worse. Numbers: 61. Not sure about A.', (2, 1, 1)),
    ('07', 'The comparison favours A (72% vs 61%). Still, seasonality and novelty effects could inflate early '
           'returns, so I recommend a second cohort before a full rollout.', (4, 3, 3)),
    ('08', 'A and B are different groups and the result is certain: A is definitely better by exactly 11 percent.', (3, 1, 3)),
]


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    criteria = TEMPLATE['criteria']
    names = [c['criterion'] for c in criteria]
    inputs, targets, ids = [], [], []
    for suffix, text, scores in WORKS:
        sid = f'synthetic-eval-{suffix}'
        value = GradingInput.model_validate(TEMPLATE | {'request_id': f'fixture-{suffix}', 'submission_id': sid,
                                                        'text': text, 'text_hash': text_hash(text)})
        assert value.rubric_hash == rubric_hash(value.rubric_version, value.criteria)
        target_scores = dict(zip(names, scores, strict=True))
        target = GradingTarget(submission_id=sid, rubric_scores=target_scores, grade_band=grade_band_from_scores(target_scores))
        inputs.append(value.model_dump_json()); targets.append(target.model_dump_json()); ids.append(sid)
    files = {'inputs.jsonl': '\n'.join(inputs) + '\n', 'targets.jsonl': '\n'.join(targets) + '\n'}
    for name, content in files.items():
        (OUT / name).write_text(content)
    manifest = {'name': 'synthetic-v1', 'kind': 'synthetic_fixture',
                'note': 'Authored synthetic texts and invented targets for evaluator software tests. '
                        'Not archive data; any metric on it is not a model-quality measurement.',
                'ids': ids, 'files': {name: sha256(content.encode()) for name, content in files.items()}}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Wrote {len(ids)} synthetic works to {OUT.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
