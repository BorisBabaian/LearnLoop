"""One fixed structural/latent-feature model comparison, train CV then dev once."""
import json,time,hashlib,platform
from importlib.metadata import version
from pathlib import Path
import joblib
from threadpoolctl import threadpool_limits
from learnloop.data.model_exports import load_development_data,load_dev_inputs,load_dev_targets
from learnloop.models.structural import CANDIDATES,fit_structural
from learnloop.models.improvement import folds_for
from learnloop.models.metrics import score_predictions

PUBLIC=Path('reports/local_ml_v5');PRIVATE=Path('artifacts/local_ml/experimental-v5')


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,x):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('x') as out:json.dump(x,out,ensure_ascii=False,indent=2);out.write('\n')


def main():
 data,prov=load_development_data(Path('data/manifests/split-v1'),Path('data/local/evaluation/split-v1'),parts=('train',))
 rows=data['train'];manifest=json.loads(Path('data/manifests/split-v1/train.json').read_text());folds=folds_for(manifest,5,1729)
 spec={'policy':'structural-v5','candidates':list(CANDIDATES),'seed':1729,'folds':5,'train_provenance':prov,'dev_fit':False,'test_access':False,
   'sources':{p:sha(p) for p in ['docs/training_protocol_v5.md','scripts/train_structural_v5.py','src/learnloop/models/structural.py']},
   'runtime':{'python':platform.python_version(),**{k:version(k) for k in ['scikit-learn','numpy','scipy','joblib']}}}
 save(PUBLIC/'manifest.json',spec);results={}
 with threadpool_limits(limits=1):
  for candidate in CANDIDATES:
   started=time.monotonic();predictions=[None]*len(rows)
   for fold in range(5):
    fit=[r for r in rows if folds[r[1].submission_id]!=fold];indices=[i for i,r in enumerate(rows) if folds[r[1].submission_id]==fold]
    model=fit_structural(fit,candidate)
    for i,pred in zip(indices,model.predict_many([rows[i][0] for i in indices]),strict=True):predictions[i]=pred
   results[candidate]=score_predictions(rows,predictions)|{'seconds':time.monotonic()-started}
   save(PUBLIC/(candidate+'-cv.json'),results[candidate]);print(candidate,results[candidate]['band_matches'],'/',len(rows),flush=True)
  winner=sorted(CANDIDATES,key=lambda c:(-results[c]['band_matches'],-results[c]['criterion_accuracy_all'],CANDIDATES.index(c)))[0]
  save(PUBLIC/'selection.json',{'winner':winner,'selected_on':'train_grouped_CV_only','dev_read':False,'metrics':results})
  model=fit_structural(rows,winner);PRIVATE.mkdir(parents=True,exist_ok=True)
  path=PRIVATE/'model.joblib'
  if path.exists():raise ValueError('Preserve existing artifact')
  joblib.dump(model,path)
  dev,_,inputhashes=load_dev_inputs();ids=list(dev);start=time.monotonic();predictions=model.predict_many([dev[s].input for s in ids]);elapsed=time.monotonic()-start
  private=Path('data/local/structural-v5');save(private/'predictions.json',{'ids':ids,'predictions':[p.model_dump() for p in predictions],'targets_read':False})
  # Targets are read only after selection and every dev prediction exist.
  targets,targethashes=load_dev_targets();metrics=score_predictions([(dev[s].input,targets[s]) for s in ids],predictions)
  out={'winner':winner,'dev_metrics':metrics,'dev_reused_for_prior_development':True,'test_access':False,'training_examples':len(rows),
    'input_hashes':inputhashes,'target_hashes':targethashes,'dev_prediction_seconds':elapsed,'artifact_bytes':path.stat().st_size,'artifact_sha256':sha(path),
    'provisional_dev_signal':metrics['band_matches']>=76 and metrics['valid_works']==114,'promoted':False,'runtime':spec['runtime']}
  # A separately loaded local artifact must infer the same new authored text.
  new=dev[ids[0]].input.model_copy(update={'text':'Это новый текст для проверки загрузки. Нужен эксперимент и контрольная группа, прежде чем делать вывод.'})
  reloaded=joblib.load(path);assert model.predict(new)==reloaded.predict(new)
  out['new_text_reload_inference_equal']=True
  save(PRIVATE/'metadata.json',spec|{'winner':winner,'support':model.support,'artifact_sha256':sha(path),'registered_for_product':False})
  save(PUBLIC/'dev_results.json',out);print(json.dumps(out,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
