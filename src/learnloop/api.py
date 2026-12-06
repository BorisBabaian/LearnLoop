"""Local grading and persistent manual review API; no training or student delivery."""
from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
import sqlite3
import ipaddress

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from learnloop import __version__
from learnloop.domain.inputs import GradingInput, StrictRecord
from learnloop.grading_service import GradingFailure, GradingService
from learnloop.models.artifacts import DEFAULT_MODEL_ID
from learnloop.reviews import DecisionInput, ReviewResponse, ReviewStore, RevisionConflict
from learnloop.domain.contracts import (
    GradingInput as ContractInput, GradingResponse, SemanticAudit, ValidationRequest, ValidationOutcome, from_legacy,
)
from learnloop.domain.runs import RunRequest, RunResponse, DraftInput, TERMINAL
from learnloop.domain.validation import issue
from learnloop.run_store import IdempotencyConflict
from learnloop.validation_service import grade_stored, validate_external
from uuid import uuid4
from learnloop.providers.base import load_config as load_provider_config
from learnloop.providers.runner import ProviderRunner, make_provider, ERROR_MESSAGES

ROOT = Path(__file__).resolve().parents[2]
logger = logging.getLogger(__name__)


class ApiError(StrictRecord):
    code: str
    message: str
    details: list[dict[str, str]]


class ApiErrorResponse(StrictRecord):
    error: ApiError
    review_id: str | None
    saved: bool
    manual_review_available: bool
    review_url: str | None
    decision_url: str | None


def error_response(code, message, status, *, review_id=None, details=None):
    payload = ApiErrorResponse.model_validate({
        'error': {'code': code, 'message': message, 'details': details or []},
        'review_id': review_id, 'saved': review_id is not None,
        'manual_review_available': review_id is not None,
        'review_url': f'/reviews/{review_id}' if review_id else None,
        'decision_url': f'/reviews/{review_id}/decision' if review_id else None,
    })
    return JSONResponse(status_code=status, content=payload.model_dump())


