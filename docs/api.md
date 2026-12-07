Current audit (2026-12-06): teacher and Director cabinets are implemented. Use `python -m learnloop demo` for the packaged local-ml-v3 demo and [storage_api.md](storage_api.md) for current frontend routes. v3 registered test: 65/107 (60.7%); final release remains pending. The legacy API notes below describe their original implementation, including its v1 default.

# Frontend workflow update — 1.2.0

The new `/api` catalog/review/finalize/history/summary routes and SQLite schema 6
are documented in [storage_api.md](storage_api.md). Use these for the forthcoming
frontend; the earlier model/run interfaces below remain compatible.

# Local grading and manual-review API

New clients use [GradingService and POST /v1/runs](grading_service.md), with the
1.1.0 run envelope around unchanged 1.0.0 model contracts. `/v1/grade` and
`/v1/grade/llm` remain synchronous single-mode wrappers. The `/grade` examples below describe the deprecated
compatibility interface, retained for earlier callers; it also uses the shared
validator. `/v1/validate` is external response validation only, not an LLM call.

Implemented with the existing local-ml-v1 artifact and optional Ollama. No training,
test scoring, student delivery or target lookup occurs at startup or per request.
local_ml does not initialize or call LLM. The local model was
selected on AN dev (61/114 = 53.51%); its test quality is unknown. Its learned features
are submission text only. Assignment/rubric are validated and choose applicable
criteria; the baseline does not reason over new assignment/rubric descriptors.
Use as a teacher-reviewed suggestion, not an automatically approved grade.

## Run and inspect

From the repository with `.venv` active:

```sh
python -m uvicorn learnloop.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Restart an older Uvicorn process to load this code. Open `http://127.0.0.1:8000/docs`
for interactive requests and input/output schemas. `/openapi.json` is available.
Swagger UI uses its default CDN assets; JSON API itself runs offline.
`GET /health` reports liveness, model_ready and manual_review_ready separately.
application_ready remains false because the teacher website/final demo are unfinished.

This is a local single-process, single-operator MVP, without authentication/roles.
Run one worker; startup recovery assumes the previous process has stopped. Do not
start multiple processes against the same review database. No public deployment is
configured. Teacher identity is implicit in the local operator, not authenticated.

Export optional server settings before launch (no automatic `.env` loading):
`LEARNLOOP_MODEL_ID` defaults to local-ml-v1; `LEARNLOOP_DATABASE_PATH` defaults to
`data/local/reviews.sqlite3` under the repository. A relative configured DB path is
relative to the server's working directory. Artifact paths/IDs are not request fields.
The controlled local registry and hashes are checked before deserialization. If
loading fails, the server remains available for manual review; no Dummy fallback or
retraining occurs. Repair/restart the server to reload a model.

## Submit work

```sh
curl --fail-with-body http://127.0.0.1:8000/grade \
  -H 'Content-Type: application/json' --data-binary @examples/grade_request.json
```

The included example is a newly authored synthetic work/rubric for checking the API,
not a test-set example or quality claim. Body is exactly `GradingInput`:
`text`, `assignment` (title/prompt), `rubric` (3–5 unique canonical criteria, each with
all four band descriptors). No student/instructor ID, feedback, target scores,
archived grade or artifact path is accepted; nested extra fields are rejected too.

HTTP 200 returns a saved review containing review_id, original input, model_id,
revision=0, status=awaiting_review, prediction, error=null and decisions=[]. Inside
prediction: scores only for applicable criteria, grade_band, evidence=[],
evidence_status=unavailable_in_local_ml and manual_review_required=true. The shared
exact-mean function calculates the band, without pre-rounding.

Missing trained criteria produce HTTP 200 with prediction.status=unsupported_criterion,
known scores only, unsupported_criteria and grade_band=null. This is a refusal to
provide a complete grade, not a successful full prediction. It requires manual review.

## Save a teacher decision

Use the returned review_id in place of REVIEW_ID:

```sh
curl --fail-with-body http://127.0.0.1:8000/reviews/REVIEW_ID
curl --fail-with-body http://127.0.0.1:8000/reviews/REVIEW_ID/decision \
  -H 'Content-Type: application/json' --data-binary @examples/manual_decision.json
```

Decision fields: scores (strict integers 1–4, exactly the saved rubric criteria),
feedback (teacher-authored, up to 20,000 characters, may be empty), expected_revision
(from the latest GET). The example uses revision 0. No submitted overall grade is
accepted; the server computes it centrally. A successful explicit decision returns
status=reviewed and the top-level manual_review_required=false. The original prediction
retains its own review-required marker as an immutable record of a suggestion.

Each teacher edit appends a numbered decision with UTC timestamp, feedback and band;
the original input, model suggestion/error and older decisions remain unchanged.
A stale revision receives 409: GET the current review, reconcile edits and resubmit
with its revision. Duplicate submissions are not silently applied twice. Repeated
POST /grade creates separate reviews; there is no request-id deduplication yet.

To bypass the model from the start:

```sh
curl --fail-with-body http://127.0.0.1:8000/reviews/manual \
  -H 'Content-Type: application/json' --data-binary @examples/grade_request.json
```

HTTP 201 gives a saved review with model_id/prediction=null. Use the same decision
endpoint. This works even if the model is missing or invalid. Decisions are saved
locally only; they are never sent to students.

## Errors and recovery

| HTTP | Code | Action |
|---|---|---|
| 422 | invalid_input | Correct the indicated field/type; invalid request changes were not saved |
| 422 | invalid_scores | Use exactly the stored rubric criteria and scores 1–4 |
| 404 | review_not_found | Check the review ID and database configuration |
| 409 | revision_conflict | Reload the latest review; don't overwrite unseen changes |
| 503 | model_unavailable | Valid work is saved; follow decision_url for manual review |
| 503 | model_busy | The single inference slot is busy; work is saved for manual review |
| 503 | inference_failed / invalid_model_output | Work is saved; continue manually |
| 504 | model_timeout | Work is saved; continue manually; late model result is discarded |
| 503 | storage_unavailable | Storage could not confirm the operation; retain your local input and retry/check the review |

Errors have error.code/message/details, review_id, saved, manual_review_available,
review_url and decision_url. A saved=true model failure means the original valid
input was persisted before inference. A storage error must not be interpreted as a
confirmed successful save. Validation errors and logs do not echo essay text, feedback,
exception messages or local file paths.

Only one model call runs at a time; the response deadline is 5 seconds by default.
A timed-out Python worker cannot be forcibly killed safely. It occupies the slot
until finished; subsequent inference receives model_busy, while manual review stays
available. Late results do not update a review or overwrite the teacher's decision.
A process restart marks previously processing reviews as processing_interrupted and
makes them manually reviewable. SQLite migrates schemas 1–4 to version 5 without rewriting input/decisions;
unknown newer versions fail safely. Draft revisions and run lifecycle events now exist
through the new service API; multi-user deployment, director dashboards and the visual
teacher cabinet remain future work. The five-second limit above is the ML component
budget; the new service uses a 100-second overall run deadline by default.

## Observed checks

`python scripts/smoke_api.py` starts temporary loopback servers with a temporary DB,
uses the real artifact and authored example, verifies grading/manual decision,
restart persistence and manual recovery with a missing model, then stops the servers
and removes the temporary DB. It does not touch the user's live DB or held-out data.
It needs permission to bind a local socket. See `reports/api_check.json`.
Unit tests additionally cover malformed/forbidden inputs, invalid scores, stale
revisions, unsupported criteria, inference failures, invalid outputs, timeouts,
busy behavior, database failure and interrupted-request recovery.
