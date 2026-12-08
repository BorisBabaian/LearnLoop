Current frontend: the connected teacher cabinet is implemented; see
[teacher_cabinet.md](teacher_cabinet.md). The storage-stage notes below preserve the
scope and checks at that stage; API paths/semantics remain unchanged.

# Storage and frontend API — schema 7 / workflow contract 1.3.0

Implemented locally on 2026-12-06. Owner C maintains storage/API; owner D uses
`web/static/api.mjs` for the forthcoming teacher/director UI. The client paths and
bodies are covered by Node tests. This is a technical handoff, not a completed UI
or a claim that other team members have approved a design.

## Migration and ownership

`ReviewStore.initialize` upgrades schema 0–6 to 7. `PRAGMA user_version` and
`schema_migrations` record version, previous version, timestamp, DDL checksum and
backup filename. A newer unknown version is rejected without downgrade.
A process lock serializes migration; SQLite `BEGIN IMMEDIATE` covers DDL, backfill,
integrity/foreign-key checks and version update. No `executescript` implicit commit
is used. A failure rolls back the transaction; all user records are retained. Version 7 transactionally rebuilds review_sessions to remove the mandatory-run constraint.

Before upgrading an existing database, SQLite's backup API creates a consistent
private copy in its sibling `backups/` directory (file mode 0600). Backup names are
unique. Existing v7 startup verifies the DDL checksum and does not create another
backup. Stop the old API before upgrading; this is a one-worker local application.
The migration lock currently uses POSIX `fcntl`; Windows support is not verified.
Backups contain private texts/audits, remain local and must not enter Git. This is
migration recovery, not a complete production backup/retention strategy.

Original reviews, decisions, drafts, component results, raw responses and attempts
remain in their existing tables. Legacy drafts/decisions also receive read-only
catalog projections with `legacy-unknown` reviewer and a null run link when no
reliable historical link exists. Their provenance explicitly says authorship and
run attribution are unverified. Old empty feedback is retained as history; new
finalizations require nonblank feedback. Restart converts interrupted runs to
manual review as before; it never replays a provider call automatically.

| Entity | Storage and invariant |
|---|---|
| submissions | Immutable exact text, text hash, allowed input, source ID, data version/hash, assignment snapshot link |
| assignment_snapshots / rubric_snapshots | Immutable assignment prompt and all applicable criterion descriptors/version/hash |
| inference_runs | SQL view over canonical `grading_runs` and submission links; no second mutable run state |
| grading_runs / run_components | Immutable input/settings snapshot; requested/effective modes, lifecycle, timestamps, accepted results and errors |
| validation_runs / provider_attempts | Private raw/wire response, accepted result separately, validation issues, model/prompt versions, provider metadata, usage/cost and each attempt's times |
| criterion_suggestions | Immutable per-criterion projection with component/audit/run links and accepted-response flag; independently valid parts of rejected replies stay marked rejected |
| evidence_spans | Exact quote plus every occurrence's Python-code-point start/end, quote/occurrence index |
| review_sessions | Reviewer pseudonym, concrete run link for assisted sessions, null for independent manual sessions, immutable identity, draft/finalized state and revision head |
| review_revisions | Append-only scores, own feedback, correction reasons, time, final band and comparison snapshot |
| events | Append-only submission, run lifecycle, review and reference-access events; no archive labels |
| idempotency_receipts | Stable operation/body hash and committed resource/revision |

A canonical submission ID is content/provenance-derived (`sub_…`); use the returned
ID for URLs, not `GradingInput.submission_id` (the source ID). Identical content and
provenance reuse the submission. A changed input produces a new immutable record.
The model sees only the established allowlisted input, never review decisions.
Legacy `/v1` interfaces remain compatible; their `review_id` is not a new workflow
session ID. `/api/runs` omits that ambiguous legacy ID and supplies `submission_id`.

## Exact routes

All paths below are relative to the local API. JSON Schema write contracts are in
`schemas/1.2.0`; older 1.0.0/1.1.0 files are unchanged. `/docs` also documents routes.

