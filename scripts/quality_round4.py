"""Frozen dev-only train calibration / cross-model judge campaign, no test reader."""
import argparse
from datetime import datetime,timezone
import json,math,statistics,time
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from learnloop.calibration_experiment import CalibratedPrompt,TrainCalibrationBank,CrossModelJudgePrompt,NonThinkingExperimentProvider
from learnloop.data.model_exports import load_dev_inputs,dev_grading_input,load_dev_targets
from learnloop.data.grouping import assert_disjoint
from learnloop.domain.contracts import GradingInput,OverallResult,text_hash
from learnloop.domain.validation import RunContext,validate_response,rejected,issue
from learnloop.models.metrics import score_predictions
from learnloop.providers.base import load_config,ProviderConfig
from learnloop.providers.ollama import OllamaProvider
from learnloop.providers.prompts import PromptBundle

PUBLIC=Path('reports/quality_round4');PRIVATE=Path('data/local/quality-round4')
PROTOCOL=Path('docs/quality_round4_protocol.md')
SOURCES=[PROTOCOL,Path(__file__),Path('src/learnloop/calibration_experiment.py'),Path('src/learnloop/judge_experiment.py'),
 Path('src/learnloop/providers/ollama.py'),Path('src/learnloop/providers/prompts.py'),Path('src/learnloop/providers/wire_schema.py'),
 Path('src/learnloop/domain/validation.py'),Path('src/learnloop/data/model_exports.py'),Path('src/learnloop/models/metrics.py')]


def sha(p):return text_hash(Path(p).read_text())
def save(p,data):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x') as out:json.dump(data,out,ensure_ascii=False,indent=2);out.write('\n')
def read(p):return json.loads(Path(p).read_text())

def configs():
 s=load_config(Path('configs/provider.toml'))
 old=s.model_copy(update={'timeout':180.0})
 new=old.model_copy(update={'model':'qwen3.5:9b-q4_K_M','pin_path':'artifacts/ollama/qwen3.5-9b-q4km.pin.json','context_budget':16384})
 return {'S':old,'A':old.model_copy(update={'context_budget':24576}),'B':new,'C':new,
         'D':new.model_copy(update={'context_budget':24576})}


def freeze():
 rows,_,hashes=load_dev_inputs();bank=TrainCalibrationBank.load();cs=configs()
 train=read('data/manifests/split-v1/train.json');dev=read('data/manifests/split-v1/dev.json')
 assert_disjoint({'train':train,'dev':dev})
 known=read('reports/judge_dev_v1/manifest.json')['ids'];fresh=read('reports/llm_quality_v3/manifest.json')['confirmation_ids']
 groups={e['submission_id']:e['group_id'] for e in dev}
 assert len(known)==12 and len(fresh)==24 and not({groups[x] for x in known}&{groups[x] for x in fresh})
 original={sid:sha(PRIVATE.parent/'judge-dev-v1'/f'{sid}.direct.json') for sid in known}
 selected={sid:bank.selection_metadata(dev_grading_input(rows[sid],'preflight')) for sid in known+fresh}
 bounds={}
 for condition,c in cs.items():
  p=PromptBundle.load(c)
  if condition in ('A','D'):p=CalibratedPrompt(p,bank)
  sizes=[]
  for sid in known+fresh:
   v=dev_grading_input(rows[sid],'preflight');pr=p
   if condition=='C' and sid in known:
    accepted=read(PRIVATE.parent/'judge-dev-v1'/f'{sid}.direct.json')['outcome']['accepted_result']
    if accepted:pr=CrossModelJudgePrompt(p,OverallResult.model_validate(accepted))
   sizes.append(sum(len(x['content'].encode()) for x in pr.messages(v))+len(read(c.pin_path)['chat_template'].encode())+512+c.max_output_tokens)
  bounds[condition]={'maximum_utf8_context_upper_bound':max(sizes),'budget':c.context_budget,'known_preflight_overflows':sum(n>c.context_budget for n in sizes),'C_fresh_candidate_unknown_until_generation':condition=='C'}
 m={'version':'quality-round4-v1','created_at':datetime.now(timezone.utc).isoformat(),'test_access':False,'tuning_ids':known,
    'confirmation_ids':fresh,'input_hashes':hashes,'train_provenance':bank.provenance,'configs':{k:v.model_dump() for k,v in cs.items()},
    'source_hashes':{str(p.relative_to(Path.cwd()) if p.is_absolute() else p):sha(p) for p in SOURCES},
    'pin_hashes':{c.pin_path:sha(c.pin_path) for c in cs.values()},
    'prompt_hashes':{p:sha(p) for c in cs.values() for p in (c.l1_path,c.l2_path)},
    'historical_direct_hashes':original,'selection_hash':sha('reports/llm_quality_v3/manifest.json'),
    'control_hashes':{str(p):sha(p) for p in Path('examples/llm_diagnostics').glob('*.json')},
    'calibration_selection':selected,'context_preflight':bounds,'human_gold_reviewers':0}
 save(PUBLIC/'manifest.json',m);print(json.dumps(bounds),flush=True)


