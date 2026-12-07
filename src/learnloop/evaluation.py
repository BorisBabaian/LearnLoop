"""`python -m learnloop evaluate`: registered, resumable campaigns on the shared GradingService.

Order of operations (each enforced in code):
1. Preflight builds a campaign spec from manifests, model/prompt/config hashes, code and
   runtime versions. A dry run stops here and writes nothing; no inputs or targets are read.
2. The spec is frozen (never overwritten). Resume requires an identical spec.
3. Inputs only (strict GradingInput, no labels) go to GradingService.start for every
   registered mode x selected work, sequentially. Each outcome is appended once; resume
   reuses the original persisted run (same request_id), never regenerating a result.
4. Targets are read only after every outcome exists, then metrics are computed with the
   shared score accounting. Failures stay in N. Reports are never overwritten.
The held-out test set is refused by the dataset layer.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
import csv
import json
import math
from pathlib import Path
import statistics
import subprocess
from types import SimpleNamespace

from learnloop import __version__
from learnloop.data import evaluation_sets as sets
from learnloop.data.prepared import sha256
from learnloop.domain.contracts import GradingInput, ModelResponse, text_hash
from learnloop.domain.runs import DISAGREEMENT_POLICY, RunRequest, TERMINAL
from learnloop.domain.validation import strict_json
from learnloop.models.artifacts import DEFAULT_MODEL_ID
from learnloop.models.metrics import score_predictions
from learnloop.runtime_pack import ROOT

THRESHOLD = 0.66
MODES = ('local_ml', 'llm', 'hybrid')
PROVIDER_MAX_ATTEMPTS = 2  # Fixed in ProviderRunner; recorded, not configurable here.
SPEC_VERSION = 'evaluation-campaign-v1'
VOLATILE = ('created_at', 'provider_server')


class CampaignError(Exception):
    """Refusal before or during generation; nothing inconsistent is written."""


class CampaignIncomplete(Exception):
    """Generation stopped early; resume with --resume. Targets were not read."""


@dataclass
class Campaign:
    name: str
    dataset: str
    modes: list[str]
    fixture_dir: Path | None = None
    ids_file: Path | None = None
    limit: int | None = None
    work_dir: Path | None = None
    report_dir: Path | None = None
    model_id: str = DEFAULT_MODEL_ID
    provider_config: Path = field(default_factory=lambda: ROOT / 'configs/provider.toml')
    run_timeout_seconds: float = 100.0
    allow_unavailable_provider: bool = False
    test_registration: Path | None = None

    def __post_init__(self):
        if not self.name or not all(ch.isalnum() or ch in '-_.' for ch in self.name):
            raise CampaignError('Campaign name may contain letters, digits, "-", "_" and "." only.')
        if not self.modes or len(set(self.modes)) != len(self.modes) or not set(self.modes) <= set(MODES):
            raise CampaignError(f'Modes must be unique values from {", ".join(MODES)}.')
        self.modes = [m for m in MODES if m in self.modes]  # Registered, canonical order.
        self.work_dir = Path(self.work_dir or ROOT / 'data/local/evaluation/campaigns' / self.name)
        self.report_dir = Path(self.report_dir or ROOT / 'reports/evaluation' / self.name)


# ---------------------------------------------------------------- preflight / spec

def _file_hash(path: Path) -> str | None:
    return sha256(path.read_bytes()) if path.is_file() else None


def _git():
    def run(*args):
        try:
            result = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, timeout=10)
            return result.stdout.strip() if result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            return None
    status = run('status', '--porcelain')
    return {'commit': run('rev-parse', 'HEAD'), 'dirty': bool(status) if status is not None else None}


def _source_tree_hash() -> str:
    digests = [f'{p.relative_to(ROOT)}:{sha256(p.read_bytes())}' for p in sorted((ROOT / 'src/learnloop').rglob('*.py'))]
    return text_hash('\n'.join(digests))


def _local_model_spec(model_id: str) -> dict:
    from learnloop.runtime_pack import model_status
    from learnloop.models.artifacts import DEFAULT_ROOT
    status = model_status(model_id)
    if not status['ready']:
        raise CampaignError(f'local model not ready: {status["message"]}')
    metadata = json.loads((DEFAULT_ROOT / model_id / 'metadata.json').read_text())
    return {'model_id': model_id, 'registry_sha256': _file_hash(DEFAULT_ROOT / 'registry.json'),
            'metadata_sha256': _file_hash(DEFAULT_ROOT / model_id / 'metadata.json'),
            'selected_sha256': metadata['model_sha256']['selected'], 'runtime_versions': metadata['runtime_versions'],
            'selected_config': metadata.get('selected'),
            'dev_used_for_training': (metadata.get('config', {}).get('version') == 'baseline-policy-3'
                                      or 'dev' in metadata.get('training_splits', [])),
            'training_data_note': metadata.get('provenance', {}).get('note')}


def _provider_spec(path: Path, allow_unavailable: bool, diagnose=None) -> dict:
    from learnloop.providers.base import load_config
    config = load_config(path)
    if config.provider == 'disabled':
        raise CampaignError('LLM/hybrid modes are registered but the provider is disabled in the config.')
    pin = ROOT / config.pin_path
    pin_data = json.loads(pin.read_text()) if pin.is_file() else {}
    if not pin_data.get('model_digest'):
        raise CampaignError(f'Provider model pin missing: {config.pin_path} (a mutable tag is not a version).')
    if diagnose is None:
        from learnloop.providers.diagnostics import diagnose
    report = diagnose(config)
    server = {'reachable': report.get('server_version') is not None, 'server_version': report.get('server_version'),
              'error': report.get('server_error'),
              'pinned_digest_installed': any((m or {}).get('digest') == pin_data['model_digest']
                                             for m in report.get('installed_models') or [])}
    if not (server['reachable'] and server['pinned_digest_installed']) and not allow_unavailable:
        raise CampaignError('the local LLM server or the pinned model is unavailable '
                            f'(error: {server["error"]}). Start Ollama (python scripts/ollama_local.py serve) or pass '
                            '--allow-unavailable-provider to register a run whose LLM attempts will fail and be counted.')
    return {'config_path': str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
            'config_sha256': _file_hash(path), 'config': config.model_dump(),
            'l1_sha256': _file_hash(ROOT / config.l1_path), 'l2_sha256': _file_hash(ROOT / config.l2_path),
            'pin_sha256': _file_hash(pin), 'model_digest': pin_data['model_digest'],
            'quantization': pin_data.get('quantization'), 'pinned_server_version': pin_data.get('server_version'),
            'allow_unavailable_provider': allow_unavailable}, server


def registration_for(c: Campaign) -> dict | None:
    if c.dataset != 'test':
        return None
    registration = sets.load_registration(c.test_registration)
    entry = registration['campaigns'].get(c.name)
    if entry is None or c.modes != [registration['mode']] or c.model_id != entry['model_id']:
        raise CampaignError('Campaign name, mode and model must match the test registration exactly.')
    return registration


def build_spec(c: Campaign, *, diagnose=None) -> dict:
    registration = registration_for(c)
    sets.refuse_unregistered(c.dataset, registration)
    selected = None
    if c.ids_file is not None:
        selected = [line.strip() for line in Path(c.ids_file).read_text().splitlines() if line.strip()]
    dataset = sets.describe(c.dataset, fixture_dir=c.fixture_dir, selected=selected, limit=c.limit, registration=registration)
    from learnloop.models.artifacts import runtime_versions
    spec = {'spec_version': SPEC_VERSION, 'campaign': c.name, 'created_at': datetime.now(timezone.utc).isoformat(),
            'purpose': {'dev': 'development evaluation (no test data)', 'test': 'registered single final test campaign',
                        'fixture': 'software fixture (synthetic, not a quality measurement)'}[c.dataset],
            'dataset': dataset, 'N': len(dataset['ids']), 'modes': c.modes,
            'code': {'learnloop': __version__, **_git(), 'source_tree_sha256': _source_tree_hash()},
            'runtime_versions': runtime_versions(),
            'settings': {'concurrency': 1, 'run_timeout_seconds': c.run_timeout_seconds,
                         'provider_max_attempts': PROVIDER_MAX_ATTEMPTS, 'disagreement_policy': DISAGREEMENT_POLICY,
                         'request_id': 'eval-<sha256(campaign:mode:submission_id)[:40]>'},
            'metrics': {'primary': 'C/N, N = all selected works; failures, partial and timeouts are nonmatches',
                        'threshold': THRESHOLD, 'secondary': ['C/V', 'V/N', 'criterion exact accuracy/MAE/coverage',
                        'failure taxonomy', 'latency median/p95', 'raw quote audit', 'model fee known/unknown'],
                        'hybrid': 'scored as registered hybrid including local_ml_fallback; breakdown by effective mode'},
            'local_model': _local_model_spec(c.model_id) if {'local_ml', 'hybrid'} & set(c.modes) else None,
            'provider': None, 'provider_server': None}
    if {'llm', 'hybrid'} & set(c.modes):
        spec['provider'], spec['provider_server'] = _provider_spec(c.provider_config, c.allow_unavailable_provider, diagnose)
    if c.dataset == 'dev' and (spec['local_model'] or {}).get('dev_used_for_training'):
        raise CampaignError('This local model was trained on dev. Dev cannot be scored as held-out quality '
                            'for local_ml or hybrid with this artifact. Use an untrained-on-dev artifact '
                            'or llm-only; synthetic fixtures remain available for software checks.')
    if spec['N'] == 0:
        raise CampaignError('No works selected.')
    if registration is not None:
        entry = registration['campaigns'][c.name]
        model = spec['local_model'] or {}
        if model.get('metadata_sha256') != entry['metadata_sha256'] or model.get('selected_sha256') != entry['selected_sha256']:
            raise CampaignError('Model files differ from the hashes registered before the test campaign.')
        spec['test_registration'] = {'sha256': sha256(Path(c.test_registration).read_bytes()),
                                     'registration': registration['registration'], 'role': entry['role'],
                                     'threshold': registration['threshold'], 'required_matches': registration['required_matches']}
    return spec


def comparable(spec: dict) -> dict:
    """What must not change between freeze and resume. Code identity is the source-tree hash;
    the git commit/dirty flags are informational (a docs-only commit does not block resume)."""
    result = {k: v for k, v in spec.items() if k not in VOLATILE}
    result['code'] = {k: v for k, v in spec['code'].items() if k not in ('commit', 'dirty')}
    return result


# ---------------------------------------------------------------- generation

def request_id(campaign: str, mode: str, submission_id: str) -> str:
    return 'eval-' + text_hash(f'{campaign}:{mode}:{submission_id}')[:40]


def _read_outcomes(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    keys = [(r['mode'], r['submission_id']) for r in rows]
    if len(set(keys)) != len(keys):
        raise CampaignError('Outcome log has duplicate records; refusing to continue.')
    return rows


def quote_audit(raw: str | None, text: str) -> dict:
    """Raw attempt provenance (not semantic support). Mirrors scripts/audit_llm_quotes.py."""
    if raw is None:  # Transport failure: nothing was generated, so nothing can be audited.
        return {'response': False, 'parsed': False, 'quotes': 0, 'nonverbatim': 0}
    try:
        parsed = ModelResponse.model_validate(strict_json(raw))
    except (ValueError, TypeError):
        return {'response': True, 'parsed': False, 'quotes': 0, 'nonverbatim': 0}
    quotes = [q for criterion in parsed.criteria for q in criterion.evidence]
    return {'response': True, 'parsed': True, 'quotes': len(quotes), 'nonverbatim': sum(q not in text for q in quotes)}


def _attempts(db, run_id: str, text: str) -> list[dict]:
    rows = db.execute('''SELECT v.run_id, v.raw_response, v.issues_json, v.accepted_result_json IS NOT NULL AS accepted,
                                v.run_context_json, p.attempt_number, p.request_sent, p.usage_json, p.error_code
                         FROM validation_runs v LEFT JOIN provider_attempts p ON p.run_id = v.run_id
                         WHERE v.parent_run_id = ? ORDER BY v.rowid''', (run_id,)).fetchall()
    attempts = []
    for row in rows:
        context = json.loads(row['run_context_json']) if row['run_context_json'] else {}
        component = context.get('effective_mode')
        usage = json.loads(row['usage_json']) if row['usage_json'] else context.get('usage') or {}
        item = {'component': component, 'attempt_number': row['attempt_number'], 'accepted': bool(row['accepted']),
                'request_sent': None if row['request_sent'] is None else bool(row['request_sent']),
                'error_code': row['error_code'], 'issue_codes': sorted({i['code'] for i in json.loads(row['issues_json'])}),
                'usage': usage, 'latency_ms': context.get('response_latency_ms'),
                'model_version': context.get('model_version'), 'prompt_version': context.get('prompt_version')}
        if component == 'llm':
            item['quote_audit'] = quote_audit(row['raw_response'], text)  # Raw text stays in the private DB.
        attempts.append(item)
    return attempts


def _ms(start: str | None, end: str | None) -> float | None:
    if not start or not end:
        return None
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds() * 1000


def outcome_record(campaign: str, mode: str, value: GradingInput, run, db) -> dict:
    primary = None
    if run.primary is not None:
        scores = {c.criterion: c.score for c in run.primary.criteria if c.score is not None}
        primary = {'grade_band': run.primary.grade_band, 'scores': scores,
                   'abstained': sorted(c.criterion for c in run.primary.criteria if c.score is None),
                   'complete': run.primary.grade_band is not None and len(scores) == len(value.criteria),
                   'source_versions': run.primary.source_versions.model_dump(mode='json')}
    parts = sum(len(c.valid_parts) for m, c in run.components.items() if run.primary is None)
    return {'campaign': campaign, 'mode': mode, 'submission_id': value.submission_id, 'run_id': run.run_id,
            'request_id': run.request_id, 'requested_mode': run.requested_mode, 'effective_mode': run.effective_mode,
            'state': run.state, 'warnings': run.warnings, 'disagreement': run.disagreement, 'primary': primary,
            'valid_parts_without_primary': parts, 'created_at': run.created_at, 'started_at': run.started_at,
            'completed_at': run.completed_at, 'latency_ms': _ms(run.created_at, run.completed_at),
            'attempts': _attempts(db, run.run_id, value.text), 'recorded_at': datetime.now(timezone.utc).isoformat()}


def make_service(c: Campaign):
    from learnloop.grading_service import GradingService
    from learnloop.providers.base import load_config
    from learnloop.providers.runner import ProviderRunner, make_provider
    from learnloop.reviews import ReviewStore
    store = ReviewStore(c.work_dir / 'runs.sqlite3')  # Private: raw attempts and texts stay local.
    store.initialize()
    service = GradingService(c.model_id)
    if {'local_ml', 'hybrid'} & set(c.modes):
        service.load()
    def provider_factory():
        config = load_config(c.provider_config)
        return ProviderRunner(make_provider(config), config)
    service.bind(store, provider_factory=provider_factory, run_timeout_seconds=c.run_timeout_seconds)
    return service, store


def generate(c: Campaign, spec: dict, inputs: dict, *, service=None, store=None, progress=print) -> list[dict]:
    path = c.work_dir / 'outcomes.jsonl'
    done = {(r['mode'], r['submission_id']) for r in _read_outcomes(path)}
    ids = spec['dataset']['ids']
    owned = service is None
    if owned:
        service, store = make_service(c)
    try:
        total, count = len(ids) * len(c.modes), len(done)
        with path.open('a') as log:
            for mode in c.modes:
                for sid in ids:
                    if (mode, sid) in done:
                        continue
                    value = GradingInput.model_validate(inputs[sid].model_dump() | {'request_id': request_id(c.name, mode, sid)})
                    run = service.start(RunRequest(input=value, requested_mode=mode))
                    if run.state not in TERMINAL:
                        run = service.wait(run.run_id)
                    with store.connect() as db:
                        record = outcome_record(c.name, mode, value, run, db)
                    log.write(json.dumps(record, ensure_ascii=False) + '\n'); log.flush()
                    count += 1
                    progress(f'[{count}/{total}] {mode} {sid}: {run.effective_mode} / {run.state}')
    finally:
        if owned:
            service.close()
    return _read_outcomes(path)


# ---------------------------------------------------------------- scoring

def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]  # Nearest-rank.


def failure_reason(row: dict) -> str | None:
    primary = row['primary']
    if primary and primary['complete']:
        return None
    if primary:
        return 'partial_primary:abstained=' + ','.join(primary['abstained'])
    detail = row['warnings'][0] if row['warnings'] else row['state']
    codes = sorted({a['error_code'] for a in row['attempts'] if a['component'] == 'llm' and a['error_code']})
    return f"{row['effective_mode'] or 'unfinished'}:{detail}" + (f":{'+'.join(codes)}" if codes else '')


def mode_metrics(mode: str, rows: list[dict], targets: dict) -> dict:
    n = len(rows)
    predictions, pairs = [], []
    for row in rows:
        primary = row['primary']
        reason = failure_reason(row)
        predictions.append(SimpleNamespace(status='ok' if reason is None else reason,
                                           grade_band=primary['grade_band'] if primary else None,
                                           scores=primary['scores'] if primary else {}))
        pairs.append((None, targets[row['submission_id']]))
    shared = score_predictions(pairs, predictions)  # The single score accounting used by training.
    c, v = shared['band_matches'], shared['valid_works']
    required = math.ceil(THRESHOLD * n)
    by_effective = Counter()
    matches_by_effective = Counter()
    for row, prediction in zip(rows, predictions):
        by_effective[row['effective_mode']] += 1
        matches_by_effective[row['effective_mode']] += (prediction.status == 'ok' and
                                                        prediction.grade_band == targets[row['submission_id']].grade_band)
    latencies = [r['latency_ms'] for r in rows if r['latency_ms'] is not None]
    attempts = [a for r in rows for a in r['attempts'] if a['component'] == 'llm']
    fees = [a['usage'].get('model_fee_usd') for a in attempts]
    known = [f for f in fees if f is not None]
    tokens = {}
    for name in ('input_tokens', 'output_tokens'):
        values = [a['usage'].get(name) for a in attempts if a.get('request_sent')]
        tokens[name] = sum(values) if values and all(x is not None for x in values) else (0 if not values else None)
    audit = None
    if mode != 'local_ml':
        audited = [a for a in attempts if 'quote_audit' in a]
        bad_works = {r['submission_id'] for r in rows for a in r['attempts'] if a.get('quote_audit', {}).get('nonverbatim')}
        producing = sum(a['quote_audit']['quotes'] > 0 for a in audited)
        audit = {'llm_attempts_audited': len(audited),
                 'attempts_without_response': sum(not a['quote_audit'].get('response', True) for a in audited),
                 'unparseable_or_invalid_schema_attempts': sum(a['quote_audit'].get('response', True) and not a['quote_audit']['parsed'] for a in audited),
                 'evidence_producing_attempts': producing,
                 'quote_strings': sum(a['quote_audit']['quotes'] for a in audited),
                 'nonverbatim_quotes': sum(a['quote_audit']['nonverbatim'] for a in audited),
                 'attempts_with_nonverbatim_quotes': sum(a['quote_audit']['nonverbatim'] > 0 for a in audited),
                 'works_with_nonverbatim_quotes': len(bad_works), 'works': n,
                 # Not evaluable (null) when no attempt produced any quote.
                 'zero_fabrication_gate': (sum(a['quote_audit']['nonverbatim'] for a in audited) == 0) if producing else None,
                 'note': 'Exact raw-substring provenance only; it does not show the quote supports the score.'}
    return {'mode': mode, 'N': n, 'V': v, 'C': c,
            'primary_agreement_C_over_N': c / n if n else None,
            'valid_only_agreement_C_over_V': c / v if v else None,
            'coverage_V_over_N': v / n if n else None,
            'gate': {'threshold': THRESHOLD, 'required_matches': required, 'achieved': c >= required},
            'effective_modes': dict(sorted((str(k), x) for k, x in by_effective.items())),
            'matches_by_effective_mode': dict(sorted((str(k), x) for k, x in matches_by_effective.items())),
            'states': dict(sorted(Counter(r['state'] for r in rows).items())),
            'failure_taxonomy': dict(sorted(shared['failure_reasons'].items())),
            'valid_parts_without_primary': sum(r['valid_parts_without_primary'] for r in rows),
            'criteria': shared['criteria'], 'criterion_accuracy_all': shared['criterion_accuracy_all'],
            'criterion_opportunities': shared['criterion_opportunities'],
            'latency_ms_all_outcomes': {'n': len(latencies), 'median': statistics.median(latencies) if latencies else None,
                                        'p95_nearest_rank': _percentile(latencies, 0.95)},
            'llm_attempts': {'total': len(attempts), 'retries': sum((a['attempt_number'] or 1) > 1 for a in attempts),
                             'without_accepted_result': sum(not a['accepted'] for a in attempts),
                             'error_codes': dict(sorted(Counter(a['error_code'] for a in attempts if a['error_code']).items()))},
            'tokens_sent_attempts': tokens,
            'model_fee_usd': {'applicable': bool(fees), 'attempts': len(fees), 'known_attempts': len(known),
                              'unknown_attempts': len(fees) - len(known),
                              'known_subtotal': sum(known) if known else None,
                              'total': sum(known) if fees and len(known) == len(fees) else None,
                              'per_work': sum(known) / n if fees and len(known) == len(fees) and n else None,
                              'note': 'External model fee only, failed/retried attempts included; null = unknown or not '
                                      'applicable (no provider attempt), never zero. Local compute, hosting and teacher time are separate.'},
            'evidence_audit': audit if audit is not None else 'not_applicable_local_ml'}


def fee_text(fee: dict) -> str:
    if not fee['applicable']:
        return 'not applicable (no external-model attempts)'
    total = 'unknown' if fee['total'] is None else f"${fee['total']:.4f}"
    return f"{total}; known {fee['known_attempts']} / unknown {fee['unknown_attempts']} of {fee['attempts']} attempts (unknown is never zero)"


def _pct(x):
    return 'n/a' if x is None else f'{100 * x:.1f}%'


def write_reports(c: Campaign, spec: dict, outcomes: list[dict], targets: dict, target_hashes: dict) -> dict:
    by_mode = {mode: [r for r in outcomes if r['mode'] == mode] for mode in c.modes}
    order = {sid: i for i, sid in enumerate(spec['dataset']['ids'])}
    for rows in by_mode.values():
        rows.sort(key=lambda r: order[r['submission_id']])
    result = {'campaign': c.name, 'spec_sha256': text_hash(json.dumps(comparable(spec), sort_keys=True)),
              'dataset': spec['dataset']['dataset'], 'dataset_name': spec['dataset']['name'], 'N': spec['N'],
              'test_data_used': spec['dataset']['dataset'] == 'test', 'test_registration': spec.get('test_registration'),
              'targets_read_after_all_predictions': True, 'target_hashes': target_hashes,
              'outcomes_sha256': _file_hash(c.work_dir / 'outcomes.jsonl'),
              'scored_at': datetime.now(timezone.utc).isoformat(),
              'modes': {mode: mode_metrics(mode, rows, targets) for mode, rows in by_mode.items()}}
    c.report_dir.mkdir(parents=True, exist_ok=True)
    with (c.report_dir / 'metrics.json').open('x') as handle:
        json.dump(result, handle, indent=2, ensure_ascii=False); handle.write('\n')
    with (c.report_dir / 'campaign_spec.json').open('x') as handle:
        json.dump(spec, handle, indent=2, ensure_ascii=False); handle.write('\n')
    with (c.report_dir / 'metrics.csv').open('x', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['mode', 'N', 'V', 'C', 'C_over_N', 'C_over_V', 'V_over_N', 'threshold', 'required_matches',
                         'gate_achieved', 'latency_median_ms', 'latency_p95_ms', 'llm_attempts', 'fee_total_usd'])
        for m in result['modes'].values():
            writer.writerow([m['mode'], m['N'], m['V'], m['C'], m['primary_agreement_C_over_N'], m['valid_only_agreement_C_over_V'],
                             m['coverage_V_over_N'], THRESHOLD, m['gate']['required_matches'], m['gate']['achieved'],
                             m['latency_ms_all_outcomes']['median'], m['latency_ms_all_outcomes']['p95_nearest_rank'],
                             m['llm_attempts']['total'], m['model_fee_usd']['total']])
    # Per-work rows with archive targets stay in the private, git-ignored work directory.
    with (c.work_dir / 'scored_outcomes.csv').open('x', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['mode', 'submission_id', 'effective_mode', 'state', 'predicted_band', 'target_band', 'match', 'failure_reason', 'latency_ms'])
        for mode, rows in by_mode.items():
            for r in rows:
                target = targets[r['submission_id']].grade_band
                predicted = r['primary']['grade_band'] if r['primary'] else None
                reason = failure_reason(r)
                writer.writerow([mode, r['submission_id'], r['effective_mode'], r['state'], predicted, target,
                                 reason is None and predicted == target, reason or '', r['latency_ms']])
    (c.report_dir / 'report.md').write_text(render_report(spec, result))
    return result


def render_report(spec: dict, result: dict) -> str:
    kind = {'fixture': 'Synthetic software fixture — these numbers are NOT a model-quality measurement.',
            'dev': 'Development data (dev of split-v1). Dev was used during development; this is NOT a held-out test result.',
            'test': 'FROZEN HELD-OUT TEST (split-v1), single pre-registered campaign '
                    f"({spec.get('test_registration', {}).get('role', '?')} model). No tuning on these results."}[spec['dataset']['dataset']]
    lines = [f"# Evaluation campaign `{result['campaign']}`", '', f'**{kind}**', '',
             f"Dataset: {result['dataset_name']} · N = {result['N']} selected works · modes: {', '.join(spec['modes'])}",
             f"Code: {spec['code']['commit'] or 'unknown'}{' (dirty tree)' if spec['code']['dirty'] else ''} · "
             f"spec sha256 {result['spec_sha256'][:16]}… · test data used: {'YES (registered)' if result['test_data_used'] else 'no'}", '',
             '| Mode | C/N (primary) | C/V | V/N | Gate ≥66% | Latency median / p95 (n) |', '|---|---|---|---|---|---|']
    for m in result['modes'].values():
        lat = m['latency_ms_all_outcomes']
        med = 'n/a' if lat['median'] is None else f"{lat['median']:.0f} ms"
        p95 = 'n/a' if lat['p95_nearest_rank'] is None else f"{lat['p95_nearest_rank']:.0f} ms"
        lines.append(f"| {m['mode']} | {m['C']}/{m['N']} = {_pct(m['primary_agreement_C_over_N'])} | "
                     f"{m['C']}/{m['V']} = {_pct(m['valid_only_agreement_C_over_V'])} | {m['V']}/{m['N']} | "
                     f"{'achieved' if m['gate']['achieved'] else 'not achieved'} (needs {m['gate']['required_matches']}) | "
                     f"{med} / {p95} ({lat['n']}) |")
    for m in result['modes'].values():
        lines += ['', f"## {m['mode']}", '',
                  f"- Effective modes: {json.dumps(m['effective_modes'])}; matches by effective mode: {json.dumps(m['matches_by_effective_mode'])}",
                  f"- Failure taxonomy (counted as nonmatches): {json.dumps(m['failure_taxonomy']) if m['failure_taxonomy'] else 'none'}",
                  f"- LLM attempts: {json.dumps(m['llm_attempts'])}",
                  f"- Model fee: {fee_text(m['model_fee_usd'])}",
                  f"- Evidence audit: {json.dumps(m['evidence_audit']) if isinstance(m['evidence_audit'], dict) else 'N/A for local_ml (no quotes)'}",
                  '', '| Criterion | exact accuracy (all opportunities) | coverage | MAE (valid pairs) | valid pairs / opportunities |',
                  '|---|---|---|---|---|']
        for name, x in m['criteria'].items():
            mae = 'n/a' if x['mae_valid'] is None else f"{x['mae_valid']:.2f}"
            lines.append(f"| {name} | {_pct(x['accuracy_all'])} | {_pct(x['coverage'])} | {mae} | {x['valid_pairs']}/{x['opportunities']} |")
    lines += ['', '## Caveats', '',
              '- Primary metric C/N keeps every failure, abstention, partial answer and timeout in N.',
              '- Modes are reported separately; hybrid includes its explicit local_ml_fallback outcomes (see breakdown).',
              '- Teacher-edited grades are never used as predictions. Targets (archive labels on dev, authored labels on '
              'fixtures) were read only after all outcomes existed.',
              '- Exact quotes are provenance, not semantic support; a human audit is separate.',
              '- Per-work rows with archive targets remain in the private campaign work directory, not in this report.', '']
    return '\n'.join(lines)


# ---------------------------------------------------------------- orchestration

def run(c: Campaign, *, dry_run=False, resume=False, service=None, store=None, diagnose=None, progress=print) -> dict:
    spec = build_spec(c, diagnose=diagnose)
    if dry_run:
        return {'dry_run': True, 'spec': spec, 'writes': 'none', 'inputs_read': False, 'targets_read': False}
    if (c.report_dir / 'metrics.json').exists():
        raise CampaignError(f'Campaign {c.name} is already scored; reports are never overwritten.')
    # Inputs only (no target file is opened); verified before anything is frozen or written.
    registration = registration_for(c)
    inputs = sets.load_inputs(c.dataset, spec['dataset']['ids'], fixture_dir=c.fixture_dir, registration=registration)
    spec_path = c.work_dir / 'campaign_spec.json'
    if spec_path.exists():
        if not resume:
            raise CampaignError(f'Campaign {c.name} already exists; pass --resume to continue it or choose a new name.')
        frozen = json.loads(spec_path.read_text())
        if comparable(frozen) != comparable(spec):
            drift = sorted(k for k in comparable(spec) if comparable(frozen).get(k) != comparable(spec).get(k))
            raise CampaignError(f'Frozen spec differs from the current setup ({", ".join(drift)}); refusing to resume. '
                                'Start a new campaign name for a changed configuration.')
        spec = frozen
    else:
        if resume:
            raise CampaignError(f'Nothing to resume: campaign {c.name} has no frozen spec.')
        c.work_dir.mkdir(parents=True, exist_ok=True)
        with spec_path.open('x') as handle:  # Frozen before the first generation.
            json.dump(spec, handle, indent=2, ensure_ascii=False); handle.write('\n')
    outcomes = generate(c, spec, inputs, service=service, store=store, progress=progress)
    expected = {(m, sid) for m in spec['modes'] for sid in spec['dataset']['ids']}
    observed = {(r['mode'], r['submission_id']) for r in outcomes}
    if observed != expected:
        raise CampaignIncomplete(f'{len(observed & expected)}/{len(expected)} outcomes recorded; targets not read. '
                                 'Continue with --resume.')
    targets, target_hashes = sets.load_targets(c.dataset, spec['dataset']['ids'], fixture_dir=c.fixture_dir,
                                               registration=registration)
    return write_reports(c, spec, outcomes, targets, target_hashes)