| Method/path | Body / response |
|---|---|
| GET /api/config | Contract version, localhost deployment, navigation and label policy; no credentials/config paths |
| POST /api/submissions | `SubmissionCreate`: input, data_version, optional source_hash → saved detail (201) |
| GET /api/submissions?limit=50&offset=0 | Paginated items, total, limit, offset; limit 1–200; no labels |
| GET /api/submissions/{submission_id} | Saved allowed input and provenance |
| POST /api/submissions/{submission_id}/runs | `AnalysisStart`: idempotency_key, requested_mode → run (202 pending, 200 terminal) |
| GET /api/runs/{run_id} | State, primary/comparison/valid parts, warnings, modes, hashes/versions, safe attempt metadata and usage |
| POST /api/submissions/{submission_id}/reviews | `ReviewStart`: idempotency_key, reviewer_pseudonym, optional run_id (null/omitted = manual without inference) → session revision 0 (201) |
| GET /api/reviews/{review_id} | Current draft/finalized session and revision |
| PUT /api/reviews/{review_id}/draft | `ReviewDraft`: expected_revision, scores, feedback, correction_reasons → next draft revision |
| POST /api/reviews/{review_id}/finalize | `ReviewFinalize`: expected_revision, idempotency_key, human_feedback_confirmed=true → final revision |
| GET /api/reviews/{review_id}/history | Current session and ordered immutable revisions |
| GET /api/submissions/{submission_id}/history | Run summaries and review-session summaries |
| GET /api/analytics/summary | Counts, denominators, correction/time/usage summaries |
| GET /api/reviews/{review_id}/reference | Separate archive reference only after native finalization; otherwise 409 before opening label store |

Review creation rejects a run belonging to another submission. Pseudonyms identify
study participants without implying authenticated identity. Native sessions always
have a run link, including a failed/no-model run. Repeat analysis uses a fresh key
and creates a new run; it never changes the run linked to an earlier review.

### Frontend sequence

1. Load a submission, create an operation key once, start analysis and retain its
   run ID. Poll `GET /api/runs/{id}` until terminal (or show saved in-progress state).
2. Start the human session using that exact run ID, a participant pseudonym and a
   separate stable operation key. Load its current revision.
3. Save the **entire** editable draft with `expected_revision`. PUT replaces draft
   fields, not a partial merge: omitted scores/feedback default to empty. Reload and
   resolve a 409 conflict explicitly; never retry a stale draft with a guessed revision.
4. Finalize the saved revision only after the person confirms their own feedback.
   Reuse the same finalize key and body on double-click/network retry. A deliberate
   different request needs another key. A finalized session cannot be edited.
5. Display history and analytics; request an archive reference only if the study
   protocol permits showing it after that participant's decision.

Example draft (criterion names must match that saved rubric):

```json
{"expected_revision":0,"scores":{"position":2,"reasoning":3,"evidence":4},"feedback":"My review of the argument…","correction_reasons":{"position":"The conclusion needs explicit support."}}
```

Example finalization:

```json
{"expected_revision":1,"idempotency_key":"final-action-01","human_feedback_confirmed":true}
```

Scores are strict integers 1–4 (bool, float, numeric strings and unknown criteria
rejected). Drafts may be incomplete. Finalization requires exactly all applicable
criteria, nonblank feedback and explicit human confirmation. Confirmation is an
attestation, not automatic proof of authorship. The server alone computes the final
band with the shared unrounded-mean function. Every change from the available full
primary suggestion requires a nonblank correction reason for that criterion.

No valid model result is required to finalize manually. If a run is still executing,
its absent primary is recorded as unavailable for comparison; a later model result
cannot rewrite the human decision or retroactively change its correction statistics.
The comparison snapshot retains requested/effective mode and run state at finalization.

Idempotency is scoped per submission for analysis/review creation and per review for
finalization. Same key/body returns the same resource/decision. Changed body with an
existing key conflicts. A second finalization with a different key returns 409.
Draft updates use optimistic revisions rather than a separate key. Revision insertion,
head update, receipt and event commit together; concurrent duplicate finalize requests
produce only one final decision. Domain errors use safe `{error:{code,message}}` JSON:
404 unknown ID; 409 stale/idempotency/finalized/reference conflict; 422 invalid input;
500 sanitized internal/storage failure. No traceback, provider raw response or input
secret is echoed. Do not render error strings or model text with `innerHTML`.

## Blind reference separation

