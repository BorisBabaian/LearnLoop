"""P9 SIMULATED pilot: registered, reproducible, honest about what is not simulated."""
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from learnloop.economics import run as run_economics
from learnloop.simulation import CONFIG_SHA256, PROTOCOL_SHA256, _sha, model_inputs, run, simulate

ROOT = Path(__file__).resolve().parents[1]
CONFIG, PROTOCOL = ROOT / 'configs/pilot_simulation_v1.json', ROOT / 'docs/pilot_simulation_protocol.md'


def test_registered_files_are_unchanged():
    assert _sha(CONFIG) == CONFIG_SHA256 and _sha(PROTOCOL) == PROTOCOL_SHA256


def test_edited_protocol_or_config_is_refused(tmp_path):
    changed = tmp_path / 'config.json'
    cfg = json.loads(CONFIG.read_text()); cfg['time_model']['assisted_base_minutes']['value'] = 4
    changed.write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match='registered'):
        run(ROOT, changed, PROTOCOL, tmp_path / 'out')


def test_model_behaviour_is_read_from_measured_reports():
    b = model_inputs(ROOT)
    metrics = json.loads((ROOT / 'reports/evaluation/test-local-ml-v3/metrics.json').read_text())['modes']['local_ml']
    assert b['local_ml']['criterion_accuracy'] == metrics['criterion_accuracy_all']
    assert b['local_ml']['failure_rate'] == 0
    assert 'not independent' in b['local_llm']['source']


def test_perfect_model_saving_matches_the_arithmetic():
    cfg = json.loads(CONFIG.read_text())
    b = {'criterion_accuracy': 1.0, 'failure_rate': 0.0, 'criteria_per_essay': 4.0}
    r = simulate(cfg, b, base=8, correction=1.5, rng=np.random.default_rng(1), reps=400)
    assert np.median(r['saved']) == pytest.approx(19 - (8 + 0.5 * 4), abs=0.5)
    assert np.all(r['corrected_share'] == 0)


def test_always_failing_model_costs_time():
    cfg = json.loads(CONFIG.read_text())
    b = {'criterion_accuracy': 0.5, 'failure_rate': 1.0, 'criteria_per_essay': 4.0}
    r = simulate(cfg, b, base=8, correction=1.5, rng=np.random.default_rng(2), reps=400)
    assert np.median(r['saved']) == pytest.approx(-1.0, abs=0.5)


def test_outputs_are_labelled_reproducible_and_never_invent_users(tmp_path):
    a, b = run(ROOT, CONFIG, PROTOCOL, tmp_path / 'a'), run(ROOT, CONFIG, PROTOCOL, tmp_path / 'b')
    assert (tmp_path / 'a/simulated_results.json').read_bytes() == (tmp_path / 'b/simulated_results.json').read_bytes()
    assert a['provenance'] == 'simulated' and a['real_participants'] == 0
    assert a['ratings_generated'] is False and a['testimonials_generated'] is False
    assert (tmp_path / 'a/SIMULATED_summary.md').read_text().startswith('# SIMULATED PILOT')
    assert a['modes']['local_ml']['minutes_saved'] == b['modes']['local_ml']['minutes_saved']


def test_registry_marks_pilot_rows_simulated_and_ratings_pending(tmp_path):
    reg = {r['id']: r for r in run_economics(ROOT, ROOT / 'configs/economics_v1.json', tmp_path)['registry']}
    assert all(reg[k]['provenance'] == 'simulated' and 'SIMULATED' in reg[k]['metric'] for k in ('pilot.simulated', 'pilot.simulated_hours'))
    assert reg['ux.rating']['provenance'] == 'pending' and reg['ux.rating']['value'] is None
    assert reg['effect.time_measured']['provenance'] == 'pending'


def test_registry_refuses_an_unlabelled_pilot_file(tmp_path):
    root = tmp_path / 'repo'
    shutil.copytree(ROOT / 'reports', root / 'reports')
    path = root / 'reports/pilot_simulation_v1/simulated_results.json'
    data = json.loads(path.read_text()); data['provenance'] = 'measured'
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='simulation'):
        run_economics(root, ROOT / 'configs/economics_v1.json', tmp_path / 'out')
