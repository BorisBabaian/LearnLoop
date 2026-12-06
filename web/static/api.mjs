// Frontend contract 1.2.0. Instructor/Director is navigation, never authorization.
// Persist one operation key across double-clicks and network retries; generate a
// fresh key only for a deliberate new analysis/finalization attempt.
export const operationKey = () => crypto.randomUUID();
export const renderText = (element, value) => { element.textContent = String(value ?? ""); };

export class LearnLoopAPI {
  constructor(fetcher = globalThis.fetch.bind(globalThis)) { this.fetcher = fetcher; }
  async request(path, method = "GET", body) {
    const response = await this.fetcher(`/api${path}`, {
      method, headers: body === undefined ? {} : {"Content-Type": "application/json"},
      ...(body === undefined ? {} : {body: JSON.stringify(body)})
    });
    let data;
    try { data = await response.json(); }
    catch { throw new Error("Сервер не вернул ожидаемый JSON. Сохраните черновик у себя."); }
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
