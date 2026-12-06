"""SIMULATED pilot (P9): time saved under measured model accuracy + explicit assumptions.

Protocol docs/pilot_simulation_protocol.md and config configs/pilot_simulation_v1.json were
hashed before any run; both hashes are enforced. Outputs are labelled SIMULATED and are not
evidence that LearnLoop saves time. No ratings or testimonials are generated.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

PROTOCOL_SHA256 = '235307a02d86565603d3475d15d82f5a67036e5342e741f7bfc03b28183f1736'
CONFIG_SHA256 = '4d10fbd180181326e9da315506fa0630152228bb0887ff32f41655df08a282c0'
LABEL = 'SIMULATED'


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def model_inputs(root: Path) -> dict:
    """Measured model behaviour, read from committed reports (never typed in)."""
    ml = json.loads((root / 'reports/evaluation/test-local-ml-v3/metrics.json').read_text())['modes']['local_ml']
    llm = json.loads((root / 'reports/llm_quality_v3/tuning_metrics.json').read_text())['conditions']['S']['metrics']
    return {
        'local_ml': {'criterion_accuracy': ml['criterion_accuracy_all'], 'failure_rate': 1 - ml['V'] / ml['N'],
                     'criteria_per_essay': ml['criterion_opportunities'] / ml['N'],
                     'source': 'reports/evaluation/test-local-ml-v3/metrics.json (frozen test, run once)'},
        'local_llm': {'criterion_accuracy': llm['criterion_accuracy_all'], 'failure_rate': 1 - llm['valid_works'] / llm['works'],
                      'criteria_per_essay': ml['criterion_opportunities'] / ml['N'],
                      'source': 'reports/llm_quality_v3/tuning_metrics.json (24 previously seen dev works; not independent)'},
    }


def simulate(cfg: dict, behaviour: dict, *, base: float, correction: float, rng: np.random.Generator, reps: int) -> dict:
    """Vectorised crossover pilot; returns per-replication summaries."""
    d, t = cfg['design'], cfg['time_model']
    I, E = d['instructors']['value'], d['essays_per_instructor']['value']
    mean_manual, s_e, s_i = t['manual_mean_minutes']['value'], t['essay_noise_sigma_log']['value'], t['instructor_speed_sigma_log']['value']
    check, overhead = t['check_minutes_per_criterion']['value'], t['fallback_overhead_minutes']['value']
    acc, fail = behaviour['criterion_accuracy'], behaviour['failure_rate']
    k = behaviour['criteria_per_essay']
    n_crit = np.floor(k) + (rng.random((reps, I, E)) < k - np.floor(k))          # e.g. 3.95 -> mostly 4
    # Lognormal noise with mean 1 (so the manual mean stays 19 min); same draws for both arms' structure.
    speed = np.exp(rng.normal(-s_i ** 2 / 2, s_i, (reps, I, 1)))
    noise = np.exp(rng.normal(-s_e ** 2 / 2, s_e, (reps, I, E)))
    assisted = rng.random((reps, I, E)) < 0.5
    manual_t = mean_manual * speed * noise
    wrong = rng.binomial(n_crit.astype(int), 1 - acc)
    failed = rng.random((reps, I, E)) < fail
    assisted_t = np.where(failed, manual_t + overhead, (base + check * n_crit + correction * wrong) * speed * noise)
    m_mean = np.where(~assisted, manual_t, 0).sum((1, 2)) / (~assisted).sum((1, 2))
    a_mean = np.where(assisted, assisted_t, 0).sum((1, 2)) / assisted.sum((1, 2))
    shown = np.where(assisted & ~failed, n_crit, 0).sum((1, 2))
    with np.errstate(invalid='ignore', divide='ignore'):  # no suggestion shown at all -> NaN, not 0
        corrected = np.where(assisted & ~failed, wrong, 0).sum((1, 2)) / shown
    return {'manual_mean': m_mean, 'assisted_mean': a_mean, 'saved': m_mean - a_mean, 'corrected_share': corrected}


def _q(x):
    return {'median': float(np.median(x)), 'p05': float(np.percentile(x, 5)), 'p95': float(np.percentile(x, 95))}


def run(root: Path, config_path: Path, protocol_path: Path, out_dir: Path) -> dict:
    if _sha(protocol_path) != PROTOCOL_SHA256 or _sha(config_path) != CONFIG_SHA256:
        raise ValueError('Simulation protocol/config differ from the versions registered before the first run; create v2 instead.')
    cfg = json.loads(config_path.read_text())
    reps, seed = cfg['replications'], cfg['seed']
    target = cfg['design']['target_minutes_saved']['value']
    volume = cfg['design']['scale_volume_per_month']['value']
    t = cfg['time_model']
    behaviour = model_inputs(root)
    modes, grid = {}, []
    for i, (mode, b) in enumerate(behaviour.items()):
        r = simulate(cfg, b, base=t['assisted_base_minutes']['value'], correction=t['correction_minutes_per_wrong_criterion']['value'],
                     rng=np.random.default_rng(seed + i), reps=reps)
        modes[mode] = {'model_inputs': b, 'manual_minutes': _q(r['manual_mean']), 'assisted_minutes': _q(r['assisted_mean']),
                       'minutes_saved': _q(r['saved']), 'share_of_target': _q(r['saved'] / target),
                       'released_hours_per_month_at_scale': _q(r['saved'] * volume / 60),
                       'criteria_corrected_share': _q(r['corrected_share']),
                       'replications_reaching_target': int((r['saved'] >= target).sum())}
        for j, base in enumerate(cfg['sensitivity']['assisted_base_minutes']):
            for c, corr in enumerate(cfg['sensitivity']['correction_minutes_per_wrong_criterion']):
                s = simulate(cfg, b, base=base, correction=corr, rng=np.random.default_rng(seed + 100 * (i + 1) + 10 * j + c), reps=reps // 4)
                grid.append({'mode': mode, 'assisted_base_minutes': base, 'correction_minutes': corr,
                             'minutes_saved_median': float(np.median(s['saved'])), 'minutes_saved_p05': float(np.percentile(s['saved'], 5)),
                             'minutes_saved_p95': float(np.percentile(s['saved'], 95))})
    result = {'label': cfg['label'], 'provenance': 'simulated', 'version': cfg['version'], 'protocol_sha256': PROTOCOL_SHA256,
              'config_sha256': CONFIG_SHA256, 'seed': seed, 'replications': reps,
              'pilot': {'instructors': cfg['design']['instructors']['value'], 'essays': cfg['design']['instructors']['value'] * cfg['design']['essays_per_instructor']['value'],
                        'period': cfg['design']['course'], 'allocation': cfg['design']['allocation']},
              'assumptions': {k: v['value'] for k, v in t.items()}, 'target_minutes_saved': target,
              'modes': modes, 'sensitivity': grid, 'not_simulated': cfg['not_simulated'],
              'real_participants': 0, 'ratings_generated': False, 'testimonials_generated': False}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / 'simulated_results.json').write_text(json.dumps(result, indent=2) + '\n')
    (out_dir / 'SIMULATED_summary.md').write_text(render(result))
    return result


def render(R: dict) -> str:
    a = R['assumptions']
    lines = [f"# {R['label']}", '',
             f"Generated by `python -m learnloop simulate-pilot` (protocol sha256 `{R['protocol_sha256'][:12]}…`, seed {R['seed']}, "
             f"{R['replications']} replications). **Real participants: 0. No ratings or testimonials were generated.**", '',
             f"Design: {R['pilot']['instructors']} simulated instructors, {R['pilot']['essays']} essays, {R['pilot']['period']}; {R['pilot']['allocation']}.",
             f"Assumptions: manual mean {a['manual_mean_minutes']} min; assisted = {a['assisted_base_minutes']} min base + "
             f"{a['check_minutes_per_criterion']} min/criterion check + {a['correction_minutes_per_wrong_criterion']} min per wrong criterion; "
             f"no suggestion → manual + {a['fallback_overhead_minutes']} min.", '',
             '| Mode (model inputs) | Criterion accuracy | Minutes saved/essay, median [90% interval] | Share of 9-min target | Criteria corrected | Hours/month at 25k |',
             '|---|---:|---:|---:|---:|---:|']
    for mode, m in R['modes'].items():
        s, h = m['minutes_saved'], m['released_hours_per_month_at_scale']
        lines.append(f"| {mode} — {m['model_inputs']['source']} | {m['model_inputs']['criterion_accuracy']:.1%} | "
                     f"{s['median']:.1f} [{s['p05']:.1f}–{s['p95']:.1f}] | {m['share_of_target']['median']:.0%} | "
                     f"{m['criteria_corrected_share']['median']:.0%} | {h['median']:,.0f} [{h['p05']:,.0f}–{h['p95']:,.0f}] |")
    lines += ['', '## Sensitivity: median minutes saved (local ML inputs)', '',
              '| Base min \\ correction min | ' + ' | '.join(str(c) for c in sorted({g['correction_minutes'] for g in R['sensitivity']})) + ' |',
              '|---|' + '---:|' * len({g['correction_minutes'] for g in R['sensitivity']})]
    for base in sorted({g['assisted_base_minutes'] for g in R['sensitivity']}):
        cells = [g for g in R['sensitivity'] if g['mode'] == 'local_ml' and g['assisted_base_minutes'] == base]
        lines.append(f'| {base} | ' + ' | '.join(f"{g['minutes_saved_median']:.1f}" for g in sorted(cells, key=lambda g: g['correction_minutes'])) + ' |')
    lines += ['', '## How to read this', '',
              '- This shows what the assumptions imply, combined with measured model accuracy. It is **not** evidence of time saved.',
              '- The result is driven mainly by the assumed base time for reading the essay and writing own feedback. Only a timed study with real instructors and a manual baseline can measure it.',
              '- Not simulated: ' + '; '.join(R['not_simulated']) + '.', '']
    return '\n'.join(lines)
