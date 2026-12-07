"""One registered technical context extension; never overwrite the first experiment."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
from types import SimpleNamespace

from run_judge_dev import one, write_new, PRIVATE as BASE_PRIVATE, PUBLIC as BASE_PUBLIC
from learnloop.data.model_exports import load_dev_inputs, dev_grading_input, load_dev_targets
from learnloop.domain.contracts import OverallResult, text_hash
from learnloop.judge_experiment import JudgePrompt
from learnloop.models.metrics import score_predictions
from learnloop.providers.base import ProviderConfig
from learnloop.providers.prompts import PromptBundle

PUBLIC = Path('reports/judge_context_v1')
PRIVATE = Path('data/local/judge-context-v1')


def spec():
    original = json.loads((BASE_PUBLIC/'manifest.json').read_text())
    config = ProviderConfig.model_validate(original['config'] | {'context_budget': 16384})
    files = ['docs/judge_context_extension.md', 'scripts/run_judge_context_extension.py',
             'scripts/run_judge_dev.py','src/learnloop/judge_experiment.py',
             'src/learnloop/providers/ollama.py','src/learnloop/domain/validation.py']
    return {'version':'judge-context-v1', 'ids':original['ids'], 'config':config.model_dump(),
            'base_manifest_sha256':text_hash((BASE_PUBLIC/'manifest.json').read_text()),
            'source_hashes':{p:text_hash(Path(p).read_text()) for p in files},
            'no_test_access':True, 'max_additional_generations':12}, config


def freeze():
    s,_ = spec(); write_new(PUBLIC/'manifest.json',s)
    print('Context extension frozen, no target read.')


def run():
    s,config=spec()
    assert s == json.loads((PUBLIC/'manifest.json').read_text())
    assert json.loads((BASE_PRIVATE/'complete.json').read_text())['ids'] == s['ids']
    rows,_,hashes=load_dev_inputs()
    assert hashes == json.loads((BASE_PUBLIC/'manifest.json').read_text())['input_hashes']
    originals = {sid: json.loads((BASE_PRIVATE/f'{sid}.direct.json').read_text()) for sid in s['ids']}
    write_new(PRIVATE/'started.json',{'at':datetime.now(timezone.utc).isoformat(),
        'direct_hashes':{sid:text_hash((BASE_PRIVATE/f'{sid}.direct.json').read_text()) for sid in s['ids']}})
    prompt=PromptBundle.load(config)
    for sid in s['ids']:
        direct=originals[sid]
        accepted=direct['outcome']['accepted_result']
        if accepted:
            record=one(dev_grading_input(rows[sid],'judge-context-v1-'+sid),config,
                       JudgePrompt(prompt,OverallResult.model_validate(accepted)))
            record['candidate_run_id']=direct['run_id']
        else:
            record={'skipped':'direct_response_rejected','elapsed_ms':0,'request_sent':False,
                    'usage':{'input_tokens':None,'output_tokens':None,'model_fee_usd':None},
                    'outcome':{'accepted_result':None,'validation_status':'rejected',
                               'issues':[{'code':'direct_response_rejected'}]}}
        write_new(PRIVATE/f'{sid}.judge.json',record)
        print(json.dumps({'id':sid,'status':record['outcome']['validation_status'],
                          'error':record.get('error_code'),'seconds':round(record['elapsed_ms']/1000,1)}),flush=True)
    write_new(PRIVATE/'complete.json',{'ids':s['ids'],'targets_read':False})


def evaluate():
    s,_=spec();assert s==json.loads((PUBLIC/'manifest.json').read_text())
    assert json.loads((PRIVATE/'complete.json').read_text())['ids']==s['ids']
    rows,_,_=load_dev_inputs()
    records=[json.loads((PRIVATE/f'{sid}.judge.json').read_text()) for sid in s['ids']]
    targets,target_hashes=load_dev_targets()
    predictions=[]
    for r in records:
        a=r['outcome']['accepted_result']
        predictions.append(SimpleNamespace(status='ok' if a and a['grade_band'] else 'needs_manual_review',
            grade_band=a['grade_band'] if a else None,
            scores={c['criterion']:c['score'] for c in a['criteria'] if c['score'] is not None} if a else {}))
    metrics=score_predictions([(rows[sid].input,targets[sid]) for sid in s['ids']],predictions)
    pairs=json.loads((BASE_PRIVATE/'paired_reference_comparison.json').read_text())
    gains=losses=0
    for p,r in zip(pairs,predictions,strict=True):
        correct=r.grade_band==p['archive'];gains+=correct and not p['direct_matches'];losses+=not correct and p['direct_matches']
    base=json.loads((BASE_PUBLIC/'results.json').read_text())
    direct=[json.loads((BASE_PRIVATE/f'{sid}.direct.json').read_text()) for sid in s['ids']]
    first_judge=[json.loads((BASE_PRIVATE/f'{sid}.judge.json').read_text()) for sid in s['ids']]
    total_records=direct+first_judge+records
    quote_errors=sum(i['code']=='quote_not_in_essay' for r in records for i in r['outcome']['issues'])
    output={'dataset':'12 already seen dev works; not test or independent confirmation',
        'no_test_access':True,'same_model_judge':True,'context_budget':16384,'direct_context_budget':12288,
        'metrics':metrics,'paired_improvements':gains,'paired_regressions':losses,'raw_quote_errors':quote_errors,
        'generation_requests':sum(r['request_sent'] for r in records),
        'issue_codes':sorted({i['code'] for r in records for i in r['outcome']['issues']}),
        'tokens':{k:sum(r['usage'][k] for r in records) if all(r['usage'][k] is not None for r in records) else None for k in ('input_tokens','output_tokens')},
        'all_experiments_request_count':sum(r['request_sent'] for r in total_records),
        'all_experiments_elapsed_seconds':sum(r['elapsed_ms'] for r in total_records)/1000,
        'known_tokens_all_experiments':{k:sum(r['usage'][k] or 0 for r in total_records) for k in ('input_tokens','output_tokens')},
        'attempts_with_unknown_tokens':sum(r['usage']['input_tokens'] is None or r['usage']['output_tokens'] is None for r in total_records),
        'model_fee_usd':None,'stage_median_seconds':statistics.median(r['elapsed_ms']/1000 for r in records),
        'two_stage_median_seconds':statistics.median((a['elapsed_ms']+b['elapsed_ms'])/1000 for a,b in zip(direct,records,strict=True)),
        'promising_signal_gate':gains-losses>=2 and metrics['valid_works']>=base['conditions']['direct']['valid_works'] and quote_errors<=base['conditions']['direct']['raw_quote_errors'],
        'promoted':False,'target_hashes':target_hashes,'human_gold_reviewers':0,
        'manifest_sha256':text_hash((PUBLIC/'manifest.json').read_text()),
        'prediction_hashes':{p.name:text_hash(p.read_text()) for p in PRIVATE.glob('*.judge.json')}}
    write_new(PUBLIC/'results.json',output)
    print(json.dumps(output,indent=2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run','evaluate'])
    globals()[p.parse_args().action]()
