# Evaluation campaign `synthetic-v1-smoke`

**Synthetic software fixture — these numbers are NOT a model-quality measurement.**

Dataset: synthetic-v1 · N = 8 selected works · modes: local_ml, llm, hybrid
Code: 636d503cee7fd2b0ab413c5367f15a48529500d8 (dirty tree) · spec sha256 898b0cda25f24cdf… · test data used: no

| Mode | C/N (primary) | C/V | V/N | Gate ≥66% | Latency median / p95 (n) |
|---|---|---|---|---|---|
| local_ml | 3/8 = 37.5% | 3/8 = 37.5% | 8/8 | not achieved (needs 6) | 10 ms / 38 ms (8) |
| llm | 0/8 = 0.0% | 0/0 = n/a | 0/8 | not achieved (needs 6) | 11 ms / 22 ms (8) |
| hybrid | 3/8 = 37.5% | 3/8 = 37.5% | 8/8 | not achieved (needs 6) | 14 ms / 16 ms (8) |

## local_ml

- Effective modes: {"local_ml": 8}; matches by effective mode: {"local_ml": 3}
- Failure taxonomy (counted as nonmatches): none
- LLM attempts: {"total": 0, "retries": 0, "without_accepted_result": 0, "error_codes": {}}
- Model fee: not applicable (no external-model attempts)
- Evidence audit: N/A for local_ml (no quotes)

| Criterion | exact accuracy (all opportunities) | coverage | MAE (valid pairs) | valid pairs / opportunities |
|---|---|---|---|---|
| evidence | 37.5% | 100.0% | 0.62 | 8/8 |
| position | 37.5% | 100.0% | 0.88 | 8/8 |
| reasoning | 50.0% | 100.0% | 0.75 | 8/8 |

## llm

- Effective modes: {"manual": 8}; matches by effective mode: {"manual": 0}
- Failure taxonomy (counted as nonmatches): {"manual:llm_incomplete_or_invalid:connection_refused": 8}
- LLM attempts: {"total": 16, "retries": 8, "without_accepted_result": 16, "error_codes": {"connection_refused": 16}}
- Model fee: unknown; known 0 / unknown 16 of 16 attempts (unknown is never zero)
- Evidence audit: {"llm_attempts_audited": 16, "attempts_without_response": 16, "unparseable_or_invalid_schema_attempts": 0, "evidence_producing_attempts": 0, "quote_strings": 0, "nonverbatim_quotes": 0, "attempts_with_nonverbatim_quotes": 0, "works_with_nonverbatim_quotes": 0, "works": 8, "zero_fabrication_gate": null, "note": "Exact raw-substring provenance only; it does not show the quote supports the score."}

| Criterion | exact accuracy (all opportunities) | coverage | MAE (valid pairs) | valid pairs / opportunities |
|---|---|---|---|---|
| evidence | 0.0% | 0.0% | n/a | 0/8 |
| position | 0.0% | 0.0% | n/a | 0/8 |
| reasoning | 0.0% | 0.0% | n/a | 0/8 |

## hybrid

- Effective modes: {"local_ml_fallback": 8}; matches by effective mode: {"local_ml_fallback": 3}
- Failure taxonomy (counted as nonmatches): none
- LLM attempts: {"total": 16, "retries": 8, "without_accepted_result": 16, "error_codes": {"connection_refused": 16}}
- Model fee: unknown; known 0 / unknown 16 of 16 attempts (unknown is never zero)
- Evidence audit: {"llm_attempts_audited": 16, "attempts_without_response": 16, "unparseable_or_invalid_schema_attempts": 0, "evidence_producing_attempts": 0, "quote_strings": 0, "nonverbatim_quotes": 0, "attempts_with_nonverbatim_quotes": 0, "works_with_nonverbatim_quotes": 0, "works": 8, "zero_fabrication_gate": null, "note": "Exact raw-substring provenance only; it does not show the quote supports the score."}

| Criterion | exact accuracy (all opportunities) | coverage | MAE (valid pairs) | valid pairs / opportunities |
|---|---|---|---|---|
| evidence | 37.5% | 100.0% | 0.62 | 8/8 |
| position | 37.5% | 100.0% | 0.88 | 8/8 |
| reasoning | 50.0% | 100.0% | 0.75 | 8/8 |

## Caveats

- Primary metric C/N keeps every failure, abstention, partial answer and timeout in N.
- Modes are reported separately; hybrid includes its explicit local_ml_fallback outcomes (see breakdown).
- Teacher-edited grades are never used as predictions. Targets (archive labels on dev, authored labels on fixtures) were read only after all outcomes existed.
- Exact quotes are provenance, not semantic support; a human audit is separate.
- Per-work rows with archive targets remain in the private campaign work directory, not in this report.
