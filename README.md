# LearnLoop — Case 13, Team 10

## Current demo setup (8 December)

The repository contains model code in `src/learnloop/models`, **not the trained
weights**. Obtain `LearnLoop-local-ml-v8.zip` separately from the team and place it
in the repository root (next to this README), or set `LEARNLOOP_RUNTIME_PACK`.
The script also supports the team's `dist/` handoff folder when no explicit path is set.
GitHub Download ZIP alone is not a complete ML runtime distribution.

Expected size: **5,660,364 bytes**. Expected SHA-256:
`22858b42390ceaa7d3824d4478447405cc84f467373074c15c7b09c265c45104`.
The installer verifies the archive and every model file against
`docs/handoff/runtime_model_manifest.json` before trusted loading. No public Release
asset URL has been verified, so no download URL is claimed or invented.

```bash
shasum -a 256 LearnLoop-local-ml-v8.zip
bash scripts/demo_day.sh --check
bash scripts/demo_day.sh
```

The launcher uses CPython **3.12.0**, an existing `.venv` or `uv` to set it up,
installs requirements if needed, and starts local ML on `http://127.0.0.1:8000/`.
It fails explicitly when the pack is absent. Ollama and API keys are unnecessary.
A preflight pass on this Mac is not verification on a second clean computer.

Use `.venv/bin/python scripts/seed_demo_scenarios.py` for authored demo inputs.
Never distribute local SQLite databases, secrets or raw student data as source.
Closed test results are already recorded, do not rerun scoring for this handoff.
The final HW6 PDF, matching fallback video and any separately required evaluation
inputs must be checked as deliverables, not assumed to be bundled in GitHub ZIP.
See [presentation script](docs/demo_day_script_en.md) and
[remaining evidence gaps](docs/handoff/FINAL_RECONCILIATION_20261208.md).

**Current decision (7 December):** local-ml-v8 passed the original 66% offline
screening gate, but 66% is not a business-readiness threshold. Exact criterion
agreement is only 225/423 (53.2%), no active teacher time or real pilot outcome
has been measured, and LLM/hybrid quality must be reported separately. See
[quality decision and proposed pilot gates](docs/demo_day_quality_decision_20261207.md).
Sections below record earlier development stages; their v2/v3 and pending-test
statements are historical, not the current v8 result. The GitHub checkout alone
does not include the runtime model or the frozen input/target files required for
the final repository ZIP.

**Передача участнику (7 декабря):** [начать здесь](docs/handoff/START_HERE.md). Код — main; обученный `LearnLoop-local-ml-v8.zip` и новый Word-отчёт Яна передаёт отдельно. Запуск новой модели: `python -m learnloop demo --model-id local-ml-v8 --runtime-pack ../LearnLoop-local-ml-v8.zip --open`. Пакет v8 готов и зарегистрирован; test70,1% относится только к local_ml.

**Frozen v8 test follow-up (7 December): 75/107 = 70.1%, gate ≥66% met**, coverage107/107, exact criterion scores225/423=53.2%. One explicitly authorized evaluation; model/config frozen, no retraining or tuning, registration now closed. This reuses the historical split-v1 test and is not a new independent sample. [Full result and limitations](reports/evaluation/test-local-ml-v8/summary_ru.md). Default remains v3; a separate verified v8 runtime pack is now available. No commits/push.

**Quality follow-up (7 December):** local candidate **local-ml-v8 reaches 76/114 = 66.7% on all reused dev works**, with 233/428 = 54.4% exact criterion scores and full coverage. Repeat training reproduced all predictions; 362 Python tests and live API/cabinet checks passed. [Results, reproduction and limitations](docs/quality_counts_followup.md). The historical v3 test remains60.7%; v8 was subsequently tested once (70.1%, see above). To use the locally installed candidate: `python -m learnloop demo --model-id local-ml-v8 --port 8013`. Default/model pack remain v3; the v8 distribution pack is now ready and transferred separately. No commits/push.

