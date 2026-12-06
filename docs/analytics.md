# Director view — definitions

Open `http://127.0.0.1:8000/director` (or use **Director** in the top navigation).
The page renders `GET /api/analytics/summary` for the whole current database. It has
no filters, adds no metric of its own and never calls the archive-reference, review
or history endpoints. Instructor/Director is demo navigation, not access control.

Every number on the page comes from `WorkflowStore.summary()`
(`src/learnloop/workflow_store.py`). `web/static/director-core.mjs` only formats
values; `web/static/director.mjs` writes them with `textContent`.

## Fields and how they are shown

| Page element | Summary field | Definition |
|---|---|---|
| Works in catalog | `submissions` | Rows in `submissions`. |
| Analysis runs | sum of `runs_by_mode_and_state[].count` | All runs, failures and manual outcomes included. |
| Runs by mode and state | `runs_by_mode_and_state` | Requested mode (teacher's choice) and effective mode (what produced the primary) kept apart; fallback/manual highlighted. `effective_mode = null` means not finished. |
| Review sessions | `review_sessions_by_status` | Native sessions only, by status. |
| Correction rate | `corrected_reviews / comparable_reviews` | Finalized native reviews with ≥1 changed primary score ÷ finalized native reviews that had a full primary at finalization. Denominator 0 → "No data", never 0%. |
| Finalized without a primary | `finalized_without_primary` | Finalized native reviews with no full primary (e.g. LLM failed, manual). Excluded from the rate denominator. |
| By criterion | `criterion_corrections` | Per applicable criterion: corrections / comparisons, sorted by share. |
| Legacy sessions excluded | `legacy_sessions_excluded_from_comparison` | Non-native sessions with human-entered scores or feedback and unknown authorship/run link. |
| Empty placeholders | `legacy_empty_placeholders` | Non-native sessions whose every revision is empty (`{}` scores, empty feedback). Not human work; shown only when > 0. See "Phantom legacy fix". |
| Median review elapsed time | `review_elapsed_seconds` | Session opening → finalization, **including pauses**. Not active grading time, not time saved. |
| Median model inference time | `inference_elapsed_seconds` | Run start → completion, per run. |
| External model fees | `provider_model_fee_usd` | See below. |
| Snapshot time | `generated_at` | Server time when the summary was computed. |

`n` is shown next to every median. Empty data is "No data", not zero.

## Model fees

- `attempts` — provider attempts linked to grading runs, failed and retried included.
- `known_attempts` / `unknown_attempts` — attempts with / without a recorded fee.
- `known_subtotal` — sum of recorded fees, or null when none is recorded.
- `total` — only when **every** attempt has a recorded fee; otherwise null and the page
  shows "Unknown". Unknown is never treated as zero.
- `retry_attempts` — attempts with `attempt_number > 1` (second try within one run).
- `attempts_without_accepted_result` — attempts that produced no accepted result.
- `attempt_error_codes` — counts per stored code (e.g. `connection_refused`,
  `validation_rejected`).

This is the external model fee only: not hosting, hardware, development or teacher time.
Local ML records no fee; that is not a zero operating cost.

## What this page does not claim

- Teacher edits to the AI suggestion are **not** inter-instructor disagreement, archive
  accuracy or proof that the model was wrong.
- Elapsed review time is **not** measured active grading time or evidence of savings.
- Counts describe the local database, which may contain synthetic QA records.

## Phantom legacy fix (2026-12-06)

Before this fix, the first run of every submission created an empty v5 draft and
mirrored it into `review_sessions` as `origin='legacy_drafts'`. A fresh database
therefore reported one "legacy session excluded" per analysed work, and the catalog
history showed an empty legacy draft. Now:

1. `RunStore._draft` mirrors into `review_sessions` only drafts a human submitted via
   `/v1/reviews/{id}/draft` (or in a `/v1/runs` request). The v5 `human_drafts`
   record and run snapshot are unchanged.
2. Existing databases keep their old placeholder rows (no deletion of stored records);
   the summary counts them as `legacy_empty_placeholders`, not as legacy exclusions.

## Verification

`tests/test_analytics.py` (empty DB, drafts only, manual finalization without primary,
mixed local/hybrid-fallback/llm-manual with per-criterion corrections, legacy v1 draft
plus old placeholder, retry/rejected attempts, partially known fees),
`tests/frontend_director.mjs` (formatting, sorting, no-data and fee rules, no HTML
injection or label/feedback access) and `tests/test_cabinet.py` (route, CSP, nav).
Browser checks: `reports/director/verification.json`.
