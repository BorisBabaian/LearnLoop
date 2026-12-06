"""Procedural separation: incomplete inference must not trigger target reads."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


def evaluator(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    module=importlib.import_module('evaluate_llm_quality')
    monkeypatch.setattr(module,'ROOT',tmp_path)
    manifest={'tuning_ids':['a'],'confirmation_ids':['b'],'configs':{}}
    monkeypatch.setattr(module,'frozen',lambda _: (manifest,{},SimpleNamespace(model_dump=lambda: {})))
    def forbidden():
        raise AssertionError('Targets accessed before complete predictions')
    monkeypatch.setattr(module,'load_dev_targets',forbidden)
    return module


def test_tuning_waits_for_completed_predictions(monkeypatch,tmp_path):
    module=evaluator(monkeypatch,tmp_path)
    (tmp_path/'Q-controls.json').write_text(json.dumps({'status':'complete','results':[],'all_passed':True}))
    (tmp_path/'Q-tuning.json').write_text(json.dumps({'status':'running','results':[]}))
    with pytest.raises(ValueError,match='incomplete'):
        module.evaluate('tuning')
    assert not (tmp_path/'tuning_metrics.json').exists()


def test_confirmation_needs_both_sides_before_targets(monkeypatch,tmp_path):
    module=evaluator(monkeypatch,tmp_path)
    (tmp_path/'selection.json').write_text(json.dumps({'condition':'S','config':{}}))
    (tmp_path/'G-confirmation.json').write_text(json.dumps({'status':'complete','results':[{'submission_id':'b'}]}))
    (tmp_path/'S-confirmation.json').write_text(json.dumps({'status':'running','results':[]}))
    with pytest.raises(ValueError,match='incomplete'):
        module.evaluate('confirmation')
    assert not (tmp_path/'confirmation_metrics.json').exists()


def test_duplicate_or_missing_predictions_do_not_shrink_denominator(monkeypatch,tmp_path):
    module=evaluator(monkeypatch,tmp_path)
    for rows in ([],[{'submission_id':'a'},{'submission_id':'a'}]):
        (tmp_path/'Q-tuning.json').write_text(json.dumps({'status':'complete','results':rows}))
        with pytest.raises(ValueError,match='membership'):
            module.complete_report('Q','tuning',['a'])
