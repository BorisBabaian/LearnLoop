# Local ML improvement — baseline-policy-2 (2026-12-06)

**Development evidence only. No test or challenge data was read. Teacher review remains mandatory.**

Protocol fixed before any fit: [training_protocol_v2.md](../../docs/training_protocol_v2.md) (sha256 `6fbaeb334b355328…`), config [baseline-v2.toml](../../configs/baseline-v2.toml) (`2a957bc89e06dcba…`).

## Auxiliary data

Other-course main candidates added to training: {"FN": 178, "MK": 429, "PL": 356, "PM": 484, "UX": 380} (total 1827). Excluded as linked to AN dev/test/challenge components: {}; grouping reproduced the frozen AN train group ids.

## Selection: grouped 5-fold CV on AN train (318 works; dev and test not read)

| Candidate | CV band matches | CV agreement | Pooled criterion accuracy |
|---|---:|---:|---:|
| `word12-logreg-an` (v1 reference) | 176/318 | 55.3% | 47.0% |
| `word12-logreg-an_aux` | 189/318 | 59.4% | 48.4% |
| `word12-ridge-an` | 180/318 | 56.6% | 43.6% |
| `word12-ridge-an_aux` | 191/318 | 60.1% | 46.9% |
| `word12_char35-logreg-an` | 184/318 | 57.9% | 47.2% |
| `word12_char35-logreg-an_aux` | 189/318 | 59.4% | 49.3% |
| `word12_char35-ridge-an` | 186/318 | 58.5% | 45.9% |
| `word12_char35-ridge-an_aux` **winner** | 206/318 | 64.8% | 50.2% |

## Confirmation: AN dev, scored once

Rule: dev band matches >= 66/114 and all criteria supported. Decision: **promoted_to_local-ml-v2**.

| Model | Dev band matches | Agreement | Pooled criterion accuracy |
|---|---:|---:|---:|
| local-ml-v1 (`word12-logreg-an`) | 61/114 | 53.5% | 47.4% |
| **local-ml-v2** (`word12_char35-ridge-an_aux`) | **67/114** | **58.8%** | 54.4% |

| Criterion | v1 matches | v2 matches | Opportunities | v1 MAE | v2 MAE |
|---|---:|---:|---:|---:|---:|
| evidence | 45 | 56 | 114 | 0.746 | 0.561 |
| independent_thinking | 9 | 12 | 21 | 0.571 | 0.429 |
| language | 14 | 14 | 31 | 0.710 | 0.548 |
| position | 51 | 62 | 98 | 0.571 | 0.378 |
| reasoning | 61 | 67 | 114 | 0.535 | 0.412 |
| structure | 23 | 22 | 50 | 0.760 | 0.580 |

Independent check through GradingService and the evaluator: [dev-local-ml-v2](../evaluation/dev-local-ml-v2/report.md) — 67/114, identical to the confirmation.

## Interpretation and limits

- v2 = union of word (1,2) and char (3,5) TF-IDF, Ridge regression rounded/clipped to strict 1–4 per criterion, trained on AN train plus 1,827 screened works of five other courses. Features are submission text only.
- The gain is +6 dev works (+5.3 pp); 66 was the pre-registered bar (v1 + 5). Dev N = 114, so one standard error is about ±4.6 pp; the CV gain on train (+30/318) points the same way.
- Dev also selected v1 earlier, so dev numbers are mildly optimistic. Neither is a test result; the frozen test (107) stays unopened until the P7 freeze and an explicit P8 authorization.
- The ≥66% pitch target is **not** reached on dev (58.8%). For context only: two instructors agreed on the band in 37/50 AN calibration pairs (borderline-oversampled sample), 199/300 across courses.
- A train+dev refit before the final test is a separate P7 decision.
