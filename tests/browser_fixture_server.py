"""Explicit SYNTHETIC browser QA only. Never used by production create_app.
Start with uvicorn browser_fixture_server:app --app-dir tests on loopback.
Both seed texts and LLM replies are authored fixtures; no model quality claim.
"""
import json
import os
from pathlib import Path
import time
from learnloop.api import create_app
from learnloop.providers.base import ProviderConfig, ProviderResponse
from learnloop.providers.runner import ProviderRunner
from learnloop.domain.contracts import Usage
from learnloop.domain.workflow import SubmissionCreate
from learnloop.reviews import ReviewStore
from learnloop.workflow_store import WorkflowStore
from test_contracts import request

class SyntheticProvider:
    def generate(self,value,*,deadline,retry_issues=()):
        time.sleep(.8)
        if 'error' in value.submission_id:
            return ProviderResponse(None,Usage(),{'provider':'synthetic-browser-fixture'},'connection_refused')
        criteria=[{'criterion':c.criterion,'score':3,'short_rationale':'SYNTHETIC UI fixture <img src=x onerror=alert(1)>',
                   'evidence':['«Довод»'],'status':'scored','warnings':[]} for c in value.criteria]
        if 'partial' in value.submission_id:criteria[0]['evidence']=['FABRICATED FIXTURE']
        return ProviderResponse(json.dumps({'criteria':criteria}),Usage(),{'provider':'synthetic-browser-fixture'})

path=Path(os.environ['LEARNLOOP_BROWSER_QA_DB'])
store=ReviewStore(path);store.initialize();workflow=WorkflowStore(store)
for name in ('normal','partial','error'):
    value=request().model_copy(update={'submission_id':'synthetic-ui-'+name,'request_id':'synthetic-ui-'+name})
    workflow.create_submission(SubmissionCreate(input=value,data_version='synthetic-browser-qa-v1'))
app=create_app(db_path=path,provider_runner=ProviderRunner(SyntheticProvider(),ProviderConfig(provider='ollama',model='synthetic-fixture',prompt_version='synthetic-fixture')))
