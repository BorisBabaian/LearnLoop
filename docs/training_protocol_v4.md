# Embedding experiment protocol — baseline-policy-4 (2026-12-06)

Written and hashed **before** any embedding was computed or any v4 result seen. Approved by
the user: download of `sentence-transformers` + `torch` into an isolated, git-ignored
environment (`data/local/embeddings/venv`) and of one encoder. The product `.venv`, its pinned
requirements and local-ml-v1/v2/v3 are unchanged. No test or challenge data is read.

## Encoder

`BAAI/bge-small-en-v1.5` from Hugging Face, revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`,
`model.safetensors` SHA-256 `3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad`
(133,466,304 bytes). English, 384 dimensions, 512-token window (AN essays: median 186 words,
max 312, so no chunking). Encoding on CPU, batch 32, `normalize_embeddings=True`, no
instruction prefix. Environment: sentence-transformers 6.3.0, torch 2.15.0, transformers 5.26.0.

Texts encoded: AN train + dev and the same 1,827 leakage-screened auxiliary works as
baseline-policy-2/3 — nothing else. Only `GradingInput.text` is encoded.

## Estimation

Identical to baseline-policy-3: grouped 5-fold CV over AN train+dev (432 works, split-v1 group
ids, Random(1729)), auxiliary works in every training fold, metric CV band matches / 432,
tie-break pooled criterion accuracy then declared order. Per-criterion models; strict integer
scores 1–4 (rounded/clipped); band from the shared grade function.

## Candidates (fixed, 6)

| Name | Model per criterion |
|---|---|
| `r0_v2_recipe` | v2 recipe (word 1–2 + char 3–5 TF-IDF, Ridge α=1) — reference, recomputed |
| `e1_emb_ridge1` | Ridge α=1 on the embedding |
| `e2_emb_ridge10` | Ridge α=10 on the embedding |
| `e3_concat` | Ridge α=1 on [v2 TF-IDF features ‖ embedding] |
| `e4_mean1` | mean of `r0` and `e1` predictions, then rounded |
| `e5_mean10` | mean of `r0` and `e2` predictions, then rounded |

## Decision

Adopt an embedding recipe only if it beats `r0_v2_recipe` by **≥ 10/432 CV matches**.
Otherwise the experiment stops and the v2/v3 models stay as they are.

An adopted recipe is **not** silently added to the product: inference would need torch +
sentence-transformers + the encoder weights at runtime (heavier install, exact versions,
untested platforms). Integration as `local-ml-v4` is a separate, explicit decision. No seed
search or added candidates after results; no test access.
