"""Audit only existing calibration/reference tables; never read submission CSV or test exports."""
import argparse,json
from collections import Counter
from pathlib import Path
from learnloop.data.archive import load_archive,KEYS
from learnloop.data.audit import Record,normalize,deduplicate,validate_references,validate_work
from learnloop.data.grouping import text_group
from learnloop.data.model_exports import load_dev_inputs,load_development_data
from learnloop.domain.contracts import text_hash


def main(path):
 metadata,readme,raw=load_archive(path,only_tables=('calibration','assignments','rubrics','instructors'))
 tables={name:[Record(name,i,r) for i,r in enumerate(raw.get(name,[]),1)] for name in KEYS}
 for rr in tables.values():
  for r in rr:normalize(r)
  deduplicate(rr)
 indexes=validate_references(tables)
 for r in tables['calibration']:validate_work(r,indexes)
 data,prov=load_development_data(Path('data/manifests/split-v1'),Path('data/local/evaluation/split-v1'),parts=('train',))
 dev,_,_=load_dev_inputs();traintexts={text_group(x.text) for x,_ in data['train']};devtexts={text_group(x.input.text) for x in dev.values()}
 bycourse={};consensus=[]
 for course in sorted({r.normalized['course'] for r in tables['calibration']}):
  rr=[r for r in tables['calibration'] if r.normalized['course']==course];valid=[r for r in rr if r.status=='retained']
  full=[r for r in valid if r.normalized['rubric_scores_a']==r.normalized['rubric_scores_b']]
  band=[r for r in valid if r.normalized['grade_band_a']==r.normalized['grade_band_b']]
  bycourse[course]={'raw':len(rr),'valid':len(valid),'same_band':len(band),'all_criterion_scores_equal':len(full),
    'same_band_but_different_criteria':len(band)-len(full),
    'full_consensus_grade_distribution':dict(Counter(r.normalized['grade_band_a'] for r in full)),
    'exact_or_whitespace_text_overlap_train':sum(text_group(r.raw['text']) in traintexts for r in full),
    'exact_or_whitespace_text_overlap_dev':sum(text_group(r.raw['text']) in devtexts for r in full)}
  for r in full:
   consensus.append({'calibration_id':r.raw['calibration_id'],'course':course,'assignment_id':r.raw['assignment_id'],
      'text_hash':text_hash(r.raw['text']),'text_group':text_group(r.raw['text']),
      'two_distinct_archived_instructors':True,'label_status':'historical_full_consensus_not_new_adjudicated_gold',
      'student_identity_overlap_check':'unavailable_no_student_id_in_calibration','not_added_to_training':True})
 result={'source_sha256':metadata['sha256'],'selected_tables':metadata['selected_tables'],'submissions_csv_read':False,'test_inputs_or_labels_read':False,
  'courses':bycourse,'new_human_reviewers':0,'limits':['borderline-enriched calibration set','student identities absent; cannot assert student-disjointness','exact-text overlap screened only against train/dev, not test','no samples added to frozen round4 or model training','same overall band is not full criterion agreement']}
 public=Path('reports/quality_round4');public.mkdir(parents=True,exist_ok=True)
 for p,v in [(public/'consensus_reference_audit.json',result),(Path('data/local/quality-round4/consensus_reference_candidates.json'),consensus)]:
  p.parent.mkdir(parents=True,exist_ok=True)
  with p.open('x') as out:json.dump(v,out,ensure_ascii=False,indent=2);out.write('\n')
 print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--data-archive',type=Path,required=True);main(p.parse_args().data_archive)
