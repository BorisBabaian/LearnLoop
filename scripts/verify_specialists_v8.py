"""Repeat training without selection/scoring, then register the verified local candidate."""
import json,time,hashlib,tomllib
from pathlib import Path
import joblib
from threadpoolctl import threadpool_limits
from learnloop.data.model_exports import load_development_data,load_dev_inputs
from learnloop.data.auxiliary import load_auxiliary
from learnloop.domain.contracts import GradingInput
from learnloop.models.baseline import fit_baseline
from learnloop.models.counting import fit_count_baseline,predict_many
from learnloop.models.specialists import combine_heads
from learnloop.models.improvement import load_policy,_write_artifact
from learnloop.models.artifacts import load_trusted

def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 report=read('reports/local_ml_v8/dev_results.json');spec=read('reports/local_ml_v8/selection.json')
 assert report['development_gate_met']
 for p,h in spec['source_hashes'].items():assert sha(p)==h,p
 for p,h in spec['source_report_hashes'].items():assert sha(p)==h,p
 artifact=Path('artifacts/local_ml/experimental-v8/model.joblib')
 assert sha(artifact)==report['artifact_sha256'];original=joblib.load(artifact)
 data,prov=load_development_data(Path('data/manifests/split-v1'),Path('data/local/evaluation/split-v1'),parts=('train',));rows=data['train']
 aux,ap=load_auxiliary(Path('data/local/prepared')/prov['source_hash']/'data-audit-1',Path('data/manifests/split-v1'),['FN','MK','PL','PM','UX'])
 assert ap['aux_ids_sha256']==read('reports/local_ml_v7/manifest.json')['auxiliary_provenance']['aux_ids_sha256']
 combined=rows+[(v,t) for v,t,c in aux];components={};start=time.perf_counter()
 with threadpool_limits(limits=1):
  for name in sorted(set(spec['choices'].values())):
   if name=='v2_ridge_aux':component=fit_baseline(combined,load_policy(Path('configs/baseline-v2.toml')),'word12_char35-ridge-an_aux')
   else:component=fit_count_baseline(rows if name=='v6_extra_an' else combined,'selected_count_hgb' if name=='v7_hgb_aux' else 'selected_count_extra')
   components[name]=component;print('Repeated',name,flush=True)
  repeated=combine_heads(components,spec['choices']);seconds=time.perf_counter()-start
  dev,_,_=load_dev_inputs();values=[r.input for r in dev.values()]
  old=predict_many(original,values);new=predict_many(repeated,values);assert new==old
  value=GradingInput.model_validate_json(Path('examples/contracts-v1/grading_input.json').read_text()).to_model_input()
  authored=['I do not know. This is obvious. Nothing else to add.',
   'I recommend a controlled pilot rather than a full launch. Because demand may shift from existing slots, compare total weekly orders in matched areas. In a separate pilot, 18 out of 120 customers chose late slots. This is limited evidence. One objection is the staffing cost; cap the experiment at six weeks and stop if contribution margin falls. In conclusion, test before rollout.',
   'Пример новой работы: считаю, что нужен эксперимент. Однако данных пока мало. 😀',
   'Introduction. A claim.\n\nFirst, this is because the sample is biased.\n\nHowever, the alternative is costly.\n\nIn conclusion, compare both groups.']
  probes=[value.model_copy(update={'text':t}) for t in authored]
  assert predict_many(original,probes)==predict_many(repeated,probes)
  assert all(original.predict(v)==p for v,p in zip(probes,predict_many(original,probes),strict=True))
  config_path=Path('configs/baseline-v8.toml');config=tomllib.loads(config_path.read_text())
  assert config['heads']==spec['choices']
  dummy=load_trusted('local-ml-v1',kind='dummy')
  _write_artifact(Path('artifacts/local_ml'),'local-ml-v8',{'selected':original,'dummy':dummy},config,config_path,
   Path('docs/training_protocol_v8.md'),prov|{'auxiliary':ap,'source_hashes':spec['source_hashes'],'selection_report_sha256':sha('reports/local_ml_v8/selection.json'),'development_only':True},
   'criterion-specialists-v8',report['dev_metrics'])
  loaded=load_trusted('local-ml-v8');assert predict_many(loaded,probes)==predict_many(original,probes)
  output={'repeat_training_seconds':seconds,'dev_predictions_identical':len(values),'dev_targets_read_for_repeat':False,
   'authored_probe_count':len(probes),'new_text_predictions_identical':True,'authored_distinct_predictions':len({p.model_dump_json() for p in predict_many(original,probes)}),
   'trusted_artifact_reload':True,'registered_model_id':'local-ml-v8','global_default_changed':False,'test_exports_read':False,'test_scoring':False}
  with Path('reports/local_ml_v8/reproducibility.json').open('x') as out:json.dump(output,out,indent=2);out.write('\n')
  print(json.dumps(output),flush=True)

if __name__=='__main__':main()
