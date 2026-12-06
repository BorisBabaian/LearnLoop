# Local ML refinement — baseline-policy-3 (2026-12-06)

**Development evidence only. No test or challenge data was read.**

Protocol fixed before any fit: [training_protocol_v3.md](../../docs/training_protocol_v3.md) (`695d1d784b497ed2…`), config [baseline-v3.toml](../../configs/baseline-v3.toml) (`7b20744fb1b5c058…`). Dev had already been used twice, so every candidate is estimated by grouped 5-fold CV over AN train+dev (432 works) with the same 1,827 screened auxiliary works in every training fold.

| Candidate | CV band matches / 432 | CV agreement | Pooled criterion accuracy |
|---|---:|---:|---:|
| `r0_v2_recipe` (reference = v2 recipe) | 261 | 60.4% | 51.0% |
| `r1_alpha05` | 262 | 60.6% | 51.7% |
| `r2_alpha2` | 257 | 59.5% | 50.0% |
| `r3_an_weight3` | 260 | 60.2% | 51.8% |
| `r4_features100k` | 260 | 60.2% | 50.9% |
| `r5_char25` best | 264 | 61.1% | 51.1% |
| `r6_word13` | 256 | 59.3% | 50.8% |
| `r7_ridge_logreg_mean` | 261 | 60.4% | 50.5% |
| `r8_weight3_100k` | 255 | 59.0% | 51.2% |

Best `r5_char25` gained 3 matches; the pre-registered bar was 10. Decision: **reference_recipe_kept** — the v2 recipe is kept.

## local-ml-v3

- Same recipe as v2 (word 1–2 + char 3–5 TF-IDF, Ridge α=1 rounded to 1–4, AN + other courses), refitted on **AN train + dev (432)** plus the 1,827 auxiliary works.
- Development estimate: grouped CV **261/432 = 60.4%**. v3 has no dev score: dev is part of its training data. Do not compare this CV number directly with v2’s dev 67/114.
- v2 (dev 67/114 = 58.8%) stays the default; v1 and v2 remain available. Which model(s) enter the single test campaign is a P7 decision.

## Interpretation

- All nine candidates lie within 255–264/432 (59.0–61.1%), i.e. within noise (±1 SE ≈ ±2.4 pp). Tuning TF-IDF features, regularisation, weighting or a Ridge/LogReg mean does not move the needle.
- Remaining levers need a different representation (pretrained sentence embeddings, requiring downloads and heavy dependencies) or the LLM path; neither was used here. The ≥66% target is not reached in development estimates.
