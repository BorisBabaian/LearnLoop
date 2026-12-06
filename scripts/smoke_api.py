"""Loopback HTTP check using an authored example and temporary review database."""
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]


def start(db, model_id):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    env = os.environ | {'LEARNLOOP_DATABASE_PATH': str(db), 'LEARNLOOP_MODEL_ID': model_id}
    log = tempfile.TemporaryFile(mode='w+')
    process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'learnloop.api:create_app', '--factory',
                                '--host', '127.0.0.1', '--port', str(port), '--workers', '1'],
                               cwd=ROOT, env=env, stdout=log, stderr=log)
    client = httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=10, trust_env=False)
    for _ in range(100):
        try:
            if client.get('/health').status_code == 200:
                return process, client, log
        except httpx.TransportError:
            pass
        if process.poll() is not None:
            break
        time.sleep(0.1)
    process.terminate()
    process.wait(timeout=10)
    log.seek(0)
    raise RuntimeError('Smoke server failed: ' + log.read())


def stop(process, client, log):
    client.close()
    process.terminate()
    process.wait(timeout=10)
    log.close()


def main():
    payload = json.loads((ROOT/'examples/grade_request.json').read_text())
    decision = json.loads((ROOT/'examples/manual_decision.json').read_text())
    contract_root = ROOT/'examples/contracts-v1'
    contract_input = json.loads((contract_root/'grading_input.json').read_text())
    validation_request = json.loads((contract_root/'validation_request.json').read_text())
    with tempfile.TemporaryDirectory(prefix='learnloop-api-') as tmp:
        db = Path(tmp)/'reviews.sqlite3'
        process, client, log = start(db, 'local-ml-v1')
        try:
            health = client.get('/health').json()
            assert health['model_ready'] and health['manual_review_ready']
            assert client.get('/docs').status_code == 200
            schema = client.get('/openapi.json')
            assert schema.status_code == 200 and '/v1/grade' in schema.json()['paths']
            response = client.post('/grade', json=payload)
            assert response.status_code == 200, response.text
            record = response.json()
            assert record['prediction']['status'] == 'ok'
            assert set(record['prediction']['scores']) == {x['criterion'] for x in payload['rubric']}
            assert record['prediction']['evidence'] == []
            rid = record['review_id']
            reviewed = client.post(f'/reviews/{rid}/decision', json=decision)
            assert reviewed.status_code == 200, reviewed.text
            assert reviewed.json()['prediction'] == record['prediction']
            assert reviewed.json()['decisions'][0]['grade_band'] == 'Merit'
            v1 = client.post('/v1/grade', json=contract_input)
            assert v1.status_code == 200, v1.text
            assert v1.json()['outcome']['accepted_result']['effective_mode'] == 'local_ml'
            assert v1.json()['outcome']['accepted_result']['source_versions']['text_hash'] == contract_input['text_hash']
            external = client.post('/v1/validate', json=validation_request)
            assert external.status_code == 200, external.text
            cli = subprocess.run([sys.executable, '-m', 'learnloop', 'validate-response',
                '--input', str(contract_root/'grading_input.json'), '--response', str(contract_root/'model_response.json'),
                '--db', str(Path(tmp)/'cli.sqlite3')], cwd=ROOT, capture_output=True, text=True)
            assert cli.returncode == 0, cli.stderr
            def semantic(outcome):
                value = json.loads(json.dumps(outcome))
                value.pop('run_id')
                for field in ('run_id', 'timestamps', 'latency'):
                    value['accepted_result'].pop(field)
                return value
            assert semantic(external.json()['outcome']) == semantic(json.loads(cli.stdout)['outcome'])
            with sqlite3.connect(db) as connection:
                row = connection.execute('SELECT raw_response, issues_json, accepted_result_json FROM validation_runs WHERE run_id=?',
                    (external.json()['outcome']['run_id'],)).fetchone()
                assert row[0] == validation_request['raw_response'] and row[1] and row[2]
        finally:
            stop(process, client, log)
        # Restart the same DB with an unavailable model: existing and new reviews work.
        process, client, log = start(db, 'nonexistent-api-smoke-model')
        try:
            assert not client.get('/health').json()['model_ready']
            assert client.get(f'/reviews/{rid}').json() == reviewed.json()
            failure = client.post('/grade', json=payload)
            assert failure.status_code == 503
            assert failure.json()['saved'] and failure.json()['error']['code'] == 'model_unavailable'
            failed_id = failure.json()['review_id']
            assert client.post(f'/reviews/{failed_id}/decision', json=decision).status_code == 200
            manual = client.post('/reviews/manual', json=payload)
            assert manual.status_code == 201 and manual.json()['model_id'] is None
        finally:
            stop(process, client, log)
    result = {'scope':'real loopback HTTP; authored synthetic input, real local-ml-v1 artifact',
              'normal_grade': {'http':200,'prediction':record['prediction']},
              'manual_decision':{'http':200,'grade_band':'Merit','original_prediction_preserved':True},
              'restart_persistence':True,'missing_model':{'http':503,'work_saved':True,'manual_decision_succeeded':True},
              'manual_without_model':{'http':201},'docs_http':200,'temporary_database_removed':True,
              'servers_stopped':True,'test_data_used':False,'model_retrained':False}
    result['contracts_v1'] = {'real_local_model_http':200, 'cli_http_validator_equivalent':True,
        'comparison_excludes':['run_id','timestamps','latency'], 'exact_raw_stored_separately':True,
        'schema_version':'1.0.0', 'external_validation_execution':'validation_only'}
    (ROOT/'reports/api_check.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__ == '__main__':
    main()
