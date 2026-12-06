# Embedding experiment — baseline-policy-4 (2026-12-06)

**Development evidence only. No test or challenge data was read. No model was promoted.**

Protocol fixed before any embedding: [training_protocol_v4.md](../../docs/training_protocol_v4.md) (`6e2b42b972d25a6e…`).
Encoder `BAAI/bge-small-en-v1.5` revision `5c38ec7c405e…`, 2259 texts × 384 dims, no truncation (max 403 tokens), 26 ms/text on CPU, computed in an isolated git-ignored environment (sentence-transformers 6.3.0, torch 2.15.0). Product `.venv` unchanged.

Grouped 5-fold CV over AN train+dev (432), same folds and auxiliary works as baseline-policy-3.

| Candidate | CV band matches / 432 | CV agreement | Pooled criterion accuracy |
|---|---:|---:|---:|
| `r0_v2_recipe` | 261 | 60.4% | 51.0% |
| `e1_emb_ridge1` | 236 | 54.6% | 43.5% |
| `e2_emb_ridge10` | 205 | 47.5% | 37.1% |
| `e3_concat` | 262 | 60.6% | 51.2% |
| `e4_mean1` | 246 | 56.9% | 46.5% |
| `e5_mean10` | 234 | 54.2% | 43.3% |

Best `e3_concat` +1 over the v2 recipe (bar +10). Decision: **stopped_no_qualifying_gain**. The reference reproduced the baseline-policy-3 result exactly (261/432), so the comparison is like-for-like.

## Interpretation

- General-purpose sentence embeddings encode topic and meaning, not the rubric-level quality signals that word and character n-grams capture (hedging, numbers, structure, phrasing). Alone they are clearly worse; combined they add nothing.
- Together with baseline-policy-3 this indicates a plateau of about 60–61% grouped-CV agreement for local text-only models on this data. The ≥66% target and 70% are not reached by these approaches.
- Untried, heavier options: fine-tuning a transformer on the 2,259 training texts (hours, larger runtime, overfitting risk) and the LLM path (needs a machine with Ollama/Qwen 7B). Neither is implied to succeed.
