# Final test campaign v1 — split-v1 test (107 works), 2026-12-06

**Single pre-registered campaign on the frozen held-out test.** Registration
[configs/test_campaign_v1.json](../../../configs/test_campaign_v1.json) (`a5955196b8df84c6…`) fixed both
models' hashes and the primary model before any test record was read. Authorization: explicit user instruction in
the working session. Mode: local_ml only (no Ollama on this machine).

| Model | Role | C/N (primary metric) | 95% interval (Wilson) | V/N | Gate ≥66% (needs 71) |
|---|---|---|---|---|---|
| **local-ml-v3** | **primary** | **65/107 = 60.7%** | 51.3–69.5% | 107/107 | not achieved |
| local-ml-v2 | secondary | 67/107 = 62.6% | 53.2–71.2% | 107/107 | not achieved |

Paired on the same works: both correct 58, only v3 7, only v2 9 (exact McNemar p = 0.80) — no evidence of a
difference. As registered, **local-ml-v3 remains the primary model**; choosing v2 now because of these numbers would
be selection on test.

Development estimates before test: v2 dev 67/114 = 58.8%; v3 grouped CV 261/432 = 60.4%. Test results are in line
with them. Earlier v1 (dev 53.5%) was not registered and not run on test.

## Per criterion (exact matches / opportunities, MAE)

**local-ml-v3**

| Criterion | Matches | MAE |
|---|---:|---:|
| evidence | 45/107 | 0.598 |
| independent_thinking | 20/38 | 0.474 |
| language | 13/28 | 0.643 |
| position | 55/97 | 0.433 |
| reasoning | 59/107 | 0.458 |
| structure | 21/46 | 0.652 |

**local-ml-v2**

| Criterion | Matches | MAE |
|---|---:|---:|
| evidence | 48/107 | 0.570 |
| independent_thinking | 19/38 | 0.500 |
| language | 11/28 | 0.714 |
| position | 56/97 | 0.423 |
| reasoning | 59/107 | 0.458 |
| structure | 25/46 | 0.565 |

No failures or partial results (V/N = 107/107). Median latency ≈ 15 ms per work (local CPU, excluding HTTP).

## Limits

- The ≥66% pitch target is **not met** (60.7% primary). Teacher review remains mandatory; local_ml provides no quotes.
- N = 107 related works from one synthetic archive course; ±9 pp uncertainty; group effects make it wider.
- Human context, not a comparable metric: two instructors agreed on the band in 37/50 AN calibration pairs (borderline-oversampled).
- The test set is now spent for local ML: no further tuning may be validated on it. LLM/hybrid were not evaluated.

Details: [v3 report](../test-local-ml-v3/report.md), [v2 report](../test-local-ml-v2/report.md), [record](record.json).
