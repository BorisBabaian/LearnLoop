import sys,json,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'scripts'))
from smoke_api import start,stop
out=[]
with tempfile.TemporaryDirectory() as tmp:
 for mode in ('local-ml-v8','deliberately-missing-model'):
  process,c,log=start(Path(tmp)/(mode+'.sqlite3'),mode)
  try:
   h=c.get('/health').json();assert h['model_ready']==(mode=='local-ml-v8') and h['manual_review_ready']
   inp=json.loads(Path('web/static/synthetic-example.json').read_text())
   s=c.post('/api/submissions',json={'input':inp,'data_version':'synthetic-final-handoff-check'});assert s.status_code==201,s.text
   sid=s.json()['submission_id'];run=None
   if h['model_ready']:
    r=c.post(f'/api/submissions/{sid}/runs',json={'idempotency_key':'analysis','requested_mode':'local_ml'});assert r.status_code in (200,202),r.text
    rid=r.json()['run_id']
    for _ in range(100):
     run=c.get('/api/runs/'+rid).json()
     if run['state'] in ('succeeded','failed','needs_manual_review'):break
     time.sleep(.1)
    assert run['state']=='succeeded',run
   for case in (('accept','correct') if run else ('manual_failure',)):
    r=c.post(f'/api/submissions/{sid}/reviews',json={'idempotency_key':case,'reviewer_pseudonym':'demo_check','run_id':run['run_id'] if run else None});assert r.status_code==201,r.text
    review=r.json();scores={x['criterion']:x['score'] for x in run['primary']['criteria']} if run else {x['criterion']:2 for x in inp['criteria']}
    reasons={}
    if case=='correct':
     key=next(iter(scores));scores[key]=1 if scores[key]!=1 else 2;reasons[key]='Synthetic workflow correction to verify the audit trail, not a quality judgement.'
    draft={'expected_revision':review['revision'],'scores':scores,'feedback':'Synthetic smoke check, feedback authored for this workflow test.','correction_reasons':reasons}
    r=c.put('/api/reviews/'+review['review_id']+'/draft',json=draft);assert r.status_code==200,r.text
    r=c.post('/api/reviews/'+review['review_id']+'/finalize',json={'expected_revision':r.json()['revision'],'idempotency_key':'final-'+case,'human_feedback_confirmed':True});assert r.status_code==200,r.text
    assert c.get('/api/reviews/'+review['review_id']).json()['scores']==scores
    out.append({'case':case,'model':mode,'status':'passed','grade_band':r.json()['grade_band']})
  finally:stop(process,c,log)
Path('reports/handoff_v8/final_workflow_check_20261208.json').write_text(json.dumps({'scope':'Local HTTP smoke on synthetic fixture only, not pilot or model quality; not second-machine verification','checks':out},indent=2)+'\n')
print(json.dumps(out))
