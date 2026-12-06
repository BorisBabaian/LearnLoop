# Evaluation campaign `dev-local-ml-v2`

**Development data (dev of split-v1). Dev was used during development; this is NOT a held-out test result.**

Dataset: split-v1/dev · N = 114 selected works · modes: local_ml
Code: c5eb72f3d2ef797355188d774e9785e26518b536 (dirty tree) · spec sha256 47bb779691d7ff91… · test data used: no

| Mode | C/N (primary) | C/V | V/N | Gate ≥66% | Latency median / p95 (n) |
|---|---|---|---|---|---|
| local_ml | 67/114 = 58.8% | 67/114 = 58.8% | 114/114 | not achieved (needs 76) | 15 ms / 19 ms (114) |

## local_ml

- Effective modes: {"local_ml": 114}; matches by effective mode: {"local_ml": 67}
- Failure taxonomy (counted as nonmatches): none
- LLM attempts: {"total": 0, "retries": 0, "without_accepted_result": 0, "error_codes": {}}
- Model fee: not applicable (no external-model attempts)
- Evidence audit: N/A for local_ml (no quotes)

| Criterion | exact accuracy (all opportunities) | coverage | MAE (valid pairs) | valid pairs / opportunities |
|---|---|---|---|---|
| evidence | 49.1% | 100.0% | 0.56 | 114/114 |
| independent_thinking | 57.1% | 100.0% | 0.43 | 21/21 |
| language | 45.2% | 100.0% | 0.55 | 31/31 |
| position | 63.3% | 100.0% | 0.38 | 98/98 |
| reasoning | 58.8% | 100.0% | 0.41 | 114/114 |
| structure | 44.0% | 100.0% | 0.58 | 50/50 |

## Caveats

- Primary metric C/N keeps every failure, abstention, partial answer and timeout in N.
- Modes are reported separately; hybrid includes its explicit local_ml_fallback outcomes (see breakdown).
- Teacher-edited grades are never used as predictions. Targets (archive labels on dev, authored labels on fixtures) were read only after all outcomes existed.
- Exact quotes are provenance, not semantic support; a human audit is separate.
- Per-work rows with archive targets remain in the private campaign work directory, not in this report.
