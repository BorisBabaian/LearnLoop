import {errorMessage} from './errors.mjs';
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
  const reason = code === "timeout" ? `The server did not respond within ${Math.round(timeoutMs / 1000)} seconds.` : "Cannot reach the server.";
  const error = new Error(write
    ? `${reason} The outcome is unknown. Retry the same action to recover it without creating a duplicate.`
    : `${reason} Your input is retained. Try again when the connection is restored.`);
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
      throw new Error("The server returned an unreadable response. Keep a copy of your draft.");
    }
    if (!response.ok) {
      const error = new Error(errorMessage(data.error?.code));
      error.code = data.error?.code ?? "request_failed";
      error.status = response.status;
      throw error; // UI renders message with textContent, never innerHTML.
    }
    return data;
  }
  listSubmissions(limit = 50, offset = 0, status = '', search = '') { const filters=new URLSearchParams();if(status)filters.set('status',status);if(search)filters.set('search',search);return this.request(`/submissions?limit=${limit}&offset=${offset}${filters.size?'&'+filters:''}`); }
  createSubmission(body) { return this.request("/submissions", "POST", body); }
  getSubmission(id) { return this.request(`/submissions/${encodeURIComponent(id)}`); }
  startRun(id, {idempotency_key, requested_mode = "local_ml"}) {
    if (!idempotency_key) throw new Error("A saved operation key is required.");
    return this.request(`/submissions/${encodeURIComponent(id)}/runs`, "POST", {idempotency_key, requested_mode});
  }
  getRun(id) { return this.request(`/runs/${encodeURIComponent(id)}`); }
  startReview(id, body) { return this.request(`/submissions/${encodeURIComponent(id)}/reviews`, "POST", body); }
  getReview(id) { return this.request(`/reviews/${encodeURIComponent(id)}`); }
  saveDraft(id, body) { return this.request(`/reviews/${encodeURIComponent(id)}/draft`, "PUT", body); }
  finalize(id, body) {
    if (!body.idempotency_key) throw new Error("A saved finalization key is required.");
    return this.request(`/reviews/${encodeURIComponent(id)}/finalize`, "POST", body);
  }
  reviewHistory(id) { return this.request(`/reviews/${encodeURIComponent(id)}/history`); }
  submissionHistory(id) { return this.request(`/submissions/${encodeURIComponent(id)}/history`); }
  summary() { return this.request("/analytics/summary"); }
  reference(id) { return this.request(`/reviews/${encodeURIComponent(id)}/reference`); }
}
