"""Explicit live HTTP integration check using the first frozen dev demo, no labels."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx

from learnloop.data.model_exports import dev_grading_input, load_dev_inputs
from learnloop.domain.contracts import GradingResponse
from learnloop.providers.base import load_config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--experiment-dir', type=Path, default=Path('reports/llm_abstention_v1'))
    args = parser.parse_args()
    report_path = args.experiment_dir/'api_integration.json'
    if report_path.exists():
        raise ValueError('Live integration already recorded; do not overwrite')
    config = load_config(Path('configs/provider.toml'))
    selection = json.loads((args.experiment_dir/'selection.json').read_text())
    if config.model_dump() != selection['config']:
        raise ValueError('Active configuration does not match frozen selection')
    inputs, demos, hashes = load_dev_inputs()
    value = dev_grading_input(inputs[demos[0]], str(uuid4()))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, LEARNLOOP_DATABASE_PATH=f'data/local/{args.experiment_dir.name}-api.sqlite3',
               LEARNLOOP_PROVIDER_CONFIG='configs/provider.toml')
    report = {'scope': 'live HTTP integration/repeatability, not another accuracy sample',
              'test_data_used': False, 'targets_read': False, 'submission_id': demos[0],
              'input_hashes': hashes, 'status': 'failed'}
    with Path(f'data/local/{args.experiment_dir.name}-api.log').open('w') as log:
        process = subprocess.Popen([sys.executable, '-m', 'uvicorn',
            'learnloop.api:create_app', '--factory', '--host', '127.0.0.1',
            '--port', str(port), '--workers', '1'], env=env, stdout=log, stderr=log)
        try:
            with httpx.Client(base_url=f'http://127.0.0.1:{port}',
                              timeout=config.timeout + 30, trust_env=False) as client:
                deadline = time.monotonic() + 30
                while True:
                    if process.poll() is not None:
                        raise RuntimeError('Temporary API exited before readiness')
                    try:
                        health = client.get('/health', timeout=1)
                        if health.status_code == 200:
                            break
                    except httpx.RequestError:
                        pass
                    if time.monotonic() >= deadline:
                        raise TimeoutError('Temporary API startup timeout')
                    time.sleep(0.1)
                report['health'] = health.json()
                status = client.get('/v1/provider-status')
                status.raise_for_status()
                assert status.json()['model'] == config.model
                report['provider_status'] = status.json()
                response = client.post('/v1/grade/llm', json=value.model_dump(mode='json'))
                result = GradingResponse.model_validate(response.json())
                review = client.get(f'/v1/reviews/{result.review_id}')
                review.raise_for_status()
                saved = review.json()
                assert saved['input'] == value.model_dump(mode='json')
                assert saved['manual_review_required'] is True
                assert saved['decisions'] == []
                assert saved['outcome'] == result.outcome.model_dump(mode='json')
                accepted = result.outcome.accepted_result
                report.update(http_status=response.status_code, review_id=result.review_id,
                    validation_status=result.outcome.validation_status,
                    manual_review_required=True, original_input_preserved=True,
                    issues=[i.code for i in result.outcome.issues],
                    scores={c.criterion:c.score for c in accepted.criteria} if accepted else {},
                    grade_band=accepted.grade_band if accepted else None,
                    source_versions=accepted.source_versions.model_dump() if accepted else None,
                    latency=accepted.latency.model_dump() if accepted else None,
                    usage=accepted.usage.model_dump() if accepted else None,
                    status='passed' if accepted and accepted.grade_band else 'grading_failed_manual_available')
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            report['owned_temporary_backend_stopped'] = True
            with report_path.open('x') as out:
                json.dump(report, out, indent=2)
                out.write('\n')
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