def check_frozen():
 m=read(PUBLIC/'manifest.json')
 for name,h in (m['source_hashes']|m['pin_hashes']|m['prompt_hashes']|m['control_hashes']).items():
  if sha(name)!=h:raise ValueError('Frozen source drift: '+name)
 rows,_,hashes=load_dev_inputs()
 if hashes!=m['input_hashes']:raise ValueError('Dev input drift')
 bank=TrainCalibrationBank.load()
 if bank.provenance!=m['train_provenance']:raise ValueError('Train bank drift')
 for sid,h in m['historical_direct_hashes'].items():
  if sha(PRIVATE.parent/'judge-dev-v1'/f'{sid}.direct.json')!=h:raise ValueError('Historical direct drift')
 return m,rows,bank


def one(value,config,prompt,new_model):
 clock=time.monotonic();start=datetime.now(timezone.utc)
 provider=(NonThinkingExperimentProvider if new_model else OllamaProvider)(config,prompts=prompt)
 try:r=provider.generate(value,deadline=clock+config.timeout)
 finally:provider.close()
 elapsed=(time.monotonic()-clock)*1000
 ctx=RunContext(str(uuid4()),'llm','llm','inference',config.model+'@'+r.metadata.get('model_digest','unresolved'),
     r.metadata.get('prompt_version',config.prompt_version),start,datetime.now(timezone.utc),elapsed,r.usage)
 audit=(rejected(r.raw_response,ctx,[issue(r.error_code)],'ollama_chat_v1') if r.error_code else validate_response(value,r.raw_response or '',ctx))
 return {'run_id':ctx.run_id,'raw_response':r.raw_response,'wire_response':r.wire_response,'provider_metadata':r.metadata,
   'usage':r.usage.model_dump(),'request_sent':r.request_sent,'error_code':r.error_code,'elapsed_ms':elapsed,
   'outcome':audit.outcome.model_dump(mode='json'),'started_at':start.isoformat(),'completed_at':ctx.completed_at.isoformat()}


def control_passed(record,expected):
 a=record['outcome']['accepted_result'];scores=[c['score'] for c in a['criteria'] if c['score'] is not None] if a else []
 if expected=='all_abstain':return bool(a and all(c['status']=='abstain' for c in a['criteria']))
 if not a or not a['grade_band'] or not scores:return False
 return sum(scores)/len(scores)<=2 if expected=='full_grade_mean_at_most_2' else sum(scores)/len(scores)>=3


