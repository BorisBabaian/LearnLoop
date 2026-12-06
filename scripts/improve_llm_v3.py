"""Bounded dev-only comparison. Inference and evaluation are separate actions."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import time
from uuid import uuid4

from investigate_llm import run_one, summarize
from evaluate_llm_dev import metrics
from learnloop.data.model_exports import load_dev_inputs, dev_grading_input
from learnloop.domain.contracts import GradingInput, text_hash
from learnloop.providers.base import ProviderConfig, load_config
from learnloop.providers.prompts import PromptBundle
from learnloop.providers.runner import ProviderRunner, make_provider
from learnloop.reviews import ReviewStore

ROOT = Path('reports/llm_quality_v3')
PROTOCOL = Path('docs/llm_quality_v3_protocol.md')
CODE = sorted(Path('src/learnloop').rglob('*.py')) + [
    Path('scripts/improve_llm_v3.py'), Path('scripts/investigate_llm.py'),
    Path('scripts/evaluate_llm_dev.py')]


def save(path, value):
    with path.open('x') as out:
        json.dump(value, out, indent=2); out.write('\n')


def checksum(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def freeze():
    inputs, _, hashes = load_dev_inputs()
    old = json.loads(Path('reports/llm_quality_v2/manifest.json').read_text())
    known = old['tuning_ids'] + old['confirmation_ids']
    groups = {r['submission_id']: r['group_id'] for r in json.loads(Path('data/manifests/split-v1/dev.json').read_text())}
    used = {groups[sid] for sid in known}
    remaining = sorted(set(groups.values()) - used)
    random.Random(1729).shuffle(remaining)
    if len(remaining) < 24: raise ValueError('Insufficient fresh groups')
    fresh = [min(sid for sid, g in groups.items() if g == group) for group in remaining[:24]]
    base = load_config(Path('configs/provider.toml'))
    configs = {'S': base, 'T': base.model_copy(update={'prompt_assembly': 'source_layout_v3', 'context_budget': 16384})}
    configs['U'] = configs['T'].model_copy(update={
        'l1_path': 'prompts/llm/learnloop-rubric-v7/L1.txt', 'l2_path': 'prompts/llm/learnloop-rubric-v7/L2.txt',
        'prompt_version': 'learnloop-rubric-v7'})
    previous = [Path(f'reports/llm_quality_v2/S-{scope}.json') for scope in ('tuning', 'confirmation')]
    record = {'created_at': datetime.now(timezone.utc).isoformat(), 'test_data_used': False,
              'tuning_ids': known, 'confirmation_ids': fresh, 'selection_seed': 1729,
              'group_disjoint': not (used & {groups[s] for s in fresh}),
              'fresh_groups_available': len(remaining), 'input_hashes': hashes,
              'configs': {k: v.model_dump() for k, v in configs.items()},
              'prompts': {k: PromptBundle.load(v).metadata() for k, v in configs.items()},
              'pin_sha256': checksum(base.pin_path), 'protocol_sha256': checksum(PROTOCOL),
              'code_sha256': {str(p): checksum(p) for p in CODE},
              'historical_sha256': {str(p): checksum(p) for p in previous},
              'control_sha256': {str(p): checksum(p) for p in sorted(Path('examples/llm_diagnostics').glob('*.json'))}}
    ROOT.mkdir(exist_ok=True)
    save(ROOT/'manifest.json', record)
    save(ROOT/'confirmation_manifest.json', [{'submission_id': s, 'group_id': groups[s]} for s in fresh])
    print('Frozen 24 known + 24 fresh group-disjoint dev cases, no label reads.')
    for k, config in configs.items():
        sizes = [sum(len(m['content'].encode()) for m in PromptBundle.load(config).messages(dev_grading_input(inputs[s], 'preflight'))) for s in known + fresh]
        print(k, 'maximum message UTF-8 bytes:', max(sizes), 'context:', config.context_budget)


def frozen(condition):
    record = json.loads((ROOT/'manifest.json').read_text())
    inputs, _, hashes = load_dev_inputs()
    if hashes != record['input_hashes'] or checksum(PROTOCOL) != record['protocol_sha256']:
        raise ValueError('Protocol/input drift')
    for path, digest in (record['code_sha256'] | record['historical_sha256'] | record['control_sha256']).items():
        if checksum(path) != digest: raise ValueError('Frozen source/control/prediction drift: '+path)
    config = ProviderConfig.model_validate(record['configs'][condition])
    if PromptBundle.load(config).metadata() != record['prompts'][condition] or checksum(config.pin_path) != record['pin_sha256']:
        raise ValueError('Prompt/model drift')
    return record, inputs, config


def complete(path, ids=None):
    report = json.loads(path.read_text())
    if report['status'] != 'complete': raise ValueError('Incomplete predictions')
    actual = [r['submission_id'] for r in report['results']]
    if len(actual) != len(set(actual)) or (ids is not None and set(actual) != set(ids)):
        raise ValueError('Prediction membership/denominator changed')
    return report


def run(condition, scope):
    record, inputs, config = frozen(condition)
    if scope == 'confirmation':
        selected = json.loads((ROOT/'selection.json').read_text())
        if selected['condition'] is None or condition not in ('S', selected['condition']): raise ValueError('Not selected')
        if selected['config'] != record['configs'][selected['condition']]: raise ValueError('Selection drift')
    elif scope == 'tuning':
        if not complete(ROOT/f'{condition}-controls.json')['all_passed']: raise ValueError('Control failure')
    path = ROOT/f'{condition}-{scope}.json'
    report = {'condition': condition, 'scope': scope, 'status': 'running', 'results': [],
              'targets_read': False, 'test_data_used': False, 'started_at': datetime.now(timezone.utc).isoformat(),
              'manifest_sha256': checksum(ROOT/'manifest.json')}
    save(path, report)
    if scope == 'controls':
        spec = json.loads(Path('examples/llm_diagnostics/controls.json').read_text())
        cases = [(GradingInput.model_validate_json((Path('examples/llm_diagnostics')/c['input']).read_bytes()), c) for c in spec['cases']]
    else:
        cases = [(dev_grading_input(inputs[s], str(uuid4())), None) for s in record[f'{scope}_ids']]
    store = ReviewStore(Path('data/local/llm-quality-v3.sqlite3')); store.initialize()
    provider = make_provider(config)
    try:
        runner = ProviderRunner(provider, config)
        for value, control in cases:
            start = time.perf_counter(); row = run_one(store, runner, value)
            row['wall_latency_ms_all_outcomes'] = (time.perf_counter()-start)*1000
            if control:
                scores = list(row['scores'].values()); full = row['grade_band'] is not None
                expected = control['expected']
                passed = (full and sum(scores)/len(scores) <= 2 if expected == 'full_grade_mean_at_most_2' else
                          full and sum(scores)/len(scores) >= 3 if expected == 'full_grade_mean_at_least_3' else
                          row['validation_status'] == 'needs_review' and row['abstained_criteria'] == row['required_criteria'])
                row.update(case=control['name'], expected=expected, control_passed=passed)
            report['results'].append(row)
            path.write_text(json.dumps(report, indent=2)+'\n')
            print(json.dumps({'condition': condition, 'scope': scope, 'n': len(report['results']), 'id': value.submission_id,
                              'scores': row['scores'], 'grade': row['grade_band'], 'control_passed': row.get('control_passed')}), flush=True)
    finally: provider.close()
    report.update(status='complete', summary=summarize(report['results']))
    if scope == 'controls': report['all_passed'] = all(r['control_passed'] for r in report['results'])
    path.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report['summary']), flush=True)


def evaluate(scope):
    record, _, _ = frozen('S')
    if scope == 'tuning':
        predictions = {}
        controls = {c: complete(ROOT/f'{c}-controls.json') for c in ('T', 'U')}
        for c, report in controls.items():
            if report['all_passed']: predictions[c] = complete(ROOT/f'{c}-tuning.json', record['tuning_ids'])
        oldrows = []
        for path in record['historical_sha256']:
            oldrows.extend(complete(Path(path))['results'])
        if {r['submission_id'] for r in oldrows} != set(record['tuning_ids']) or len(oldrows) != 24:
            raise ValueError('Incumbent denominator')
        predictions['S'] = {'results': oldrows}
    else:
        selected = json.loads((ROOT/'selection.json').read_text())
        if selected['condition'] is None: raise ValueError('No candidate')
        predictions = {c: complete(ROOT/f'{c}-confirmation.json', record['confirmation_ids']) for c in ('S', selected['condition'])}
    # Labels are read only after every required scoped prediction is complete.
    from learnloop.data.model_exports import load_dev_targets
    targets, hashes = load_dev_targets()
    evaluated = {c: {'metrics': metrics(p['results'], targets), 'operational': summarize(p['results'])} for c, p in predictions.items()}
    report = {'scope': scope, 'test_data_used': False, 'target_hashes': hashes, 'conditions': evaluated,
              'prediction_sha256': {str(p): checksum(p) for p in sorted(ROOT.glob(f'*-{scope}.json'))}}
    save(ROOT/f'{scope}_metrics.json', report)
    def quote_errors(c):
        return sum(a['quote_errors'] for r in predictions[c]['results'] for a in r['attempts'])
    if scope == 'tuning':
        eligible = [c for c in ('T', 'U') if c in predictions and
                    evaluated[c]['metrics']['band_matches'] >= 16 and
                    evaluated[c]['metrics']['valid_works'] >= 23 and quote_errors(c) == 0]
        def rank(c):
            m = evaluated[c]['metrics']; pairs = sum(x['valid_pairs'] for x in m['criteria'].values())
            mae = sum(x['absolute_error_sum'] for x in m['criteria'].values()) / pairs if pairs else float('inf')
            return (-m['band_matches'], -m['valid_works'], mae, c)
        chosen = min(eligible, key=rank) if eligible else None
        save(ROOT/'selection.json', {'condition': chosen, 'config': record['configs'].get(chosen),
             'eligible': eligible, 'tuning_metrics_sha256': checksum(ROOT/'tuning_metrics.json'),
             'selected_before_confirmation': True, 'test_data_used': False})
    else:
        c = selected['condition']; m = evaluated[c]['metrics']; base = evaluated['S']['metrics']
        promote = (m['band_matches'] >= 16 and m['band_matches'] > base['band_matches'] and
                   m['valid_works'] >= base['valid_works'] and quote_errors(c) == 0 and
                   complete(ROOT/f'{c}-controls.json')['all_passed'])
        save(ROOT/'confirmation_decision.json', {'condition': c, 'eligible_for_promotion': promote,
             'confirmation_metrics_sha256': checksum(ROOT/'confirmation_metrics.json'), 'test_data_used': False})
    print(json.dumps({c: e['metrics'] for c, e in evaluated.items()}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['freeze', 'run', 'evaluate'])
    parser.add_argument('--condition', choices=['S', 'T', 'U'], default='T')
    parser.add_argument('--scope', choices=['controls', 'tuning', 'confirmation'], default='tuning')
    args = parser.parse_args()
    if args.action == 'freeze': freeze()
    elif args.action == 'run': run(args.condition, args.scope)
    else: evaluate(args.scope)