def create_app(*, db_path: Path | None = None, model_id: str | None = None, timeout_seconds: float = 5.0,
               provider_runner=None, run_timeout_seconds=100, max_parallel_runs=1, labels_path: Path | None = None) -> FastAPI:
    store = ReviewStore(db_path or Path(os.environ.get('LEARNLOOP_DATABASE_PATH') or ROOT / 'data/local/reviews.sqlite3'))
    service = GradingService(model_id or os.environ.get('LEARNLOOP_MODEL_ID') or DEFAULT_MODEL_ID, timeout_seconds)
    def provider_factory():
        provider_config = load_provider_config(Path(os.environ.get('LEARNLOOP_PROVIDER_CONFIG') or ROOT/'configs/provider.toml'))
        return ProviderRunner(make_provider(provider_config), provider_config)
    service.bind(store, provider_runner=provider_runner, provider_factory=provider_factory,
                 run_timeout_seconds=run_timeout_seconds, max_parallel_runs=max_parallel_runs)

    @asynccontextmanager
    async def lifespan(app):
        app.state.storage_ready = False
        try:
            store.initialize()
            app.state.storage_ready = True
        except (OSError, sqlite3.Error, ValueError) as exc:
            logger.error('Review storage unavailable (%s)', type(exc).__name__)
        service.load()
        if service.load_error_type:
            logger.error('Local model unavailable (%s)', service.load_error_type)
        try:
            yield
        finally:
            service.close()

    app = FastAPI(title='LearnLoop local API', version=__version__, lifespan=lifespan,
                  description='Local single-operator MVP. Model suggestions require teacher review. No student delivery.',
                  docs_url='/docs', redoc_url=None,
                  responses={code: {'model': ApiErrorResponse} for code in (404, 409, 422, 500, 503, 504)})
    app.state.store = store
    app.state.grading_service = service
    app.state.storage_ready = False
    app.state.provider_runner = provider_runner
    from learnloop.archive_labels import ArchiveLabelStore
    configured_labels = labels_path or os.environ.get('LEARNLOOP_LABELS_DATABASE_PATH')
    if configured_labels and Path(configured_labels).resolve() == store.path.resolve():
        raise ValueError('Archive labels require a separate database')
    app.state.archive_labels = ArchiveLabelStore(configured_labels) if configured_labels else None

    @app.middleware('http')
    async def content_type_safety(request, call_next):
        peer = request.client.host if request.client else ''
        try: local_peer = ipaddress.ip_address(peer).is_loopback
        except ValueError: local_peer = peer == 'testclient'  # ASGI TestClient, not an HTTP-provided value.
        if not local_peer or request.url.hostname not in {'localhost','127.0.0.1','::1','testserver'}:
            return error_response('localhost_only', 'Этот MVP доступен только на localhost.', 403)
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error('Request failed (%s)', type(exc).__name__)
            response = error_response('internal_error', 'Не удалось обработать запрос. Сохраните ввод и повторите позже.', 500)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        if request.url.path in ('/', '/director') or request.url.path.startswith('/static/'):
            response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        return response

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error('Request failed (%s)', type(exc).__name__)
        return error_response('internal_error', 'Не удалось обработать запрос. Сохраните ввод и повторите позже.', 500)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        # FastAPI defaults can echo the original essay/feedback in validation errors.
        known = {'body', 'query', 'path', 'text', 'assignment', 'title', 'prompt', 'rubric', 'levels',
                 'band', 'label', 'descriptor', 'criterion', 'name', 'input', 'criteria', 'descriptors',
                 'schema_version', 'request_id', 'submission_id', 'assignment_id', 'text_hash',
                 'rubric_version', 'rubric_hash', 'scores', 'feedback', 'expected_revision',
                 'raw_response', 'run_id', 'reviewer', 'audited_at', 'judgment', 'reviewed_full_essay',
                 'absence_claim_checked', 'notes'}
        fields = [{'field': '.'.join(str(p) if isinstance(p, int) or p in known else 'unknown_field' for p in e['loc']),
                   'type': e['type']} for e in exc.errors()]
        return error_response('invalid_input', 'Проверьте текст, задание, рубрику и баллы. Изменения не сохранены.', 422, details=fields)

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request: Request, exc: sqlite3.Error):
        logger.error('Review storage error (%s)', type(exc).__name__)
        return error_response('storage_unavailable', 'Не удалось сохранить или прочитать данные. Сохраните ввод у себя и повторите запрос.', 503)

    @app.exception_handler(IdempotencyConflict)
    async def idempotency_conflict(request, exc):
        return error_response('idempotency_conflict', 'request_id уже использован для другого запроса или изменён исходный текст. Для нового анализа нужен новый request_id.', 409)

    @app.exception_handler(RevisionConflict)
    async def draft_conflict(request, exc):
        return error_response('revision_conflict', 'Загрузите последнюю версию черновика.', 409)

    def storage_ready():
        if not app.state.storage_ready:
            raise sqlite3.OperationalError('storage unavailable')

    from learnloop.workflow_api import install_workflow_routes
    install_workflow_routes(app, store, service, storage_ready)

    # Same-origin local cabinet; never serve repository/data directories.
    app.mount('/static', StaticFiles(directory=ROOT/'web/static'), name='static')

    @app.get('/', include_in_schema=False)
    def teacher_cabinet():
        return FileResponse(ROOT/'web/templates/index.html', media_type='text/html')

    @app.get('/director', include_in_schema=False)
    def director_view():
        # Demo navigation only; the page reads the same aggregate summary API.
        return FileResponse(ROOT/'web/templates/director.html', media_type='text/html')

    @app.post('/v1/runs', response_model=RunResponse)
    def start_run(request: RunRequest):
        storage_ready()
        try:
            run = service.start(request)
        except KeyError:
            return error_response('review_not_found', 'Работа не найдена.', 404)
        return JSONResponse(status_code=200 if run.state in TERMINAL else 202, content=run.model_dump(mode='json'))

    @app.get('/v1/run-evaluation')
    def run_evaluation():
        storage_ready()
        return {'scope': 'persisted runs, not a scored benchmark; retain failures and group by both modes',
                'rows': list(service.runs.store.evaluation_rows())}

    @app.get('/v1/runs/{run_id}', response_model=RunResponse)
    def get_run(run_id: str):
        storage_ready()
        try: return service.runs.store.get(run_id)
        except KeyError: return error_response('run_not_found', 'Запуск не найден.', 404)

    @app.get('/v1/runs/{run_id}/snapshot')
    def get_run_snapshot(run_id: str):
        storage_ready()
        try: return service.runs.store.snapshot(run_id)
        except KeyError: return error_response('run_not_found', 'Запуск не найден.', 404)

    @app.get('/v1/runs/{run_id}/events')
    def get_run_events(run_id: str):
        storage_ready()
        try: return service.runs.store.events(run_id)
        except KeyError: return error_response('run_not_found', 'Запуск не найден.', 404)

    @app.get('/v1/reviews/{review_id}/runs')
    def review_runs(review_id: str):
        storage_ready()
        try: store.get(review_id)
        except KeyError: return error_response('review_not_found', 'Работа не найдена.', 404)
        return service.runs.store.history(review_id)

    @app.get('/v1/reviews/{review_id}/draft')
    def get_draft(review_id: str):
        storage_ready()
        try: return service.runs.store.get_draft(review_id)
        except KeyError: return error_response('review_not_found', 'Работа не найдена.', 404)

    @app.put('/v1/reviews/{review_id}/draft')
    def save_draft(review_id: str, draft: DraftInput):
        storage_ready()
        try: return service.runs.store.save_draft(review_id, draft)
        except KeyError: return error_response('review_not_found', 'Работа не найдена.', 404)
        except ValueError: return error_response('invalid_draft_scores', 'Баллы черновика должны относиться к критериям этой работы.', 422)

    def compatible_grade(value, mode):
        run = service.wait(service.start(RunRequest(input=value, requested_mode=mode)).run_id)
        component = run.components.get(mode)
        outcome = component.outcome if component else ValidationOutcome(run_id=run.run_id, validation_status='rejected',
            accepted_result=None, issues=[issue(run.warnings[0] if run.warnings else 'run_failed')])
        status = 200 if outcome.accepted_result else (504 if any('timeout' in i.code for i in outcome.issues) or 'run_timeout' in run.warnings else 503)
        return JSONResponse(status_code=status, content=GradingResponse(review_id=run.review_id, outcome=outcome).model_dump(mode='json'))

    @app.get('/health')
    def health():
        # Liveness plus per-component availability; never a claim of product readiness.
        return {'status': 'ok', 'version': __version__, 'stage': 'grading_api',
                'application_ready': False, 'model_ready': service.model is not None,
                'manual_review_ready': app.state.storage_ready,
                'readiness': {'storage': app.state.storage_ready, 'local_ml_model': service.model is not None,
                              'local_ml_model_error': service.load_error_type,
                              'teacher_cabinet': (ROOT/'web/templates/index.html').is_file(),
                              'director_view': (ROOT/'web/templates/director.html').is_file(),
                              'llm_provider': 'not_checked_by_health',
                              'final_evaluation': False}}

    @app.post('/grade', response_model=ReviewResponse, deprecated=True)
    def grade(value: GradingInput):
        storage_ready()
        contract = from_legacy(value, str(uuid4()))
        review_id, outcome, error, status = grade_stored(store, service, contract, legacy_input=value)
        if error:
            return error_response(error['code'], error['message'], status, review_id=review_id)
        return store.get(review_id)

    @app.post('/v1/grade', response_model=GradingResponse,
              responses={code: {'model': GradingResponse | ApiErrorResponse} for code in (503, 504)})
    def grade_v1(value: ContractInput):
        storage_ready()
        return compatible_grade(value, 'local_ml')

    @app.post('/v1/validate', response_model=GradingResponse)
    def validate_v1(request: ValidationRequest):
        """External response validation only; this endpoint never invokes an LLM."""
        storage_ready()
        review_id, outcome = validate_external(store, request.input, request.raw_response)
        return GradingResponse(review_id=review_id, outcome=outcome)

    @app.get('/v1/provider-status')
    def provider_status():
        provider_runner = service.runs.provider
        return {'provider':provider_runner.config.provider, 'model':provider_runner.config.model,
                'configured':provider_runner.config.provider != 'disabled',
                'runtime_readiness':'checked_per_request', 'no_automatic_downloads':True}

    @app.post('/v1/grade/llm', response_model=GradingResponse,
              responses={code: {'model':GradingResponse | ApiErrorResponse} for code in (503,504)})
    def grade_llm(value: ContractInput):
        storage_ready()
        return compatible_grade(value, 'llm')

    @app.get('/v1/reviews/{review_id}')
    def review_v1(review_id: str):
        storage_ready()
        try:
            value = store.get_contract_input(review_id)
            record = store.get(review_id)
        except KeyError:
            return error_response('review_not_found', 'Работа не найдена.', 404)
        except ValueError:
            return error_response('legacy_review', 'Используйте прежний маршрут для этой работы.', 409)
        outcome = store.get_outcome(review_id)
        runs = service.runs.store.history(review_id)
        if runs:
            latest = runs[-1]
            selected = 'local_ml' if latest.effective_mode in ('local_ml', 'local_ml_fallback') else 'llm'
            component = latest.components.get(selected)
            outcome = component.outcome if component else None
            if not latest.primary:
                codes = [i.code for c in latest.components.values() for i in c.outcome.issues if i.severity == 'error']
                code = codes[0] if codes else (latest.warnings[0] if latest.warnings else 'manual_review_required')
                record['error'] = {'code': code, 'message': ERROR_MESSAGES.get(code, 'Полная оценка недоступна.') + ' Продолжите проверку вручную.'}
        return {'review_id': review_id, 'input': value.model_dump(mode='json'),
                'outcome': outcome.model_dump(mode='json') if outcome else None,
                'status': record['status'], 'revision': record['revision'], 'decisions': record['decisions'],
                'error': record['error'],
                'latest_run': runs[-1].model_dump(mode='json') if runs else None,
                'manual_review_required': record['manual_review_required']}

    @app.post('/v1/semantic-audits', status_code=201)
    def semantic_audit(form: SemanticAudit):
        storage_ready()
        try:
            audit_id = store.save_semantic_audit(form)
        except KeyError:
            return error_response('run_not_found', 'Запуск не найден.', 404)
        except ValueError:
            return error_response('invalid_audit_criterion', 'Критерий не относится к работе.', 422)
        return {'audit_id': audit_id, 'saved': True}

    @app.post('/reviews/manual', status_code=201, response_model=ReviewResponse)
    def start_manual(value: GradingInput):
        storage_ready()
        return store.get(store.create(value))

    @app.get('/reviews/{review_id}', response_model=ReviewResponse)
    def get_review(review_id: str):
        storage_ready()
        try:
            return store.get(review_id)
        except KeyError:
            return error_response('review_not_found', 'Работа не найдена.', 404)

    @app.post('/reviews/{review_id}/decision', response_model=ReviewResponse)
    def decide(review_id: str, decision: DecisionInput):
        storage_ready()
        try:
            return store.decide(review_id, decision)
        except KeyError:
            return error_response('review_not_found', 'Работа не найдена.', 404)
        except RevisionConflict:
            return error_response('revision_conflict', 'Загрузите актуальную версию работы перед сохранением.', 409, review_id=review_id)
        except ValueError:
            return error_response('invalid_scores', 'Укажите баллы 1–4 ровно для критериев сохранённой рубрики.', 422, review_id=review_id)

    return app
