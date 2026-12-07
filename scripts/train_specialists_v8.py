"""Conditional per-criterion selection using only historical train-CV metrics."""
import json,time,hashlib
from pathlib import Path
from datetime import datetime,timezone
import joblib
from threadpoolctl import threadpool_limits
from learnloop.data.model_exports import load_development_data,load_dev_inputs,load_dev_targets
from learnloop.data.auxiliary import load_auxiliary
from learnloop.models.baseline import fit_baseline
from learnloop.models.counting import fit_count_baseline,predict_many
from learnloop.models.improvement import load_policy
from learnloop.models.metrics import score_predictions
from learnloop.models.artifacts import runtime_versions
from learnloop.models.specialists import select_heads,combine_heads

PUBLIC=Path('reports/local_ml_v8');PRIVATE=Path('artifacts/local_ml/experimental-v8')
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x') as out:json.dump(x,out,ensure_ascii=False,indent=2);out.write('\n')

def main():
 if read('reports/local_ml_v7/dev_results.json')['development_gate_met']:
  print('v7 passed; conditional v8 is not run.');return
 v2=read('reports/local_ml_v2/selection.json');v7=read('reports/local_ml_v7/manifest.json')
 assert hashlib.sha256(json.dumps(v7['folds'],sort_keys=True).encode()).hexdigest()==v2['fold_assignment_sha256']
 assert runtime_versions()==v2['runtime_versions']==v7['runtime']
 assert v2['auxiliary']['aux_ids_sha256']==v7['auxiliary_provenance']['aux_ids_sha256']
 extra=read('reports/local_ml_v7/selected_count_extra-cv.json');hgb=read('reports/local_ml_v7/selected_count_hgb-cv.json')
 pool={}
 if not any(extra['auxiliary_fold_exclusions'].values()):
  pool['v2_ridge_aux']=next(x['cv_metrics'] for x in v2['candidates'] if x['name']=='word12_char35-ridge-an_aux')
 pool['v6_extra_an']=read('reports/local_ml_v6_fixed/selected_count_extra-cv.json')
 pool['v7_extra_aux']=extra;pool['v7_hgb_aux']=hgb
 choices=select_heads(pool)
 reports=['reports/local_ml_v2/selection.json','reports/local_ml_v6_fixed/selected_count_extra-cv.json','reports/local_ml_v7/selected_count_extra-cv.json','reports/local_ml_v7/selected_count_hgb-cv.json']
 sources=['docs/training_protocol_v8.md','scripts/train_specialists_v8.py','src/learnloop/models/specialists.py','src/learnloop/models/counting.py','src/learnloop/models/baseline.py','src/learnloop/models/structural.py','src/learnloop/domain/grading.py','src/learnloop/data/auxiliary.py','src/learnloop/data/model_exports.py']
 spec={'created_at':datetime.now(timezone.utc).isoformat(),'choices':choices,'pool':pool,'selection_basis':'train_CV_criterion_accuracy_then_MAE','dev_used_for_head_selection':False,'runtime':runtime_versions(),'source_hashes':{p:sha(p) for p in sources},'source_report_hashes':{p:sha(p) for p in reports},'test_exports_read':False,'test_scoring':False}
 save(PUBLIC/'selection.json',spec);print('Heads:',choices,flush=True)
 data,prov=load_development_data(Path('data/manifests/split-v1'),Path('data/local/evaluation/split-v1'),parts=('train',));rows=data['train']
 aux,ap=load_auxiliary(Path('data/local/prepared')/prov['source_hash']/'data-audit-1',Path('data/manifests/split-v1'),['FN','MK','PL','PM','UX'])
 assert ap['aux_ids_sha256']==v7['auxiliary_provenance']['aux_ids_sha256'];combined=rows+[(v,t) for v,t,c in aux]
 components={};start=time.perf_counter()
 with threadpool_limits(limits=1):
  for name in pool:
   if name not in choices.values():continue
   if name=='v2_ridge_aux':component=fit_baseline(combined,load_policy(Path('configs/baseline-v2.toml')),'word12_char35-ridge-an_aux')
   else:component=fit_count_baseline(rows if name=='v6_extra_an' else combined,'selected_count_hgb' if name=='v7_hgb_aux' else 'selected_count_extra')
   components[name]=component;print('Fitted',name,flush=True)
  model=combine_heads(components,choices);training_seconds=time.perf_counter()-start
  dev,_,ih=load_dev_inputs();ids=list(dev);start=time.perf_counter();preds=predict_many(model,[dev[s].input for s in ids]);seconds=time.perf_counter()-start
  save(Path('data/local/specialists-v8/predictions.json'),{'ids':ids,'predictions':[p.model_dump() for p in preds],'targets_read':False})
  targets,th=load_dev_targets();metrics=score_predictions([(dev[s].input,targets[s]) for s in ids],preds)
  PRIVATE.mkdir(parents=True,exist_ok=True);p=PRIVATE/'model.joblib'
  if p.exists():raise ValueError('Preserve artifact')
  joblib.dump(model,p)
  out={'dev_metrics':metrics,'development_gate_met':metrics['band_matches']>=76 and metrics['valid_works']==114,'dev_is_reused':True,'promoted':False,'choices':choices,'training_seconds':training_seconds,'prediction_seconds_114_batch':seconds,'artifact_bytes':p.stat().st_size,'artifact_sha256':sha(p),'input_hashes':ih,'target_hashes':th,'test_exports_read':False,'test_scoring':False}
  save(PRIVATE/'metadata.json',spec|{'train_provenance':prov,'auxiliary_provenance':ap,'support':model.support,'result':out});save(PUBLIC/'dev_results.json',out);print(json.dumps(out,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
