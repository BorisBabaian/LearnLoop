// Frontend contract 1.2.0. Instructor/Director is navigation, never authorization.
// Persist one operation key across double-clicks and network retries; generate a
// fresh key only for a deliberate new analysis/finalization attempt.
export const operationKey = () => crypto.randomUUID();
export const renderText = (element, value) => { element.textContent = String(value ?? ""); };

// A request that outlives its deadline is aborted, so a hung connection never locks the
// UI forever. For writes the outcome is then UNKNOWN: the error says so, and the caller
// repeats with the same operation key (or checks the revision) instead of a blind new call.
export const REQUEST_TIMEOUT_MS = 20000;
function transportError(code, method, timeoutMs) {
  const write = method !== "GET";
  const reason = code === "timeout" ? `Сервер не ответил за ${Math.round(timeoutMs / 1000)} с.` : "Нет связи с сервером.";
  const error = new Error(write
    ? `${reason} Исход действия неизвестен. Повторите то же действие: оно отправит тот же ключ или ревизию, дубль не создастся.`
    : `${reason} Ввод не потерян. Повторите после восстановления связи.`);
  error.code = code; error.status = 0; error.uncertain = write;
  return error;
}

export class LearnLoopAPI {
  constructor(fetcher = globalThis.fetch.bind(globalThis), {timeoutMs = REQUEST_TIMEOUT_MS} = {}) {
    this.fetcher = fetcher; this.timeoutMs = timeoutMs;
  }
  async request(path, method = "GET", body) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    let response, data;
    try {
      response = await this.fetcher(`/api${path}`, {
        method, signal: controller.signal, headers: body === undefined ? {} : {"Content-Type": "application/json"},
        ...(body === undefined ? {} : {body: JSON.stringify(body)})
      });
      // The deadline also covers reading the body, not only the response headers.
      data = await response.json().catch(() => undefined);
    } catch (cause) {
      throw transportError(controller.signal.aborted ? "timeout" : "network", method, this.timeoutMs);
    } finally { clearTimeout(timer); }
    if (data === undefined) {
      if (controller.signal.aborted) throw transportError("timeout", method, this.timeoutMs);
      throw new Error("Сервер не вернул ожидаемый JSON. Сохраните черновик у себя.");
    }
    if (!response.ok) {
      const error = new Error(data.error?.message ?? "Запрос не выполнен. Повторите после проверки состояния.");
      error.code = data.error?.code ?? "request_failed";
      error.status = response.status;
      throw error; // UI renders message with textContent, never innerHTML.
    }
    return data;
  }
  listSubmissions(limit = 50, offset = 0) { return this.request(`/submissions?limit=${limit}&offset=${offset}`); }
  createSubmission(body) { return this.request("/submissions", "POST", body); }
  getSubmission(id) { return this.request(`/submissions/${encodeURIComponent(id)}`); }
  startRun(id, {idempotency_key, requested_mode = "local_ml"}) {
    if (!idempotency_key) throw new Error("Нужен сохранённый ключ операции.");
    return this.request(`/submissions/${encodeURIComponent(id)}/runs`, "POST", {idempotency_key, requested_mode});
  }
  getRun(id) { return this.request(`/runs/${encodeURIComponent(id)}`); }
  startReview(id, body) { return this.request(`/submissions/${encodeURIComponent(id)}/reviews`, "POST", body); }
  getReview(id) { return this.request(`/reviews/${encodeURIComponent(id)}`); }
  saveDraft(id, body) { return this.request(`/reviews/${encodeURIComponent(id)}/draft`, "PUT", body); }
  finalize(id, body) {
    if (!body.idempotency_key) throw new Error("Нужен сохранённый ключ финализации.");
    return this.request(`/reviews/${encodeURIComponent(id)}/finalize`, "POST", body);
  }
  reviewHistory(id) { return this.request(`/reviews/${encodeURIComponent(id)}/history`); }
  submissionHistory(id) { return this.request(`/submissions/${encodeURIComponent(id)}/history`); }
  summary() { return this.request("/analytics/summary"); }
  reference(id) { return this.request(`/reviews/${encodeURIComponent(id)}/reference`); }
}
