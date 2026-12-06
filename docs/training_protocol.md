# Local baseline protocol — baseline-policy-1

Defined before inspecting model performance. Uses the existing split-v1 evaluation
protocol without amending its membership, seed or test access rules. AN remains the
preselected course. Training seed 1729; no seed search. This stage never opens test
or challenge inputs/targets for scoring, fitting or selection.

Input features are the original submission text only (submission_text_only_v1).
Assignment/rubric selects applicable criteria; its text is not added as features.
IDs, feedback, archived grade, scores, timing and instructor metadata are excluded.
Each criterion is fitted only on train examples having that criterion's valid target.
Missing criteria are absent, never zero. Each pipeline fits its own vocabulary and
IDF on its criterion-specific train subset. Train is not combined with dev.

First fit DummyClassifier(strategy=most_frequent) for every criterion. Then fit
exactly the three ordered candidates in configs/baseline.toml: word (1,2), C=1;
word (1,2), C=4; character (3,5), C=1. TF-IDF lowercase=True, min_df=1,
max_features=30000, sublinear_tf=True; otherwise sklearn defaults. LogisticRegression
uses lbfgs, L2 regularization, tol=1e-4, max_iter=1000, no class weighting, seed 1729.
Constrain native numeric threads to one for repeated fixed-environment runs.
Record all candidates, failures, warnings, per-criterion support and elapsed time.
A single-class train criterion uses most_frequent Dummy, explicitly marked as a
single_class fallback. Empty vocabulary is unsupported, not an invented score.
An absent model returns unsupported_criterion and requires manual review; incomplete
responses never receive an aggregate band. No target lookup, pretrained download,
post-hoc heuristic evidence or calibrated-confidence claims.

Select one global ML configuration by highest dev overall-band matches / all dev
works; break ties by pooled criterion exact accuracy (missing outputs count as
nonmatches), then original candidate order. Dummy is reported separately, not silently
substituted when ML is worse. No further configurations may be tried under this
protocol after seeing results. Repeated training uses the same fixed configuration
for reproducibility only. A changed search needs a new documented development policy.

Report all-work band agreement, valid-only agreement, coverage, criterion accuracy,
valid-pair MAE and their counts/denominators for Dummy and every candidate. Dev is
used for selection and is not an unbiased held-out test estimate. The 66% pitch goal
is a future test gate, not a reason to remove poor development results.

Save selected ML and Dummy as local pickle bundles without texts, IDs or labels.
Metadata binds source/train/dev manifest hashes, exports, config/protocol hashes,
library/Python versions, seed, selected hyperparameters, support, timing and sizes.
Serialization is executable: only the local controlled artifact registry authorizes
an artifact ID and checks metadata/model SHA256 before unpickling. Web routes must
never accept model files, pickle bytes, registry edits or arbitrary filesystem paths.
Hashes provide integrity relative to that trusted registry, not safety for arbitrary
user-supplied files. A future release must package and review its registry/artifacts;
the current artifacts are ignored local files, not a published distribution.

Reproduce the full bounded experiment in a second fresh process. Compare selected
configuration, dev predictions, learned-state/model hashes and metrics, excluding
wall-clock timing. Benchmark warmed single-work prediction over all dev works
(one pass, 114 samples here), report median/p95 plus measured artifact loading time
separately. Latency is local model execution, not web or production SLA.
Verify predictions on newly authored texts with a valid rubric, without IDs or
access to source/target files. No claim that differing prose must change the grade.