def run(condition,scope):
 m,rows,bank=check_frozen();config=ProviderConfig.model_validate(m['configs'][condition]);base=PromptBundle.load(config)
 folder=PRIVATE/scope/condition;folder.mkdir(parents=True,exist_ok=True)
 if scope=='controls':
  cases=[(c['name'],GradingInput.model_validate_json((Path('examples/llm_diagnostics')/c['input']).read_bytes()),c['expected']) for c in read('examples/llm_diagnostics/controls.json')['cases']]
 else:
  if condition!='S' and not read(PUBLIC/f'{condition}-controls.json')['all_passed']:raise ValueError('Control failure')
  if scope=='confirmation' and condition not in ('S',read(PUBLIC/'selection.json')['condition']):raise ValueError('Not selected')
  cases=[(sid,dev_grading_input(rows[sid],'round4-'+scope+'-'+condition+'-'+sid),None) for sid in m[scope+'_ids']]
 if not (folder/'started.json').exists():save(folder/'started.json',{'manifest_sha256':sha(PUBLIC/'manifest.json'),'targets_read':False})
 if read(folder/'started.json')['manifest_sha256']!=sha(PUBLIC/'manifest.json'):raise ValueError('Run drift')
 summaries=[]
 for sid,value,expected in cases:
  path=folder/(sid+'.json')
  if path.exists():record=read(path)
  else:
   prompt=CalibratedPrompt(base,bank) if condition in ('A','D') else base
   dependency=None
   if condition=='C':
    p=(PRIVATE/'controls'/'S'/(sid+'.json') if scope=='controls' else
       PRIVATE.parent/'judge-dev-v1'/(sid+'.direct.json') if scope=='tuning' else PRIVATE/'confirmation'/'S'/(sid+'.json'))
    dependency=read(p);a=dependency['outcome']['accepted_result']
    if a:prompt=CrossModelJudgePrompt(base,OverallResult.model_validate(a))
   if condition=='C' and not dependency['outcome']['accepted_result']:
    record={'elapsed_ms':0,'request_sent':False,'usage':{'input_tokens':None,'output_tokens':None,'model_fee_usd':None},
      'outcome':{'accepted_result':None,'validation_status':'rejected','issues':[{'code':'candidate_unavailable'}]}}
   else:record=one(value,config,prompt,condition in ('B','C','D'))
   record.update(submission_id=sid,condition=condition,scope=scope,targets_read=False)
   if condition in ('A','D'):record['calibration_examples']=bank.selection_metadata(value)
   if dependency:record['dependency']={'run_id':dependency.get('run_id'),'elapsed_ms':dependency['elapsed_ms'],'usage':dependency['usage'],'path':str(p),'sha256':sha(p)}
   if expected:record['control_passed']=control_passed(record,expected)
   save(path,record)
  summaries.append(record)
  a=record['outcome']['accepted_result']
  print(json.dumps({'condition':condition,'scope':scope,'id':sid,'status':record['outcome']['validation_status'],
      'grade':a['grade_band'] if a else None,'control_passed':record.get('control_passed'),'error':record.get('error_code'),'seconds':round(record['elapsed_ms']/1000,1)}),flush=True)
 marker=folder/'complete.json'
 if not marker.exists():save(marker,{'ids':[x[0] for x in cases],'targets_read':False,'outputs_sha256':{x[0]:sha(folder/(x[0]+'.json')) for x in cases}})
 if scope=='controls' and not (PUBLIC/f'{condition}-controls.json').exists():
  save(PUBLIC/f'{condition}-controls.json',{'all_passed':all(r['control_passed'] for r in summaries),
    'cases':[{'case':r['submission_id'],'passed':r['control_passed'],'error':r.get('error_code')} for r in summaries]})


def records(condition,scope,ids):
 folder=PRIVATE/scope/condition;c=read(folder/'complete.json')
 if c['ids']!=ids:raise ValueError('Changed scope membership')
 for sid,h in c['outputs_sha256'].items():
  if sha(folder/(sid+'.json'))!=h:raise ValueError('Output drift')
 return [read(folder/(sid+'.json')) for sid in ids]


def summarize(condition,scope,ids,rows,targets):
 rr=records(condition,scope,ids);preds=[]
 for r in rr:
  a=r['outcome']['accepted_result'];preds.append(SimpleNamespace(status='ok' if a and a['grade_band'] else 'needs_manual_review',
    grade_band=a['grade_band'] if a else None,scores={c['criterion']:c['score'] for c in a['criteria'] if c['score'] is not None} if a else {}))
 metrics=score_predictions([(rows[sid].input,targets[sid]) for sid in ids],preds)
 quote_errors=sum(i['code']=='quote_not_in_essay' for r in rr for i in r['outcome']['issues'])
 all_control_records=[read(p) for p in (PRIVATE/'controls'/condition).glob('*.json') if p.name not in ('complete.json','started.json')]
 quote_errors+=sum(i['code']=='quote_not_in_essay' for r in all_control_records for i in r['outcome']['issues'])
 metrics.update(quote_errors=quote_errors,stage_median_seconds=statistics.median(r['elapsed_ms']/1000 for r in rr),
    pipeline_median_seconds=statistics.median((r['elapsed_ms']+r.get('dependency',{}).get('elapsed_ms',0))/1000 for r in rr),
    error_codes=sorted({i['code'] for r in rr for i in r['outcome']['issues']}))
 return metrics,preds


