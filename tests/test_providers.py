"""Synthetic native-HTTP fixtures only; these tests are NOT a live model smoke."""
from copy import deepcopy
import json
from pathlib import Path
import time

from fastapi.testclient import TestClient
import httpx
from pydantic import ValidationError
import pytest

from test_contracts import request as grading_input, response as model_response
from test_api import decision, model
from learnloop.api import create_app
from learnloop.domain.contracts import ModelResponse, text_hash
from learnloop.providers.base import DisabledProvider, ProviderConfig, ProviderError
from learnloop.providers.ollama import OllamaProvider, write_pin
from learnloop.providers.prompts import PromptBundle
from learnloop.providers.runner import ProviderRunner
from learnloop.reviews import ReviewStore

DIGEST = 'a' * 64
TEMPLATE = 'synthetic template for adapter tests only'
CONFIG = ProviderConfig(provider='ollama')
PROMPTS = PromptBundle('Fixture system instructions, not production L1.', 'Fixture L2.', 'test-fixture-v1')
PIN = dict(provider='ollama',server_version='0.40.21',model=CONFIG.model,
           model_digest=DIGEST,quantization='Q4_K_M',chat_template_sha256=text_hash(TEMPLATE),context_length=32768)


def chat(payload=None, **changes):
    result = dict(model=CONFIG.model,message={'role':'assistant','content':json.dumps(payload or model_response(),ensure_ascii=False)},
                  done=True,done_reason='stop',prompt_eval_count=100,eval_count=50)
    return result | changes


class NativeFixture:
    def __init__(self, replies=None):
        self.replies = list(replies or [chat()])
        self.calls, self.chats = [], []
        self.version = '0.40.21'
        self.tags_count = 0
        self.changed_after = False
        self.tags = [{'name':CONFIG.model,'digest':'sha256:'+DIGEST,'size':986000000}]
        self.show = dict(template=TEMPLATE,modelfile='FROM /fixture/blobs/sha256-'+DIGEST,
            details={'quantization_level':'Q4_K_M','family':'qwen2'},
            model_info={'general.architecture':'qwen2','qwen2.context_length':32768},license='Apache-2.0')

    def __call__(self, req):
        self.calls.append(req.url.path)
        if req.url.path == '/api/version':
            return httpx.Response(200,json={'version':self.version})
        if req.url.path == '/api/tags':
            self.tags_count += 1
            tags = deepcopy(self.tags)
            if self.changed_after and self.tags_count > 1:
                tags[0]['digest'] = 'b'*64
            return httpx.Response(200,json={'models':tags})
        if req.url.path == '/api/show':
            assert json.loads(req.content) == {'model':CONFIG.model,'verbose':False}
            return httpx.Response(200,json=self.show)
        assert req.url.path == '/api/chat' and req.method == 'POST'
        self.chats.append(json.loads(req.content))
        assert self.replies, 'Hidden third generation attempt'
        reply = self.replies.pop(0)
        if isinstance(reply,Exception): raise reply
        if isinstance(reply,httpx.Response): return reply
        return httpx.Response(200,json=reply)


def adapter(fixture, config=CONFIG, **kwargs):
    return OllamaProvider(config,client=httpx.Client(transport=httpx.MockTransport(fixture)),
                          prompts=kwargs.get('prompts',PROMPTS),pin=kwargs.get('pin',PIN))


def generate(provider):
    return provider.generate(grading_input(),deadline=time.monotonic()+10)


def run(tmp_path, fixture, config=CONFIG):
    provider=adapter(fixture,config)
    store=ReviewStore(tmp_path/'reviews.sqlite3');store.initialize()
    rid,outcome,status=ProviderRunner(provider,config).grade(store,grading_input())
    with store.connect() as db:
        attempts=[dict(r) for r in db.execute('SELECT * FROM provider_attempts ORDER BY attempt_number')]
        validations=[dict(r) for r in db.execute('SELECT * FROM validation_runs ORDER BY rowid')]
    return store,rid,outcome,status,attempts,validations


