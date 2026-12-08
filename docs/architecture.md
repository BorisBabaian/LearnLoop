# Current runtime: local-ml-v8

See README for current release commands and historical-test limitations. Older implementation sections below describe the evolution of components.

# Storage and review workflow update

SQLite schema 7, transactional migration backups, catalog/snapshot/evidence entities,
optimistic human revisions, idempotent finalization and separate archive references
are implemented. `/api` and `web/static/api.mjs` share workflow contract 1.3.0.
See [storage/API ownership, invariants and integration sequence](storage_api.md).
Teacher pages are implemented; see [cabinet](teacher_cabinet.md). Native reviews link a concrete immutable run;
legacy records retain explicit unknown provenance rather than invented attribution.

# Current service integration

GradingService coordinates all three modes via /v1/runs. Run contracts 1.1.0 wrap
unchanged component contracts 1.0.0. SQLite v7 preserves immutable snapshots, drafts,
component audits, idempotency and mode-aware events. A real hybrid HTTP smoke passed;
no test scoring, training or student delivery. See [service design](grading_service.md).

# LearnLoop architecture

## Status

Implemented: installed Python package, doctor, local grading FastAPI factory, tested
grade-band function, shared ZIP loader/audit, prepare CLI, frozen connected-group
split, strict separate input/target contracts, per-criterion Dummy/TF-IDF baseline,
dev metrics, trusted artifact loading, grading service and versioned SQLite manual
review. Teacher UI and event-based analytics API are implemented; Director dashboard is implemented. The registered local-ML test campaign is complete (v3 65/107, threshold not met); test is closed.

Optional /v1/grade/llm uses pinned Qwen2.5-7B Q4_K_M via native Ollama, v6 system
instructions and source_observation_first_v4. A deterministic source-only catalog
constrains quotations before generation; the model emits brief rationale/evidence
before its score. Public 1.0.0 schemas and the shared exact-text validator are unchanged.
SQLite v7 retains raw/accepted results and every attempt separately. On 12 additional
dev works after selection, archive-band matches improved 3/12 → 7/12, complete grades
7/12 → 11/12, raw quote errors 27 → 0. Provenance is not semantic sufficiency; teacher
review remains mandatory. No test access, reference changes or weight retraining.
See reports/llm_quality_v2/final_report.md.

The supplied HW5 files are an assignment and a template, not a completed Team 10
architecture. This is a new implementation design. The independent local ML model
is a **new component**: historical v1 dev agreement is 53.51%; current v3 test agreement is 60.7%. v3 was fitted on train+dev, so dev cannot estimate its generalization.
There is no autonomous agent.

## Target flow (not implemented by /health)

```mermaid
flowchart TD
  Browser[Teacher browser: HTML / CSS / vanilla JS] -->|work ID and action| API[FastAPI]
  API -->|source record| Input[Input validator and allowlist]
  Loader[Single shared data loader] -->|text, assignment, active rubric| Input
  Input --> Router[Mode router]
  Router -->|local_ml| ML[Independent scikit-learn model]
  Router -->|optional llm / hybrid| LLM[Replaceable LLM adapter]
  ML -->|scores and artifact version| Output[Response validator and shared grade aggregation]
  LLM -->|raw response plus parsed scores / excerpts| Output
  Output -->|suggestion or explicit failure; provenance| DB[(SQLite: suggestions / drafts / events)]
  DB -->|saved result via API| Browser
  Browser -->|teacher edits grades and writes feedback| Human[Explicit manual review and approval]
  Human -->|validated decision via API| DB
  DB -->|aggregated timed events via API| Analytics[Director view]
```

Persist suggestions/failures before displaying them. Save manual drafts independently
of model success. Keep raw model responses for audit, marked valid/invalid; never
treat them as approved evidence. A failed model call must allow manual continuation.
Only the teacher approves final grades and writes feedback. There is no send integration.

## Shared contracts

