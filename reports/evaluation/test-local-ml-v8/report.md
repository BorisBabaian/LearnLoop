# Evaluation campaign `test-local-ml-v8`

**FROZEN HELD-OUT TEST (split-v1), single pre-registered campaign (primary_followup model). No tuning on these results.**

Dataset: split-v1/test · N = 107 selected works · modes: local_ml
Code: 19ca87b256575da0b4d8c02c73eaeefe76be1105 (dirty tree) · spec sha256 9a69679cd69bdac2… · test data used: YES (registered)

| Mode | C/N (primary) | C/V | V/N | Gate ≥66% | Latency median / p95 (n) |
|---|---|---|---|---|---|
| local_ml | 75/107 = 70.1% | 75/107 = 70.1% | 107/107 | achieved (needs 71) | 52 ms / 70 ms (107) |

## local_ml

- Effective modes: {"local_ml": 107}; matches by effective mode: {"local_ml": 75}
- Failure taxonomy (counted as nonmatches): none
- LLM attempts: {"total": 0, "retries": 0, "without_accepted_result": 0, "error_codes": {}}
- Model fee: not applicable (no external-model attempts)
- Evidence audit: N/A for local_ml (no quotes)

| Criterion | exact accuracy (all opportunities) | coverage | MAE (valid pairs) | valid pairs / opportunities |
|---|---|---|---|---|
| evidence | 45.8% | 100.0% | 0.57 | 107/107 |
| independent_thinking | 44.7% | 100.0% | 0.61 | 38/38 |
| language | 39.3% | 100.0% | 0.71 | 28/28 |
| position | 51.5% | 100.0% | 0.49 | 97/97 |
| reasoning | 61.7% | 100.0% | 0.39 | 107/107 |
| structure | 69.6% | 100.0% | 0.33 | 46/46 |

## Caveats

- Primary metric C/N keeps every failure, abstention, partial answer and timeout in N.
- Modes are reported separately; hybrid includes its explicit local_ml_fallback outcomes (see breakdown).
- Teacher-edited grades are never used as predictions. Targets (archive labels on dev, authored labels on fixtures) were read only after all outcomes existed.
- Exact quotes are provenance, not semantic support; a human audit is separate.
- Per-work rows with archive targets remain in the private campaign work directory, not in this report.
