"""Unified grading entry point: trusted local inference and persistent mode runs."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from threading import BoundedSemaphore

from learnloop.models.artifacts import load_trusted
from learnloop.models.baseline import LocalPrediction


class GradingFailure(Exception):
    def __init__(self, code, message, http_status):
        self.code, self.message, self.http_status = code, message, http_status


class GradingService:
    def __init__(self, model_id, timeout_seconds=5.0):
        self.model_id = model_id
        self.timeout_seconds = timeout_seconds
        self.model = None
        self.load_error_type = None
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='learnloop-predict')
        self.available = BoundedSemaphore(1)

    def load(self):
        try:
            self.model = load_trusted(self.model_id)
        except Exception as exc:
            # Do not expose paths, artifact bytes or exception messages to clients.
            self.load_error_type = type(exc).__name__

    def close(self):
        if hasattr(self, 'runs'):
            self.runs.close()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def infer(self, value, *, timeout_seconds=None):
        if self.model is None:
            raise GradingFailure('model_unavailable', 'Модель недоступна. Работа сохранена для ручной проверки.', 503)
        if not self.available.acquire(blocking=False):
            raise GradingFailure('model_busy', 'Модель занята. Продолжите ручную проверку.', 503)
        try:
            future = self.pool.submit(self.model.predict, value)
        except Exception:
            self.available.release()
            raise GradingFailure('inference_failed', 'Обработка недоступна. Продолжите ручную проверку.', 503) from None
        future.add_done_callback(lambda _: self.available.release())
        try:
            return future.result(timeout=min(self.timeout_seconds, timeout_seconds) if timeout_seconds is not None else self.timeout_seconds)
        except FutureTimeout:
            # A running Python thread cannot be safely killed. It holds the single
            # slot until done; its late result is discarded and never updates SQLite.
            raise GradingFailure('model_timeout', 'Модель не ответила вовремя. Продолжите ручную проверку.', 504) from None
        except Exception:
            raise GradingFailure('inference_failed', 'Не удалось получить оценку модели. Продолжите ручную проверку.', 503) from None
    def predict(self, value):
        """Legacy adapter; HTTP/CLI use the common versioned validator instead."""
        result = self.infer(value)
        try:
            prediction = LocalPrediction.model_validate(result.model_dump())
            applicable = {c.criterion for c in value.rubric}
            if set(prediction.scores) | set(prediction.unsupported_criteria) != applicable:
                raise ValueError('Response criteria mismatch')
            return prediction
        except Exception:
            raise GradingFailure('invalid_model_output', 'Ответ модели не прошёл проверку. Продолжите ручную проверку.', 503) from None

    def bind(self, store, *, provider_runner=None, provider_factory=None, run_timeout_seconds=100, max_parallel_runs=1):
        from learnloop.run_service import RunCoordinator
        self.runs = RunCoordinator(self, store, provider_runner=provider_runner, provider_factory=provider_factory,
                                   timeout_seconds=run_timeout_seconds, max_parallel=max_parallel_runs)
        return self

    def start(self, request):
        return self.runs.start(request)

    def wait(self, run_id):
        return self.runs.wait(run_id)