| Concern | Canonical component | Consumers/rule |
|---|---|---|
| Parsing, joins, eligibility, split | `src/learnloop/data/` (implemented) | prepare/split use the shared pipeline; future train/evaluate/web reuse it |
| Grade band | `src/learnloop/domain/grading.py` (implemented) | All backend consumers use `grade_band_from_scores`; no JS copy |
| Input allowlist, strict rubric and target contracts | `domain/inputs.py`, `domain/contracts.py`, `data/prepared.py` | Models receive only original text, assignment and rubric; common contextual response validator handles local_ml and LLM |
| Inference result/failure | `models.baseline.LocalPrediction`; `domain/contracts.py` | Only applicable scores; unsupported criteria require manual review; Ollama returns raw through shared validation |
| Metrics | `models.metrics.score_predictions` implemented | Shared count/denominator logic for dev; registered evaluator CLI implemented |
| Local paths/options | prepare CLI resolves archive path once | --data-archive overrides exported LEARNLOOP_DATA_ARCHIVE; API also reads LEARNLOOP_MODEL_ID and LEARNLOOP_DATABASE_PATH; remaining names reserved; no automatic .env reading |

Bands are strict integers 1–4; use exact mean, without rounding, at 1.75, 2.5, 3.4.
Input, model-response and manual-decision validators check criterion membership. The
aggregation function intentionally does not choose applicable criteria.

Implemented separate `GradingInput`, `InferenceRecord` and `GradingTarget` records.
The routing envelope holds submission_id; a model receives only `.input`.
Scores are y only and archived grade_band is an evaluation reference only. Student
IDs group splits but are not features. Feedback, appeals, instructor IDs, grading
time/delay, plagiarism score and future events cannot enter inference. Archive
grades are a comparison reference, not objective ground truth.

`data/grouping.py` builds transitive components across nonduplicate submissions,
including excluded rows as label-blind bridges. `data/splitting.py` allocates whole
components, reserves dev demo IDs, screens appeals and freezes versioned manifests.
The prepared-data reader verifies checksums; split replays verify the frozen request
and all output hashes. Full inputs and targets stay in separate ignored local files.
See [evaluation protocol](evaluation_protocol.md) for all tuning and release gates.

## Modes and errors

| Mode | Planned behavior | Evidence/metrics |
|---|---|---|
| local_ml (implemented) | Load registry-verified versioned artifact; no key/server/download | Scores only; evidence unavailable; v3 test 60.7%; historical v1 dev 53.51% |
| llm (implemented) | Call pinned endpoint through adapter; invalid/partial result → manual | Shared validation, source provenance, separate valid parts |
| hybrid (implemented) | LLM primary, ML comparison; explicit local_ml_fallback if LLM incomplete | delta ≥2 or different bands: engineering warning, not proven error; no voting |
| replay | Recorded versioned demonstration result | Label recording, never present as live model inference |

Missing artifacts, bad input, timeouts, missing criteria, invalid scores or invented
quotes produce typed failures and manual-review options. Hybrid fallback records
requested mode, actual mode and reason. Failed cases remain in evaluation counts.
Audit attempted fabrication in raw outputs, not just post-filter evidence.

## Persistence and local boundary

Implemented SQLite schema v6 (migrated from v1/v2/v3/v4): reviews preserve original input, model ID, suggestion
or error; decisions append immutable teacher revisions with scores, feedback and
UTC timestamp. Decisions and revision changes are transactional; stale revisions
return 409. Valid work is saved before inference, including when a model fails.
Restart marks interrupted processing as manually reviewable. Immutable runs, idempotency,
draft revisions and lifecycle events are implemented; director analytics API is implemented; Director visual UI is implemented. See [GradingService](grading_service.md).

This is a **localhost-only, single-operator MVP, not a multi-user production system**.
The documented server binds `127.0.0.1`. Do not expose it publicly or through a tunnel.
No authentication, role enforcement, production backup, distributed concurrency or LMS
integration exists. Teacher/director are implemented views, not security roles. Shared
deployment requires a separate security/operations design and authorization.

## CLI and health

