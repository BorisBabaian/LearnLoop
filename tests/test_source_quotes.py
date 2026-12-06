import json
import time

import pytest
from test_baseline import value
from test_providers import NativeFixture, adapter, CONFIG, run
from learnloop.domain.contracts import from_legacy, ModelResponse
from learnloop.providers.base import ProviderError
from learnloop.providers.evidence_catalog import quote_candidates
from learnloop.providers.wire_schema import response_schema


def test_source_candidates_are_exact_deterministic_and_preserve_unicode():
    text = '  Привет 😀! «Цена — $19.50».\r\n\r\nОшибка spellling. Ещё строка.\nПривет 😀!'
    choices = quote_candidates(text)
    assert choices == quote_candidates(text)
    assert len(choices) == len(set(choices))
    assert all(c and c in text for c in choices)
    assert 'Привет 😀!' in choices and '«Цена — $19.50».' in choices
    assert 'Ошибка spellling.' in choices
    assert 'Ошибка spelling.' not in choices


@pytest.mark.parametrize('text', ['word\n' * 0, '  \r\n'])
def test_empty_catalog_rejected(text):
    with pytest.raises(ProviderError, match='evidence_catalog_empty'):
        quote_candidates(text)


def test_catalog_limit_fails_instead_of_truncating():
    with pytest.raises(ProviderError, match='evidence_catalog_too_large'):
        quote_candidates('\n'.join(f'Unique sentence {i}.' for i in range(257)))
    with pytest.raises(ProviderError, match='evidence_catalog_too_large'):
        quote_candidates('a' * 131073)


def test_native_quote_enum_uses_only_essay_not_assignment_or_labels():
    original = ModelResponse.model_json_schema()
    inp = from_legacy(value('Мой текст 😀. Second sentence.'), 'request')
    schema = response_schema(inp, 'source_quotes_v3')
    evidence = schema['$defs']['ScoredSuggestion']['properties']['evidence']
    assert evidence['minItems'] == 1 and evidence['maxItems'] == 2
    assert evidence['items']['enum'] == quote_candidates(inp.text)
    assert inp.prompt not in evidence['items']['enum']
    assert ModelResponse.model_json_schema() == original
    assert 'enum' not in response_schema(inp, 'scored_or_abstained_v2')['$defs']['ScoredSuggestion']['properties']['evidence']['items']
    assert schema['$defs']['AbstainedSuggestion']['properties']['score'] == {'type':'null'}


def test_adapter_records_exact_catalog_and_preserves_input():
    fixture = NativeFixture()
    config = CONFIG.model_copy(update={'wire_schema_version':'source_quotes_v3'})
    inp = from_legacy(value('Original. Другой фрагмент 😀.'), 'request')
    result = adapter(fixture,config).generate(inp,deadline=time.monotonic()+10)
    assert result.error_code is None
    assert result.metadata['evidence_selection'] == 'lines_and_sentences_v1'
    assert result.metadata['evidence_choice_count'] == len(quote_candidates(inp.text))
    payload = fixture.chats[0]
    assert json.loads(payload['messages'][1]['content'])['data']['text'] == inp.text
    assert payload['format']['$defs']['ScoredSuggestion']['properties']['evidence']['items']['enum'] == quote_candidates(inp.text)


def test_grammar_is_not_a_substitute_for_validator(tmp_path):
    from test_contracts import response
    from test_providers import chat
    bad = response()
    bad['criteria'][0]['evidence'] = ['FABRICATED QUOTE OUTSIDE THE SOURCE']
    fixture = NativeFixture([chat(bad),chat(bad)])
    config = CONFIG.model_copy(update={'wire_schema_version':'source_quotes_v3'})
    _,_,outcome,_,attempts,validations = run(tmp_path,fixture,config)
    assert outcome.validation_status == 'rejected'
    assert any(i.code == 'quote_not_in_essay' for i in outcome.issues)
    assert len(attempts) == 2 and len(validations) == 2
    assert all('FABRICATED QUOTE' in row['raw_response'] for row in validations)


def test_observation_first_schema_and_hash_preserve_generation_order():
    from learnloop.domain.contracts import text_hash
    fixture=NativeFixture()
    config=CONFIG.model_copy(update={'wire_schema_version':'source_observation_first_v4'})
    inp=from_legacy(value('Original source. Another detail.'),'request')
    result=adapter(fixture,config).generate(inp,deadline=time.monotonic()+10)
    assert result.error_code is None
    schema=fixture.chats[0]['format']
    expected=['criterion','short_rationale','evidence','status','score','warnings']
    for name in ('ScoredSuggestion','AbstainedSuggestion'):
        assert list(schema['$defs'][name]['properties'])==expected
        assert schema['$defs'][name]['required']==expected
    assert result.metadata['wire_schema_hash_format']=='ordered_json_ascii_v1'
    assert result.metadata['wire_schema_sha256']==text_hash(json.dumps(schema,separators=(',',':')))
    assert result.metadata['wire_schema_sha256']!=text_hash(json.dumps(schema,sort_keys=True,separators=(',',':')))
    assert list(response_schema(inp,'source_quotes_v3')['$defs']['ScoredSuggestion']['properties'])!=expected
