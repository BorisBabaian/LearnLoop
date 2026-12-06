# Evaluation campaign `test-local-ml-v3`

**FROZEN HELD-OUT TEST (split-v1), single pre-registered campaign (primary model). No tuning on these results.**

Dataset: split-v1/test · N = 107 selected works · modes: local_ml
Code: c5eb72f3d2ef797355188d774e9785e26518b536 (dirty tree) · spec sha256 8d452fa8dd279067… · test data used: YES (registered)

| Mode | C/N (primary) | C/V | V/N | Gate ≥66% | Latency median / p95 (n) |
|---|---|---|---|---|---|
| local_ml | 65/107 = 60.7% | 65/107 = 60.7% | 107/107 | not achieved (needs 71) | 15 ms / 19 ms (107) |

## local_ml

- Effective modes: {"local_ml": 107}; matches by effective mode: {"local_ml": 65}
- Failure taxonomy (counted as nonmatches): none
- LLM attempts: {"total": 0, "retries": 0, "without_accepted_result": 0, "error_codes": {}}
- Model fee: not applicable (no external-model attempts)
- Evidence audit: N/A for local_ml (no quotes)

| Criterion | exact accuracy (all opportunities) | coverage | MAE (valid pairs) | valid pairs / opportunities |
|---|---|---|---|---|
| evidence | 42.1% | 100.0% | 0.60 | 107/107 |
| independent_thinking | 52.6% | 100.0% | 0.47 | 38/38 |
| language | 46.4% | 100.0% | 0.64 | 28/28 |
| position | 56.7% | 100.0% | 0.43 | 97/97 |
| reasoning | 55.1% | 100.0% | 0.46 | 107/107 |
| structure | 45.7% | 100.0% | 0.65 | 46/46 |

## Caveats

- Primary metric C/N keeps every failure, abstention, partial answer and timeout in N.
- Modes are reported separately; hybrid includes its explicit local_ml_fallback outcomes (see breakdown).
- Teacher-edited grades are never used as predictions. Targets (archive labels on dev, authored labels on fixtures) were read only after all outcomes existed.
- Exact quotes are provenance, not semantic support; a human audit is separate.
- Per-work rows with archive targets remain in the private campaign work directory, not in this report.
