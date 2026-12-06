# Local ML refinement protocol — baseline-policy-3 (2026-12-06)

Written and hashed **before** any v3 fit or v3 result. `local-ml-v1` and `local-ml-v2`
and their reports stay unchanged. No test or challenge data is read. The frozen split,
labels, grade function and contracts are unchanged.

## Why the estimation method changes

Dev (114) has now been used twice (v1 selection, v2 confirmation). A third selection on
dev would make its number increasingly optimistic. This round therefore estimates every
candidate by **grouped 5-fold cross-validation over AN train + dev (432 works)**, folds by
the frozen split-v1 group ids (sorted, Random(1729) shuffle, round-robin). In each fold the
model is trained on the other AN folds plus all leakage-screened auxiliary works (same
1,827 FN/MK/PL/PM/UX works and screen as baseline-policy-2) and scored on the held-out AN
fold. Metric: CV band matches / 432 (every work in N), tie-break pooled criterion accuracy,
then declared order. The only untouched estimate remains the frozen test (107).

## Candidates (fixed, 9)

All: per-criterion models, submission text only, strict integer scores 1–4, band from the
shared grade function, sublinear TF-IDF, min_df 1, seed 1729, one numeric thread.

| Name | Change versus the v2 recipe |
|---|---|
| `r0_v2_recipe` | word(1,2)+char(3,5), 30k features each, Ridge α=1, rounded/clipped (reference) |
| `r1_alpha05` | Ridge α=0.5 |
| `r2_alpha2` | Ridge α=2 |
| `r3_an_weight3` | AN rows weight 3 (auxiliary weight 1) |
| `r4_features100k` | 100k features per vectorizer |
| `r5_char25` | char (2,5) instead of (3,5) |
| `r6_word13` | word (1,3) instead of (1,2) |
| `r7_ridge_logreg_mean` | mean of the Ridge prediction and the LogisticRegression (C=4) expected score, then rounded/clipped |
| `r8_weight3_100k` | `r3` + `r4` |

## Decision rule and final model

- Winner = best CV candidate. It replaces the v2 recipe only if it beats `r0_v2_recipe` by
  **≥ 10/432 CV matches** (≈2.3 pp); otherwise the recipe stays `r0_v2_recipe`.
- `local-ml-v3` = the chosen recipe refitted on **AN train + dev + auxiliary**. Because dev
  is then training data, v3 has no dev score; its development estimate is the CV number,
  reported with the caveat that the best of 9 CV results is optimistic (selection bias).
- v2 (dev 67/114) is kept. Which model(s) enter the single test campaign is decided at P7.
- No seed search, no added candidates or thresholds after seeing CV results, no test access.

## Not done in this round (would need separate approval)

Pretrained sentence-embedding models (download of weights and heavy dependencies),
calibration pairs (no student IDs, disjointness from AN test cannot be proven),
appeal/challenge or pilot data, or any LLM features.
