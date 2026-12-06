# Human semantic evidence audit — form v1.0.0

One form per run/criterion. This is separate from substring validation and from the
teacher's final grade. Do not fill it automatically from exact_match=true. No real
human audit or quality result is claimed by the synthetic integration examples.

1. Open the saved original essay, assignment and rubric, and the criterion suggestion.
2. Check every evidence occurrence. For ambiguous repeated text, inspect all contexts.
3. Decide whether the cited material supports this particular rubric score. Check
   relevance, reasoning and factual claims; verbatim copying alone is insufficient.
4. If the rationale claims an argument/evidence is absent, review the entire essay.
   A single excerpt cannot establish global absence. Record uncertainty when needed.
5. Save your own judgment and notes; do not overwrite the raw model output.

| Field | Fill in |
|---|---|
| run_id | Saved result's run ID |
| reviewer | Human reviewer label (local MVP, not authenticated identity) |
| audited_at | ISO 8601 timestamp with explicit timezone |
| criterion | Applicable rubric criterion |
| judgment | supports_score / insufficient / contradicts_score / not_assessable |
| reviewed_full_essay | true or false |
| absence_claim_checked | true only after reviewing the whole essay |
| notes | Explain evidence sufficiency, limitations and any disagreement |

Use the SemanticAudit schema at `schemas/1.0.0/SemanticAudit.schema.json`.
Submit the completed form to POST /v1/semantic-audits. It is appended to the local
semantic_audits table; suggestions, previous audits and teacher decisions remain
separate. A missing run or inapplicable criterion is rejected. Setting
absence_claim_checked=true with reviewed_full_essay=false is rejected.

This form does not establish independent inter-instructor agreement by itself.
A separate sampling/paired-review protocol is needed before reporting such a metric.