**Team handoff (6 December 2026):** start with [the teammate checklist and DOCX
reports](docs/handoff/START_HERE.md), then the one-command [local demo](#quick-start-local-demo-in-one-command).
The tiny trusted ML runtime pack is transferred separately; a bare clone opens manual
review but cannot produce ML scores without that pack. The final HW6 release package remains pending. The historical v3 campaign is closed (60.7%); the separately registered v8 follow-up reached70.1% and is also closed. LLM/hybrid test quality is unmeasured.

**Local audit (6 December):** see [verified functionality, remaining work and judge experiment](docs/audit_20261206.md). Audit changes are local and have not been pushed.

**Further quality experiments:** [complete comparison, gold/silver limits and error audit](docs/quality_round4_status.md). Qwen3.5 direct reached 9/12 on reused screening but only 6/24 on separate dev confirmation, versus incumbent 10/24; it was not promoted. Structural-tree ML gave 66/114 = 57.9% dev. The separately registered calibrated candidate reached 9/14 = 64.3% on further dev groups versus incumbent 6/14; its predeclared 10/14 gate failed, so it was not promoted. These are development results; the frozen-test metric above remains unchanged.

An instructor-controlled grading assistant for written assignments. The product
suggests rubric scores; teachers decide final grades and write feedback.
The teacher cabinet, persistent reviews and director analytics API are implemented.

**Current status: local grading API plus installed Ollama; LLM grades require teacher review.** Working: package/doctor,
shared data and grade functions, frozen splits, trained baseline, trusted loading,
grading API and SQLite review history with teacher-authored decisions.
**Frozen-test result (single pre-registered campaign, 2026-12-06):** default model
**local-ml-v3 matches 65/107 test bands = 60.7%** (95% interval 51–70%); secondary v2
67/107 = 62.6% (difference not significant). The ≥66% target (71/107) is **not met**.
See [test summary](reports/evaluation/test-campaign-v1/summary.md). Development history:
v1 dev 53.5% → v2 dev 58.8% ([v2](reports/local_ml_v2/report.md)) → v3 CV 60.4%
([v3](reports/local_ml_v3/report.md)); embeddings gave no gain ([v4](reports/local_ml_v4/report.md)). The teacher cabinet is available at the local API root. No completed HW5 architecture was supplied with the attachments.
No pilot, cost saving or user benefit has been measured here.

Unified `GradingService` now supports **local_ml / llm / hybrid** through `POST /v1/runs`.
It persists immutable run snapshots, human drafts, component results and lifecycle
events; repeated request IDs are idempotent. Hybrid explicitly identifies local ML
fallback and model disagreement. Local mode needs no Ollama configuration/server.
See [service API, modes and recovery](docs/grading_service.md); contracts 1.0.0 remain
unchanged and the run envelope is published as 1.1.0. No automatic student delivery.

SQLite **schema 6** now adds the submission catalog, immutable rubric/evidence
snapshots, reviewer sessions, draft/final revision history and director summary API.
Migrations back up existing databases and roll back on failure. Frontend contract
**1.2.0** and a tested JS client connect the teacher cabinet to the backend. See
[storage, exact API routes and frontend workflow](docs/storage_api.md). Archive
references live separately and are unavailable until the human session is finalized.

Optional LLM setup, version pinning, two-attempt retry budget and manual recovery:
[docs/providers.md](docs/providers.md). `POST /v1/grade/llm` uses the common validator;
Ollama 0.40.21 and pinned Qwen2.5-7B Q4_K_M are installed locally. Active L1/L2:
**v6**, system assembly, **source_observation_first_v4** native schema. The model
selects verbatim source fragments and produces a brief observation before its score.
Public contracts and exact-quote validation remain unchanged; teacher review is required.

On the original 12 development works, agreement improved **2/12 → 8/12 (66.7%)**.
On 12 additional dev works from disjoint groups, selected before generation and
compared after configuration freeze, agreement improved **3/12 → 7/12 (58.3%)**;
complete grades **7/12 → 11/12**. One criterion abstained, so one work has no overall
band and remains in the denominator. Raw quote errors fell **27 → 0** on this second
sample. This does not establish semantic correctness or the 66% target on unseen test.
Remaining rationale/scoring errors and one suspected reference-label inconsistency
are documented. No reference labels were changed, no weights retrained, no test read.
All unsuccessful variants and old model/prompt versions remain available.
See [diagnosis and measured comparison](reports/llm_quality_v2/final_report.md).
Fixture tests are not live quality measurements.

Historical round 3 retained S: on the same 24 previously inspected works,
S matches **15/24 (62.5%)**, while explicit paragraph layout/reordered criteria (T)
regressed to **8/24 (33.3%)**. A longer v7 prompt (U) failed two controls and was rejected.
Neither candidate was promoted; the 24 groups were still unscored at that stage.
No 66% claim. See [round 3 results and remaining errors](reports/llm_quality_v3/final_report.md).

```sh
python -m learnloop provider-doctor
python -m pytest tests/test_providers.py -q
```

After restarting the Mac, start the project-local server in its own terminal:
`python scripts/ollama_local.py serve`. No global PATH/login startup was changed.
The provider TOML is enabled, while `/v1/grade` continues to use local_ml.

## Quick start: local demo in one command

The trusted local ML model is delivered separately as `LearnLoop-local-ml-v3.zip`
(about 4.7 MB, the default local-ml-v3 only; ask the team). The older `LearnLoop-local-ml-v1.zip`
is still accepted (v1 only; run it with `--model-id local-ml-v1`). Its SHA-256 and every file's SHA-256 are committed in
[runtime_model_manifest.json](docs/handoff/runtime_model_manifest.json). The model
checks exact runtime versions, including **CPython 3.12.0** — another 3.12.x patch
release is rejected. On macOS (verified arm64) or Linux (untested):

```sh
uv python install 3.12.0 --no-bin          # isolated interpreter, PATH unchanged
"$(uv python find 3.12.0)" -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation --no-deps -e .
python -m learnloop demo --runtime-pack /path/to/LearnLoop-local-ml-v3.zip --open
```

Without `uv`, install CPython 3.12.0 from python.org and create `.venv` with it.
Later runs need only `python -m learnloop demo`. The command:

- verifies the pack against the manifest and copies only missing files into the ignored
  `artifacts/` folder (never overwrites a different file; merges registry entries);
- loads the model with the same integrity and runtime checks as the API and explains a
  mismatch instead of weakening it;
- uses its own database `data/local/demo/learnloop-demo.sqlite3` (never the regular
  `data/local/reviews.sqlite3`), migrates it non-destructively and adds the synthetic
  example once; decisions survive restarts;
- serves http://127.0.0.1:8000/ (one worker, localhost only; `--port` to change it).

No training, downloads, Ollama or API key are needed. LLM/hybrid modes use a local
Ollama if one is running; otherwise they end in manual review or an explicit
`local_ml_fallback`. `python -m learnloop demo --check` runs every preflight step
without starting the server. Windows is not supported yet (the migration lock uses
`fcntl`). Details: [docs/demo.md](docs/demo.md).

## Open the teacher cabinet

Start/restart the API with the command below and open **http://127.0.0.1:8000/**.
The cabinet supports work selection, local_ml/llm/hybrid analysis, exact-quote
highlighting, editable scores, own feedback, persistent drafts and final decisions
with history. An explicitly synthetic example is available for an empty catalog.
No separate frontend server/build is needed. See [cabinet guide and checks](docs/teacher_cabinet.md).
The Director view at `/director` shows aggregate counts, correction rate with its
denominator, elapsed times and known/unknown model fees; see [analytics definitions](docs/analytics.md).

## Install in the project environment

Use CPython **3.12.0** exactly if you need the trusted model (see Quick start).
From this repository folder on macOS/Linux:

```sh
"$(uv python find 3.12.0)" -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation --no-deps -e .
python -m learnloop doctor
```

If `.venv` already exists, activate it rather than recreating it. Windows activation
uses `.venv\Scripts\Activate.ps1`. Verified platform: macOS arm64 / Python 3.12.0;
Windows and Linux have not been tested. Downloads need network access; doctor and
the health check need no keys, model server or student data.

`pyproject.toml` pins installed direct dependencies. `requirements.txt` pins the
runtime dependency closure; `requirements-build.txt` pins build tooling;
`requirements-dev.txt` includes both and test dependencies. Versions come from the
installed and checked environment. These are version pins, not artifact hashes or
a cross-platform lock. Do not regenerate from an unrelated global environment.

For runtime-only setup, install `requirements.txt` and `requirements-build.txt`
before the same editable-install command. pytest/httpx are development dependencies.

## Commands that work now

```sh
python -m learnloop doctor
python -m learnloop doctor --json
python -m pytest -q
```

Start the local API (Ctrl+C stops it; restart an older server to load changes):

```sh
python -m uvicorn learnloop.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

In a second terminal:

```sh
curl --fail http://127.0.0.1:8000/health
```

Expected body:

```json
{"status":"ok","version":"0.1.0","stage":"grading_api","application_ready":false,"model_ready":true,"manual_review_ready":true}
```

HTTP 200 is liveness. The two readiness flags reflect the local model/database;
application_ready stays false until the full product is ready. There is no homepage
yet. Open `http://127.0.0.1:8000/docs` to try the API. This is a Python/FastAPI project;
Live Server is not used. See [VS Code setup](docs/vscode_setup.md).

Send the newly authored example (no test data):

```sh
curl --fail-with-body http://127.0.0.1:8000/grade \
  -H 'Content-Type: application/json' --data-binary @examples/grade_request.json
```

The saved review contains `review_id` and `prediction.scores` / `prediction.grade_band`.
Use `POST /reviews/{review_id}/decision` for teacher scores/feedback, or
`POST /reviews/manual` to begin without a model. `GET /reviews/{review_id}` preserves
the original suggestion and decision history across restarts. On a model error the
work is saved and the response gives a manual-review URL. See [API guide](docs/api.md)
for request formats, revision conflicts and failure recovery. The shared domain grade
function computes model and manual bands; no automatic student delivery occurs.

`python -m learnloop demo` starts the local cabinet (see Quick start).
`python -m learnloop evaluate` runs registered, resumable campaigns on dev or synthetic
fixtures with all failures in N; the frozen test set is refused. See
[evaluation guide](docs/evaluation.md#evaluator-command-implemented-2026-12-06-p4).

## Shared contracts before UI integration

Use public `domain.contracts.GradingInput` and `POST /v1/grade` for new clients.
It binds request/submission IDs, immutable text/hash, assignment/prompt and versioned
rubric/hash. The model still receives only the allowlisted text/prompt/rubric payload.
The old `/grade` route is a deprecated compatibility adapter and now calls the same
validator. Frozen datasets and the trained model remain unchanged.

[Contract rules](docs/contracts.md) · [Combined JSON Schema](schemas/1.0.0/contracts.schema.json)
· [Human semantic audit form](docs/semantic_audit.md)

```sh
python -m learnloop export-schemas
python -m learnloop validate-response --input examples/contracts-v1/grading_input.json --response examples/contracts-v1/model_response.json
```

The second command validates an authored example, saves a local audit and prints the
accepted outcome; it does not call an LLM. `/v1/validate` uses this same service.
`examples/contracts-v1/validation_request.json` is the matching HTTP request.
Unexpected criteria/scores and fabricated quotes reject the entire response; raw,
issues and accepted results are separate SQLite fields. `abstain` with null score
is valid and leaves the aggregate band null. Exact quotes have all matching ranges
in Python code points and server-escaped segments for JS rendering. Provenance is
not semantic sufficiency: human audit remains separate. Current suite: **145 tests**.

## Prepare the source data

From the repository folder with `.venv` active, point to your own local ZIP:

```sh
python -m learnloop prepare --data-archive "/path/to/case-13-learnloop-data.zip"
```

Alternatively export `LEARNLOOP_DATA_ARCHIVE` in your shell and run
`python -m learnloop prepare`. The command-line path takes precedence. `.env` is not
automatically loaded. Optional `--output-dir` and `--report-dir` are relative to the
current directory; defaults are `data/local/prepared` and `reports`.

The ZIP is never extracted or modified. Preparation reads all eight tables, logs
every source record, checks schema/keys/joins/rubrics/labels and records the actual
SHA-256. A changed archive hash/count is reported, not forced to match v1. Unsafe
ZIPs, missing required columns and unreadable tables fail explicitly before writing
new success reports; previous reports still identify their original archive hash.

Results: [quality summary](reports/data_quality.md), [quality JSON](reports/data_quality.json)
and [verification](reports/data_verification.json). The supplied archive has 3003
submissions after 8 exact duplicates; 2366 main candidates, including 539 AN records.
There are 13 invalid JSON labels and 2 empty texts in quarantine. These are source
audit counts, not model results. Preparation itself does not select a course.

Lossless local records and subset references are in
`data/local/prepared/<archive-sha256>/data-audit-1/` (ignored by Git). Each source
record has raw and normalized values, errors, disposition and a stable row reference.
See [data policy](docs/data_policy.md) before consuming the subset views.

## Freeze or verify the split

After preparation, with `.venv` active:

```sh
python -m learnloop split
```

This uses [configs/split.toml](configs/split.toml): course AN, seed 1729, version
`split-v1`. AN was selected for its 539 valid human archive examples before any
model was trained. The command discovers a single prepared pack; if several exist,
pass `--prepared-dir data/local/prepared/<archive-sha256>/data-audit-1` explicitly.
Use `--help` for the configurable course and version options.

| Part | Works | Connected groups |
|---|---:|---:|
| train | 318 | 172 |
| dev | 114 | 58 |
| test | 107 | 58 |

Student IDs and complete texts (including whitespace-normalized duplicates) define
288 connected groups; the largest has 6 selected works. All six criteria and all
four score classes have training support above the predefined minimums. Three dev
examples are reserved for demos. The 98 eligible AN appeal examples are disjoint
from the entire main selection and remain a separate biased challenge set.
No representative independent pilot proxy is available; an interface try-out is
a UX check, not an independent quality measurement.

[Frozen summary](data/manifests/split-v1/summary.md) and
[freeze record](data/manifests/split-v1/freeze.json) contain the exact counts,
support and checksums. Repeating `split` verifies existing files without rewriting
them. Changed data, seed, course or protocol for the same version fail explicitly.
A subsequent version requires a new version name, `--new-version` and
`--protocol-note`; do not search seeds or regenerate after looking at test results.

Input and target files live separately in ignored `data/local/evaluation/split-v1/`:
`train.inputs.jsonl` / `train.targets.jsonl`, similarly for dev, test and challenge.
Models receive only the validated `input` field (text, assignment, rubric); the
outer submission ID routes results. Evaluators read targets separately. This is a
procedural boundary, not cryptographic secrecy. Follow the frozen
[evaluation protocol](docs/evaluation_protocol.md) before modeling.
No training or test predictions were run at this stage.

## Train and use the local baseline

The fixed [training protocol](docs/training_protocol.md) and
[configuration](configs/baseline.toml) allow three ML candidates, plus Dummy.
Features are submission text only; each criterion has its own TF-IDF fitted only
on applicable train examples. Dev chooses one global configuration; no train+dev
refit. No network, key, pretrained download or large neural network is involved.

On a fresh prepared checkout, run:

```sh
python -m learnloop train
```

This produces `artifacts/local_ml/local-ml-v1/` and the
[development report](reports/baseline/local-ml-v1.md). The command refuses to overwrite
an existing run. On this workspace it has **already run**, including a second run:

```sh
python -m learnloop train --run-id local-ml-v1-repeat
python scripts/verify_baseline.py
```

The repeat command is a fresh-process reproduction, not extra tuning. Both run IDs
already exist locally, so now use the verification command without retraining. A new
reproduction requires an unused run ID with the same fixed policy; changed search
settings require a documented new development policy, not an ad-hoc override.

| Model | Dev band matches | Agreement |
|---|---:|---:|
| Dummy most_frequent | 36 / 114 | 31.58% |
| Word (1,2), C=1 | 49 / 114 | 42.98% |
| **Word (1,2), C=4 — selected** | **61 / 114** | **53.51%** |
| Character (3,5), C=1 | 55 / 114 | 48.25% |

All dev works received complete predictions. Selected artifact: 2,622,695 bytes;
warm median 2.041 ms / p95 2.568 ms across 114 dev works on this Mac, excluding HTTP
and model load. These development results fall below the 66% pitch target; they are
retained honestly and are not an estimate from the unopened test.

Python integration: `load_trusted("local-ml-v1")` from `learnloop.models.artifacts`,
then `model.predict(validated_grading_input)`. It accepts a `GradingInput`, not an ID.
Only applicable criterion scores are returned. The shared arithmetic-mean function
computes the band. An untrained criterion returns `unsupported_criterion` with no
aggregate band; the teacher must review it. Single-class train criteria use a logged
Dummy fallback (none needed in this actual run). All results require teacher review.
Evidence is always empty with `evidence_status="unavailable_in_local_ml"`; there are
no generated explanations, heuristic quotes or claimed calibrated probabilities.

Only registered local artifacts may be deserialized, after metadata/model hashes
and runtime versions pass. Pickle is executable: never add web uploads or arbitrary
artifact paths. A registry supplied by an unknown user is not a trusted registry.
The current registry and models are ignored local files; a future deliverable must
package reviewed artifacts explicitly. Nothing was published or committed.

[Reproducibility report](reports/baseline/reproducibility.json): exact vocabulary,
IDF, coefficients/classes/priors and dev/new-text predictions match between fresh
processes. Serialized bytes differ, so each file keeps its own integrity hash.
Three new texts were graded with all dataset file access denied. The second full
training [file-access audit](reports/baseline/training_file_access.json) opened only
train/dev exports/manifests and freeze metadata, never test/challenge data.

## Sources and reproducibility

Read the [requirements matrix](docs/requirements.md), [architecture](docs/architecture.md),
[source inventory](docs/sources.md), [evaluation plan](docs/evaluation.md),
[data setup](data/README.md) and [current state](docs/project_state.md).

All source data are synthetic Case 13 material. Use your own local source-pack path
for preparation; never hardcode a teammate's path. `.env.example` documents the active
archive variable and future settings; this stage does not load it automatically. Do not upload
source documents, student texts or credentials. `data/raw/`, `data/local/`, local
artifacts and `.env` are ignored. No source archive is bundled.

`data/manifests/split-v1/` contains the frozen ID/hash manifests and protocol snapshot;
full inputs and labels stay local. `data/evaluation/` is reserved for later evaluation
deliverables. There is no grading results table. Preparation isolates `appeal_extra`
/ `PILOT`; splitting checks direct and transitive overlap before model/prompt tuning.
All commands/web must use one loader and one grade-band function.

## Targets and stand-ins

Pitch targets: ≥66% AI/archive same-band agreement, zero fabricated excerpts in
audit, ≤$0.05 model fee per essay. These are **targets, not results**. Model fees are
distinct from full operating costs. Teacher correction frequency is not independent
inter-instructor disagreement. Live impact requires a separate study.

Local trained ML/Dummy artifacts are under ignored `artifacts/local_ml/`. The optional
Ollama runtime and one model are installed under ignored `artifacts/ollama/` on this
computer; they are not included in the repository. No replay, fake pilot or fabricated
business result is included.
Unit tests use synthetic fixtures for runtime, data and leakage checks. Empty folders
and failing CLI placeholders are unfinished components, not stand-in model results.
The health endpoint identifies the grading_api stage and false full-product readiness.

Implemented local_ml supplies no quotations (`evidence=[]`). LLM/hybrid quotations must be validated and
audited including raw responses; metrics stay mode-specific. Replay/simulations,
if added, will be explicitly labelled.

Observed scaffold checks and dependency warnings are recorded in
[reports/scaffold_check.json](reports/scaffold_check.json). The earlier
[split verification](reports/split_verification.json) records split byte/mtime
stability and real input/target contracts. Current provider-stage checks are recorded in
[reports/provider_check.json](reports/provider_check.json), including criterion membership, train-only IDF,
trusted loading, grading errors, manual decisions and persistent review history.
The real HTTP check is recorded in [reports/api_check.json](reports/api_check.json). Three warnings
remain: OpenTelemetry and TestClient dependency deprecations, plus the deliberately
duplicated ZIP-entry fixture. They are not model failures.

## Development boundary

This localhost-only MVP is not a multi-user production service. No authentication,
student delivery, corporate LLM, autonomous agent or public hosting is configured.
**No commits or push for any implementation prompt until explicitly authorized.**
Changes remain local and uncommitted.

Next: build the teacher cabinet against the fixed v1 contracts and shared validator. Test scoring still waits for the final registered campaign. The one-command local demo exists; HW6 final packaging remains a future gate.