def test_native_schema_payload_and_provenance():
    fixture=NativeFixture(); result=generate(adapter(fixture))
    assert result.error_code is None and result.request_sent
    payload=fixture.chats[0]
    assert payload['format']==ModelResponse.model_json_schema()
    assert payload['stream'] is False and payload['truncate'] is False and payload['shift'] is False
    assert payload['options']==dict(temperature=0.0,num_predict=1024,num_ctx=8192,seed=1729)
    assert payload['keep_alive']==0
    assert payload['messages'][0]==dict(role='system',content=PROMPTS.l1)
    data=json.loads(payload['messages'][1]['content'])
    assert data['data']['text']==grading_input().text
    assert set(data['data'])=={'assignment','rubric','text'}
    serialized=json.dumps(data)
    for key in ('student_id','submission_id','request_id','rubric_scores','grade_band','feedback','local_ml'):
        assert key not in serialized
    assert result.metadata['weights_sha256']==DIGEST
    assert result.metadata['model_digest']==DIGEST
    assert result.metadata['quantization']=='Q4_K_M'
    assert result.metadata['chat_template']==TEMPLATE
    assert result.usage.input_tokens==100 and result.usage.model_fee_usd is None


def test_native_union_schema_is_audited_and_keeps_same_response_contract():
    from learnloop.providers.wire_schema import response_schema
    fixture=NativeFixture()
    config=CONFIG.model_copy(update={'wire_schema_version':'scored_or_abstained_v2'})
    result=generate(adapter(fixture,config))
    schema=response_schema(grading_input(),'scored_or_abstained_v2')
    assert fixture.chats[0]['format']==schema
    assert result.metadata['wire_schema_version']=='scored_or_abstained_v2'
    assert result.metadata['wire_schema_sha256']==text_hash(json.dumps(schema,sort_keys=True,separators=(',',':')))
    assert result.error_code is None


def test_valid_round_uses_common_validator_and_private_audit(tmp_path):
    store,rid,outcome,status,attempts,validations=run(tmp_path,NativeFixture())
    result=outcome.accepted_result
    assert status==200 and result.grade_band=='Merit'
    assert result.criteria[0].evidence[0].occurrences[0].start==2
    assert len(attempts)==len(validations)==1
    assert json.loads(attempts[0]['metadata_json'])['model_digest']==DIGEST
    assert json.loads(attempts[0]['wire_response'])['message']['content']==validations[0]['raw_response']
    assert store.get_contract_input(rid)==grading_input()
    assert store.get(rid)['manual_review_required']


def test_schema_retry_preserves_fabrication_and_aggregates_usage(tmp_path):
    bad=model_response(); bad['criteria'][0]['evidence']=['FABRICATED']
    fixture=NativeFixture([chat(bad),chat()])
    _,_,outcome,status,attempts,validations=run(tmp_path,fixture)
    assert status==200 and len(fixture.chats)==2
    assert 'FABRICATED' in validations[0]['raw_response']
    assert validations[0]['accepted_result_json'] is None
    assert json.loads(validations[0]['issues_json'])
    assert any(i.code.startswith('prior_attempt:') for i in outcome.issues)
    assert outcome.accepted_result.usage.input_tokens==200
    assert outcome.accepted_result.usage.output_tokens==100
    assert outcome.accepted_result.usage.model_fee_usd is None
    assert len(attempts)==2
    retry_payload=json.loads(fixture.chats[1]['messages'][1]['content'])
    assert retry_payload['previous_validation_issue_codes']
    assert 'FABRICATED' not in json.dumps(retry_payload)


def test_transport_and_schema_share_two_attempts_and_manual_recovery(tmp_path):
    fixture=NativeFixture([httpx.ConnectError('private secret'),chat(message={'content':'{}'})])
    store,rid,outcome,status,attempts,validations=run(tmp_path,fixture)
    assert status==503 and outcome.accepted_result is None and len(fixture.chats)==2
    assert len(attempts)==2 and len(validations)==2
    assert attempts[0]['error_code']=='connection_refused'
    assert json.loads(attempts[0]['usage_json'])['input_tokens'] is None
    assert json.loads(attempts[1]['usage_json'])['input_tokens']==100
    from learnloop.reviews import DecisionInput
    assert store.decide(rid,DecisionInput.model_validate(decision()))['status']=='reviewed'


def test_unknown_failed_usage_not_treated_as_zero(tmp_path):
    fixture=NativeFixture([httpx.ReadTimeout('private secret'),chat()])
    _,_,outcome,status,attempts,_=run(tmp_path,fixture)
    assert status==200 and len(attempts)==2
    assert outcome.accepted_result.usage.input_tokens is None
    assert outcome.accepted_result.usage.model_fee_usd is None


