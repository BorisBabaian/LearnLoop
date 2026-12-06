# Frontend workflow update — 1.2.0

The new `/api` catalog/review/finalize/history/summary routes and SQLite schema 6
are documented in [storage_api.md](storage_api.md). Use these for the forthcoming
frontend; the earlier model/run interfaces below remain compatible.

# Shared contracts 1.0.0

The public source of truth is `learnloop.domain.contracts`. All Pydantic models are
strict and forbid unknown fields, including nested fields. JSON Schema is published
in `schemas/1.0.0/`: one self-contained file per public model, a combined
`contracts.schema.json`, and a checksum manifest. The installed LLM adapter uses these
same contracts. New orchestration envelopes are separately versioned in `schemas/1.1.0/`:
RunRequest, RunResponse and DraftInput; see [service contract](grading_service.md).

```sh
python -m learnloop export-schemas
```

First publication creates the version; repeated publication verifies identical bytes
without rewriting files. A changed schema cannot overwrite this version. Increment
CONTRACT_VERSION, retain the previous directory and document migration before a new
publication. JSON Schema describes the structural contract. Context checks (hashes,
criterion membership, substring matches, computed bands) additionally require the
common `learnloop.domain.validation.validate_response`; JSON Schema alone is not
evidence that a response is safe to accept. Runtime also rejects floats such as 2.0
for strict integer scores; JSON Schema integer semantics alone cannot enforce that
lexical distinction for every JSON implementation.

## Request and model boundary

Public GradingInput contains request_id, submission_id, immutable text, exact
text_hash, assignment_id, prompt, rubric_version, rubric_hash and 3–5 applicable
criteria. Every criterion has its name and exactly four distinct descriptors with
bands 1–4. schema_version defaults to 1.0.0. Input and nested rubric objects are
frozen, with tuple collections; no text/rubric-edit endpoint exists after saving.
Changed work should receive a new request ID, never mutate an existing review.
Request IDs are routing metadata, not an idempotency key in this MVP.

Text hash = SHA-256 of exact UTF-8 bytes of the decoded original text, including
spaces, Cyrillic, emoji, quote style and CR/LF. No trimming, lowercasing or Unicode
normalization. A mismatch rejects input. Rubric hash = SHA-256 of UTF-8 JSON:
`{"rubric_version": ..., "criteria": ...}` using ensure_ascii=False, sort_keys=True,
separators=(',', ':'). Array order is significant. Use the shared `rubric_hash`
helper rather than a second ad-hoc implementation. It binds the descriptors and
version; it does not prove that the provided rubric is authorized for a course.
Source versions also bind assignment_id and prompt SHA-256.

`to_model_input()` explicitly allowlists only text, prompt and rubric descriptors.
IDs, hashes, archived scores, grade_band, feedback and checking metadata do not enter
the ML/LLM object. The legacy `domain.inputs.GradingInput` is this model-only shape,
retained for frozen train/dev exports and trained artifact compatibility. It is not
the new public request contract. The original ML feature extraction stays text-only.
No prepared files, manifests or trained weights are regenerated.

## Provider response and acceptance

ModelResponse has only `criteria`. Each CriterionSuggestion has criterion, score,
short_rationale, evidence (verbatim strings), status and warnings. Scores are strict
integers 1–4. bool, strings, floats, 0 and 5 fail. score=null is required exactly when
status=abstain; an abstention cannot hide a numeric score. The provider cannot submit
an overall grade, offsets, source versions, mode, usage or arbitrary extra fields.
Duplicate JSON keys are rejected instead of taking their last value.

There must be exactly one result per applicable criterion: none missing, extra or
duplicated. Every quote must contain a non-whitespace character and occur literally
in the saved essay. A quote found only in the assignment fails. No fuzzy matching,
case folding, normalization, fabricated offsets or substitution is performed.
Any invalid quote rejects the **whole response**: accepted_result=null; raw response
and issues remain available in the private audit store. There is no accepted response
silently stripped of invalid quotes.

For LLM/hybrid/external validation, a scored criterion without evidence is rejected
with missing_evidence_use_abstain. Explicit abstain with null and [] is valid; the
partial result has validation_status=needs_review and grade_band=null. This is the
honest alternative when evidence is unavailable, not a requirement to invent quotes.
For local_ml, [] is required and evidence_status=unavailable_in_local_ml; rationale
must be empty. No post-hoc explanations are invented for the classifier. Its legacy
serialized output is validated then converted into the same result contract.

OverallResult is server-created: run_id, request/submission routing IDs, requested
and effective modes, source versions, accepted criteria, server-computed grade_band,
validation status/issues, usage, latency and timezone-aware timestamps. The single
domain function calculates unrounded means and boundaries 1.75 / 2.5 / 3.4. Any
abstention means no aggregate band. An inconsistent aggregate label is rejected.
All suggestions still require a human final decision, including fully accepted ones.

