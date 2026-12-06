"""Real loopback + process restart on authored synthetic data, disabled LLM, no labels."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx


def main():
    root = Path('reports/storage_v6'); root.mkdir(exist_ok=True)
    output = root/'live_workflow.json'
    db = Path('data/local/workflow-smoke.sqlite3')
    config = Path('data/local/workflow-smoke-provider.toml')
    if output.exists() or db.exists() or config.exists(): raise ValueError('Smoke already exists; preserve previous records')
    config.write_text('provider = "disabled"\n')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port = sock.getsockname()[1]
    env = dict(os.environ, LEARNLOOP_DATABASE_PATH=str(db), LEARNLOOP_PROVIDER_CONFIG=str(config))
    env.pop('LEARNLOOP_LABELS_DATABASE_PATH', None)
    report = {'scope':'authored synthetic HTTP workflow, not a human study or LLM quality test',
              'test_data_used':False, 'archive_labels_read':False, 'student_delivery':False, 'status':'failed'}
    process = log = None
    def stop():
        if process:
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait(timeout=5)
        if log: log.close()
    def start(index):
        stream = Path(f'data/local/workflow-smoke-{index}.log').open('w')
        child = subprocess.Popen([sys.executable,'-m','uvicorn','learnloop.api:create_app','--factory',
                                  '--host','127.0.0.1','--port',str(port),'--workers','1'], env=env, stdout=stream, stderr=stream)
        return child, stream
    try:
        process,log = start(1)
        with httpx.Client(base_url=f'http://127.0.0.1:{port}',timeout=10,trust_env=False) as client:
            def ready():
                until=time.monotonic()+30
                while True:
                    try:
                        if client.get('/health').json().get('manual_review_ready'): return
                    except (httpx.RequestError,ValueError): pass
                    if process.poll() is not None or time.monotonic()>until: raise RuntimeError('Smoke server unavailable')
                    time.sleep(.1)
            ready()
            value=json.loads(Path('examples/contracts-v1/grading_input.json').read_text())
            value['request_id']=str(uuid4())
            created=client.post('/api/submissions',json={'input':value,'data_version':'synthetic-http-smoke-v1'});created.raise_for_status()
            sid=created.json()['submission_id']
            command={'idempotency_key':'analysis-1','requested_mode':'llm'}
            first=client.post(f'/api/submissions/{sid}/runs',json=command);first.raise_for_status();run_id=first.json()['run_id']
            assert client.post(f'/api/submissions/{sid}/runs',json=command).json()['run_id']==run_id
            until=time.monotonic()+10
            while True:
                run=client.get('/api/runs/'+run_id).json()
                if run['state'] not in ('queued','running'): break
                if time.monotonic()>until: raise TimeoutError('Disabled provider smoke stalled')
                time.sleep(.05)
            assert run['state']=='needs_manual_review' and run['primary'] is None
            opened=client.post(f'/api/submissions/{sid}/reviews',json={
                'idempotency_key':'review-1','reviewer_pseudonym':'synthetic-smoke','run_id':run_id});opened.raise_for_status()
            rid=opened.json()['review_id']
            draft={'expected_revision':0,'scores':{c['criterion']:3 for c in value['criteria']},
                   'feedback':'Authored synthetic fixture feedback; not a real teacher decision.', 'correction_reasons':{}}
            saved=client.put(f'/api/reviews/{rid}/draft',json=draft);saved.raise_for_status();saved=saved.json()
            original=client.get(f'/api/submissions/{sid}').json()
            assert client.get(f'/api/reviews/{rid}/reference').status_code==409
            print('Draft saved; restarting the owned API process.',flush=True)
            stop();process,log=start(2);ready()
            assert client.get(f'/api/reviews/{rid}').json()==saved
            assert client.get(f'/api/submissions/{sid}').json()==original
            assert client.put(f'/api/reviews/{rid}/draft',json=draft).status_code==409
            assert client.get('/api/reviews/unknown').status_code==404
            # Confirmation is a contract test fixture, never represented as a real human study.
            command={'idempotency_key':'final-1','expected_revision':1,'human_feedback_confirmed':True}
            finalized=client.post(f'/api/reviews/{rid}/finalize',json=command);finalized.raise_for_status();finalized=finalized.json()
            assert finalized['status']=='finalized' and finalized['revision']==2
            assert client.post(f'/api/reviews/{rid}/finalize',json=command).json()==finalized
            assert client.post(f'/api/reviews/{rid}/finalize',json=dict(command,idempotency_key='final-2')).status_code==409
            assert client.get('/api/runs/'+run_id).json()==run
            summary=client.get('/api/analytics/summary').json()
            assert summary['finalized_reviews']==1 and summary['comparable_reviews']==0
            report.update(status='passed', draft_survived_process_restart=True, text_scores_feedback_preserved=True,
                          stale_revision_rejected=True, unknown_id_rejected=True, duplicate_run_idempotent=True,
                          duplicate_finalize_idempotent=True, manual_finalize_after_llm_error=True,
                          original_run_unchanged=True, reference_locked_before_final=True,
                          requested_mode=run['requested_mode'], effective_mode=run['effective_mode'],
                          final_revision=finalized['revision'], analytics_denominators_correct=True)
    finally:
        stop(); report['owned_temporary_servers_stopped']=True
        with output.open('x') as out: json.dump(report,out,indent=2);out.write('\n')
    print(json.dumps(report,indent=2))
    return 0 if report['status']=='passed' else 1


if __name__=='__main__': raise SystemExit(main())
