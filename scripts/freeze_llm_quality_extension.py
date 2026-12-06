"""Freeze one declared observation-first extension after Q/R complete; no targets."""
import importlib.util
import json
from pathlib import Path
from improve_llm_dev import ROOT,CODE,save_new
from learnloop.data.model_exports import load_dev_inputs,dev_grading_input
from learnloop.domain.contracts import text_hash
from learnloop.providers.base import ProviderConfig
from learnloop.providers.prompts import PromptBundle
from learnloop.providers.wire_schema import response_schema

base=json.loads((ROOT/'manifest.json').read_text())
snapshot=Path('artifacts/llm_quality_v2/pre_s_sources')
for path,digest in base['code_sha256'].items():
    assert text_hash((snapshot/path).read_text())==digest
prior={}
for condition in ('Q','R'):
    for scope in ('controls','tuning'):
        path=ROOT/f'{condition}-{scope}.json'
        assert json.loads(path.read_text())['status']=='complete'
        prior[str(path)]=text_hash(path.read_text())
config=ProviderConfig.model_validate(base['configs']['Q']).model_copy(update={
    'wire_schema_version':'source_observation_first_v4','prompt_version':'learnloop-rubric-v6',
    'l1_path':'prompts/llm/learnloop-rubric-v6/L1.txt','l2_path':'prompts/llm/learnloop-rubric-v6/L2.txt'})
inputs,_,hashes=load_dev_inputs();assert hashes==base['input_hashes']
spec=importlib.util.spec_from_file_location('preserved_wire_schema',snapshot/'src/learnloop/providers/wire_schema.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
pin=json.loads(Path(config.pin_path).read_text());bounds=[]
for sid in base['tuning_ids']+base['confirmation_ids']:
    value=dev_grading_input(inputs[sid],'preflight')
    for version in ('scored_or_abstained_v2','source_quotes_v3'):
        assert json.dumps(old.response_schema(value,version))==json.dumps(response_schema(value,version))
    bounds.append(sum(len(m['content'].encode()) for m in PromptBundle.load(config).messages(value))
                  +len(pin['chat_template'].encode())+512+config.max_output_tokens)
assert max(bounds)<=config.context_budget
prompt=PromptBundle.load(config).metadata()
save_new(Path('prompts/llm/learnloop-rubric-v6.manifest.json'),prompt | {
    'files':{'L1':config.l1_path,'L2':config.l2_path},'authored_on':'2026-12-06',
    'reason':'Brief observation before score; explicit assessability before low grade; declared single extension'})
record={'base_manifest_sha256':text_hash((ROOT/'manifest.json').read_text()),
    'protocol_sha256':text_hash(Path('docs/llm_quality_v2_extension.md').read_text()),
    'prior_source_snapshot':str(snapshot),'prior_prediction_hashes':prior,
    'config':config.model_dump(),'prompt':prompt,
    'code_sha256':{str(p):text_hash(p.read_text()) for p in CODE},
    'legacy_G_Q_schemas_byte_order_equal_on_24_dev':True,
    'max_conservative_input_plus_output':max(bounds),'test_data_used':False,'target_reads':False}
save_new(ROOT/'extension.json',record)
print('S frozen; G/Q schemas unchanged on 24 dev inputs; max context estimate',max(bounds))
