"""Frozen, bounded dev-only experiment. Inference never reads target exports."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import time
from uuid import uuid4

from investigate_llm import run_one, summarize
from learnloop.data.model_exports import load_dev_inputs, dev_grading_input
from learnloop.domain.contracts import GradingInput, text_hash
from learnloop.providers.base import ProviderConfig
from learnloop.providers.prompts import PromptBundle
from learnloop.providers.runner import ProviderRunner, make_provider
from learnloop.reviews import ReviewStore

ROOT = Path('reports/llm_quality_v2')
PROTOCOL = Path('docs/llm_quality_v2_protocol.md')
DB = Path('data/local/llm-quality-v2.sqlite3')
CODE = [Path('src/learnloop/providers')/f for f in
        ('base.py','evidence_catalog.py','wire_schema.py','prompts.py','ollama.py','runner.py')]
CODE += [Path('src/learnloop/domain/validation.py')]


def save_new(path, value):
    with path.open('x') as out:
        json.dump(value,out,indent=2);out.write('\n')


def freeze():
    inputs,_,hashes = load_dev_inputs()
    old = json.loads(Path('reports/llm_abstention_v1/manifest.json').read_text())
    base = json.loads(Path('reports/llm_abstention_v1/selection.json').read_text())['config']
    configs = {'G':ProviderConfig.model_validate(base)}
    configs['Q'] = configs['G'].model_copy(update={'wire_schema_version':'source_quotes_v3'})
    configs['R'] = configs['Q'].model_copy(update={
        'l1_path':'prompts/llm/learnloop-rubric-v5/L1.txt',
        'l2_path':'prompts/llm/learnloop-rubric-v5/L2.txt','prompt_version':'learnloop-rubric-v5'})
    manifest = json.loads(Path('data/manifests/split-v1/dev.json').read_text())
    groups = {r['submission_id']:r['group_id'] for r in manifest}
    used = {groups[sid] for sid in old['selected_dev_ids']}
    remaining = sorted(set(groups.values())-used)
    random.Random(1729).shuffle(remaining)
    if len(remaining)<12: raise ValueError('Insufficient disjoint dev groups')
    confirmation = [sorted(sid for sid,g in groups.items() if g==group)[0] for group in remaining[:12]]
    record = {'created_at':datetime.now(timezone.utc).isoformat(),'test_data_used':False,
        'protocol_sha256':text_hash(PROTOCOL.read_text()),'input_hashes':hashes,
        'tuning_ids':old['selected_dev_ids'],'confirmation_ids':confirmation,
        'selection_seed':1729,'group_disjoint':True,
        'configs':{k:v.model_dump() for k,v in configs.items()},
        'prompts':{k:PromptBundle.load(v).metadata() for k,v in configs.items()},
        'pin_sha256':text_hash(Path(configs['G'].pin_path).read_text()),
        'code_sha256':{str(p):text_hash(p.read_text()) for p in CODE},
        'control_sha256':{str(p):text_hash(p.read_text()) for p in sorted(Path('examples/llm_diagnostics').glob('*.json'))}}
    ROOT.mkdir(exist_ok=True)
    save_new(ROOT/'manifest.json',record)
    print('Frozen 12 tuning + 12 group-disjoint confirmation dev inputs; no target reads.')


def frozen(condition):
    record = json.loads((ROOT/'manifest.json').read_text())
    code_hashes = record['code_sha256']
    if (ROOT/'extension.json').exists():
        extension = json.loads((ROOT/'extension.json').read_text())
        if extension['base_manifest_sha256'] != text_hash((ROOT/'manifest.json').read_text()) or extension['protocol_sha256'] != text_hash(Path('docs/llm_quality_v2_extension.md').read_text()):
            raise ValueError('Extension drift')
        for path,expected in record['code_sha256'].items():
            if text_hash((Path(extension['prior_source_snapshot'])/path).read_text())!=expected:
                raise ValueError('Historical source snapshot drift')
        for path,expected in extension['prior_prediction_hashes'].items():
            if text_hash(Path(path).read_text())!=expected: raise ValueError('Historical predictions changed')
        record['configs']['S'] = extension['config']
        record['prompts']['S'] = extension['prompt']
        code_hashes = extension['code_sha256']
    inputs,_,hashes = load_dev_inputs()
    if hashes != record['input_hashes'] or text_hash(PROTOCOL.read_text())!=record['protocol_sha256']:
        raise ValueError('Protocol or input drift')
    for path,expected in (code_hashes | record['control_sha256']).items():
        if text_hash(Path(path).read_text())!=expected: raise ValueError('Frozen code/control drift')
    config = ProviderConfig.model_validate(record['configs'][condition])
    if PromptBundle.load(config).metadata()!=record['prompts'][condition]: raise ValueError('Prompt drift')
    if text_hash(Path(config.pin_path).read_text())!=record['pin_sha256']: raise ValueError('Pin drift')
    return record,inputs,config


def run(condition,scope):
    record,inputs,config = frozen(condition)
    if scope=='confirmation':
        selected=json.loads((ROOT/'selection.json').read_text())
        if condition not in ('G',selected['condition']): raise ValueError('Not selected')
    path = ROOT/f'{condition}-{scope}.json'
    if path.exists(): raise ValueError('Existing run; no silent replacement or resume')
    report={'condition':condition,'scope':scope,'status':'running','results':[],
            'targets_read':False,'test_data_used':False,'started_at':datetime.now(timezone.utc).isoformat(),
            'execution_code_sha256':{str(p):text_hash(p.read_text()) for p in CODE}}
    save_new(path,report)
    if scope=='controls':
        spec=json.loads(Path('examples/llm_diagnostics/controls.json').read_text())
        cases=[(GradingInput.model_validate_json((Path('examples/llm_diagnostics')/c['input']).read_bytes()),c) for c in spec['cases']]
    else:
        cases=[(dev_grading_input(inputs[sid],str(uuid4())),None) for sid in record[f'{scope}_ids']]
    store=ReviewStore(DB);store.initialize();provider=make_provider(config)
    try:
        runner=ProviderRunner(provider,config)
        for value,control in cases:
            clock=time.perf_counter();row=run_one(store,runner,value)
            row['wall_latency_ms_all_outcomes']=(time.perf_counter()-clock)*1000
            if control:
                scores=list(row['scores'].values());full=row['grade_band'] is not None
                expected=control['expected']
                passed=(full and sum(scores)/len(scores)<=2 if expected=='full_grade_mean_at_most_2' else
                        full and sum(scores)/len(scores)>=3 if expected=='full_grade_mean_at_least_3' else
                        row['validation_status']=='needs_review' and row['abstained_criteria']==row['required_criteria'])
                row.update(case=control['name'],expected=expected,control_passed=passed)
            report['results'].append(row)
            path.write_text(json.dumps(report,indent=2)+'\n')
            print(json.dumps({'condition':condition,'scope':scope,'id':value.submission_id,
                  'status':row['validation_status'],'scores':row['scores'],
                  'quote_errors':sum(a['quote_errors'] for a in row['attempts']),
                  'control_passed':row.get('control_passed')}),flush=True)
    finally: provider.close()
    report.update(status='complete',summary=summarize(report['results']))
    if scope=='controls': report['all_passed']=all(r['control_passed'] for r in report['results'])
    path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['summary']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['freeze','run'])
    parser.add_argument('--condition',choices=['G','Q','R','S'],default='Q')
    parser.add_argument('--scope',choices=['tuning','controls','confirmation'],default='tuning')
    args=parser.parse_args()
    if args.action=='freeze': freeze()
    else: run(args.condition,args.scope)
