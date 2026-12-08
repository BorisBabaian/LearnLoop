"""Export assignment/rubric metadata only, never submissions or evaluation labels."""
import argparse
import json
from pathlib import Path
from learnloop.data.archive import load_archive
from learnloop.domain.contracts import GradingInput, text_hash
from learnloop.catalog_migration import canonical

def export_catalog(archive, output):
    metadata, _, tables = load_archive(archive, only_tables=('assignments','rubrics'))
    items=[]
    for assignment in tables['assignments']:
        if assignment['course'].strip().upper()!='AN': continue
        criteria=[]
        for criterion in assignment['criteria'].split(';'):
            levels=sorted((r for r in tables['rubrics'] if r['assignment_id']==assignment['assignment_id'] and r['criterion']==criterion),key=lambda r:int(r['band']))
            if [int(r['band']) for r in levels]!=[1,2,3,4]: raise ValueError('Incomplete rubric')
            criteria.append({'criterion':criterion,'name':levels[0]['criterion_name'],'descriptors':[{'band':int(r['band']),'descriptor':r['descriptor']} for r in levels]})
        version='data-pack-v1-'+assignment['assignment_id']
        payload={'schema_version':'1.0.0','request_id':'catalog-validation','submission_id':'catalog-validation','text':'Catalog validation only','text_hash':text_hash('Catalog validation only'),'assignment_id':assignment['assignment_id'],'prompt':assignment['prompt'],'rubric_version':version,'rubric_hash':text_hash(canonical({'rubric_version':version,'criteria':criteria})),'criteria':criteria}
        GradingInput.model_validate(payload)
        items.append({k:assignment[k] for k in ('assignment_id','title','prompt','module','active_from','active_to')} | {'course':'AN','rubric_version':version,'criteria':criteria})
    result={'version':'assignment-catalog-v1','source_sha256':__import__('hashlib').sha256(archive.read_bytes()).hexdigest(),'tables':['assignments','rubrics'],'items':items}
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return len(items)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--data-archive',type=Path,required=True);parser.add_argument('--output',type=Path,default=Path('web/static/assignment-catalog.json'));args=parser.parse_args()
    print(f'Exported {export_catalog(args.data_archive,args.output)} assignments')
