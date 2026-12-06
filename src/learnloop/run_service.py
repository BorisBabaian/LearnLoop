"""Private coordinator behind GradingService; no labels, training or student send."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from threading import BoundedSemaphore, Lock, Timer
import time

from learnloop.domain.contracts import GradingInput
from learnloop.domain.runs import ComponentResult, RunRequest, TERMINAL, DISAGREEMENT_POLICY
from learnloop.domain.validation import RunContext, valid_parts
from learnloop.domain.contracts import Usage
from learnloop.providers.base import DisabledProvider, ProviderConfig
from learnloop.providers.runner import ProviderRunner
from learnloop.run_store import RunStore, now
from learnloop.validation_service import grade_stored


class RunCoordinator:
    def __init__(self, local, store, *, provider_runner=None, provider_factory=None, timeout_seconds=100, max_parallel=1):
        if not 0 < timeout_seconds <= 300 or not isinstance(max_parallel, int) or not 1 <= max_parallel <= 4:
            raise ValueError('Invalid run limits')
        self.local, self.reviews, self.store = local, store, RunStore(store)
        self._provider, self.factory = provider_runner, provider_factory
        self.provider_lock, self.finish_lock = Lock(), Lock()
        self.timeout_seconds = timeout_seconds
        self.pool = ThreadPoolExecutor(max_workers=max_parallel, thread_name_prefix='learnloop-run')
        self.slots = BoundedSemaphore(max_parallel)
        self.closed = False
        self.active, self.active_lock = set(), Lock()

    @property
    def provider(self):
        # Local ML never touches this property: missing Ollama/config cannot break it.
        with self.provider_lock:
            if self._provider is None:
                try:
                    self._provider = self.factory() if self.factory else ProviderRunner(DisabledProvider(), ProviderConfig())
                except Exception:
                    self._provider = ProviderRunner(DisabledProvider(), ProviderConfig())
            return self._provider

    def start(self, request):
        request = RunRequest.model_validate_json(request.model_dump_json())
        settings = {'local_model_id': self.local.model_id, 'run_timeout_seconds': self.timeout_seconds,
                    'disagreement_policy': DISAGREEMENT_POLICY, 'contract': '1.1.0'}
        # Saving the work/draft must precede even a provider configuration failure.
        run_id, created = self.store.create(request, settings)
        if not created: return self.store.get(run_id)
        if self.closed or not self.slots.acquire(blocking=False):
            self.finalize(run_id, reason='service_closed' if self.closed else 'service_busy')
            return self.store.get(run_id)
        with self.active_lock: self.active.add(run_id)
        try:
            self.pool.submit(self.execute, run_id)
        except Exception:
            self.slots.release()
            with self.active_lock: self.active.discard(run_id)
            self.finalize(run_id, reason='scheduling_failed', failed=True)
        return self.store.get(run_id)

    def wait(self, run_id):
        # Compatibility HTTP routes use this bounded wait; /v1/runs is asynchronous.
        deadline = time.monotonic() + self.timeout_seconds + 1
        while True:
            result = self.store.get(run_id)
            if result.state in TERMINAL: return result
            if time.monotonic() >= deadline:
                self.finalize(run_id, reason='run_timeout')
                return self.store.get(run_id)
            time.sleep(0.01)

    def execute(self, run_id):
        timer = None
        try:
            if not self.store.mark_running(run_id): return
            deadline = time.monotonic() + self.timeout_seconds
            timer = Timer(self.timeout_seconds, self.finalize, args=(run_id,), kwargs={'reason': 'run_timeout'})
            timer.daemon = True; timer.start()
            run = self.store.get(run_id)
            saved = self.reviews.get_run_input(run_id)
            if run.requested_mode in ('local_ml', 'hybrid'):
                _, outcome, _, _ = grade_stored(self.reviews, self.local, saved, review_id=run.review_id,
                                               parent_run_id=run_id, deadline=deadline)
                parts = [c for c in outcome.accepted_result.criteria if c.status == 'scored'] if outcome.accepted_result else []
                with self.finish_lock:
                    self.store.component(run_id, 'local_ml', ComponentResult(outcome=outcome, valid_parts=parts))
            if self.store.get(run_id).state in TERMINAL: return
            if run.requested_mode in ('llm', 'hybrid'):
                # The runner reads the SAME saved GradingInput, never ML output/draft.
                _, outcome, _ = self.provider.grade(self.reviews, saved, review_id=run.review_id,
                                                    parent_run_id=run_id, deadline=deadline)
                parts = self.llm_parts(saved, outcome.run_id)
                with self.finish_lock:
                    self.store.component(run_id, 'llm', ComponentResult(outcome=outcome, valid_parts=parts))
            self.finalize(run_id)
        except Exception:
            # No exception text, traceback or raw model output in public state.
            self.finalize(run_id, reason='run_internal_error', failed=True)
        finally:
            if timer: timer.cancel()
            with self.active_lock: self.active.discard(run_id)
            self.slots.release()

    def llm_parts(self, value, audit_id):
        with self.reviews.connect() as db:
            row = db.execute('SELECT raw_response,run_context_json FROM validation_runs WHERE run_id=?', (audit_id,)).fetchone()
        if not row or not row['raw_response']: return []
        c = json.loads(row['run_context_json'])
        context = RunContext(c['run_id'], c['requested_mode'], c['effective_mode'], c['execution'],
            c['model_version'], c['prompt_version'], datetime.fromisoformat(c['started_at']),
            datetime.fromisoformat(c['completed_at']), c['response_latency_ms'], Usage.model_validate(c['usage']))
        return valid_parts(value, row['raw_response'], context)

    def finalize(self, run_id, *, reason=None, failed=False):
        with self.finish_lock:
            run = self.store.get(run_id)
            if run.state in TERMINAL: return
            full = {}
            for mode, component in run.components.items():
                result = component.outcome.accepted_result
                if result and result.validation_status == 'accepted' and result.grade_band is not None:
                    full[mode] = result
            warnings = [reason] if reason else []
            primary, effective = None, 'manual'
            if run.requested_mode == 'local_ml':
                if 'local_ml' in full: primary, effective = full['local_ml'], 'local_ml'
            elif run.requested_mode == 'llm':
                if 'llm' in full: primary, effective = full['llm'], 'llm'
            elif 'llm' in full:
                primary = full['llm']
                effective = 'hybrid' if 'local_ml' in full else 'llm'
                if 'local_ml' not in full: warnings.append('ml_comparison_unavailable')
            elif 'local_ml' in full:
                primary, effective = full['local_ml'], 'local_ml_fallback'
                warnings.append('llm_unavailable_local_ml_fallback')
            for mode in ('local_ml', 'llm'):
                if mode in run.components and mode not in full:
                    warnings.append(mode + '_incomplete_or_invalid')
            differences = []
            disagreement = False
            if run.requested_mode == 'hybrid' and {'local_ml', 'llm'} <= run.components.keys():
                ml = {c.criterion:c.score for c in run.components['local_ml'].valid_parts}
                llm = {c.criterion:c.score for c in run.components['llm'].valid_parts}
                differences = sorted(c for c in ml.keys() & llm.keys() if abs(ml[c]-llm[c]) >= 2)
                bands_differ = ({'local_ml', 'llm'} <= full.keys() and full['local_ml'].grade_band != full['llm'].grade_band)
                disagreement = bool(differences) or bool(bands_differ)
                if ml and llm and not {'local_ml', 'llm'} <= full.keys(): warnings.append('partial_model_comparison')
                if disagreement: warnings.append('model_disagreement_not_proven_error')
            state = 'failed' if failed else ('needs_manual_review' if reason or not primary or effective == 'local_ml_fallback' or disagreement else 'succeeded')
            if primary is None: warnings.append('no_complete_numeric_suggestion')
            self.store.finish(run.model_copy(update={'state': state, 'effective_mode': effective, 'primary': primary,
                'warnings': warnings, 'disagreement': disagreement, 'disagreement_criteria': differences,
                'completed_at': now()}))

    def close(self):
        self.closed = True
        with self.active_lock: active = list(self.active)
        for run_id in active: self.finalize(run_id, reason='service_shutdown')
        self.pool.shutdown(wait=False, cancel_futures=True)
        if self._provider is not None:
            close = getattr(self._provider.provider, 'close', None)
            if close: close()
