"""Bounded dev-only abstention experiment; inference never loads target files."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
from uuid import uuid4

from learnloop.data.model_exports import load_dev_inputs, dev_grading_input
from learnloop.domain.contracts import text_hash
from learnloop.providers.base import ProviderConfig, load_config
from learnloop.providers.prompts import PromptBundle
from learnloop.providers.runner import ProviderRunner, make_provider
from learnloop.reviews import ReviewStore

ROOT = Path('reports/llm_abstention_v1')
DB = Path('data/local/llm-abstention-v1.sqlite3')
PROTOCOL = Path('docs/llm_abstention_protocol.md')


def freeze():
    inputs,demos,hashes = load_dev_inputs()
    base = load_config(Path('configs/provider.toml'))
    configs = {'A':base.model_copy(update={'prompt_assembly':'json_instructions_v1'})}
    configs['B'] = base.model_copy(update={'l1_path':'prompts/llm/learnloop-rubric-v3/L1.txt',
        'l2_path':'prompts/llm/learnloop-rubric-v3/L2.txt','prompt_version':'learnloop-rubric-v3',
        'prompt_assembly':'json_instructions_v1'})
    configs['C'] = configs['B'].model_copy(update={'prompt_assembly':'system_instructions_v2'})
    selected = demos + sorted(set(inputs)-set(demos))[:9]
    record = {'protocol_sha256':text_hash(PROTOCOL.read_text()),'input_hashes':hashes,
        'selected_dev_ids':selected,'demo_ids':demos,'test_data_used':False,
        'configs':{key:c.model_dump() for key,c in configs.items()},
        'prompts':{key:PromptBundle.load(c).metadata() for key,c in configs.items()},
        'pin_sha256':text_hash(Path(base.pin_path).read_text())}
    ROOT.mkdir(parents=True,exist_ok=True)
    path = ROOT/'manifest.json'
    if path.exists():
        if json.loads(path.read_text()) != record: raise ValueError('Frozen experiment differs')
    else:
        with path.open('x') as out: json.dump(record,out,indent=2);out.write('\n')
    print('Frozen experiment:',len(selected),'dev inputs; targets not read')


def frozen(condition):
    record=json.loads((ROOT/'manifest.json').read_text())
    if condition=='D':
        extension=json.loads((ROOT/'extension.json').read_text())
        if extension['base_manifest_sha256'] != text_hash((ROOT/'manifest.json').read_text()) or extension['protocol_sha256'] != text_hash(Path('docs/llm_abstention_extension.md').read_text()):
            raise ValueError('Extension protocol drift')
        record['configs']['D']=extension['config']
        record['prompts']['D']=extension['prompt']
    elif condition in ('E','F'):
        extension=json.loads((ROOT/'model_extension.json').read_text())
        if extension['base_manifest_sha256'] != text_hash((ROOT/'manifest.json').read_text()) or extension['protocol_sha256'] != text_hash(Path('docs/llm_model_comparison.md').read_text()):
            raise ValueError('Model comparison protocol drift')
        record['configs'][condition]=extension['configs'][condition]
        record['prompts'][condition]=extension['prompts'][condition]
        record['pin_sha256']=extension['pin_sha256']
    elif condition=='G':
        extension=json.loads((ROOT/'schema_extension.json').read_text())
        if extension['base_manifest_sha256'] != text_hash((ROOT/'manifest.json').read_text()) or extension['protocol_sha256'] != text_hash(Path('docs/llm_schema_alignment.md').read_text()):
            raise ValueError('Schema alignment protocol drift')
        record['configs']['G']=extension['config']
        record['prompts']['G']=extension['prompt']
        record['pin_sha256']=extension['pin_sha256']
    elif condition=='H':
        extension=json.loads((ROOT/'fair_extension.json').read_text())
        if extension['base_manifest_sha256'] != text_hash((ROOT/'manifest.json').read_text()) or extension['protocol_sha256'] != text_hash(Path('docs/llm_fair_wire_comparison.md').read_text()):
            raise ValueError('Matched-schema comparison drift')
        record['configs']['H']=extension['config']
        record['prompts']['H']=extension['prompt']
        record['pin_sha256']=extension['pin_sha256']
    inputs,demos,hashes=load_dev_inputs()
    if hashes != record['input_hashes'] or text_hash(PROTOCOL.read_text()) != record['protocol_sha256']:
        raise ValueError('Protocol or input drift')
    config=ProviderConfig.model_validate(record['configs'][condition])
    if PromptBundle.load(config).metadata() != record['prompts'][condition]: raise ValueError('Prompt drift')
    if text_hash(Path(config.pin_path).read_text()) != record['pin_sha256']: raise ValueError('Model pin drift')
    return record,inputs,config


def run_one(store,runner,value):
    rid,outcome,status=runner.grade(store,value)
    accepted=outcome.accepted_result
    with store.connect() as db:
        attempts=[]
        for row in db.execute('SELECT p.*,v.issues_json FROM provider_attempts p JOIN validation_runs v USING(run_id) WHERE v.review_id=? ORDER BY p.attempt_number',(rid,)):
            issues=json.loads(row['issues_json'])
            attempts.append({'number':row['attempt_number'],'sent':bool(row['request_sent']),
                'usage':json.loads(row['usage_json']),'error_code':row['error_code'],
                'quote_errors':sum(i['code']=='quote_not_in_essay' for i in issues),
                'issue_codes':[i['code'] for i in issues]})
    return {'submission_id':value.submission_id,'review_id':rid,'http_status':status,
        'validation_status':outcome.validation_status,
        'scores':{c.criterion:c.score for c in accepted.criteria if c.score is not None} if accepted else {},
        'grade_band':accepted.grade_band if accepted else None,
        'abstained_criteria':sum(c.status=='abstain' for c in accepted.criteria) if accepted else None,
        'verified_quotes':sum(len(c.evidence) for c in accepted.criteria) if accepted else 0,
        'latency_ms':accepted.latency.total_ms if accepted else None,
        'required_criteria':len(value.criteria),'attempts':attempts}


def summarize(results):
    latencies=[r['latency_ms'] for r in results if r['latency_ms'] is not None]
    return {'works':len(results),'full_grades':sum(r['grade_band'] is not None for r in results),
        'rejected':sum(r['validation_status']=='rejected' for r in results),
        'scored_criteria':sum(len(r['scores']) for r in results),
        'criterion_opportunities':sum(r['required_criteria'] for r in results),
        'abstained_criteria':sum(r['abstained_criteria'] or 0 for r in results),
        'verified_quotes':sum(r['verified_quotes'] for r in results),
        'raw_quote_errors':sum(a['quote_errors'] for r in results for a in r['attempts']),
        'generation_attempts':sum(a['sent'] for r in results for a in r['attempts']),
        'median_latency_ms_accepted':statistics.median(latencies) if latencies else None,
        'model_fee_usd':None}


def run(condition,scope):
    record,inputs,config=frozen(condition)
    ids=record['demo_ids'] if scope=='demo' else [s for s in record['selected_dev_ids'] if s not in record['demo_ids']]
    path=ROOT/f'{condition}-{scope}.json'
    if path.exists(): raise ValueError('Run already recorded; no silent reruns')
    report={'condition':condition,'scope':scope,'status':'running','results':[],
        'started_at':datetime.now(timezone.utc).isoformat(),'targets_read':False,'test_data_used':False}
    path.write_text(json.dumps(report,indent=2)+'\n')
    store=ReviewStore(DB);store.initialize();provider=make_provider(config)
    try:
        runner=ProviderRunner(provider,config)
        for sid in ids:
            row=run_one(store,runner,dev_grading_input(inputs[sid],str(uuid4())))
            report['results'].append(row)
            path.write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps({'condition':condition,'id':sid,'status':row['validation_status'],
                'scores':row['scores'],'abstain':row['abstained_criteria'],
                'quote_errors':sum(a['quote_errors'] for a in row['attempts'])}),flush=True)
    finally: provider.close()
    report.update(status='complete',summary=summarize(report['results']))
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['summary']),flush=True)


def controls(condition):
    from learnloop.domain.contracts import GradingInput
    _,_,config=frozen(condition)
    path=ROOT/f'{condition}-controls.json'
    if path.exists(): raise ValueError('Controls already recorded')
    folder=Path('examples/llm_diagnostics')
    specification=json.loads((folder/'controls.json').read_text())
    report={'condition':condition,'scope':'synthetic controls, not dataset accuracy','results':[]}
    store=ReviewStore(DB);store.initialize();provider=make_provider(config)
    try:
        runner=ProviderRunner(provider,config)
        for case in specification['cases']:
            value=GradingInput.model_validate_json((folder/case['input']).read_bytes())
            row=run_one(store,runner,value)
            scores=list(row['scores'].values())
            full=row['grade_band'] is not None
            expected=case['expected']
            passed=(full and sum(scores)/len(scores)<=2 if expected=='full_grade_mean_at_most_2' else
                    full and sum(scores)/len(scores)>=3 if expected=='full_grade_mean_at_least_3' else
                    row['validation_status']=='needs_review' and row['abstained_criteria']==row['required_criteria'])
            row.update(case=case['name'],expected=expected,control_passed=passed)
            report['results'].append(row)
            path.write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps({'case':case['name'],'passed':passed,'scores':row['scores'],'status':row['validation_status']}),flush=True)
    finally: provider.close()
    report.update(all_passed=all(r['control_passed'] for r in report['results']),summary=summarize(report['results']))
    path.write_text(json.dumps(report,indent=2)+'\n')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['freeze','run','controls'])
    parser.add_argument('--condition',choices=['A','B','C','D','E','F','G','H'],default='A')
    parser.add_argument('--scope',choices=['demo','additional'],default='demo')
    args=parser.parse_args()
    if args.action=='freeze': freeze()
    elif args.action=='controls': controls(args.condition)
    else: run(args.condition,args.scope)


if __name__=='__main__': main()
