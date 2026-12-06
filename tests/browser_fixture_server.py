"""Explicit SYNTHETIC browser QA only. Never used by production create_app.
Start with uvicorn browser_fixture_server:app --app-dir tests on loopback.
Both seed texts and LLM replies are authored fixtures; no model quality claim.

Scenarios (by submission ID): normal, partial (one fabricated quote), error (provider
refused), quotes (emoji/ZWJ, Cyrillic, line breaks, quote marks, overlapping and repeated
quotes) and hard (long text, slow 45 s provider for polling/reload checks).
Lost-response simulation: write "METHOD /api/path-prefix" into <DB>.lose-next; the next
matching request is committed normally, then its response is held for 25 s so the browser
deadline (20 s) fires with an unknown outcome. The flag file is consumed once.
"""
import asyncio
import json
import os
from pathlib import Path
import time
from learnloop.api import create_app
from learnloop.providers.base import ProviderConfig, ProviderResponse
from learnloop.providers.runner import ProviderRunner
from learnloop.domain.contracts import GradingInput, Usage, text_hash
from learnloop.domain.workflow import SubmissionCreate
from learnloop.reviews import ReviewStore
from learnloop.workflow_store import WorkflowStore
from test_contracts import request

QUOTES_TEXT=('👩‍🏫 Учитель сказал: «Довод» важен.\n'
             'Первая строка мысли\nвторая строка мысли.\n'
             'Он написал "цитату в кавычках" и снова «Довод».\n'
             'Мама мыла раму 😀 <img src=x onerror=alert(1)> конец.')
QUOTES_EVIDENCE=[['Мама мыла','мыла раму','строка мысли\nвторая'],['«Довод»','"цитату в кавычках"'],['👩‍🏫 Учитель']]
HARD_TEXT='\n\n'.join(f'Абзац {i}. «Довод» требует проверки источника; аргумент развивается, но вывод остаётся спорным.'
                         for i in range(1,61))

class SyntheticProvider:
    def generate(self,value,*,deadline,retry_issues=()):
        time.sleep(45 if 'hard' in value.submission_id else .8)
        if 'error' in value.submission_id:
            return ProviderResponse(None,Usage(),{'provider':'synthetic-browser-fixture'},'connection_refused')
        criteria=[{'criterion':c.criterion,'score':3,'short_rationale':'SYNTHETIC UI fixture <img src=x onerror=alert(1)>',
                   'evidence':['«Довод»'],'status':'scored','warnings':[]} for c in value.criteria]
        if 'partial' in value.submission_id:criteria[0]['evidence']=['FABRICATED FIXTURE']
        if 'quotes' in value.submission_id:
            for c,quotes in zip(criteria,QUOTES_EVIDENCE):c['evidence']=quotes
        return ProviderResponse(json.dumps({'criteria':criteria}),Usage(),{'provider':'synthetic-browser-fixture'})

def seed(name,text=None):
    value=request().model_dump(mode='json')
    value.update(submission_id='synthetic-ui-'+name,request_id='synthetic-ui-'+name)
    if text:value.update(text=text,text_hash=text_hash(text))
    return GradingInput.model_validate(value)

path=Path(os.environ['LEARNLOOP_BROWSER_QA_DB'])
store=ReviewStore(path);store.initialize();workflow=WorkflowStore(store)
existing={x['source_submission_id'] for x in workflow.submissions(200,0)['items']}
for name,text in (('normal',None),('partial',None),('error',None),('quotes',QUOTES_TEXT),('hard',HARD_TEXT)):
    if 'synthetic-ui-'+name not in existing:
        workflow.create_submission(SubmissionCreate(input=seed(name,text),data_version='synthetic-browser-qa-v1'))
# Optional catalog size for pagination checks (LEARNLOOP_BROWSER_QA_BULK=60).
for n in range(1,int(os.environ.get('LEARNLOOP_BROWSER_QA_BULK','0'))+1):
    if f'synthetic-ui-bulk-{n:03d}' not in existing:
        workflow.create_submission(SubmissionCreate(input=seed(f'bulk-{n:03d}',f'Синтетическая работа {n}. «Довод» и вывод.'),
                                                    data_version='synthetic-browser-qa-v1'))
app=create_app(db_path=path,provider_runner=ProviderRunner(SyntheticProvider(),ProviderConfig(provider='ollama',model='synthetic-fixture',prompt_version='synthetic-fixture')))

LOSE_FLAG=path.with_name(path.name+'.lose-next')

@app.middleware('http')
async def lose_response_once(request,call_next):
    response=await call_next(request)  # The request is committed exactly as in production.
    if LOSE_FLAG.exists():
        method,_,prefix=LOSE_FLAG.read_text().strip().partition(' ')
        if request.method==method and request.url.path.startswith(prefix):
            LOSE_FLAG.unlink()
            await asyncio.sleep(25)
    return response
