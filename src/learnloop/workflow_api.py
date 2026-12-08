"""Frontend-facing /api routes; same GradingService, no new model executor."""
from datetime import date
from typing import Literal
from fastapi import Query, HTTPException
from fastapi.responses import JSONResponse

from learnloop.domain.runs import TERMINAL
from learnloop.domain.workflow import SubmissionCreate, AnalysisStart, ReviewStart, ReviewDraft, ReviewFinalize
from learnloop.workflow_store import WorkflowStore, WorkflowError, log_event


def install_workflow_routes(app, store, service, storage_ready):
    workflow = WorkflowStore(store)
    app.state.workflow = workflow

    @app.exception_handler(WorkflowError)
    async def workflow_error(request, exc):
        return JSONResponse(status_code=exc.status, content={'error':{'code':exc.code, 'message':exc.message}})

    @app.get('/api/config')
    def config():
        return {'contract_version':'1.2.0', 'deployment':'localhost_demo', 'role_switch_is_authorization':False,
                'available_navigation':['Instructor','Director'], 'archive_reference_policy':'after_native_finalization_only'}

    @app.post('/api/submissions', status_code=201)
    def create_submission(request: SubmissionCreate):
        storage_ready()
        return workflow.create_submission(request)

    @app.get('/api/submissions')
    def list_submissions(limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0),
                         status: Literal['pending','draft','finalized'] | None = None,
                         search: str = Query(default='', max_length=128)):
        storage_ready()
        return workflow.submissions(limit, offset, status, search)

    @app.get('/api/submissions/{submission_id}')
    def submission(submission_id: str):
        storage_ready()
        return workflow.submission(submission_id)

    @app.post('/api/submissions/{submission_id}/runs')
    def start_analysis(submission_id: str, request: AnalysisStart):
        storage_ready()
        result = service.start(workflow.analysis_request(submission_id, request))
        return JSONResponse(status_code=200 if result.state in TERMINAL else 202, content=workflow.run(result.run_id))

    @app.get('/api/runs/{run_id}')
    def run(run_id: str):
        storage_ready()
        return workflow.run(run_id)

    @app.post('/api/submissions/{submission_id}/reviews', status_code=201)
    def start_review(submission_id: str, request: ReviewStart):
        storage_ready()
        return workflow.start_review(submission_id, request)

    @app.get('/api/reviews/{review_id}')
    def review(review_id: str):
        storage_ready()
        return workflow.review(review_id)

    @app.put('/api/reviews/{review_id}/draft')
    def draft(review_id: str, request: ReviewDraft):
        storage_ready()
        return workflow.save_draft(review_id, request)

    @app.post('/api/reviews/{review_id}/finalize')
    def finalize(review_id: str, request: ReviewFinalize):
        storage_ready()
        return workflow.finalize(review_id, request)

    @app.get('/api/reviews/{review_id}/history')
    def review_history(review_id: str):
        storage_ready()
        return workflow.review_history(review_id)

    @app.get('/api/submissions/{submission_id}/history')
    def submission_history(submission_id: str):
        storage_ready()
        return workflow.submission_history(submission_id)

    @app.get('/api/analytics/reviews')
    def review_analytics(date_from: date | None = None, date_to: date | None = None,
                         reviewer: str | None = Query(default=None, max_length=64)):
        storage_ready()
        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=422, detail='Дата начала должна быть не позже даты окончания.')
        return workflow.review_analytics(date_from, date_to, reviewer)

    @app.get('/api/analytics/summary')
    def analytics():
        storage_ready()
        return workflow.summary()

    @app.get('/api/reviews/{review_id}/reference')
    def reference(review_id: str):
        storage_ready()
        result = workflow.review(review_id)
        # Check before even opening the separate label file. Neither role/navigation
        # nor any client parameter can change this condition.
        if result['origin'] != 'native' or result['status'] != 'finalized':
            raise WorkflowError('reference_locked')
        labels = app.state.archive_labels
        label = labels.get(result['submission_id']) if labels is not None else None
        with store.connect() as db:
            log_event(db, 'reference_requested', result['submission_id'], run_id=result['run_id'], review_id=review_id,
                      reviewer=result['reviewer_pseudonym'], payload={'available':label is not None})
        return {'available':label is not None, 'reference':label}
