"""Evaluate frozen dev predictions, then select/promote by the written protocol."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics

from evaluate_llm_dev import metrics
from improve_llm_dev import ROOT, frozen, save_new
from investigate_llm import summarize
from learnloop.data.model_exports import load_dev_targets
from learnloop.domain.contracts import text_hash


def complete_report(condition,scope,ids):
    path=ROOT/f'{condition}-{scope}.json'
    report=json.loads(path.read_text())
    if report['status']!='complete': raise ValueError('Predictions incomplete; do not read targets')
    observed=[r['submission_id'] for r in report['results']]
    if scope!='controls' and (len(observed)!=len(set(observed)) or set(observed)!=set(ids)):
        raise ValueError('Prediction membership mismatch')
    return report,text_hash(path.read_text())


def measurements(rows,targets):
    result={'metrics':metrics(rows,targets),'operational':summarize(rows)}
    signed=defaultdict(list);confusion=Counter()
    for row in rows:
        target=targets[row['submission_id']]
        confusion[(target.grade_band,row['grade_band'] or row['validation_status'])]+=1
        for criterion,score in row['scores'].items():
            signed[criterion].append(score-target.rubric_scores[criterion])
    result['criterion_bias_valid']={c:{'n':len(v),'mean_signed_error':sum(v)/len(v),
        'mae':sum(abs(x) for x in v)/len(v)} for c,v in sorted(signed.items())}
    differences=[v for values in signed.values() for v in values]
    result['mae_valid']=sum(abs(v) for v in differences)/len(differences) if differences else None
    result['confusion']=[{'archive':truth,'predicted':pred,'count':n} for (truth,pred),n in sorted(confusion.items())]
    latencies=[r['wall_latency_ms_all_outcomes'] for r in rows if 'wall_latency_ms_all_outcomes' in r]
    result['latency_all_outcomes']={'n':len(latencies),'median_ms':statistics.median(latencies) if latencies else None}
    for field in ('input_tokens','output_tokens'):
        counts=[a['usage'][field] for r in rows for a in r['attempts'] if a['sent']]
        result['operational'][field]=sum(counts) if all(x is not None for x in counts) else None
    return result


def evaluate(scope):
    manifest,_,_=frozen('G')
    ids=manifest[f'{scope}_ids'];reports={};hashes={};controls={};skipped={}
    candidate_names=['Q','R']+(['S'] if 'S' in manifest['configs'] else [])
    output=ROOT/f'{scope}_metrics.json'
    if output.exists(): raise ValueError('Evaluation already recorded; no overwrite')
    if scope=='tuning':
        for condition in candidate_names:
            controls[condition],hashes[f'{condition}-controls']=complete_report(condition,'controls',[])
            if condition=='S' and not controls[condition]['all_passed'] and not (ROOT/f'{condition}-{scope}.json').exists():
                skipped[condition]='not_run_after_control_failure'
                continue
            reports[condition],hashes[f'{condition}-{scope}']=complete_report(condition,scope,ids)
        original=[]
        original_metric=json.loads(Path('reports/llm_abstention_v1/dev_metrics.json').read_text())
        for part in ('demo','additional'):
            p=Path(f'reports/llm_abstention_v1/G-{part}.json')
            digest=text_hash(p.read_text())
            if digest!=original_metric['prediction_hashes'][p.name]: raise ValueError('Historical report changed')
            original.extend(json.loads(p.read_text())['results']);hashes[p.name]=digest
        if {r['submission_id'] for r in original}!=set(ids):raise ValueError('Historical membership changed')
        reports['G']={'results':original}
    else:
        selection=json.loads((ROOT/'selection.json').read_text())
        chosen=selection['condition']
        for condition in ('G',chosen):
            _,_,config=frozen(condition)
            if condition==chosen and config.model_dump()!=selection['config']:raise ValueError('Selection drift')
            reports[condition],hashes[f'{condition}-{scope}']=complete_report(condition,scope,ids)
        hashes['selection']=text_hash((ROOT/'selection.json').read_text())
    # No target read until every required prediction report is complete and verified.
    targets,target_hashes=load_dev_targets()
    result={'scope':scope,'test_data_used':False,'target_hashes':target_hashes,
        'prediction_hashes':hashes,'conditions':{c:measurements(r['results'],targets) for c,r in reports.items()},'skipped':skipped,
        'evaluated_at':datetime.now(timezone.utc).isoformat()}
    save_new(output,result)
    if scope=='tuning':
        eligible=[];reasons={}
        for condition in candidate_names:
            if condition in skipped:
                reasons[condition]=['control_failed',skipped[condition]]
                continue
            m=result['conditions'][condition];reasons[condition]=[]
            if not controls[condition]['all_passed']:reasons[condition].append('control_failed')
            if m['metrics']['band_matches']<=2:reasons[condition].append('no_band_improvement')
            if m['metrics']['valid_works']<10:reasons[condition].append('coverage_below_10_of_12')
            if m['operational']['raw_quote_errors']>34:reasons[condition].append('more_quote_errors')
            if not reasons[condition]:eligible.append(condition)
        eligible.sort(key=lambda c:(-result['conditions'][c]['metrics']['band_matches'],
            result['conditions'][c]['mae_valid'],result['conditions'][c]['operational']['generation_attempts'],c))
        chosen=eligible[0] if eligible else None
        selection={'condition':chosen,'status':'frozen_before_confirmation' if chosen else 'no_eligible_candidate',
            'config':manifest['configs'][chosen] if chosen else None,'exclusion_reasons':reasons,
            'tuning_metrics_sha256':text_hash(output.read_text()),'confirmation_targets_inspected':False,
            'selected_at':datetime.now(timezone.utc).isoformat(),'test_data_used':False}
        save_new(ROOT/'selection.json',selection)
        print('SELECTION',json.dumps(selection),flush=True)
    else:
        base=result['conditions']['G']['metrics'];candidate=result['conditions'][chosen]['metrics']
        promotion={'condition':chosen,'eligible_for_promotion':candidate['band_matches']>base['band_matches'] and candidate['valid_works']>=base['valid_works'],
            'confirmation_metrics_sha256':text_hash(output.read_text()),'test_data_used':False,
            'note':'Development confirmation only; no post-confirmation tuning.'}
        save_new(ROOT/'confirmation_decision.json',promotion)
        print('DECISION',json.dumps(promotion),flush=True)
    print(json.dumps({c:{'metrics':r['metrics'],'operational':r['operational']} for c,r in result['conditions'].items()},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('scope',choices=['tuning','confirmation'])
    evaluate(parser.parse_args().scope)
