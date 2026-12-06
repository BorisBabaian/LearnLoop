"""P10 economics: totals are computed from config + committed reports, never typed in."""
import json
from pathlib import Path

import pytest

from learnloop.cli import main
from learnloop.economics import MODES, PROVENANCE, capacity_hours, measured, monthly_costs, run

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'configs/economics_v1.json'


@pytest.fixture(scope='module')
def result(tmp_path_factory):
    return run(ROOT, CONFIG, tmp_path_factory.mktemp('economics'))


def params():
    cfg = json.loads(CONFIG.read_text())
    return cfg['parameters'], cfg['measured_sources']


def test_pitch_formula_is_reproduced_exactly(result):
    pr = result['pitch_reproduction']
    assert (pr['monthly_low'], pr['monthly_high']) == (5750, 12750)
    assert (round(pr['per_essay_low'], 2), round(pr['per_essay_high'], 2)) == (0.23, 0.51)


def test_capacity_is_the_documented_one_line_formula():
    P, _ = params()
    assert capacity_hours(P, 19 - 10) == 25000 * 9 / 60 == 3750
    assert capacity_hours(P, 0) == 0


def test_manual_only_adds_no_cost_and_no_capacity(result):
    rows = [r for r in result['scenarios'] if r['mode'] == 'no_ai']
    assert rows and all(r['monthly_high'] == 0 and r['capacity_hours_at_target'] == 0 and r['build_plus_24m_high'] == 0 for r in rows)


def test_hosted_fee_uses_measured_tokens_and_official_prices():
    P, S = params()
    M = measured(ROOT, S)
    price = P['hosted_price_list']['models']['claude-sonnet-5-5']
    c = monthly_costs('hosted_claude-sonnet-5-5', P, M, bound='low')
    expected = 25000 * M['llm_attempts_per_work'] * (M['llm_input_tokens_mean'] * price['input_usd_per_mtok']
                                                     + M['llm_output_tokens_mean'] * price['output_usd_per_mtok']) / 1e6
    assert c['api_fee'] == pytest.approx(expected)
    assert c['total'] == pytest.approx(sum(c[k] for k in ('app_hosting', 'maintenance', 'quality_checks', 'hardware', 'electricity', 'api_fee')))


def test_external_price_stress_does_not_touch_labour():
    P, S = params()
    M = measured(ROOT, S)
    one, two = (monthly_costs('hosted_claude-haiku-5-5', P, M, price_mult=m) for m in (1, 2))
    assert two['api_fee'] == pytest.approx(2 * one['api_fee'])
    assert two['app_hosting'] == 2 * one['app_hosting']
    assert (two['maintenance'], two['quality_checks']) == (one['maintenance'], one['quality_checks'])


def test_local_llm_machines_follow_measured_load():
    P, S = params()
    M = measured(ROOT, S)
    base = monthly_costs('local_llm_hybrid', P, M, bound='low')
    triple = monthly_costs('local_llm_hybrid', P, M, volume_mult=3, bound='low')
    assert triple['busy_hours'] == pytest.approx(3 * base['busy_hours'])
    assert triple['machines'] >= base['machines'] >= 1


def test_unknown_fee_stays_null_not_zero(result):
    assert result['measured']['llm_model_fee_usd'] is None
    row = next(r for r in result['registry'] if r['id'] == 'cost.model_fee_local')
    assert row['value'] is None and 'not zero' in row['limitation']


def test_registry_numbers_come_from_reports_with_provenance(result):
    record = json.loads((ROOT / 'reports/evaluation/test-campaign-v1/record.json').read_text())
    reg = {r['id']: r for r in result['registry']}
    assert all(r['provenance'] in PROVENANCE and r['source'] for r in reg.values())
    assert (reg['q.test_v3']['numerator'], reg['q.test_v3']['denominator']) == (record['primary']['C'], record['N'])
    assert reg['q.gate']['numerator'] == record['required_matches'] == 71
    assert reg['q.llm_dev']['provenance'] == 'measured' and 'NOT test' in reg['q.llm_dev']['limitation']
    assert reg['effect.capacity']['provenance'] == 'target' and reg['pilot.simulated']['provenance'] == 'simulated'


def test_bad_provenance_is_refused(tmp_path):
    cfg = json.loads(CONFIG.read_text())
    cfg['parameters']['app_hosting_usd_per_month']['provenance'] = 'guess'
    bad = tmp_path / 'bad.json'
    bad.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match='provenance'):
        run(ROOT, bad, tmp_path / 'out')


def test_outputs_are_deterministic_and_cli_writes_them(tmp_path):
    assert main(['economics', '--out', str(tmp_path / 'a')]) == 0
    run(ROOT, CONFIG, tmp_path / 'b')
    for name in ('economics.json', 'scenarios.csv', 'numbers_registry.csv', 'numbers_registry.md', 'summary.md'):
        assert (tmp_path / 'a' / name).read_bytes() == (tmp_path / 'b' / name).read_bytes()
    assert len({r['mode'] for r in json.loads((tmp_path / 'a/economics.json').read_text())['scenarios']}) == len(MODES)
