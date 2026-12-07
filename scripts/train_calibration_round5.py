"""A single pre-registered follow-up, reusing round4 inference and checks."""
import argparse,hashlib,json,math
from datetime import datetime,timezone
from pathlib import Path
import quality_round4 as engine

engine.PUBLIC=Path('reports/train_calibration_round5')
engine.PRIVATE=Path('data/local/train-calibration-round5')

def freeze():
 m=engine.read('reports/quality_round4/manifest.json')
 assert engine.read('reports/quality_round4/confirmation_metrics.json')['confirmation_gate_passed'] is False
 dev=engine.read('data/manifests/split-v1/dev.json')
 used=set(engine.read('reports/llm_quality_v3/manifest.json')['tuning_ids'])|set(m['confirmation_ids'])
 groups={e['submission_id']:e['group_id'] for e in dev};blocked={groups[s] for s in used}
 available=[e for e in dev if e['group_id'] not in blocked]
 available.sort(key=lambda e:(hashlib.sha256(('round5-1729:'+e['group_id']).encode()).hexdigest(),e['submission_id']))
 chosen=[];seen=set()
 for e in available:
  if e['group_id'] not in seen:chosen.append(e['submission_id']);seen.add(e['group_id'])
  if len(chosen)==14:break
 assert len(chosen)==14 and not(set(chosen)&used)
 m.update(version='train-calibration-round5-v1',created_at=datetime.now(timezone.utc).isoformat(),confirmation_ids=chosen,
  parent_manifest_sha256=engine.sha('reports/quality_round4/manifest.json'),excluded_previously_seen_ids=sorted(used),
  source_hashes=m['source_hashes']|{p:engine.sha(p) for p in ['docs/train_calibration_round5_protocol.md','scripts/train_calibration_round5.py']})
 engine.save(engine.PUBLIC/'manifest.json',m)
 print('Frozen: 12 reused screening works;14 additional dev groups;one candidate;no targets read.',flush=True)

def screen():
 engine.run('D','controls')
 if engine.read(engine.PUBLIC/'D-controls.json')['all_passed']:engine.run('D','tuning')
 out=engine.select(('D',),'screening_metrics.json')
 engine.save(engine.PUBLIC/'selection.json',{'condition':out['selected'],'manifest_sha256':engine.sha(engine.PUBLIC/'manifest.json'),'selected_before_confirmation':True,'promoted':False})

def confirmation():
 chosen=engine.read(engine.PUBLIC/'selection.json')['condition']
 if chosen is None:print('Screening failed; no confirmation or promotion.');return
 engine.run('S','confirmation');engine.run(chosen,'confirmation')
 m,rows,_=engine.check_frozen();ids=m['confirmation_ids'];targets,hashes=engine.load_dev_targets()
 a,ap=engine.summarize('S','confirmation',ids,rows,targets);b,bp=engine.summarize(chosen,'confirmation',ids,rows,targets)
 gains=sum(x.grade_band!=targets[s].grade_band and y.grade_band==targets[s].grade_band for s,x,y in zip(ids,ap,bp,strict=True))
 losses=sum(x.grade_band==targets[s].grade_band and y.grade_band!=targets[s].grade_band for s,x,y in zip(ids,ap,bp,strict=True))
 for x in (a,b):
  n=x['works'];p=x['band_matches']/n;z=1.959963984540054;d=1+z*z/n;centre=(p+z*z/(2*n))/d;half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;x['wilson95']=[centre-half,centre+half]
 gate=b['band_matches']>=math.ceil(.66*len(ids)) and b['band_matches']>a['band_matches'] and b['valid_works']>=a['valid_works'] and b['quote_errors']==0
 out={'scope':'additional_dev_confirmation_not_test','N':len(ids),'selected':chosen,'conditions':{'S':a,chosen:b},'paired_gains':gains,'paired_losses':losses,'confirmation_gate_passed':gate,'promoted':False,'target_hashes':hashes,'test_access':False}
 engine.save(engine.PUBLIC/'confirmation_metrics.json',out);print(json.dumps(out,ensure_ascii=False),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','screen','confirm']);a=p.parse_args()
 {'freeze':freeze,'screen':screen,'confirm':confirmation}[a.action]()
