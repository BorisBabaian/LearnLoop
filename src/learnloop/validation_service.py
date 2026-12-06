"""Shared orchestration for stored inputs, raw audit and accepted results."""
from datetime import datetime, timezone
import json
import time
from uuid import uuid4

from learnloop.domain.contracts import Usage
from learnloop.domain.validation import RunContext, issue, rejected, validate_response
from learnloop.grading_service import GradingFailure
from learnloop.models.baseline import LocalPrediction


def context(started, start_clock, *, mode, execution, model):
    return RunContext(run_id=str(uuid4()), requested_mode=mode, effective_mode=mode, execution=execution,
        model_version=model, prompt_version='not_used' if mode == 'local_ml' else 'external_unverified',
        started_at=started, completed_at=datetime.now(timezone.utc), latency_ms=(time.perf_counter()-start_clock)*1000,
        usage=Usage(model_fee_usd=0.0 if mode == 'local_ml' else None))


def grade_stored(store, service, value, *, legacy_input=None, review_id=None, parent_run_id=None, deadline=None):
    review_id = review_id or store.create(legacy_input or value.to_model_input(), service.model_id, contract_input=value)
    # Quote checks use the immutable saved copy, never an edited request buffer.
    saved = store.get_run_input(parent_run_id) if parent_run_id else store.get_contract_input(review_id)
    started, clock = datetime.now(timezone.utc), time.perf_counter()
    error, prediction, status_code = None, None, 200
    try:
        if deadline is not None and time.monotonic() >= deadline:
            raise GradingFailure('model_timeout', 'Работа сохранена для ручной проверки.', 504)
        output = service.infer(saved.to_model_input(), timeout_seconds=max(0.001, deadline-time.monotonic())) if deadline is not None else service.infer(saved.to_model_input())
        if hasattr(output, 'model_dump_json'):
            raw = output.model_dump_json()
        elif isinstance(output, str):
            raw = output
        else:
            raw = json.dumps(output, ensure_ascii=False, allow_nan=False)
        run = context(started, clock, mode='local_ml', execution='inference', model=service.model_id)
        audit = validate_response(saved, raw, run, response_format='local_prediction_v0')
        if audit.outcome.accepted_result is not None:
            prediction = LocalPrediction.model_validate_json(raw)  # Legacy view of the same accepted response.
        else:
            error = {'code': 'invalid_model_output', 'message': 'Ответ модели отклонён. Продолжите ручную проверку.'}
            status_code = 503
    except GradingFailure as exc:
        run = context(started, clock, mode='local_ml', execution='inference', model=service.model_id)
        audit = rejected(None, run, [issue(exc.code)], 'local_prediction_v0')
        error, status_code = {'code': exc.code, 'message': exc.message}, exc.http_status
    except (TypeError, ValueError):
        run = context(started, clock, mode='local_ml', execution='inference', model=service.model_id)
        audit = rejected(None, run, [issue('unserializable_model_output')], 'local_prediction_v0')
        error, status_code = {'code':'invalid_model_output','message':'Ответ модели отклонён. Продолжите ручную проверку.'}, 503
    store.finish_validation(review_id, audit, prediction=prediction, error=error,
                            finalize=parent_run_id is None, parent_run_id=parent_run_id)
    return review_id, audit.outcome, error, status_code


def validate_external(store, value, raw):
    review_id = store.create(value.to_model_input(), contract_input=value)
    saved = store.get_contract_input(review_id)
    started, clock = datetime.now(timezone.utc), time.perf_counter()
    run = context(started, clock, mode='llm', execution='validation_only', model='external_unverified')
    audit = validate_response(saved, raw, run)
    store.finish_validation(review_id, audit)
    return review_id, audit.outcome
