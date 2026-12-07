"""Freeze/run/evaluate one explicit dev-only experiment; no product integration."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import time
from types import SimpleNamespace
from uuid import uuid4

from learnloop.data.model_exports import load_dev_inputs, dev_grading_input, load_dev_targets
from learnloop.domain.contracts import OverallResult, text_hash
from learnloop.domain.validation import RunContext, validate_response, rejected, issue
from learnloop.judge_experiment import JudgePrompt, candidate_payload
from learnloop.models.metrics import score_predictions
from learnloop.providers.base import load_config
from learnloop.providers.ollama import OllamaProvider
from learnloop.providers.prompts import PromptBundle

PUBLIC = Path('reports/judge_dev_v1')
PRIVATE = Path('data/local/judge-dev-v1')
PROTOCOL = Path('docs/judge_dev_protocol.md')
SOURCES = [PROTOCOL, Path('scripts/run_judge_dev.py'), Path('src/learnloop/judge_experiment.py'),
           Path('src/learnloop/domain/validation.py'), Path('src/learnloop/providers/ollama.py')]


def write_new(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as out:
        json.dump(obj, out, ensure_ascii=False, indent=2)
        out.write('\n')


def specification():
    inputs, _, hashes = load_dev_inputs()
    prior = Path('reports/llm_quality_v2/manifest.json')
    ids = json.loads(prior.read_text())['confirmation_ids']
    assert len(ids) == len(set(ids)) == 12 and set(ids) <= inputs.keys()
    config = load_config(Path('configs/provider.toml'))
    return {'version': 'judge-dev-v1', 'ids': ids, 'dataset': 'already_seen_dev',
            'no_test_access': True, 'max_generations_per_work': 2,
            'input_hashes': hashes, 'selection_manifest_sha256': text_hash(prior.read_text()),
            'config': config.model_dump(), 'prompt': PromptBundle.load(config).metadata(),
            'pin_sha256': text_hash(Path(config.pin_path).read_text()),
            'source_hashes': {str(p): text_hash(p.read_text()) for p in SOURCES}}, inputs, config


def freeze():
    spec, _, _ = specification()
    write_new(PUBLIC / 'manifest.json', spec)
    print('Frozen 12 previously seen dev works; labels not read; no test access.', flush=True)


def one(value, config, prompts):
    start, clock = datetime.now(timezone.utc), time.monotonic()
    provider = OllamaProvider(config, prompts=prompts)
    try:
        response = provider.generate(value, deadline=time.monotonic() + config.timeout)
    finally:
        provider.close()
    elapsed = (time.monotonic() - clock) * 1000
    ctx = RunContext(str(uuid4()), 'llm', 'llm', 'inference',
                     config.model + '@' + response.metadata.get('model_digest', 'unresolved'),
                     response.metadata.get('prompt_version', config.prompt_version),
                     start, datetime.now(timezone.utc), elapsed, response.usage)
    audit = (rejected(response.raw_response, ctx, [issue(response.error_code)], 'ollama_chat_v1')
             if response.error_code else validate_response(value, response.raw_response or '', ctx))
    return {'run_id': ctx.run_id, 'raw_response': response.raw_response,
            'wire_response': response.wire_response, 'provider_metadata': response.metadata,
            'usage': response.usage.model_dump(), 'request_sent': response.request_sent,
            'error_code': response.error_code, 'elapsed_ms': elapsed,
            'outcome': audit.outcome.model_dump(mode='json'),
            'started_at': start.isoformat(), 'completed_at': ctx.completed_at.isoformat()}


def run():
    spec, rows, config = specification()
    if spec != json.loads((PUBLIC / 'manifest.json').read_text()):
        raise ValueError('Frozen experiment drift; do not silently regenerate')
    # Refuse reruns; all private outputs remain immutable.
    write_new(PRIVATE / 'started.json', {'at': datetime.now(timezone.utc).isoformat(),
              'manifest_sha256': text_hash((PUBLIC / 'manifest.json').read_text())})
    prompt = PromptBundle.load(config)
    for sid in spec['ids']:
        value = dev_grading_input(rows[sid], 'judge-dev-v1-' + sid)
        write_new(PRIVATE / f'{sid}.input.json', value.model_dump(mode='json'))
        direct = one(value, config, prompt)
        write_new(PRIVATE / f'{sid}.direct.json', direct)
        accepted = direct['outcome']['accepted_result']
        if accepted:
            candidate = OverallResult.model_validate(accepted)
            judged = one(value, config, JudgePrompt(prompt, candidate))
            judged['candidate_run_id'] = direct['run_id']
            judged['candidate_sha256'] = text_hash(json.dumps(candidate_payload(candidate), sort_keys=True))
        else:
            judged = {'skipped': 'direct_response_rejected', 'elapsed_ms': 0,
                      'usage': {'input_tokens': None, 'output_tokens': None, 'model_fee_usd': None},
                      'request_sent': False, 'outcome': {'accepted_result': None,
                      'validation_status': 'rejected', 'issues': [{'code': 'direct_response_rejected'}]}}
        write_new(PRIVATE / f'{sid}.judge.json', judged)
        print(json.dumps({'id': sid, 'direct': direct['outcome']['validation_status'],
                          'judge': judged['outcome']['validation_status'],
                          'seconds': round((direct['elapsed_ms'] + judged['elapsed_ms']) / 1000, 1)}), flush=True)
    write_new(PRIVATE / 'complete.json', {'ids': spec['ids'], 'targets_read': False})


def evaluate():
    spec, rows, _ = specification()
    if spec != json.loads((PUBLIC / 'manifest.json').read_text()):
        raise ValueError('Frozen experiment drift')
    assert json.loads((PRIVATE / 'complete.json').read_text())['ids'] == spec['ids']
    outputs = {mode: [json.loads((PRIVATE / f'{sid}.{mode}.json').read_text()) for sid in spec['ids']]
               for mode in ('direct', 'judge')}
    # Labels deliberately unavailable to either model stage.
    targets, target_hashes = load_dev_targets()
    results, summaries = {}, {}
    for mode, records in outputs.items():
        preds = []
        for r in records:
            a = r['outcome']['accepted_result']
            preds.append(SimpleNamespace(status='ok' if a and a['grade_band'] else 'needs_manual_review',
                         grade_band=a['grade_band'] if a else None,
                         scores={c['criterion']: c['score'] for c in a['criteria'] if c['score'] is not None} if a else {}))
        results[mode] = preds
        summaries[mode] = score_predictions([(rows[sid].input, targets[sid]) for sid in spec['ids']], preds)
        summaries[mode]['stage_median_seconds'] = statistics.median(r['elapsed_ms'] / 1000 for r in records)
        summaries[mode]['generation_requests'] = sum(r['request_sent'] for r in records)
        summaries[mode]['raw_quote_errors'] = sum(i['code'] == 'quote_not_in_essay' for r in records for i in r['outcome']['issues'])
        summaries[mode]['issue_codes'] = sorted({i['code'] for r in records for i in r['outcome']['issues']})
        summaries[mode]['model_fee_usd'] = None
        summaries[mode]['tokens'] = {field: sum(r['usage'][field] for r in records) if all(r['usage'][field] is not None for r in records) else None
                                   for field in ('input_tokens', 'output_tokens')}
    pairs = [{'submission_id': sid, 'archive': targets[sid].grade_band,
              'direct': a.grade_band, 'judge': b.grade_band,
              'direct_matches': a.grade_band == targets[sid].grade_band,
              'judge_matches': b.grade_band == targets[sid].grade_band}
             for sid, a, b in zip(spec['ids'], results['direct'], results['judge'], strict=True)]
    write_new(PRIVATE / 'paired_reference_comparison.json', pairs)
    improvements = sum(not p['direct_matches'] and p['judge_matches'] for p in pairs)
    regressions = sum(p['direct_matches'] and not p['judge_matches'] for p in pairs)
    signal = (improvements - regressions >= 2 and summaries['judge']['valid_works'] >= summaries['direct']['valid_works']
              and summaries['judge']['raw_quote_errors'] <= summaries['direct']['raw_quote_errors'])
    output = {'dataset': '12 previously seen dev works, NOT held-out test', 'no_test_access': True,
              'same_model_judge': True, 'human_gold_reviewers': 0, 'target_hashes': target_hashes,
              'conditions': summaries, 'paired_improvements': improvements, 'paired_regressions': regressions,
              'promising_signal_gate': signal, 'promoted': False,
              'two_stage_median_seconds': statistics.median((a['elapsed_ms'] + b['elapsed_ms'])/1000 for a,b in zip(outputs['direct'], outputs['judge'], strict=True)),
              'manifest_sha256': text_hash((PUBLIC / 'manifest.json').read_text()),
              'prediction_hashes': {p.name: text_hash(p.read_text()) for p in PRIVATE.glob('*.json') if p.name.endswith(('.direct.json', '.judge.json'))}}
    write_new(PUBLIC / 'results.json', output)
    # Blind human package: original data only, no candidate/archived scores.
    folder = PRIVATE / 'blind-human-review'; folder.mkdir()
    for sid in spec['ids']:
        (folder / f'{sid}.input.json').write_bytes((PRIVATE / f'{sid}.input.json').read_bytes())
    for reviewer in ('R1', 'R2'):
        with (folder / f'{reviewer}.csv').open('x') as out:
            writer = csv.writer(out)
            writer.writerow(['submission_id','criterion','reviewer','score_1_to_4','reason','reviewed_full_text','adjudication_pending'])
            for sid in spec['ids']:
                for c in rows[sid].input.rubric:
                    writer.writerow([sid, c.criterion, reviewer, '', '', '', 'true'])
    print(json.dumps(output, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['freeze','run','evaluate'])
    globals()[p.parse_args().action]()