ValidationOutcome wraps the run ID, status, issues and accepted_result. A rejected
response has no accepted OverallResult; its raw data and run context (including
usage/response timing even on failure) are stored separately. `accepted` means
structural/provenance checks passed, never that a teacher approved its semantics.
Provider token/cost fields are not trusted. Current local model fee is zero (not
zero operating cost); unknown external-validation usage is null, not an invented zero.
Source model version identifies the controlled artifact registry entry. Latency in
an accepted result includes response processing plus validation, not HTTP/storage;
private run context separately records response-stage latency.

## Exact offsets and safe rendering

Offsets are **Python Unicode code points**, zero-based, end-exclusive: text[start:end]
equals the stored quote. Exact matches are retained as occurrences, each with
exact_match=true. All occurrences are kept, including overlaps, in ascending order.
More than one occurrence sets ambiguous=true and a warning; the server does not guess
which occurrence the model intended.

JavaScript string indices use UTF-16 code units, so never pass these positions directly
to JS substring/slice. The accepted criterion includes server-produced segments with
escaped_text and highlighted. Reassemble segments in order; no JS slicing is needed.
Only escaped_text may be used in a fixed trusted highlight template, e.g. wrap it in
a constant `<mark>` when highlighted. Do not concatenate raw quote/text/rationale as
HTML or decode escaped content twice. Quotes and original text remain literal JSON
data for auditing; return Content-Type application/json and X-Content-Type-Options:
nosniff. Rationale and warning display strings are HTML-escaped. Unit tests cover
emoji before a quote (Python offset 2 vs JS offset 3), Cyrillic, curly/straight quotes,
newlines, repeated quotes, overlapping matches and script-like source text.

## Audit persistence and human semantics

SQLite migrates non-destructively from review schema 1 through contract storage 2
to schema 3 (run context retained for failed responses). Original reviews/decisions
remain unchanged. New reviews retain canonical contract_input_json separately from
the legacy model-only payload. validation_runs stores separate raw_response,
issues_json, accepted_result_json and run_context_json, linked by run_id/review_id.
Raw provider JSON is stored exactly as received, including CR/LF and invalid content;
local classifier raw means its serialized adapter output. Transport failure before
a response records raw_response=null, never a fake empty successful response.

Raw content has **no public GET endpoint**, is not included in CLI validation output,
and is never rendered as HTML. Unexpected exceptions, validation messages and unknown
field names cannot echo secrets/tracebacks to clients. Raw audit data are local and
ignored by Git; there is no public artifact-upload or model-file route.

Exact provenance does not prove relevance, factual correctness or sufficient support
for a score. A human must audit those separately with the
[semantic audit form](semantic_audit.md), its SemanticAudit JSON Schema and
POST /v1/semantic-audits. No semantic audit has been performed by this implementation.
A fragment cannot establish that an argument is absent everywhere in an essay;
absence_claim_checked=true requires reviewed_full_essay=true. This records a human
attestation, not automatic proof or authenticated reviewer identity in this local MVP.

## CLI and HTTP integration

The example is authored synthetic material, not a held-out test or live LLM output:

```sh
python -m learnloop validate-response \
  --input examples/contracts-v1/grading_input.json \
  --response examples/contracts-v1/model_response.json
```

CLI stores an audit in ignored data/local/validation.sqlite3 (override with --db).
Exit 0 = accepted/needs_review, 2 = rejected response (raw still saved), 1 = invalid
input/storage failure. No model or LLM call happens. Output is GradingResponse.

With the local API running:

```sh
curl --fail-with-body http://127.0.0.1:8000/v1/grade \
  -H 'Content-Type: application/json' --data-binary @examples/contracts-v1/grading_input.json
curl --fail-with-body http://127.0.0.1:8000/v1/validate \
  -H 'Content-Type: application/json' --data-binary @examples/contracts-v1/validation_request.json
```

POST /v1/grade invokes the existing local model and validates the raw adapter result.
POST /v1/validate runs the **same external-response service as CLI**, with
execution=validation_only and external_unverified source versions. It does not claim
to have called an LLM; a submitted result is not a measured model run. HTTP 200 means
validation completed: inspect outcome.validation_status, including rejected.
GET /v1/reviews/{id} returns saved input/outcome/decisions, never raw response. Existing
POST /reviews/{id}/decision still records the teacher's final grade and feedback.

POST /grade remains a deprecated compatibility adapter. It constructs explicit
legacy-unversioned provenance and calls the common validator too. Its historical
response shape remains supported so previous examples/tests do not silently break.
New UI code must use /v1/runs and the 1.1.0 service envelope around these public schemas. For inference failures the compatible single-mode v1 routes
returns HTTP 503/504 with a rejected outcome/review ID; storage/input errors use the
safe ApiErrorResponse envelope. OpenAPI describes both alternatives.

`python scripts/smoke_api.py` checks real loopback HTTP, actual local model integration,
CLI/HTTP validation equivalence, exact raw persistence and existing manual recovery.
Comparison excludes run IDs and independently measured timestamps/latency; validation
status, issues, criterion results, source versions, offsets and grade are identical.