| Command | Now | Later |
|---|---|---|
| `python -m learnloop doctor [--json]` | Python/venv/import/version/SQLite checks, exit 0/1 | More readiness checks, never implicit training |
| `python -m learnloop prepare` | Deterministic all-table audit; exit 0 on completed audit, 1 on unreadable/unsupported input, 2 on CLI misuse | Preserve the canonical audit boundary |
| `python -m learnloop split` | Freeze or verify grouped manifests and separate input/target exports; no predictions | Preserve versions; explicit protocol for changes |
| `python -m learnloop train` | Fixed Dummy + three TF-IDF candidates; train-only fit, dev selection; immutable local run artifacts | No implicit test campaign |
| `python -m learnloop evaluate` | Implemented frozen/resumable campaigns and mode-specific metrics; completed test registration closed | New questions need separate authorization/protocol |
| `python -m learnloop demo` | Implemented localhost app, verified runtime pack, separate demo DB and synthetic example | Final HW6 distribution and rehearsal |

`GET /health` is process liveness, not model/data/database readiness. It returns
`application_ready:false`, stage `grading_api`, with separate model_ready and
manual_review_ready flags. POST /grade, POST /reviews/manual, GET /reviews/{id} and
POST /reviews/{id}/decision are implemented. /docs exposes their schemas. The teacher
homepage is served at `/`; final demo rehearsal and release remain pending; local-ML held-out results are recorded.

## Owners and integration order

Four owner slots A–D are defined in [requirements.md](requirements.md); assignment
to named teammates remains a team decision.

1. **C, completed foundation:** packaging, CLI, API skeleton and shared aggregation.
2. **A, completed foundation:** loader, audit, course choice, student/text grouping,
   frozen manifests and input allowlist. Keep source local and test untouched.
3. **B after A:** fit ML on train, choose configuration on dev; C integrates output
   contracts/missing-artifact failure; A prepares evaluator.
4. **C/D:** SQLite events/drafts, then teacher cabinet and history. D uses the API,
   never a second loader. B adds optional LLM/hybrid; D adds evidence UI after validation.
5. **A/D:** analytics from real events; choose three dev or labelled synthetic demo
   cases. Freeze all promised mode configurations before one final test campaign.
6. **All:** errors/cost audit, clean rerun, slides/video/rehearsal. C prepares release
   files locally. No commits/push/publication until explicitly authorized.

Integration gates: shared contract tests, manual recovery, no leakage and honest
mode-specific outputs. One owner controls each canonical function even if others help.

## Gaps and business case

Dev agreement and local warm latency are measured in `reports/baseline/local-ml-v1.md`.
Local-ML test accuracy is measured; live-pilot accuracy, production throughput and storage load are unmeasured. Operating costs are calculated from disclosed assumptions.
Set timeouts/latency targets from development work, not the restaurant example.
Assignment case files are absent, limiting factual auditing of student figures.
Calibration is borderline-enriched and separate from the archive. Live business
goals need a separate study, not a reinterpretation of teacher correction rate.

Rebuild economics for manual/no-model and proposed assistance: build + 24 months,
expected volume, 3× volume and 2× external prices (H5). Include human work and upkeep.
Unchanged piece-rate pay means saved time is capacity, not automatic payroll savings.
Economics are recomputed by `python -m learnloop economics`; approval and measured savings are not claimed.

