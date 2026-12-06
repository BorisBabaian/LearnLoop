"""The only retry coordinator: at most two rounds across transport AND validation."""
from dataclasses import replace
from datetime import datetime, timezone
from threading import Lock
import time
from uuid import uuid4

from learnloop.domain.contracts import Latency, Timestamps, Usage, ValidationOutcome, text_hash
from learnloop.domain.validation import RunContext, issue, rejected, validate_response
from learnloop.providers.base import DisabledProvider, ProviderResponse
from learnloop.providers.ollama import OllamaProvider

ERROR_MESSAGES = {
    'provider_disabled':'LLM отключена в настройках сервера.',
    'prompts_missing':'Не добавлены утверждённые L1/L2 или версия промптов.',
    'model_not_pinned':'Сначала зафиксируйте установленную модель командой provider-pin.',
    'model_missing':'Указанная модель не установлена в Ollama.',
    'connection_refused':'Локальный сервер Ollama недоступен. Проверьте его запуск.',
    'provider_timeout':'Ollama не завершила ответ за отведённое время.',
    'context_budget_exceeded':'Весь текст, задание и рубрика не помещаются в бюджет контекста. Ничего не обрезано.',
    'context_budget_exceeds_model':'Настроенный контекст превышает ёмкость модели.',
    'context_exhausted':'Сервер сообщил о нехватке контекста.',
    'server_version_unsupported':'Эта версия Ollama ещё не проверена адаптером.',
    'provider_version_changed':'Модель, шаблон или версия сервера отличаются от зафиксированных.',
    'provider_schema_unsupported':'Сервер не принял формат ответа или настройки запроса.',
    'output_limit_or_incomplete':'Ответ не завершён: проверьте лимит выходных токенов.',
    'insufficient_memory':'Сервер сообщил о нехватке памяти.',
    'provider_busy':'Другая проверка LLM ещё выполняется.',
    'evidence_catalog_too_large':'Слишком много фрагментов для выбора цитат. Текст сохранён целиком; продолжите вручную.',
    'evidence_catalog_empty':'В тексте нет доступных фрагментов для цитирования. Продолжите вручную.',
}


def make_provider(config):
    return DisabledProvider() if config.provider == 'disabled' else OllamaProvider(config)


def total_usage(usages):
    def total(field):
        values = [getattr(u,field) for u in usages]
        return sum(values) if all(v is not None for v in values) else None
    return Usage(input_tokens=total('input_tokens'), output_tokens=total('output_tokens'), model_fee_usd=total('model_fee_usd'))


class ProviderRunner:
    def __init__(self, provider, config):
        self.provider, self.config = provider, config
        self.slot = Lock()

    def grade(self, store, value, *, review_id=None, parent_run_id=None, deadline=None):
        request_started, request_clock = datetime.now(timezone.utc), time.monotonic()
        review_id = review_id or store.create(value.to_model_input(), 'llm:' + self.config.provider, contract_input=value)
        saved = store.get_run_input(parent_run_id) if parent_run_id else store.get_contract_input(review_id)
        acquired = self.slot.acquire(blocking=False)
        deadline = min(deadline, time.monotonic() + self.config.timeout) if deadline is not None else time.monotonic() + self.config.timeout
        usages, previous_codes = [], ()
        try:
            for number in range(1, 3):  # Shared budget; no inner transport/schema retry loops.
                started, clock = datetime.now(timezone.utc), time.monotonic()
                if time.monotonic() >= deadline:
                    response = ProviderResponse(None,Usage(),{'provider':self.config.provider},'provider_timeout')
                elif not acquired:
                    response = ProviderResponse(None,Usage(),{'provider':self.config.provider},'provider_busy')
                else:
                    try:
                        response = self.provider.generate(saved, deadline=deadline, retry_issues=previous_codes)
                    except Exception:
                        # Last-resort sanitized failure; never invent a provider response.
                        response = ProviderResponse(None,Usage(),{'provider':self.config.provider},'provider_internal_error')
                completed = datetime.now(timezone.utc)
                usages.append(response.usage)
                metadata = response.metadata
                model = metadata.get('model', self.config.model)
                model_version = f"{self.config.provider}:{model}@{metadata.get('model_digest','unresolved')}"
                prompt_version = metadata.get('prompt_version','unavailable')
                if metadata.get('l1_sha256'):
                    prompt_version += ':' + text_hash(metadata['l1_sha256']+metadata['l2_sha256']+metadata.get('assembly_version','legacy')+metadata.get('wire_schema_sha256','legacy'))
                context = RunContext(str(uuid4()), 'llm','llm','inference',model_version,prompt_version,
                    started,completed,(time.monotonic()-clock)*1000,response.usage)
                if response.error_code:
                    audit = rejected(response.raw_response,context,[issue(response.error_code)],'ollama_chat_v1')
                    may_retry = response.retryable
                else:
                    audit = validate_response(saved,response.raw_response or '',context)
                    may_retry = audit.outcome.validation_status == 'rejected'
                codes = tuple(i.code for i in audit.outcome.issues if i.severity == 'error')
                success = audit.outcome.accepted_result is not None
                final = success or not may_retry or number == 2 or time.monotonic() >= deadline
                if success:
                    warnings = [issue('prior_attempt:' + c,severity='warning') for c in previous_codes]
                    result = audit.outcome.accepted_result.model_copy(update={
                        'usage':total_usage(usages), 'issues':audit.outcome.issues + warnings,
                        'latency':Latency(total_ms=(time.monotonic()-request_clock)*1000),
                        'timestamps':Timestamps(started_at=request_started,completed_at=datetime.now(timezone.utc))})
                    outcome = ValidationOutcome(run_id=context.run_id, validation_status=result.validation_status,
                        issues=result.issues,accepted_result=result)
                    audit = replace(audit,outcome=outcome)
                record = {'attempt_number':number,'request_sent':response.request_sent,
                    'usage':response.usage.model_dump(), 'provider_metadata':metadata,
                    'error_code':response.error_code or ('validation_rejected' if not success else None),
                    'wire_response':response.wire_response, 'started_at':started.isoformat(),'completed_at':completed.isoformat()}
                store.finish_validation(review_id,audit,finalize=final and parent_run_id is None,provider_record=record,
                    parent_run_id=parent_run_id,
                    error=None if success else {'code':codes[0] if codes else 'provider_failed',
                        'message':ERROR_MESSAGES.get(codes[0] if codes else '', 'LLM не дала проверенный ответ.')
                                  + ' Работа сохранена для ручной проверки.'})
                if final:
                    status = 200 if success else (504 if 'provider_timeout' in codes else 503)
                    return review_id,audit.outcome,status
                previous_codes = codes  # No raw response, labels, ML output or essay interpolation on retry.
        finally:
            if acquired:
                self.slot.release()
