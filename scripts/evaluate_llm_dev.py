"""Read dev labels ONLY after a passing condition and its predictions are frozen."""
import json
from pathlib import Path
from types import SimpleNamespace

from investigate_llm import ROOT, frozen, summarize
from learnloop.data.prepared import sha256
from learnloop.domain.inputs import GradingTarget
from learnloop.models.metrics import score_predictions


def metrics(results, targets):
    rows=[(None,targets[r['submission_id']]) for r in results]
    predictions=[SimpleNamespace(status='ok' if r['grade_band'] is not None else r['validation_status'],
                                 scores=r['scores'],grade_band=r['grade_band']) for r in results]
    return score_predictions(rows,predictions)


def main():
    selection=json.loads((ROOT/'selection.json').read_text())
    if not selection['controls_passed'] or selection['targets_read_before_selection']:
        raise ValueError('No label-blind passing selection')
    condition=selection['condition']
    manifest,_,config=frozen(condition)
    if config.model_dump()!=selection['config']:
        raise ValueError('Selected configuration changed')
    results=[]
    prediction_hashes={}
    for scope in ('demo','additional'):
        path=ROOT/f'{condition}-{scope}.json'
        blob=path.read_bytes(); report=json.loads(blob)
        if report['status']!='complete': raise ValueError('Predictions not complete')
        results.extend(report['results']);prediction_hashes[path.name]=sha256(blob)
    ids=[r['submission_id'] for r in results]
    if len(set(ids))!=len(ids) or set(ids)!=set(manifest['selected_dev_ids']):
        raise ValueError('Every frozen dev work must remain in the denominator')
    output=ROOT/'dev_metrics.json'
    if output.exists(): raise ValueError('Evaluation already recorded; do not overwrite')
    # First target-file access happens below, after selection and complete predictions.
    lock=json.loads(Path('data/manifests/split-v1/freeze.json').read_bytes())
    blob=Path('data/local/evaluation/split-v1/dev.targets.jsonl').read_bytes()
    if sha256(blob)!=lock['local_sha256']['dev.targets.jsonl']: raise ValueError('Dev targets checksum mismatch')
    target_rows=[GradingTarget.model_validate_json(line) for line in blob.splitlines()]
    targets={r.submission_id:r for r in target_rows}
    if len(targets)!=len(target_rows) or not set(ids)<=targets.keys(): raise ValueError('Target membership mismatch')
    report={'scope':'small fixed development sample; not an independent test or accuracy guarantee',
        'condition':condition,'test_data_used':False,'targets_read_after_selection':True,
        'prediction_hashes':prediction_hashes,'dev_target_sha256':sha256(blob),
        'selected_config':config.model_dump(),'metrics':metrics(results,targets),'operational':summarize(results),
        'same_three_demo_comparison':{}}
    for name in 'ABCDEFGH':
        path=ROOT/f'{name}-demo.json'
        if path.exists():
            data=json.loads(path.read_text())
            if data['status']=='complete': report['same_three_demo_comparison'][name]=metrics(data['results'],targets)
    with output.open('x') as out: json.dump(report,out,indent=2);out.write('\n')
    print(json.dumps({'metrics':report['metrics'],'operational':report['operational']},indent=2))


if __name__=='__main__': main()
