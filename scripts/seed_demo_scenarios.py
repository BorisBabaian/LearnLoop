"""Seed three labelled synthetic inputs into the separate demo database."""
import argparse
import hashlib
import json
from pathlib import Path

from learnloop.demo import DEMO_DB
from learnloop.domain.contracts import GradingInput
from learnloop.domain.workflow import SubmissionCreate
from learnloop.reviews import ReviewStore
from learnloop.workflow_store import WorkflowStore


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',type=Path,default=DEMO_DB)
    args=parser.parse_args()
    example = json.loads(Path('web/static/synthetic-example.json').read_text())
    cases = [
        ('demo-typical', example['text']),
        ('demo-hard',
         'Retention may have improved, or it may not. In one group 72 of 100 returned, '
         'in another 61 of 100 returned. The groups were assigned at random, but we do '
         'not know the confidence interval, so I cannot claim the product caused the difference.'),
        ('demo-provider-failure',
         'I would compare the two randomly assigned groups and check uncertainty before '
         'recommending a change. This is a synthetic demonstration input.'),
    ]
    store = ReviewStore(args.db)
    store.initialize()
    workflow = WorkflowStore(store)
    for name, text in cases:
        payload = dict(example, request_id=name, submission_id=name, text=text,
                       text_hash=hashlib.sha256(text.encode()).hexdigest())
        result = workflow.create_submission(SubmissionCreate(
            input=GradingInput.model_validate(payload), data_version='synthetic-demo-day-v1'))
        print(name, result['submission_id'])


if __name__ == '__main__':
    main()