@pytest.mark.parametrize('reply,code,retryable',[
    (httpx.ReadTimeout('secret'), 'provider_timeout', True),
    (httpx.ConnectError('secret'), 'connection_refused', True),
    (httpx.Response(404,json={'error':'model missing'}), 'model_missing', False),
    (httpx.Response(400,json={'error':'invalid schema format'}), 'provider_schema_unsupported', False),
    (httpx.Response(400,json={'error':'input too long'}), 'context_exhausted', False),
    (httpx.Response(500,json={'error':'out of memory'}), 'insufficient_memory', False),
    (httpx.Response(200,text='not JSON'), 'invalid_provider_json', True),
    (chat(done_reason='length'), 'output_limit_or_incomplete', False),
    (chat(model='another-model'), 'response_model_mismatch', False),
])
def test_native_failures(reply,code,retryable):
    fixture=NativeFixture([reply]); result=generate(adapter(fixture))
    assert result.error_code==code and result.retryable==retryable
    assert len(fixture.chats)==1
    assert result.usage.model_fee_usd is None


@pytest.mark.parametrize('change,code',[
    ('version','server_version_unsupported'),('template','provider_version_changed'),
    ('digest','provider_version_changed'),('absent','model_missing'),
    ('remote','remote_model_not_allowed'),('context','context_budget_exceeds_model'),
])
def test_metadata_checks_precede_generation(change,code):
    fixture=NativeFixture(); pin=deepcopy(PIN)
    if change=='version': fixture.version='0.4.0'
    if change=='template': fixture.show['template']='changed'
    if change=='digest': fixture.tags[0]['digest']='b'*64
    if change=='absent': fixture.tags=[]
    if change=='remote': fixture.show['remote_host']='https://example.invalid'
    if change=='context':
        fixture.show['model_info']['qwen2.context_length']=4096
        pin['context_length']=4096
    result=generate(adapter(fixture,pin=pin))
    assert result.error_code==code and not result.request_sent and not fixture.chats


def test_mutable_tag_change_during_generation_rejected_with_usage():
    fixture=NativeFixture(); fixture.changed_after=True
    result=generate(adapter(fixture))
    assert result.error_code=='provider_version_changed'
    assert result.raw_response and result.usage.output_tokens==50


def test_overlong_input_is_not_silently_truncated():
    fixture=NativeFixture()
    from learnloop.domain.contracts import from_legacy
    from test_baseline import value
    original=from_legacy(value('😀'*3000),'long')
    result=adapter(fixture).generate(original,deadline=time.monotonic()+10)
    assert result.error_code=='context_budget_exceeded' and not fixture.chats
    assert len(original.text)==3000


def test_missing_prompts_and_pin_and_disabled_do_not_generate(tmp_path):
    fixture=NativeFixture()
    config=CONFIG.model_copy(update={'l1_path':str(tmp_path/'absent'),'pin_path':str(tmp_path/'pin')})
    result=generate(adapter(fixture,config,prompts=None))
    assert result.error_code=='prompts_missing' and not fixture.calls
    result=generate(adapter(fixture,config,pin=None))
    assert result.error_code=='model_not_pinned' and not fixture.calls
    result=generate(DisabledProvider())
    assert result.error_code=='provider_disabled' and not result.request_sent


def test_pin_is_full_digest_and_not_overwritten(tmp_path):
    fixture=NativeFixture(); provider=adapter(fixture)
    path=tmp_path/'pin.json'
    first,created=write_pin(provider,path)
    assert created and first['model_digest']==DIGEST and first['weights_sha256']==DIGEST
    assert write_pin(provider,path)[1] is False
    fixture.show['template']='different'
    with pytest.raises(ProviderError,match='pin_exists_different_version'): write_pin(provider,path)
    assert json.loads(path.read_text())==first and not fixture.chats


@pytest.mark.parametrize('url',['https://example.com','http://127.0.0.1:11434/path','http://user:pass@localhost:11434','http://localhost:11434?q=x'])
def test_backend_configuration_is_local_only(url):
    with pytest.raises(ValidationError): ProviderConfig(base_url=url)


