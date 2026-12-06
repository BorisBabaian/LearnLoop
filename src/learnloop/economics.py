"""Economics model and shared numbers registry (P10).

Inputs: configs/economics_v1.json (sourced facts, pitch estimates, dated official prices and
explicit assumptions) plus MEASURED values read from committed reports. Every total is
computed here; nothing is typed in by hand. Unknown stays None, never zero.

Run: python -m learnloop economics  ->  reports/economics/
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from pathlib import Path
from statistics import mean, median

HOURS_PER_MONTH = 730
MODES = ('no_ai', 'local_ml_assist', 'local_llm_hybrid', 'hosted_claude-haiku-5-5', 'hosted_claude-sonnet-5-5')
MODE_LABEL = {
    'no_ai': 'Manual only (no AI)',
    'local_ml_assist': 'Human review + local ML suggestions',
    'local_llm_hybrid': 'Human review + local LLM (Qwen2.5-7B) + ML',
    'hosted_claude-haiku-5-5': 'Human review + hosted API (Claude Haiku 5.5 price scenario)',
    'hosted_claude-sonnet-5-5': 'Human review + hosted API (Claude Sonnet 5.5 price scenario)',
}
PROVENANCE = {'measured', 'source_fact', 'pitch_estimate', 'official_price', 'assumption', 'target', 'derived', 'simulated', 'pending'}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _range(p):
    """(low, high) of a parameter that is either a single value or a low/high range."""
    return (p['value'], p['value']) if 'value' in p else (p['low'], p['high'])


def measured(root: Path, sources: dict) -> dict:
    """Measured operational values; every figure keeps its source file."""
    s_conf = json.loads((root / sources['llm_active_prompt_operational']).read_text())
    usage = [r for r in _walk(s_conf) if isinstance(r, dict) and r.get('input_tokens') is not None and 'output_tokens' in r]
    ins, outs = [u['input_tokens'] for u in usage], [u['output_tokens'] for u in usage if u['output_tokens'] is not None]
    s_ops = json.loads((root / sources['llm_active_prompt_tuning']).read_text())['conditions']['S']
    ops, metrics = s_ops['operational'], s_ops['metrics']
    local = json.loads((root / sources['local_ml_test_metrics']).read_text())['modes']['local_ml']
    return {
        'llm_attempt_usage_n': len(usage),
        'llm_input_tokens_mean': mean(ins), 'llm_input_tokens_median': median(ins), 'llm_input_tokens_max': max(ins),
        'llm_output_tokens_mean': mean(outs), 'llm_output_tokens_median': median(outs), 'llm_output_tokens_max': max(outs),
        'llm_works': ops['works'], 'llm_generation_attempts': ops['generation_attempts'],
        'llm_attempts_per_work': ops['generation_attempts'] / ops['works'],
        'llm_median_latency_s_accepted': ops['median_latency_ms_accepted'] / 1000,
        'llm_model_fee_usd': ops.get('model_fee_usd'),
        'llm_band_matches': metrics['band_matches'], 'llm_works_scored': metrics['works'],
        'llm_verified_quotes': ops.get('verified_quotes'), 'llm_raw_quote_errors': ops.get('raw_quote_errors'),
        'local_ml_median_latency_s': local['latency_ms_all_outcomes']['median'] / 1000,
        'local_ml_model_fee': local['model_fee_usd']['total'],
        'sources': {k: sources[k] for k in ('llm_active_prompt_operational', 'llm_active_prompt_tuning', 'local_ml_test_metrics')},
    }


def _walk(value):
    yield value
    if isinstance(value, dict):
        for v in value.values(): yield from _walk(v)
    elif isinstance(value, list):
        for v in value: yield from _walk(v)


def monthly_costs(mode: str, P: dict, M: dict, *, volume_mult=1, price_mult=1, bound='low') -> dict:
    """One month of INCREMENTAL running cost for a mode. Instructor pay is unchanged and excluded."""
    i = 0 if bound == 'low' else 1
    V = P['volume_essays_per_month']['value'] * volume_mult
    zero = {'volume': V, 'app_hosting': 0.0, 'maintenance': 0.0, 'quality_checks': 0.0, 'hardware': 0.0,
            'electricity': 0.0, 'api_fee': 0.0, 'machines': 0, 'busy_hours': 0.0}
    if mode == 'no_ai':
        return {**zero, 'total': 0.0, 'per_essay': 0.0}
    c = dict(zero)
    c['app_hosting'] = _range(P['app_hosting_usd_per_month'])[i] * price_mult
    c['maintenance'] = _range(P['maintenance_hours_per_month'])[i] * P['maintenance_rate_usd_per_hour']['value']
    # Quality checks are a fixed monthly sample, not proportional to volume (assumption kept explicit).
    c['quality_checks'] = _range(P['quality_checks_per_month'])[i] * P['quality_check_usd_each']['value']
    kw, kwh_price = P['machine_power_kw_busy']['value'], P['electricity_usd_per_kwh']['value'] * price_mult
    if mode == 'local_ml_assist':
        c['busy_hours'] = V * M['local_ml_median_latency_s'] / 3600  # runs on the app server; no extra machine
        c['electricity'] = c['busy_hours'] * kw * kwh_price
    elif mode == 'local_llm_hybrid':
        c['busy_hours'] = V * M['llm_attempts_per_work'] * M['llm_median_latency_s_accepted'] / 3600
        needed = math.ceil(c['busy_hours'] / (HOURS_PER_MONTH * P['max_machine_utilization']['value']))
        c['machines'] = max(_range(P['inference_machines'])[i], needed)
        c['hardware'] = c['machines'] * P['inference_machine_price_usd']['value'] * price_mult / P['hardware_amortization_months']['value']
        c['electricity'] = c['busy_hours'] * kw * kwh_price
    elif mode.startswith('hosted_'):
        price = P['hosted_price_list']['models'][mode.removeprefix('hosted_')]
        factor = _range(P['hosted_tokenizer_factor'])[i]
        per_attempt = factor * (M['llm_input_tokens_mean'] * price['input_usd_per_mtok']
                                + M['llm_output_tokens_mean'] * price['output_usd_per_mtok']) / 1e6
        c['api_fee'] = V * M['llm_attempts_per_work'] * per_attempt * price_mult
    else:
        raise ValueError(f'unknown mode {mode}')
    c['total'] = sum(c[k] for k in ('app_hosting', 'maintenance', 'quality_checks', 'hardware', 'electricity', 'api_fee'))
    c['per_essay'] = c['total'] / V
    return c


def capacity_hours(P: dict, minutes_saved: float, volume_mult=1) -> float:
    return P['volume_essays_per_month']['value'] * volume_mult * minutes_saved / 60


def model(P: dict, M: dict, S: dict) -> dict:
    rows = []
    for mode in MODES:
        for vm in S['volume_multipliers']:
            for pm in S['external_price_multipliers']:
                lo, hi = (monthly_costs(mode, P, M, volume_mult=vm, price_mult=pm, bound=b) for b in ('low', 'high'))
                hours = capacity_hours(P, P['manual_minutes_per_essay']['value'] - P['assisted_minutes_per_essay_target']['value'], vm)
                hours = 0.0 if mode == 'no_ai' else hours
                rows.append({'mode': mode, 'label': MODE_LABEL[mode], 'volume_multiplier': vm, 'external_price_multiplier': pm,
                             'essays_per_month': lo['volume'], 'monthly_low': lo['total'], 'monthly_high': hi['total'],
                             'per_essay_low': lo['per_essay'], 'per_essay_high': hi['per_essay'],
                             'yearly_low': 12 * lo['total'], 'yearly_high': 12 * hi['total'],
                             'build_plus_24m_low': P['poc_budget_cap_usd']['value'] * (mode != 'no_ai') + 24 * lo['total'],
                             'build_plus_24m_high': P['poc_budget_cap_usd']['value'] * (mode != 'no_ai') + 24 * hi['total'],
                             'api_fee_per_essay_low': lo['api_fee'] / lo['volume'], 'api_fee_per_essay_high': hi['api_fee'] / hi['volume'],
                             'machines_low': lo['machines'], 'machines_high': hi['machines'], 'busy_hours': lo['busy_hours'],
                             'capacity_hours_at_target': hours,
                             'cost_per_released_hour_low': lo['total'] / hours if hours else None,
                             'cost_per_released_hour_high': hi['total'] / hours if hours else None,
                             'components_low': lo, 'components_high': hi})
    base = next(r for r in rows if r['mode'] == 'local_llm_hybrid' and r['volume_multiplier'] == 1 and r['external_price_multiplier'] == 1)
    rate = P['piece_rate_usd_per_essay']['value'] * 60 / P['manual_minutes_per_essay']['value']
    sensitivity = [{'minutes_saved': m, 'capacity_hours': capacity_hours(P, m),
                    'capacity_value_equivalent_usd': capacity_hours(P, m) * rate,
                    'base_monthly_low': base['monthly_low'], 'base_monthly_high': base['monthly_high'],
                    'cost_per_released_hour_low': base['monthly_low'] / capacity_hours(P, m) if m else None,
                    'cost_per_released_hour_high': base['monthly_high'] / capacity_hours(P, m) if m else None}
                   for m in S['minutes_saved_sensitivity']]
    pitch_lo = (P['pitch_model_calls_and_hosting_usd_per_month']['low'] + P['maintenance_hours_per_month']['low'] * P['maintenance_rate_usd_per_hour']['value']
                + P['quality_checks_per_month']['low'] * P['quality_check_usd_each']['value'])
    pitch_hi = (P['pitch_model_calls_and_hosting_usd_per_month']['high'] + P['maintenance_hours_per_month']['high'] * P['maintenance_rate_usd_per_hour']['value']
                + P['quality_checks_per_month']['high'] * P['quality_check_usd_each']['value'])
    V = P['volume_essays_per_month']['value']
    return {'scenarios': rows, 'base': base, 'sensitivity': sensitivity, 'hourly_pay_equivalent_usd': rate,
            'pitch_reproduction': {'monthly_low': pitch_lo, 'monthly_high': pitch_hi, 'per_essay_low': pitch_lo / V, 'per_essay_high': pitch_hi / V}}


def registry(P: dict, M: dict, E: dict, root: Path, sources: dict) -> list[dict]:
    """Shared numbers for slides and Q&A. Values are read or computed, never typed as results."""
    test = json.loads((root / sources['test_campaign']).read_text())
    dev = {k: json.loads((root / sources[k]).read_text())['modes']['local_ml'] for k in ('dev_v1', 'dev_v2')}
    cv = next(c for c in json.loads((root / sources['cv_v3']).read_text())['candidates'] if c['name'] == 'r0_v2_recipe')['cv_metrics']
    base, V = E['base'], P['volume_essays_per_month']['value']
    hours = capacity_hours(P, P['manual_minutes_per_essay']['value'] - P['assisted_minutes_per_essay_target']['value'])
    pr, pt = test['primary'], test['secondary']

    def row(id, metric, value, display, provenance, source, *, numerator=None, denominator=None, definition='', period='', mode='', limitation=''):
        assert provenance in PROVENANCE, provenance
        return {'id': id, 'metric': metric, 'value': value, 'display': display, 'numerator': numerator, 'denominator': denominator,
                'definition': definition, 'period': period, 'mode': mode, 'provenance': provenance, 'source': source, 'limitation': limitation}

    pct = lambda c, n: f'{c}/{n} = {100 * c / n:.1f}%'
    money = lambda x: f'${x:,.0f}'
    return [
        row('ctx.volume', 'Essays per month', V, f'{V:,}', 'source_fact', P['volume_essays_per_month']['source'], period='per month'),
        row('ctx.instructors', 'Instructors', P['instructors']['value'], str(P['instructors']['value']), 'source_fact', P['instructors']['source']),
        row('ctx.wait', 'Median wait for feedback', 8, '8 days', 'source_fact', 'Case 13 Exhibits 2 and 5 via pitch slide 2'),
        row('ctx.late', 'Feedback arriving after next assignment is due', 0.60, '60%', 'source_fact', 'pitch slide 2'),
        row('ctx.completion', 'Course completion by feedback speed (<=3 / 4-7 / >7 days)', [71, 61, 52], '71% / 61% / 52%', 'source_fact',
            'pitch slide 2', limitation='Observational; not causal.'),
        row('ctx.human_disagreement_case', 'Human grade pairs differing by >=1 band', 0.34, '34%', 'source_fact', 'Case 13 calibration exercise via pitch slide 4',
            limitation='Company target <20%.'),
        row('ctx.human_agreement_data', 'Two instructors agree on band (our data pack)', [37, 50, 199, 300], 'AN 37/50; all courses 199/300 (66.3%)',
            'measured', 'reports/local_ml_v2/report.md', numerator=199, denominator=300, definition='Same band, calibration pairs',
            limitation='Calibration sample oversamples borderline work; context only, not a model metric.'),
        row('q.test_v3', 'Test band agreement, primary model local-ml-v3', pr['C_over_N'], pct(pr['C'], pr['N']), 'measured', sources['test_campaign'],
            numerator=pr['C'], denominator=pr['N'], definition='Same final band as archive label; failures count in N (none occurred)',
            period='frozen test, run once 2026-12-06', mode='local_ml', limitation=f"Wilson 95% {pr['wilson95']}; gate {test['required_matches']}/{test['N']} not met."),
        row('q.test_v2', 'Test band agreement, secondary local-ml-v2', pt['C_over_N'], pct(pt['C'], pt['N']), 'measured', sources['test_campaign'],
            numerator=pt['C'], denominator=pt['N'], mode='local_ml', limitation=f"Paired vs v3: McNemar p = {test['paired']['mcnemar_exact_p']}; no evidence of a difference."),
        row('q.gate', 'Offline gate (pitch)', test['threshold'], f">= 66% = {test['required_matches']}/{test['N']}", 'target', 'pitch slide 7; ' + sources['test_campaign'],
            numerator=test['required_matches'], denominator=test['N'], limitation='Not achieved by local ML.'),
        row('q.dev_v1', 'Dev band agreement, local-ml-v1', dev['dev_v1']['C'] / dev['dev_v1']['N'], pct(dev['dev_v1']['C'], dev['dev_v1']['N']), 'measured',
            sources['dev_v1'], numerator=dev['dev_v1']['C'], denominator=dev['dev_v1']['N'], mode='local_ml', limitation='Dev, not test.'),
        row('q.dev_v2', 'Dev band agreement, local-ml-v2', dev['dev_v2']['C'] / dev['dev_v2']['N'], pct(dev['dev_v2']['C'], dev['dev_v2']['N']), 'measured',
            sources['dev_v2'], numerator=dev['dev_v2']['C'], denominator=dev['dev_v2']['N'], mode='local_ml', limitation='Dev used once for confirmation; not test.'),
        row('q.cv_v3', 'Cross-validated band agreement, local-ml-v3 recipe', cv['band_accuracy_all'], pct(cv['band_matches'], cv['works']), 'measured',
            sources['cv_v3'], numerator=cv['band_matches'], denominator=cv['works'], mode='local_ml', limitation='Grouped 5-fold CV on train+dev; not test.'),
        row('q.llm_dev', 'LLM band agreement on previously seen dev works', M['llm_band_matches'] / M['llm_works_scored'],
            pct(M['llm_band_matches'], M['llm_works_scored']), 'measured', sources['llm_active_prompt_tuning'], numerator=M['llm_band_matches'],
            denominator=M['llm_works_scored'], mode='llm (Qwen2.5-7B, prompt S/v6)', limitation='24 already-seen dev works used for tuning; NOT test, NOT independent. LLM never run on test.'),
        row('q.quotes_verbatim', 'LLM quotes that are verbatim substrings (raw audit)', M['llm_raw_quote_errors'],
            f"{M['llm_raw_quote_errors']} errors in {M['llm_verified_quotes']} quotes", 'measured', sources['llm_active_prompt_tuning'],
            numerator=M['llm_raw_quote_errors'], denominator=M['llm_verified_quotes'], mode='llm',
            limitation='Verbatim provenance only. Human semantic audit (relevance/sufficiency) is pending.'),
        row('q.semantic_audit', 'Human semantic audit of evidence', None, 'protocol registered, 0 reviewers', 'pending', 'docs/semantic_audit_protocol.md',
            limitation='No real reviewers yet; the pitch "0 fabricated excerpts" gate is only partly evidenced (verbatim check).'),
        row('op.llm_tokens', 'LLM tokens per attempt (mean in / out)', [M['llm_input_tokens_mean'], M['llm_output_tokens_mean']],
            f"{M['llm_input_tokens_mean']:,.0f} in / {M['llm_output_tokens_mean']:,.0f} out", 'measured', sources['llm_active_prompt_operational'],
            denominator=M['llm_attempt_usage_n'], mode='llm', limitation=f"n = {M['llm_attempt_usage_n']} dev attempts; Qwen tokenizer."),
        row('op.llm_attempts', 'LLM attempts per work (retries included)', M['llm_attempts_per_work'],
            f"{M['llm_generation_attempts']}/{M['llm_works']} = {M['llm_attempts_per_work']:.2f}", 'measured', sources['llm_active_prompt_tuning'],
            numerator=M['llm_generation_attempts'], denominator=M['llm_works'], mode='llm'),
        row('op.llm_latency', 'LLM median latency per accepted work', M['llm_median_latency_s_accepted'], f"{M['llm_median_latency_s_accepted']:.1f} s",
            'measured', sources['llm_active_prompt_tuning'], mode='llm', limitation="One author laptop, single stream; not a production SLA."),
        row('op.local_ml_latency', 'Local ML median latency per work', M['local_ml_median_latency_s'], f"{M['local_ml_median_latency_s'] * 1000:.0f} ms",
            'measured', sources['local_ml_test_metrics'], mode='local_ml', limitation='Inference only; excludes UI and network.'),
        row('cost.model_fee_local', 'External model fee per essay, local Qwen', M['llm_model_fee_usd'], 'not applicable (null): no external fee; compute counted separately',
            'measured', sources['llm_active_prompt_tuning'], mode='llm', limitation='null is not zero total cost.'),
        row('cost.fee_hosted_haiku', 'Hosted API fee per essay at measured tokens (Haiku 5.5 list price)',
            [_scen(E, 'hosted_claude-haiku-5-5')['api_fee_per_essay_low'], _scen(E, 'hosted_claude-haiku-5-5')['api_fee_per_essay_high']],
            f"${_scen(E, 'hosted_claude-haiku-5-5')['api_fee_per_essay_low']:.5f}-{_scen(E, 'hosted_claude-haiku-5-5')['api_fee_per_essay_high']:.5f}",
            'derived', 'measured tokens x official price (retrieved 2026-12-06)', mode='hosted price scenario',
            limitation='Quality with this model is not measured; tokenizer factor assumed 1.0-1.6.'),
        row('cost.fee_hosted_sonnet', 'Hosted API fee per essay at measured tokens (Sonnet 5.5 list price)',
            [_scen(E, 'hosted_claude-sonnet-5-5')['api_fee_per_essay_low'], _scen(E, 'hosted_claude-sonnet-5-5')['api_fee_per_essay_high']],
            f"${_scen(E, 'hosted_claude-sonnet-5-5')['api_fee_per_essay_low']:.4f}-{_scen(E, 'hosted_claude-sonnet-5-5')['api_fee_per_essay_high']:.4f}",
            'derived', 'measured tokens x official price (retrieved 2026-12-06)', mode='hosted price scenario',
            limitation='Quality with this model is not measured; tokenizer factor assumed 1.0-1.6.'),
        row('cost.fee_target', 'Model fee target per essay', P['model_fee_target_usd_per_essay']['value'], '<= $0.05', 'target', P['model_fee_target_usd_per_essay']['source']),
        row('cost.run_base', 'Running cost, local LLM hybrid, per month', [base['monthly_low'], base['monthly_high']],
            f"{money(base['monthly_low'])}-{money(base['monthly_high'])}/month", 'derived', 'reports/economics/economics.json',
            period='per month at 25,000 essays', mode='local_llm_hybrid', limitation='Mostly pitch estimates and assumptions; integration build excluded.'),
        row('cost.run_base_per_essay', 'Running cost per essay, local LLM hybrid', [base['per_essay_low'], base['per_essay_high']],
            f"${base['per_essay_low']:.2f}-{base['per_essay_high']:.2f}", 'derived', 'reports/economics/economics.json', mode='local_llm_hybrid'),
        row('cost.build_24', 'POC cap + 24 months running, local LLM hybrid', [base['build_plus_24m_low'], base['build_plus_24m_high']],
            f"{money(base['build_plus_24m_low'])}-{money(base['build_plus_24m_high'])}", 'derived', 'reports/economics/economics.json',
            limitation='$45k is an approval cap, not actual spend; production integration not included.'),
        row('cost.pitch_run', 'Pitch running cost per essay (reproduced)', [E['pitch_reproduction']['per_essay_low'], E['pitch_reproduction']['per_essay_high']],
            f"${E['pitch_reproduction']['per_essay_low']:.2f}-{E['pitch_reproduction']['per_essay_high']:.2f}", 'pitch_estimate', 'pitch A2'),
        row('cost.poc_cap', 'POC approval cap', P['poc_budget_cap_usd']['value'], '$45,000', 'pitch_estimate', P['poc_budget_cap_usd']['source'], limitation='Not actual spend.'),
        row('effect.capacity', 'Instructor capacity released at 19->10 min target', hours, f'0-{hours:,.0f} hours/month', 'target',
            'pitch slides 3, 5: 25,000 x 9 min / 60', definition='Capacity, not payroll saving; pay unchanged',
            limitation='Review time has NOT been measured; a live timed study with a manual baseline is required.'),
        row('effect.time_measured', 'Measured review time with LearnLoop', None, 'not measured', 'pending', 'P9 / live study',
            limitation='Only the SIMULATED pilot (pilot.*) exists; it is not a measurement and must be labelled simulated.'),
    ] + _pilot_rows(root, sources, row)


def _pilot_rows(root: Path, sources: dict, row) -> list[dict]:
    """SIMULATED pilot and UX rows; pending until the simulation/real sessions exist."""
    path = root / sources.get('pilot_simulation', 'reports/pilot_simulation_v1/simulated_results.json')
    ux = row('ux.rating', 'Usability rating (SUS) and user quotes', None, 'not collected: 0 participants', 'pending', 'docs/ux/ux_protocol.md',
             limitation='Ratings/testimonials are never simulated. Internal team tests must be labelled as such.')
    if not path.exists():
        return [row('pilot.simulated', 'Simulated pilot outcomes', None, 'pending (P9)', 'pending', 'P9 simulation (not run)'), ux]
    R = json.loads(path.read_text())
    if R.get('provenance') != 'simulated' or R.get('real_participants') != 0:
        raise ValueError('Pilot simulation file is not labelled as a simulation with 0 real participants')
    m, a = R['modes']['local_ml'], R['assumptions']
    s, h = m['minutes_saved'], m['released_hours_per_month_at_scale']
    rel = str(path.relative_to(root))
    note = (f"SIMULATED: {R['pilot']['instructors']} simulated instructors, {R['pilot']['essays']} essays, {R['pilot']['period']}; "
            f"assumed {a['assisted_base_minutes']} min base + {a['correction_minutes_per_wrong_criterion']} min per wrong criterion; "
            'driven by assumptions, not evidence of time saved')
    return [
        row('pilot.simulated', 'SIMULATED minutes saved per essay (local ML accuracy)', s['median'],
            f"{s['median']:.1f} min [90%: {s['p05']:.1f}-{s['p95']:.1f}] = {m['share_of_target']['median']:.0%} of 9-min target",
            'simulated', rel, mode='local_ml', period=R['pilot']['period'], limitation=note),
        row('pilot.simulated_hours', 'SIMULATED released hours/month at 25k', h['median'],
            f"{h['median']:,.0f} h [90%: {h['p05']:,.0f}-{h['p95']:,.0f}]", 'simulated', rel, mode='local_ml', limitation=note),
        row('pilot.simulated_corrections', 'SIMULATED share of criteria the teacher corrects', m['criteria_corrected_share']['median'],
            f"{m['criteria_corrected_share']['median']:.0%}", 'simulated', rel, mode='local_ml',
            limitation='Follows from measured criterion accuracy (test); ignores anchoring.'),
        ux]


def _scen(E, mode, vm=1, pm=1):
    return next(r for r in E['scenarios'] if r['mode'] == mode and r['volume_multiplier'] == vm and r['external_price_multiplier'] == pm)


def run(root: Path, config_path: Path, out_dir: Path) -> dict:
    cfg = json.loads(config_path.read_text())
    P, S, sources = cfg['parameters'], cfg['scenarios'], cfg['measured_sources']
    for name, p in P.items():
        if p.get('provenance') not in PROVENANCE:
            raise ValueError(f'{name}: provenance must be one of {sorted(PROVENANCE)}')
    M = measured(root, sources)
    E = model(P, M, S)
    reg = registry(P, M, E, root, sources)
    result = {'version': cfg['version'], 'currency': cfg['currency'], 'config_sha256': _sha(config_path),
              'source_sha256': {k: _sha(root / v) for k, v in sorted(sources.items())},
              'measured': M, **E, 'registry': reg}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / 'economics.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    flat = [{k: v for k, v in r.items() if not k.startswith('components')} for r in E['scenarios']]
    (out_dir / 'scenarios.csv').write_text(_csv(flat))
    (out_dir / 'numbers_registry.csv').write_text(_csv([{**r, 'value': json.dumps(r['value'])} for r in reg]))
    (out_dir / 'summary.md').write_text(render(result, P))
    (out_dir / 'numbers_registry.md').write_text(render_registry(reg))
    return result


def _csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator='\n')
    w.writeheader(); w.writerows(rows)
    return buf.getvalue()


def render(R: dict, P: dict) -> str:
    m = lambda x: f'${x:,.0f}'
    b, s = R['base'], R['sensitivity']
    hours = next(x for x in s if x['minutes_saved'] == 9)['capacity_hours']
    lines = [
        '# LearnLoop economics (generated — do not edit by hand)', '',
        f"Config `configs/economics_v1.json` sha256 `{R['config_sha256'][:12]}…`. Regenerate: `python -m learnloop economics`.",
        'Instructor pay is unchanged in every scenario and is excluded from incremental cost. Saved time is capacity, not payroll saving.', '',
        '## One line for the Results slide', '',
        f"25,000 essays × 9 min target ÷ 60 = up to **{hours:,.0f} instructor-hours/month of capacity** for **{m(b['monthly_low'])}–{m(b['monthly_high'])}/month** "
        f"running cost (≈ ${b['per_essay_low']:.2f}–{b['per_essay_high']:.2f} per essay); key assumption: the 9-minute saving is a target, **not yet measured**.", '',
        '## Monthly running cost by mode (25,000 essays, list prices)', '',
        '| Mode | Monthly | Per essay | Yearly | POC cap + 24 months | API fee/essay |', '|---|---:|---:|---:|---:|---:|']
    for r in (x for x in R['scenarios'] if x['volume_multiplier'] == 1 and x['external_price_multiplier'] == 1):
        lines.append(f"| {r['label']} | {m(r['monthly_low'])}–{m(r['monthly_high'])} | ${r['per_essay_low']:.3f}–{r['per_essay_high']:.3f} | "
                     f"{m(r['yearly_low'])}–{m(r['yearly_high'])} | {m(r['build_plus_24m_low'])}–{m(r['build_plus_24m_high'])} | "
                     f"${r['api_fee_per_essay_low']:.5f}–{r['api_fee_per_essay_high']:.5f} |")
    lines += ['', '## Stress scenarios (monthly)', '', '| Mode | ×1 volume, ×2 external prices | ×3 volume, ×1 prices | ×3 volume, ×2 prices |', '|---|---:|---:|---:|']
    for mode in MODES[1:]:
        cells = [next(x for x in R['scenarios'] if x['mode'] == mode and x['volume_multiplier'] == v and x['external_price_multiplier'] == p) for v, p in ((1, 2), (3, 1), (3, 2))]
        lines.append(f"| {MODE_LABEL[mode]} | " + ' | '.join(f"{m(c['monthly_low'])}–{m(c['monthly_high'])}" for c in cells) + ' |')
    lines += ['', '## Sensitivity: minutes actually saved per essay (base mode)', '',
              '| Minutes saved | Capacity h/month | Cost per released hour | Capacity value equivalent* |', '|---:|---:|---:|---:|']
    for x in s:
        cph = f"${x['cost_per_released_hour_low']:.2f}–{x['cost_per_released_hour_high']:.2f}" if x['minutes_saved'] else 'no capacity: pure cost'
        lines.append(f"| {x['minutes_saved']} | {x['capacity_hours']:,.0f} | {cph} | {m(x['capacity_value_equivalent_usd'])} |")
    pr, M = R['pitch_reproduction'], R['measured']
    lines += ['', f"*At the pay-equivalent rate ${R['hourly_pay_equivalent_usd']:.2f}/h (piece rate ÷ 19 min). It is a capacity value, **not cash saved**: pay per essay is unchanged.", '',
              '## Links to measurement', '',
              f"- LLM tokens/attempt (mean, n={M['llm_attempt_usage_n']} dev attempts): {M['llm_input_tokens_mean']:,.0f} in / {M['llm_output_tokens_mean']:,.0f} out; "
              f"attempts/work {M['llm_attempts_per_work']:.2f}; median latency {M['llm_median_latency_s_accepted']:.1f} s (one laptop, not an SLA).",
              f"- Local ML median latency {M['local_ml_median_latency_s'] * 1000:.0f} ms/work (test campaign).",
              '- Local Qwen external fee: null (no provider bill). Hardware, electricity and hosting are counted separately as assumptions.',
              f"- Pitch reproduction: ${pr['per_essay_low']:.2f}–{pr['per_essay_high']:.2f}/essay ({m(pr['monthly_low'])}–{m(pr['monthly_high'])}/month) — same formula, pitch inputs.",
              '', '## Not included / unknown', '',
              '- Production integration with the LMS (pitch: one-off, excluded). Policy/legal review. Instructor training time.',
              '- Real review-time change, turnaround and completion effects: unmeasured; a live study is required.',
              '- Hosted-API quality: never measured; price rows are scenarios only.', '']
    return '\n'.join(lines)


def render_registry(reg: list[dict]) -> str:
    cell = lambda v: '' if v is None else str(v).replace('|', '/').replace('\n', ' ')
    lines = ['# Numbers registry for slides and Q&A (generated — do not edit by hand)', '',
             'Use only these figures on slides and in answers. `provenance`: measured = from a committed run/report; '
             'source_fact = client case/pitch context; pitch_estimate = team estimate; derived = computed from the rows '
             'and the config; target = goal, not achieved; pending = not available yet. Never present a target, '
             'estimate or simulation as a measurement.', '',
             '| ID | Metric | Value | Provenance | Mode | Source | Limitation |', '|---|---|---|---|---|---|---|']
    for r in reg:
        lines.append(f"| `{r['id']}` | {cell(r['metric'])} | **{cell(r['display'])}** | {r['provenance']} | {cell(r['mode'])} | "
                     f"{cell(r['source'])} | {cell(r['limitation'])} |")
    return '\n'.join(lines) + '\n'
