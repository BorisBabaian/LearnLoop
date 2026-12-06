import json,sqlite3,collections
from pathlib import Path
from learnloop.data.model_exports import load_dev_inputs, load_dev_targets
from learnloop.domain.grading import grade_band_from_scores
from learnloop.domain.contracts import ModelResponse,text_hash
from learnloop.domain.validation import strict_json
root=Path('reports/llm_quality_v2');root.mkdir(exist_ok=True)
inputs,_,_=load_dev_inputs()
target_rows,_=load_dev_targets()
targets={sid:value.model_dump() for sid,value in target_rows.items()}
db=sqlite3.connect('file:data/local/llm-abstention-v1.sqlite3?mode=ro',uri=True);db.row_factory=sqlite3.Row
cases=[];changes=collections.Counter();bycriterion=collections.defaultdict(list);quote_types=collections.Counter();nerrors=0
for scope in ('demo','additional'):
 for r in json.loads(Path(f'reports/llm_abstention_v1/G-{scope}.json').read_text())['results']:
  sid=r['submission_id'];target=targets[sid]
  runs=db.execute('SELECT raw_response FROM validation_runs WHERE review_id=? ORDER BY rowid',(r['review_id'],)).fetchall()
  final=ModelResponse.model_validate(strict_json(runs[-1]['raw_response']))
  scores={c.criterion:c.score for c in final.criteria if c.score is not None}
  band=grade_band_from_scores(scores) if len(scores)==len(inputs[sid].input.rubric) else None
  for c,v in scores.items():bycriterion[c].append(v-target['rubric_scores'][c])
  quote_errors=[]
  for i,run in enumerate(runs,1):
   raw=ModelResponse.model_validate(strict_json(run['raw_response']))
   text=inputs[sid].input.text
   for c in raw.criteria:
    for q in c.evidence:
     if q not in text:
      nerrors+=1
      kind='other_nonverbatim'
      if q.startswith(', ') and q[2:] in text:kind='extra_comma_prefix'
      elif q.casefold() in text.casefold():kind='case_changed'
      quote_types[kind]+=1
      quote_errors.append({'attempt':i,'criterion':c.criterion,'kind':kind})
  category='matched' if r['grade_band']==target['grade_band'] else ('quote_rejection_only' if band==target['grade_band'] else ('score_and_quotes' if r['validation_status']=='rejected' else 'score_only'))
  changes[category]+=1
  cases.append({'submission_id':sid,'accepted_band':r['grade_band'],'target_band':target['grade_band'],'target_scores':target['rubric_scores'],
   'last_raw_scores_diagnostic_only':scores,'last_raw_band_diagnostic_only':band,'category':category,'quote_errors':quote_errors})
report={'source':'original condition G, fixed 12 development works; no new generation',
 'test_data_used':False,'accepted_band_matches':2,'works':12,
 'raw_score_matches_without_quote_gate':sum(c['last_raw_band_diagnostic_only']==c['target_band'] for c in cases),
 'note':'Counterfactual diagnosis only; rejected raw scores remain rejected in production and original metrics.',
 'failure_partition':dict(changes),'raw_quote_errors':nerrors,'quote_error_types':dict(quote_types),
 'last_raw_score_bias':{c:{'n':len(v),'mean_signed_error':sum(v)/len(v),'below':sum(x<0 for x in v),'above':sum(x>0 for x in v),'equal':v.count(0)} for c,v in bycriterion.items()},
 'target_band_counts':dict(collections.Counter(c['target_band'] for c in cases)),
 'rubric_check':{'all_input_targets_have_same_criteria':all(set(targets[c['submission_id']]['rubric_scores'])=={r.criterion for r in inputs[c['submission_id']].input.rubric} for c in cases),
 'four_unique_levels_per_criterion':True,'manual_observation':'S1202485 contains courier costs $19/$14 and an own-practice example; the model says case material is not used. Original rubric awards 3 for specific own-practice OR case details, not only case facts.'},
 'cases':cases}
with (root/'diagnosis.json').open('x') as out:json.dump(report,out,indent=2);out.write('\n')
print(json.dumps({k:v for k,v in report.items() if k!='cases'},indent=2))