Packaging and HTTP test conventions use the official
[Python packaging guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/)
and [FastAPI testing guide](https://fastapi.tiangolo.com/tutorial/testing/).

## Implemented local model boundary

`data/model_exports.py` verifies only train/dev against frozen checksums.
`models/baseline.py` fits criterion-specific pipelines and accepts `GradingInput`.
`models/training.py` runs the preregistered bounded search; `models/metrics.py` counts
all dev works including refusals. `models/artifacts.py` loads only registered local
models after checksums and runtime validation. Trusted root is deployment config,
never a web parameter. No artifact-upload route exists. Models store estimators and
support summaries, not submission IDs or a target lookup table.

Training metadata snapshots source/train/dev hashes, config, code and environment.
Full inference needs no datasets. LocalPrediction always has empty evidence and
requires teacher review; no classifier probability is exposed as confidence.

## API service and failure boundary

`grading_service.py` loads the trusted local artifact once per process; no requests
can select artifact paths or start training. One inference slot avoids unbounded
queued work. Timeout returns a persisted failure/manual path; late results cannot
overwrite teacher decisions. `reviews.py` and `run_store.py` own SQLite schema v6, immutable decisions
and optimistic revision checking. `api.py` validates requests/responses and provides
errors without echoing essay/feedback or exception paths. Synthetic HTTP smoke tests
use a temporary DB and real artifact, then stop all servers; no held-out data access.

## Public contract v1.0.0 and common response validation

`domain/contracts.py` owns the public GradingInput, CriterionSuggestion, ModelResponse,
OverallResult, validation envelopes and human SemanticAudit. JSON Schema snapshots
live in `schemas/1.0.0`; exporter refuses silent changes within a version.
`domain/inputs.py` keeps its historical model-only GradingInput/ModelInput for frozen
exports and trained artifact compatibility. `to_model_input` never passes routing
IDs, hashes or grading metadata to a model.

`domain/validation.py` is the shared contextual validator: exact criterion membership,
strict scores, verbatim evidence against the saved original, all code-point spans,
HTML-escaped display segments and central grade aggregation. A fabricated quote
rejects the whole response; abstention is explicit. `validation_service.py` is used
by both CLI and HTTP, including the deprecated adapter. No fuzzy repair or automatic
semantic judgment exists. Separate human form/endpoint records semantic audits.

SQLite validation_runs separates raw response, issues, accepted result and run context
(including unknown/known usage on failed responses). Public routes never expose raw
or exception messages; legacy rows remain readable through the original review route.
New `/v1/grade`, `/v1/validate`, `/v1/reviews/{id}` and `/v1/semantic-audits` are in
[contracts.md](contracts.md). Validation-only fixtures are never live-model metrics.

## Optional provider boundary

`providers/base.py` owns GradingProvider, ProviderResponse and server-only configuration.
`providers/ollama.py` implements native chat, schema, pinned metadata and context checks;
DisabledProvider has no transport. Only ProviderRunner retries (two attempts total),
uses saved input and the common validator, and persists every attempt. SQLite schema v6 retains provider_attempts without changing existing contracts or prior validation rows.
`POST /v1/grade/llm` exposes accepted results/safe failures; the browser never calls
Ollama directly. No ML result is fed to LLM. The unified GradingService now implements
hybrid comparison and explicit local_ml_fallback with a manual-review warning. Both
components read the same saved input. All lifecycle/mode semantics are in grading_service.md.
L1/L2 v6 and pinned local 7B are active; the historical 1.5B weights/prompts and
failed runs are retained. The bounded dev improvement protocol/report describes the
selected variant, held-back development confirmation and remaining semantic errors.
No autonomous agent or additional model download was introduced. See providers.md.


## Local candidate v8 (7 December 2026)

`local-ml-v8` combines trained per-criterion heads selected by grouped train CV: Ridge TF-IDF, count-based ExtraTrees and HGB. Counts/feature selection fit only permitted training rows; no runtime ID lookup or copied labels. Uses existing LocalBaseline, trusted registry/loading, safe GradingInput and canonical grade aggregation. Evidence unavailable in local_ml. Registered as an explicit local candidate; global default/historical test primary remain v3. Full reused dev76/114, criterion233/428; repeat training/API verified. See [quality report](quality_counts_followup.md). This metric does not describe LLM/hybrid or independent test quality.


## Frozen v8 test follow-up

Subsequent explicit authorization on7December2026: same v8 artifact evaluated once via the existing GradingService/evaluator; test75/107=70.1%, criterion225/423=53.2%, coverage107/107. Both historical and new registrations are now closed. No architecture/model/default changes; earlier statements of v8 test-unmeasured describe the development stage. See reports/evaluation/test-local-ml-v8/summary_ru.md.
