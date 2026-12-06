"""Explicit real-provider smoke on one fixed dev demo example; never test/labels."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from uuid import uuid4

from learnloop.data.model_exports import load_dev_inputs, dev_grading_input
from learnloop.providers.base import load_config
from learnloop.providers.diagnostics import diagnose
from learnloop.providers.runner import ProviderRunner, make_provider
from learnloop.reviews import ReviewStore


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',type=Path,default=Path('configs/provider.toml'))
    parser.add_argument('--demo-index',type=int,choices=(0,1,2),default=0,
                        help='Fixed index in the three pre-reserved dev examples; never search for successful responses')
    args=parser.parse_args()
    config=load_config(args.config)
    diagnostic=diagnose(config)
    reasons=[]
    if config.provider=='disabled': reasons.append('provider_disabled')
    if diagnostic['server_error']: reasons.append(diagnostic['server_error'])
    if not Path(config.pin_path).exists(): reasons.append('model_not_pinned')
    if not Path(config.l1_path).exists() or not Path(config.l2_path).exists(): reasons.append('prompts_missing')
    report={'scope':'real Ollama smoke on one pre-reserved dev work; not an accuracy estimate',
            'status':'skipped','reasons':reasons,'diagnostic':diagnostic,'test_data_used':False,
            'generation_attempted':False,'downloads_performed':False,'demo_index':args.demo_index}
    if not reasons:
        inputs,demos,_=load_dev_inputs()
        sid=demos[args.demo_index]
        value=dev_grading_input(inputs[sid],str(uuid4()))
        store=ReviewStore(Path('data/local/ollama-smoke.sqlite3'));store.initialize()
        provider=make_provider(config)
        try:
            started=time.perf_counter()
            review_id,outcome,status=ProviderRunner(provider,config).grade(store,value)
            with store.connect() as db:
                rows=db.execute('SELECT p.* FROM provider_attempts p JOIN validation_runs v USING(run_id) WHERE v.review_id=? ORDER BY p.attempt_number',(review_id,)).fetchall()
                attempts=[]
                for row in rows:
                    metadata=json.loads(row['metadata_json'])
                    attempts.append({'attempt_number':row['attempt_number'],'request_sent':bool(row['request_sent']),
                        'usage':json.loads(row['usage_json']),'error_code':row['error_code'],
                        'model_digest':metadata.get('model_digest'),'prompt_version':metadata.get('prompt_version'),
                        'l1_sha256':metadata.get('l1_sha256'),'l2_sha256':metadata.get('l2_sha256'),
                        'timing_ns':metadata.get('timing_ns')})
                count=sum(a['request_sent'] for a in attempts)
            report.update(status='passed' if outcome.accepted_result else 'failed',reasons=[],
                generation_attempted=count>0,chat_requests=count,elapsed_seconds=time.perf_counter()-started,
                submission_id=sid,review_id=review_id,http_equivalent_status=status,
                validation_status=outcome.validation_status,
                issue_codes=[i.code for i in outcome.issues],
                usage=outcome.accepted_result.usage.model_dump() if outcome.accepted_result else None,
                attempts=attempts,private_audit='data/local/ollama-smoke.sqlite3')
            result=outcome.accepted_result
            report['result_summary']=None if result is None else {
                'grade_band':result.grade_band,
                'scored_criteria':sum(c.status=='scored' for c in result.criteria),
                'abstained_criteria':sum(c.status=='abstain' for c in result.criteria),
                'verified_quotes':sum(len(c.evidence) for c in result.criteria),
                'note':'passed means contract/provenance validation, including abstention; not score accuracy or semantic audit'}
        finally:
            close=getattr(provider,'close',None)
            if close: close()
    report['checked_at']=datetime.now(timezone.utc).isoformat()
    content=json.dumps(report,indent=2,ensure_ascii=False)+'\n'
    history=Path('reports/ollama_smoke_history');history.mkdir(parents=True,exist_ok=True)
    (history/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+str(uuid4())+'.json')).write_text(content)
    Path('reports/ollama_smoke.json').write_text(content)
    print(json.dumps({key:report.get(key) for key in ('status','reasons','generation_attempted','issue_codes','elapsed_seconds','usage','result_summary')},indent=2))
    return 0 if report['status']=='passed' else 2


if __name__=='__main__':
    raise SystemExit(main())
