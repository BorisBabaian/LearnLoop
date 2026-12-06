# Local ML improvement protocol — baseline-policy-2 (amendment, 2026-12-06)

Written and hashed **before** any v2 model was fitted or any v2 result was seen.
It amends `docs/training_protocol.md` (baseline-policy-1) for one bounded experiment.
The frozen split-v1, its test set, labels, the grade-band function, contracts and the
existing `local-ml-v1` artifact are unchanged. No test or challenge data is read.

## Question

Does training the per-criterion text models with additional, leakage-screened labelled
works from the other five courses in the same archive, and/or a modestly richer text
model, raise AN same-band agreement over the v1 baseline (dev 61/114)?

Motivation recorded before results: all six courses share the same six criterion names;
AN train has only 318 works (75–86 for language/independent_thinking). Human calibration
pairs (two instructors, borderline-oversampled) agree on the band in 37/50 AN pairs and
199/300 overall; this is context, not a model target or training data.

## Auxiliary training data (amendment to "train only")

- Source: the same canonical prepared archive (SHA-256 `0b08f019…4129`, data-audit-1),
  verified against `freeze.json` (source hash and prepared checksums).
- Rows: `main_candidates` of courses FN, MK, PL, PM, UX (validated human archive labels,
  same eligibility as AN), built by the shared `InputBuilder`/`build_target`.
- Leakage screen: rebuild the split-v1 connected components (student_id + whole-text
  edges over all courses). Exclude every auxiliary work whose component contains any
  AN **dev, test or challenge** work (group ids read from the committed manifests; only
  IDs/group ids, no held-out texts or labels). Grouping must reproduce the committed AN
  train group ids exactly, otherwise the experiment stops.
- Never used: appeal_extra/challenge, legacy pilot, ungraded/invalid rows, calibration
  pairs, AN dev/test. Features stay submission text only (no course, ID or label field).

## Candidates (fixed, factorial, 8)

Feature set × learner × data, TF-IDF fitted inside each training fold only:

| Factor | Levels |
|---|---|
| features | `word12` = word (1,2)-grams; `word12_char35` = union of word (1,2) and char (3,5) |
| learner | `logreg` = LogisticRegression C=4 (v1 learner); `ridge` = Ridge α=1 regression, rounded and clipped to 1–4 |
| data | `an` = AN train only; `an_aux` = AN train + screened auxiliary courses |

Shared: seed 1729, sublinear TF-IDF, max_features 30000 per vectorizer, min_df 1,
max_iter 1000, tol 1e-4, one numeric thread. `word12 × logreg × an` is the v1 reference.
Scores remain strict integers 1–4; the band comes from the shared grade function.

## Selection (no dev, no test)

Grouped 5-fold cross-validation over AN train (318 works): group ids from `train.json`,
sorted, shuffled with Random(1729), assigned round-robin to folds. In each fold, fit on the
other AN folds (plus all screened auxiliary works for `an_aux`) and predict the held-out AN
fold. Metric: CV band matches / 318 (failures count as nonmatches), tie-break pooled
criterion accuracy, then the declared candidate order. One run; no added candidates.

## Confirmation and stop rule (dev, once)

Only the CV winner is fitted on full AN train (+aux if applicable) and scored once on AN dev
(114). Dev was already used to select v1, so this confirmation is mildly optimistic; it is
reported as development evidence, never as a test result.

Promote to `local-ml-v2` only if dev band matches ≥ **66/114** (v1 61 + 5, about one
standard error) and every criterion keeps a supported model. Otherwise keep `local-ml-v1`
and stop this experiment. If the CV winner is the v1 reference, stop without dev scoring.
No seed search, threshold change, retry or post-hoc candidate after seeing dev.

## Outputs

`reports/local_ml_v2/` (selection.json, confirmation.json, report.md; aggregates only) and,
if promoted, `artifacts/local_ml/local-ml-v2/` with metadata/hashes registered like v1.
A train+dev refit before the final test is a separate P7 decision, not part of this run.