def test_api_uses_runner_and_never_exposes_wire_response(tmp_path,model):
    fixture=NativeFixture([httpx.Response(400,json={'error':'private-secret invalid schema <script>'})])
    runner=ProviderRunner(adapter(fixture),CONFIG)
    app=create_app(db_path=tmp_path/'api.sqlite3',provider_runner=runner)
    with TestClient(app) as client:
        result=client.post('/v1/grade/llm',json=grading_input().model_dump(mode='json'))
        assert result.status_code==503
        assert 'private-secret' not in result.text and '<script>' not in result.text
        rid=result.json()['review_id']
        assert client.get('/v1/reviews/'+rid).json()['manual_review_required']
        assert client.post('/reviews/'+rid+'/decision',json=decision()).status_code==200
        assert client.get('/v1/provider-status').json()['no_automatic_downloads']


def test_abstain_has_null_aggregate(tmp_path):
    raw=model_response()
    raw['criteria'][0].update(score=None,status='abstain',evidence=[])
    _,_,outcome,status,attempts,_=run(tmp_path,NativeFixture([chat(raw)]))
    assert status==200 and outcome.accepted_result.grade_band is None and len(attempts)==1


def test_two_timeouts_stop_and_preserve_both_unknown_usages(tmp_path):
    fixture=NativeFixture([httpx.ReadTimeout('one'),httpx.ReadTimeout('two')])
    _,_,outcome,status,attempts,_=run(tmp_path,fixture)
    assert status==504 and not outcome.accepted_result and len(fixture.chats)==2
    assert all(json.loads(a['usage_json'])['model_fee_usd'] is None for a in attempts)


def test_usage_on_http_failure_is_preserved(tmp_path):
    fixture=NativeFixture([httpx.Response(503,json={'error':'temporarily unavailable',
                                                  'prompt_eval_count':10,'eval_count':3}),chat()])
    _,_,outcome,status,_,_=run(tmp_path,fixture)
    assert status==200 and outcome.accepted_result.usage.input_tokens==110
    assert outcome.accepted_result.usage.output_tokens==53


def test_busy_does_not_call_provider_or_retry(tmp_path):
    fixture=NativeFixture(); runner=ProviderRunner(adapter(fixture),CONFIG)
    store=ReviewStore(tmp_path/'busy.sqlite3');store.initialize()
    runner.slot.acquire()
    try:
        rid,outcome,status=runner.grade(store,grading_input())
    finally:
        runner.slot.release()
    assert status==503 and outcome.issues[0].code=='provider_busy' and not fixture.calls
    assert store.get(rid)['status']=='awaiting_review'


def test_optional_seed_and_invalid_usage_counts():
    fixture=NativeFixture([chat(prompt_eval_count=True,eval_count=-1)])
    result=generate(adapter(fixture,CONFIG.model_copy(update={'seed':None})))
    assert 'seed' not in fixture.chats[0]['options']
    assert result.usage.input_tokens is None and result.usage.output_tokens is None


def test_default_disabled_api_requires_no_server_and_allows_manual(tmp_path,model):
    runner=ProviderRunner(DisabledProvider(),ProviderConfig())
    with TestClient(create_app(db_path=tmp_path/'disabled.sqlite3',provider_runner=runner)) as client:
        result=client.post('/v1/grade/llm',json=grading_input().model_dump(mode='json'))
        assert result.status_code==503
        rid=result.json()['review_id']
        saved=client.get('/v1/reviews/'+rid).json()
        assert saved['error']['code']=='provider_disabled' and 'отключена' in saved['error']['message']
        assert client.post('/reviews/'+rid+'/decision',json=decision()).status_code==200


def test_llm_api_success_uses_common_offsets_and_rejects_target_input(tmp_path,model):
    fixture=NativeFixture(); runner=ProviderRunner(adapter(fixture),CONFIG)
    with TestClient(create_app(db_path=tmp_path/'success.sqlite3',provider_runner=runner)) as client:
        result=client.post('/v1/grade/llm',json=grading_input().model_dump(mode='json'))
        assert result.status_code==200
        accepted=result.json()['outcome']['accepted_result']
        assert accepted['grade_band']=='Merit' and accepted['effective_mode']=='llm'
        assert accepted['criteria'][0]['evidence'][0]['occurrences'][0]['start']==2
        bad=grading_input().model_dump(mode='json') | {'grade_band':'Distinction'}
        assert client.post('/v1/grade/llm',json=bad).status_code==422
        assert len(fixture.chats)==1