Archive targets are not imported automatically. `ArchiveLabelStore.put` is an explicit
offline interface for validated `GradingTarget` records indexed by returned catalog
submission ID. It writes a **different SQLite file**, selected only by trusted server
configuration `LEARNLOOP_LABELS_DATABASE_PATH` (unset by default). Runtime and label
paths cannot coincide. There is no HTTP import/label override endpoint and no archive
label field in GradingInput. No real archive labels were read/imported in this stage.

List/detail/run/history/summary responses never contain those targets. The reference
route checks native finalized status before touching the label database, then reads
it read-only and records access without label values. `role=Director` cannot bypass
the check. Before finalization it returns 409; afterwards, with no configured/matching
reference, it returns `available:false`. An archive grade is a historical reference,
not objective truth. Synthetic fixtures check the boundary.

This is procedural blinding in a single-operator MVP, not security against a repository
owner, database reader or another local participant who can access a finalized session.
Real multi-participant studies need authenticated participant ownership/access controls.

## Analytics definitions and local boundary

- Correction rate = finalized native sessions with at least one changed primary score
  / finalized native sessions with a full primary available at finalization. Missing
  primaries are excluded from this denominator but remain in total manual reviews.
- Per criterion: corrections and comparisons only for applicable primary criteria;
  legacy sessions with uncertain attribution are counted separately and excluded.
- Review elapsed = session opening → finalization, including pauses. It is not measured
  active grading time or evidence of time savings. Inference duration is separate.
- Run counts retain requested/effective mode and state. Provider-fee totals include
  linked failed/retried attempts; unknown cost stays null, with known subtotal and
  explicit counts. This is not total operating cost or an ML cost estimate.
- Human edits to AI are not disagreement between instructors or archive accuracy.

Use one worker, binding `127.0.0.1`. Middleware also rejects non-loopback peers and
unexpected Host names (the ASGI harness has test-only names). Instructor/Director is
navigation, not authorization. Public access requires a separate security design,
authentication/authorization and a synthetic-data demo configuration. Client requests
cannot choose a provider URL, model-file path or database path. Raw output is retained
only in private audit tables, never executed or returned by `/api` as HTML. The frontend
client renders text via `textContent`; future evidence UI must honor code-point offsets
or use server-provided escaped segments instead of assuming JS UTF-16 indices.

## Verification

255 Python fixture/regression tests and 2 Node client tests passed; the existing three
warnings are dependency deprecations and an intentionally duplicated ZIP test member.
Migration tests preserve every legacy row, verify a private backup, inject a backfill
failure to prove transactional rollback, and reject future schema versions.

`reports/storage_v6/live_workflow.json` records a real HTTP smoke with two separately
started Uvicorn processes and a disabled provider. Exact draft text/scores/feedback
survive restart; stale revision, unknown ID, duplicate run/finalization, manual completion
and blind-reference gating passed. This uses authored synthetic inputs/feedback, not
a human study or a live LLM quality test. Owned temporary servers were stopped.
`tests/` denotes software tests; no held-out student test data was opened/scored.

```sh
python -m learnloop export-schemas
python -m pytest -q
node --test tests/frontend_api.mjs
python -m uvicorn learnloop.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

The live probe deliberately refuses to overwrite an existing report/database. Its
saved synthetic records are isolated from the default application database. No
commits, push, retraining, prompt changes or model downloads belong to this stage.

## Independent manual review (2026-12-08)

Workflow contract 1.3.0 adds nullable/optional `ReviewStart.run_id`; existing 1.2.0 schemas remain immutable. A missing run does not create inference records or call either model. A supplied unknown run is still rejected. Manual sessions use normal revision/idempotency/feedback validation. Their comparison snapshot has available=false and null model modes; they count as finalized reviews, never as AI comparisons. The browser does not attach an earlier model run when reopening a manual session.

Catalog filtering: GET /api/submissions accepts optional status=pending|draft|finalized and search (literal, case-insensitive Unicode substring of source ID). Filters apply before pagination, total is filtered. review_status is the latest native review status by created_at/review_id, or pending without a native session. Inference alone does not finalize work.

Director review aggregates: GET /api/analytics/reviews supports optional date_from/date_to (inclusive ISO dates in UTC, latest saved revision timestamp) and reviewer pseudonym. Invalid reversed range returns422. One latest revision per native review session, manual finalized reviews are outside correction denominator. Returns aggregate works/sessions/drafts/finalized/comparable/corrected/manual, review-duration median and criterion counts, plus reviewer options. No labels or feedback.
