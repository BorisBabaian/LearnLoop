"""One real dev-only hybrid HTTP integration, no labels or quality scoring."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx

from learnloop.data.model_exports import load_dev_inputs, dev_grading_input
from learnloop.domain.runs import RunResponse, TERMINAL


def main():
    root = Path('reports/grading_service')
    root.mkdir(exist_ok=True)
    output = root/'live_integration.json'
    if output.exists(): raise ValueError('Live smoke exists; do not overwrite')
    db = Path('data/local/grading-service-smoke.sqlite3')
    if db.exists(): raise ValueError('Smoke database exists; do not overwrite')
    inputs, demos, hashes = load_dev_inputs()
    value = dev_grading_input(inputs[demos[0]], str(uuid4()))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
    env = dict(os.environ, LEARNLOOP_DATABASE_PATH=str(db), LEARNLOOP_PROVIDER_CONFIG='configs/provider.toml')
    report = {'scope': 'one real hybrid integration on a previously reserved dev demo; NOT a quality evaluation',
              'targets_read': False, 'test_data_used': False, 'submission_id': demos[0], 'input_hashes': hashes,
              'status': 'failed', 'student_delivery': False}
    with Path('data/local/grading-service-smoke.log').open('w') as log:
        process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'learnloop.api:create_app', '--factory',
                                    '--host', '127.0.0.1', '--port', str(port)], env=env, stdout=log, stderr=log)
        try:
            with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=10, trust_env=False) as client:
                until = time.monotonic()+30
                while True:
                    try:
                        if client.get('/health').status_code == 200: break
                    except httpx.RequestError: pass
                    if process.poll() is not None or time.monotonic() > until: raise RuntimeError('Smoke startup failed')
                    time.sleep(0.1)
                payload = {'input': value.model_dump(mode='json'), 'requested_mode': 'hybrid'}
                first = client.post('/v1/runs', json=payload); first.raise_for_status()
                run_id = first.json()['run_id']
                duplicate = client.post('/v1/runs', json=payload); duplicate.raise_for_status()
                assert duplicate.json()['run_id'] == run_id
                report['duplicate_click_same_run'] = True
                print('Hybrid run queued; duplicate click returned same run_id.', flush=True)
                until = time.monotonic()+130
                while True:
                    response = client.get('/v1/runs/'+run_id); response.raise_for_status()
                    run = RunResponse.model_validate(response.json())
                    if run.state in TERMINAL: break
                    if time.monotonic() > until: raise TimeoutError('Smoke polling deadline')
                    time.sleep(0.25)
                snapshot = client.get('/v1/runs/'+run_id+'/snapshot').json()
                assert snapshot['input'] == value.model_dump(mode='json') and snapshot['draft']['revision'] == 1
                review = client.get('/v1/reviews/'+run.review_id).json()
                assert review['decisions'] == [] and review['manual_review_required'] is True
                exported = client.get('/v1/run-evaluation').json()['rows']
                assert len(exported) == 1 and exported[0]['requested_mode'] == 'hybrid'
                assert exported[0]['effective_mode'] == run.effective_mode
                events = client.get('/v1/runs/'+run_id+'/events').json()
                assert events[-1]['effective_mode'] == run.effective_mode
                report.update(run=run.model_dump(mode='json'), original_snapshot_preserved=True,
                              initial_draft_saved=True, decisions_remain_empty=True,
                              modes_persisted_and_exported=True, events=events,
                              status='passed' if run.effective_mode == 'hybrid' and run.primary else 'manual_or_fallback')
        finally:
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=5)
            report['owned_temporary_backend_stopped'] = True
            # Keep source quotations/rationales in ignored SQLite, not this report.
            if 'run' in report:
                for component in report['run']['components'].values():
                    component['valid_parts'] = []
                    accepted = component['outcome']['accepted_result']
                    if accepted:
                        component['scores'] = {c['criterion']:c['score'] for c in accepted['criteria']}
                        accepted.pop('criteria')
                if report['run']['primary']:
                    primary = report['run']['primary']
                    report['primary_scores'] = {c['criterion']:c['score'] for c in primary['criteria']}
                    primary.pop('criteria')
            with output.open('x') as out: json.dump(report, out, indent=2); out.write('\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('run','events','input_hashes')}, indent=2))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__': raise SystemExit(main())
