# Semantic evidence audit protocol (P5) — status: PENDING, 0 reviewers

Prepared 2026-12-06. This protocol uses the existing form ([semantic_audit.md](semantic_audit.md))
and API (`POST /v1/semantic-audits`). No audit has been done. The assistant must not fill
any judgment: only real human reviewers do.

## Fixed before any reading

- **Set:** the 24 dev works already used for the active LLM prompt S/v6. Raw runs are kept
  privately on the author's machine with Ollama.
- **Scope:** every criterion that has evidence. Also include the one needs-review work and
  every criterion with an absence claim in its rationale.
- **Why this set:** it is the only set with live LLM evidence. It is purposive and already
  seen, so it is **not representative** and not independent.
- **Never:** test works, or picking works by how good the result looks.
- **Reviewers:** two pseudonyms (`R1`, `R2`), working independently. Archive labels stay
  hidden until each reviewer has saved their own judgment.
- **Versions:** prompt `learnloop-rubric-v6`, model `qwen2.5:7b-instruct-q4_K_M` (digest as
  pinned), validator from the current commit.

## Per work / criterion / quote

1. Verbatim match and offsets: automatic, already 0 errors in 157 quotes. This proves
   provenance only.
2. Relevance of the quote to the criterion.
3. Sufficiency for the suggested score.
4. Whether the rationale matches the text.
5. Absence claims: the reviewer reads the whole essay and sets `absence_claim_checked`.

"The quote exists" and "the score is convincing" are recorded as separate results.

## Error taxonomy (counts with denominators, filled by humans only)

| Cause | Example dev IDs | Count / N | Risk for the teacher | Current or proposed control |
|---|---|---|---|---|
| Misread facts | pending | pending | wrong low score accepted | teacher reviews; disagreement flag |
| Overall impression carried across criteria | pending | pending | all criteria shifted together | per-criterion reasons required on change |
| Unjustified high / low score | pending | pending | anchoring | evidence highlight; human confirmation |
| Wrong abstain | pending | pending | extra manual work | manual path is always available |
| Insufficient evidence | pending | pending | false confidence from verbatim quotes | UI says that verbatim ≠ sufficient |
| Transport / schema / context failure | from run records | automatic | none (manual fallback) | needs_manual_review state |

Suspected archive-label problems are recorded as a separate reference concern with a reason.
They never change the labels. Model changes based on audit findings need a new versioned dev
check.

## Status for slides

The pitch gate "0 fabricated excerpts in audit" is only **partly** evidenced. The verbatim
check is done; the human semantic audit is pending.