def eligible(metrics):return metrics['band_matches']>=8 and metrics['valid_works']>=11 and metrics['quote_errors']==0

def select(conditions,filename):
 m,rows,_=check_frozen();ids=m['tuning_ids'];included=[]
 for c in conditions:
  if read(PUBLIC/f'{c}-controls.json')['all_passed']:
   records(c,'tuning',ids);included.append(c)
 targets,hashes=load_dev_targets();results={c:summarize(c,'tuning',ids,rows,targets)[0] for c in included}
 for c in conditions:
  if c not in results:results[c]={'disqualified':'synthetic_control_failure'}
 choices=[c for c in included if eligible(results[c])]
 choices.sort(key=lambda c:(-results[c]['band_matches'],-results[c]['valid_works'],-results[c]['criterion_accuracy_all'],results[c]['pipeline_median_seconds'],c))
 out={'scope':'previously_seen_dev','conditions':results,'selected':choices[0] if choices else None,'target_hashes':hashes,'test_access':False,'N':12}
 save(PUBLIC/filename,out);print(json.dumps(out,ensure_ascii=False),flush=True)
 return out


def tune_all():
 for c in ('A','B','C'):
  if c=='C':run('S','controls')
  run(c,'controls')
  if read(PUBLIC/f'{c}-controls.json')['all_passed']:run(c,'tuning')
 first=read(PUBLIC/'screening_metrics.json') if (PUBLIC/'screening_metrics.json').exists() else select(('A','B','C'),'screening_metrics.json')
 if first['selected'] is None:
  run('D','controls')
  if read(PUBLIC/'D-controls.json')['all_passed']:run('D','tuning')
  out=read(PUBLIC/'tuning_metrics.json') if (PUBLIC/'tuning_metrics.json').exists() else select(('A','B','C','D'),'tuning_metrics.json')
 else:out=first
 if not(PUBLIC/'selection.json').exists():save(PUBLIC/'selection.json',{'condition':out['selected'],'manifest_sha256':sha(PUBLIC/'manifest.json'),
    'selected_before_confirmation':True,'promoted':False,'source_metrics': 'tuning_metrics.json' if (PUBLIC/'tuning_metrics.json').exists() else 'screening_metrics.json'})


def confirmation():
 chosen=read(PUBLIC/'selection.json')['condition']
 if chosen is None:print('No eligible candidate; reserved confirmation not scored.');return
 run('S','confirmation');run(chosen,'confirmation')
 m,rows,_=check_frozen();ids=m['confirmation_ids'];records('S','confirmation',ids);records(chosen,'confirmation',ids)
 targets,hashes=load_dev_targets();a,ap=summarize('S','confirmation',ids,rows,targets);b,bp=summarize(chosen,'confirmation',ids,rows,targets)
 gains=sum(x.grade_band!=targets[s].grade_band and y.grade_band==targets[s].grade_band for s,x,y in zip(ids,ap,bp,strict=True))
 losses=sum(x.grade_band==targets[s].grade_band and y.grade_band!=targets[s].grade_band for s,x,y in zip(ids,ap,bp,strict=True))
 def wilson(c,n):
  z=1.959963984540054;p=c/n;d=1+z*z/n;centre=(p+z*z/(2*n))/d;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return [centre-half,centre+half]
 for x in (a,b):x['wilson95']=wilson(x['band_matches'],x['works'])
 gate=b['band_matches']>=16 and b['band_matches']>a['band_matches'] and b['valid_works']>=a['valid_works'] and b['quote_errors']==0
 output={'scope':'reserved_dev_confirmation_not_test','N':24,'selected':chosen,'conditions':{'S':a,chosen:b},'paired_gains':gains,'paired_losses':losses,
    'confirmation_gate_passed':gate,'promoted':False,'target_hashes':hashes,'test_access':False}
 save(PUBLIC/'confirmation_metrics.json',output);print(json.dumps(output,ensure_ascii=False),flush=True)


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','tune','confirm']);args=p.parse_args()
 {'freeze':freeze,'tune':tune_all,'confirm':confirmation}[args.action]()
