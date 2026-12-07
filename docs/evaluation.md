# Offline evaluation plan

## Prepare the evaluation set

Select one course from the Case 13 synthetic archive. Verify submission and rubric joins against the data dictionary. Freeze the held-out submission IDs and dataset version before tuning prompts or selecting examples. Use a separate development set for those changes and keep archived grades out of the model inputs for held-out submissions.

## Run and score

1. Generate a suggested score and one or more verbatim supporting excerpts for each rubric criterion. Check that the suggestion uses a valid rubric score and that each excerpt appears in the source submission. Audit whether the excerpts support the score for that criterion.
2. Derive the suggested overall grade band using the source pack's aggregation and band rules. Compare it with the archived overall band. Report same-band agreement as a count and percentage, along with the number of frozen submissions without a usable result.
3. Record the model and prompt versions, request attempts, token usage, and pricing assumptions. Report model cost per evaluated submission and record rerun instructions in the repository README.

## Interpret the results

The supplied calibration analysis reports 101 different-band outcomes across 300 unique human grading pairs (33.67%) after removing two duplicate records. The calibration exercise oversampled borderline work. Use the result as a historical human comparison and record a course-specific baseline separately if one becomes available.

The team pitch sets a provisional 66% same-band floor for AI suggestions versus archived grades. Its offline gate calls for revising or stopping plans for live use if an audited excerpt is fabricated, agreement falls below the floor, or another team cannot rerun the evaluation. The company target of below 20% disagreement refers to independently grading instructors and needs its own study.

## Evaluator command (implemented 2026-12-06, P4)

`python -m learnloop evaluate` runs a registered, resumable campaign through the same
`GradingService`, validator and SQLite run store as the API. Only `dev` (frozen split-v1
exports) and `fixture` (authored synthetic sets) are registered; `--dataset test` is
refused before anything is read. The final test campaign needs the P7 freeze and an
explicit team authorization (P8).

```sh
# Preflight only: no writes, no inputs or targets read
python -m learnloop evaluate --campaign dev-local-1 --dataset dev --modes local_ml --model-id local-ml-v1 --dry-run
# Run (sequential), then score automatically when every outcome exists
python -m learnloop evaluate --campaign dev-local-1 --dataset dev --modes local_ml --model-id local-ml-v1 [--limit 12 | --ids-file ids.txt]
# Continue an interrupted campaign with an identical frozen spec
python -m learnloop evaluate --campaign dev-local-1 --dataset dev --modes local_ml --model-id local-ml-v1 --resume
```

Order enforced in code (`src/learnloop/evaluation.py`):

1. **Preflight/spec**: dataset manifest hashes and selected IDs (manifest order; optional
   `--ids-file`/`--limit`), N, modes, code commit + source-tree hash, runtime versions,
   local model registry/metadata/model hashes (model must load), provider config/prompt
   L1/L2/pin hashes and pinned digest, server reachability with the pinned model (LLM
   modes refuse unless `--allow-unavailable-provider`, which registers that LLM attempts
   will fail and be counted), run timeout, fixed 2 provider attempts, concurrency 1.
2. **Freeze**: inputs are verified, then `campaign_spec.json` is written once. An existing
   campaign needs `--resume`; resume refuses any spec drift (code/model/prompt/selection).
3. **Generation**: strict `GradingInput` only (no labels/IDs reach the model) for each
   registered mode × work. Deterministic `request_id` per campaign/mode/work: resume
   reuses the original persisted run instead of regenerating. One outcome line per pair,
   including failures, effective mode, run ID, versions, all attempts (usage, errors,
   latency) and a raw-attempt quote audit (counts only; raw text stays private).
4. **Scoring**: targets are read only when every outcome exists. Shared
   `score_predictions` accounting. Reports are never overwritten.

Metrics per mode (never mixed): **C/N** (primary; failures, abstentions, partial answers
and timeouts are nonmatches), C/V, V/N, gate ≥66% with required matches `ceil(0.66·N)`,
effective-mode breakdown (hybrid includes explicit `local_ml_fallback`), failure taxonomy,
criterion exact accuracy over all opportunities, coverage and MAE over valid pairs,
latency median/p95 (nearest rank) with n, LLM attempts/retries/error codes, tokens,
model fee (known/unknown; null = unknown or not applicable, never zero) and the raw quote
audit (attempts without response, unparseable, evidence-producing, non-verbatim quotes,
zero-fabrication gate null when no quote was produced). Local ML evidence: N/A.

Outputs: shareable `reports/evaluation/<campaign>/` (`metrics.json`, `metrics.csv`,
`report.md`, `campaign_spec.json`; no essay text, no per-work labels) and private
`data/local/evaluation/campaigns/<campaign>/` (spec, `outcomes.jsonl`, `runs.sqlite3`
with raw attempts, `scored_outcomes.csv` with targets). Exit codes: 0 scored, 2 refused,
3 incomplete (resume), 1 unexpected I/O.

Synthetic fixture: `examples/evaluation/synthetic-v1/` (8 authored texts, invented targets;
regenerate with `scripts/make_synthetic_eval_fixture.py`). Its metrics are software checks,
not model quality. Recorded run: `reports/evaluation/synthetic-v1-smoke/`.

Dev runs need the local exports `data/local/evaluation/split-v1/dev.*.jsonl`. On a machine
that has the committed manifests but no exports, recreate only the development parts:

```sh
python -m learnloop prepare --data-archive /path/to/case-13-learnloop-data.zip   # SHA-256 0b08f019…4129
python -m learnloop split --restore-exports dev            # add "train" if training is needed
```

`--restore-exports` rebuilds the split deterministically, requires every committed manifest
to be reproduced byte-for-byte and every restored file to match `freeze.json`, never
overwrites, and never writes test or challenge exports. Dev has been used for development;
dev results are never test results.

Recorded dev run (2026-12-06): `reports/evaluation/dev-local-ml-v1/` — local_ml on all 114
dev works through `GradingService`: C/N = 61/114 (53.5%), V/N = 114/114, gate not achieved
(76 needed). Band and all six criterion counts equal the training report
`reports/baseline/local-ml-v1.json`, which validates the evaluator path end to end. LLM and
hybrid dev runs need a machine with Ollama and the pinned Qwen 7B.

## Final test campaign v1 (2026-12-06)

Authorized by the user in the working session and pre-registered in
`configs/test_campaign_v1.json` (hash committed in `learnloop.data.evaluation_sets`): local_ml,
`local-ml-v3` primary, `local-ml-v2` secondary, model hashes fixed, all 107 works, threshold
66% (71 matches). Test exports were restored only with this registration
(`split --restore-exports test --test-registration ...`). Results:
v3 **65/107 = 60.7%**, v2 67/107 = 62.6%, V/N 107/107 for both; gate not achieved; paired
difference not significant. See `reports/evaluation/test-campaign-v1/summary.md`. Each
campaign ran once and refuses reruns; the test set is closed for tuning. LLM/hybrid were not
evaluated on test.

## Post-campaign audit guards (2026-12-06)

The completed v1 test registration now fails closed in `load_registration`, before any
dataset read, even with fresh `--work-dir` / `--report-dir` paths. Its reports remain
readable and unchanged. A future test question needs separate authorization/registration.

The default local-ml-v3 was trained on dev. The evaluator refuses dev campaigns using
that model in local_ml or hybrid. Use a trusted train-only model (e.g. installed v1) for
historical dev comparisons, llm-only for LLM development, or synthetic fixtures for UI QA.
This guard does not change original reports or retrain any model.
