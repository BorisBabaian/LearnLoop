# Evaluation campaign `dev-local-ml-v1`

**Development data (dev of split-v1). Dev was used during development; this is NOT a held-out test result.**

Dataset: split-v1/dev · N = 114 selected works · modes: local_ml
Code: 75a6178d5d05c37603dcfbfaea74e9487ce0eb9d (dirty tree) · spec sha256 1fecc8295b112bd9… · test data used: no

| Mode | C/N (primary) | C/V | V/N | Gate ≥66% | Latency median / p95 (n) |
|---|---|---|---|---|---|
| local_ml | 61/114 = 53.5% | 61/114 = 53.5% | 114/114 | not achieved (needs 76) | 11 ms / 12 ms (114) |

## local_ml

- Effective modes: {"local_ml": 114}; matches by effective mode: {"local_ml": 61}
- Failure taxonomy (counted as nonmatches): none
- LLM attempts: {"total": 0, "retries": 0, "without_accepted_result": 0, "error_codes": {}}
- Model fee: not applicable (no external-model attempts)
- Evidence audit: N/A for local_ml (no quotes)

| Criterion | exact accuracy (all opportunities) | coverage | MAE (valid pairs) | valid pairs / opportunities |
|---|---|---|---|---|
| evidence | 39.5% | 100.0% | 0.75 | 114/114 |
| independent_thinking | 42.9% | 100.0% | 0.57 | 21/21 |
| language | 45.2% | 100.0% | 0.71 | 31/31 |
| position | 52.0% | 100.0% | 0.57 | 98/98 |
| reasoning | 53.5% | 100.0% | 0.54 | 114/114 |
| structure | 46.0% | 100.0% | 0.76 | 50/50 |

## Caveats

- Primary metric C/N keeps every failure, abstention, partial answer and timeout in N.
- Modes are reported separately; hybrid includes its explicit local_ml_fallback outcomes (see breakdown).
- Teacher-edited grades are never used as predictions. Targets (archive labels on dev, authored labels on fixtures) were read only after all outcomes existed.
- Exact quotes are provenance, not semantic support; a human audit is separate.
- Per-work rows with archive targets remain in the private campaign work directory, not in this report.
