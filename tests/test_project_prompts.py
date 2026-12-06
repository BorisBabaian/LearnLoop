"""Check production prompt assembly without claiming behavioral LLM guarantees."""
import json
from pathlib import Path

from test_contracts import request
from learnloop.providers.base import load_config
from learnloop.providers.prompts import PromptBundle

ROOT = Path(__file__).resolve().parents[1]


def test_project_prompts_are_versioned_and_keep_original_data(monkeypatch):
    monkeypatch.chdir(ROOT)
    config = load_config(Path('configs/provider.toml'))
    bundle = PromptBundle.load(config)
    assert bundle.version == 'learnloop-rubric-v6'
    manifest = json.loads(Path('prompts/llm/learnloop-rubric-v6.manifest.json').read_text())
    for key, value in bundle.metadata().items():
        assert manifest[key] == value
    assert bundle.metadata()['l1_sha256'] != bundle.metadata()['l2_sha256']
    value = request()
    messages = bundle.messages(value)
    assert messages[0] == {'role':'system','content':Path(config.l1_path).read_text()
                          + '\n\nTask instructions (L2):\n' + Path(config.l2_path).read_text()}
    payload = json.loads(messages[1]['content'])
    assert 'instructions' not in payload
    assert payload['data']['text'] == value.text
    assert payload['data']['assignment']['prompt'] == value.prompt
    assert payload['data']['rubric'] == [c.model_dump(mode='json') for c in value.criteria]
    assert set(payload['data']) == {'assignment','rubric','text'}
    assert 'previous_validation_issue_codes' not in payload
    # Historical prompts must remain reproducible after activating v6.
    from learnloop.domain.contracts import text_hash
    for version in ('v1', 'v2', 'v3', 'v4', 'v5'):
        old = json.loads(Path(f'prompts/llm/learnloop-rubric-{version}.manifest.json').read_text())
        assert text_hash(Path(old['files']['L1']).read_text()) == old['l1_sha256']
        assert text_hash(Path(old['files']['L2']).read_text()) == old['l2_sha256']
    selection = json.loads(Path('reports/llm_quality_v2/selection.json').read_text())
    assert config.model_dump() == selection['config']
