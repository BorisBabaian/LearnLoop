"""Fail closed before labels when a comparison is incomplete or loses a work."""
import importlib
import json
from pathlib import Path

import pytest


def test_confirmation_waits_for_both_conditions(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    module = importlib.import_module('improve_llm_v3')
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    monkeypatch.setattr(module, 'frozen', lambda _: ({'confirmation_ids': ['work']}, {}, None))
    import learnloop.data.model_exports as exports
    def forbidden():
        raise AssertionError('Premature target read')
    monkeypatch.setattr(exports, 'load_dev_targets', forbidden)
    (tmp_path/'selection.json').write_text(json.dumps({'condition': 'U'}))
    (tmp_path/'S-confirmation.json').write_text(json.dumps({'status': 'complete', 'results': [{'submission_id': 'work'}]}))
    (tmp_path/'U-confirmation.json').write_text(json.dumps({'status': 'running', 'results': []}))
    with pytest.raises(ValueError, match='Incomplete'):
        module.evaluate('confirmation')
    assert not (tmp_path/'confirmation_metrics.json').exists()


@pytest.mark.parametrize('ids', [[], ['work', 'work'], ['other']])
def test_v3_denominator_is_fixed(monkeypatch, tmp_path, ids):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    module = importlib.import_module('improve_llm_v3')
    path = tmp_path/'predictions.json'
    path.write_text(json.dumps({'status': 'complete', 'results': [{'submission_id': s} for s in ids]}))
    with pytest.raises(ValueError, match='membership'):
        module.complete(path, ['work'])
