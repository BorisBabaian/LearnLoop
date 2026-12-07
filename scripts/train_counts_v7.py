"""Fixed auxiliary-data follow-up with fold-specific connected-group exclusion."""
import json,time,hashlib
from datetime import datetime,timezone
from pathlib import Path
import joblib
from threadpoolctl import threadpool_limits
from learnloop.data.model_exports import load_development_data,load_dev_inputs,load_dev_targets
from learnloop.data.auxiliary import load_auxiliary
from learnloop.models.counting import fit_count_baseline,predict_many
from learnloop.models.improvement import folds_for
from learnloop.models.metrics import score_predictions
from learnloop.models.artifacts import runtime_versions

PUBLIC=Path('reports/local_ml_v7');PRIVATE=Path('artifacts/local_ml/experimental-v7')
CANDIDATES=('selected_count_extra','selected_count_hgb')

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x') as out:json.dump(x,out,ensure_ascii=False,indent=2);out.write('\n')

def main():
 data,provenance=load_development_data(Path('data/manifests/split-v1'),Path('data/local/evaluation/split-v1'),parts=('train',));rows=data['train']
 manifest=json.loads(Path('data/manifests/split-v1/train.json').read_text());folds=folds_for(manifest,5,1729);groups={e['submission_id']:e['group_id'] for e in manifest}
 prepared=Path('data/local/prepared')/provenance['source_hash']/'data-audit-1'
 aux,ap=load_auxiliary(prepared,Path('data/manifests/split-v1'),['FN','MK','PL','PM','UX'],include_group_map=True)
 assert ap['aux_ids_sha256']==json.loads(Path('reports/local_ml_v2/selection.json').read_text())['auxiliary']['aux_ids_sha256']
 assert not({t.submission_id for v,t in rows}&{t.submission_id for v,t,c in aux})
 sources=['docs/training_protocol_v7.md','scripts/train_counts_v7.py','src/learnloop/models/counting.py','src/learnloop/models/structural.py','src/learnloop/models/baseline.py','src/learnloop/data/auxiliary.py','src/learnloop/data/model_exports.py','src/learnloop/domain/grading.py']
 spec={'created_at':datetime.now(timezone.utc).isoformat(),'source_hashes':{p:sha(p) for p in sources},'runtime':runtime_versions(),'candidates':list(CANDIDATES),'seed':1729,'folds':folds,'train_provenance':provenance,'auxiliary_provenance':ap,'test_exports_read':False,'test_scoring':False,'raw_prepared_ledger_used_for_auxiliary_screening':True}
 save(PUBLIC/'manifest.json',spec)
 cache=Path('data/local/counts-v7')
 save(cache/'auxiliary_inputs.json', [{'submission_id':t.submission_id,'input':v.model_dump(),'group_id':ap['aux_group_by_submission'][t.submission_id]} for v,t,c in aux])
 save(cache/'auxiliary_targets.json',[t.model_dump() for v,t,c in aux])
 result={};exclusions={}
 with threadpool_limits(limits=1):
  for candidate in CANDIDATES:
   start=time.perf_counter();preds=[None]*len(rows)
   for fold in range(5):
    ix=[i for i,r in enumerate(rows) if folds[r[1].submission_id]==fold];held={groups[rows[i][1].submission_id] for i in ix}
    extra=[(v,t) for v,t,c in aux if ap['aux_group_by_submission'][t.submission_id] not in held];exclusions[str(fold)]=len(aux)-len(extra)
    fit=[r for r in rows if folds[r[1].submission_id]!=fold]+extra
    model=fit_count_baseline(fit,candidate)
    for i,pred in zip(ix,predict_many(model,[rows[i][0] for i in ix]),strict=True):preds[i]=pred
    print(candidate,'fold',fold,'complete',flush=True)
   result[candidate]=score_predictions(rows,preds)|{'seconds':time.perf_counter()-start,'auxiliary_fold_exclusions':exclusions.copy()}
   save(PUBLIC/(candidate+'-cv.json'),result[candidate]);print(candidate,result[candidate]['band_matches'],'/',len(rows),flush=True)
  winner=min(CANDIDATES,key=lambda c:(-result[c]['band_matches'],-result[c]['criterion_accuracy_all'],CANDIDATES.index(c)))
  save(PUBLIC/'selection.json',{'winner':winner,'selected_on':'train_grouped_CV','results':result,'dev_read':False})
  start=time.perf_counter();model=fit_count_baseline(rows+[(v,t) for v,t,c in aux],winner);train_seconds=time.perf_counter()-start
  dev,_,ih=load_dev_inputs();ids=list(dev);start=time.perf_counter();preds=predict_many(model,[dev[s].input for s in ids]);seconds=time.perf_counter()-start
  save(cache/'predictions.json',{'ids':ids,'predictions':[p.model_dump() for p in preds],'targets_read':False})
  targets,th=load_dev_targets();metrics=score_predictions([(dev[s].input,targets[s]) for s in ids],preds)
  PRIVATE.mkdir(parents=True,exist_ok=True);p=PRIVATE/'model.joblib'
  if p.exists():raise ValueError('Preserve artifact')
  joblib.dump(model,p)
  out={'winner':winner,'dev_metrics':metrics,'development_gate_met':metrics['band_matches']>=76 and metrics['valid_works']==114,'dev_is_reused':True,'promoted':False,'test_exports_read':False,'test_scoring':False,'training_examples':len(rows)+len(aux),'training_seconds':train_seconds,'prediction_seconds_114_batch':seconds,'artifact_bytes':p.stat().st_size,'artifact_sha256':sha(p),'input_hashes':ih,'target_hashes':th}
  save(PRIVATE/'metadata.json',spec|{'winner':winner,'support':model.support,'result':out});save(PUBLIC/'dev_results.json',out);print(json.dumps(out,ensure_ascii=False),flush=True)

if __name__=='__main__':main()
