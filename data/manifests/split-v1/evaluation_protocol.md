# LearnLoop evaluation protocol — split-v1

Status: defined before training, hyperparameter selection or model evaluation.
No predictions on test are authorized by Prompt 03. This protocol is copied and
hashed into the frozen split version; future amendments must not rewrite that copy.

## Population and unit of analysis

Select **AN (Data Analytics)** because the audited source has 539 valid human archive
examples, more than PM 484, MK 429, UX 380, PL 356 and FN 178. No model-quality result
informs the choice. Course is configurable with an explicit non-performance rationale.
Default configuration is `configs/split.toml`; seed **1729** is fixed before splitting.
Do not search seeds or choose a split using quality/class-balance results.

Primary unit: one submission with its applicable assignment and rubric. A rubric
criterion is the unit for criterion metrics. Related submissions are not independent;
report component counts and use group-level uncertainty estimates when implemented.
The source is a synthetic, panel-sampled archive, not a population-wide live trial.

## Eligibility, groups and allocation

Use the canonical prepared artifact and verify all checksums before splitting.
Main eligibility follows data-audit-1: archive, human, valid labels/joins/rubric/text.
Keep ordinary archived appeals. Exclude appeal_extra, legacy PILOT, missing/invalid
labels from the main pool; no repairs or test-based manual exceptions.

Create an undirected graph over all nonduplicate submission rows in the source,
including excluded rows and other courses as conservative linking evidence only.
Connect two rows sharing a nonblank student_id or the **entire** text after replacing
each whitespace run with one ASCII space and trimming boundary whitespace. Exact
text equality is included. Do not lowercase, strip punctuation, stem, compare shared
phrases, match templates or apply semantic similarity. Original text never changes.
Use connected components, including bridges joining different students. A complete
component's selected AN works belong to one part. Report selected sizes, full-graph
sizes and components spanning multiple selected student IDs.

Sort group IDs, shuffle with Python Random(1729), take ceil(20% of groups) as test.
Shuffle the remaining groups using the same RNG and take ceil(25% of remaining) as
dev. All others are train. This targets 60/20/20 by groups, not guaranteed work counts.
No class stratification, seed search or balancing by moving held-out works. Refuse a
split with fewer than three groups or an empty training part.

Check train support by criterion and classes 1–4. Predefined diagnostic thresholds:
20 train examples per criterion and 5 per class. Report sparse/missing classes without
changing the split. Unsupported criteria/classes limit claims; later models must
document fallback/abstention, not borrow test examples. No held-out prediction or
test class distribution is used for model selection at this stage.

## Freeze and reproducibility

Each train/dev/test manifest includes submission_id, student_id (audit/grouping only),
group_id, row_ref, source_hash (whole ZIP), text_hash (exact UTF-8), text_group
(whitespace-only whole-text hash), inclusion reason, preparation version, seed, course
and split version. Test JSON bytes have a recorded SHA-256 in freeze.json and summary.
Checksums cover every manifest and every local inference/target file.

Repeating the same version verifies checksums and the complete request and does not
rewrite files. A changed archive/preparation/config/seed/protocol or edited/missing
export is an error. Never silently regenerate a changed test. A new named version
requires `--new-version --protocol-note "reason and changes"` after an existing freeze.
After any result access, record what was viewed, the amendment and the new evaluation
question in a new protocol file passed with `--protocol`; keep old versions and their
results reportable. A CLI flag cannot make post-hoc reselection scientifically valid.
Do not delete the version directory to bypass this policy or search seeds in new roots.

Guards protect against accidental changes. They are **procedural**, not cryptographic
concealment from a repository owner who can edit files, hashes or code. A hash binds
content; it does not prove that the owner never viewed test labels.

## Model-input and target boundaries

Local exports separate `<part>.inputs.jsonl` and `<part>.targets.jsonl`. Inference
envelopes contain submission_id for routing plus a strict `GradingInput` value.
Only `.input` reaches an ML/LLM adapter: original text, assignment title/prompt and
full applicable rubric descriptors. Strict nested allowlists reject extra fields,
including rubric_scores, grade_band, feedback_text, IDs, timings and appeal fields.
Rubric **band descriptors** 1–4 describe the task; they are not student target scores.
Never stringify an entire ledger, manifest, input envelope or target record into a prompt.

Targets contain submission_id, criterion labels and archival band; the evaluator
loads these separately by ID. The input builder reads no target value to construct
model input. Training joins train targets explicitly; student_id remains grouping
metadata, never a feature. This does not claim that target information embedded in
the original student text could be cryptographically removed.

## Development and demo protocol

Fit TF-IDF vocabulary/IDF and other learned preprocessing on **train only**, within
each training fold when cross-validation is used. Fit model weights on train.
Use dev to compare a bounded, recorded set of hyperparameters, prompts, thresholds
and fallback rules. No fitting a vectorizer on concatenated train/dev/test.
No train+dev refit under this version unless a documented protocol amendment is made.
Few-shot examples come from train; any dev example used to revise a prompt becomes
development material and is never called independent evidence. Test/challenge/pilot
targets, examples, errors or outputs are forbidden for tuning.

Reserve up to three dev examples from distinct components using a deterministic
seeded hash ordering without reading label values. `demo.json` is a subset of dev,
not an extra independent evaluation set. Map typical/hard/failure scenarios later
using dev only; simulated failures must be labelled. Never select demo examples from
test. Demo handling, retries and instrumentation are rehearsed before final test.

## Challenge and pilot proxy

Screen same-course appeal_extra against the **entire main selection**, including all
train/dev/test students, raw text hashes, whitespace text hashes and connected groups.
Reject invalid, ungraded and PILOT records as well as direct/transitive overlaps.
Save all screened IDs/reasons and a disjoint valid challenge manifest with separate
inputs/targets. The challenge is appeal-enriched: report it separately, never combine
its metrics with main accuracy or use it for tuning. Do not call it a live pilot.

All eligible representative human archive examples of the chosen course go into the
main split, leaving no unused same-course archive pool. Remaining source material is
biased appeals, AI pilot, ungraded/invalid work, other courses, or calibration lacking
student IDs (so student disjointness cannot be proven). Therefore this protocol has
**no independent representative pilot proxy**. Future UX trials test interface/workflow
only; their quality or timing must not be presented as an independent accuracy/live
impact result. A new independent sample needs its own prespecified protocol, leakage
checks, counts and sampling limitations.

## Modes and final campaign

Register each evaluated mode and freeze artifact/config/prompt versions on dev before
the final campaign. local_ml: independent local baseline, no fabricated explanations.
llm: optional validated LLM suggestions. hybrid: independent ML/LLM with explicit actual
mode and fallback. replay is a labelled recording, excluded from live-inference claims.
Do not transfer accuracy, cost or evidence results between modes.

One final campaign on the frozen test for all registered modes, after development
freeze. No iterative test prompting or threshold adjustment. Fix retry budget and
timeouts on dev before the campaign. One output/failure per frozen submission; record
all attempts/retries. Reruns only for declared reproducibility checks, retaining the
original result; no replacement of inconvenient results. Failures never reduce the
primary denominator. No final campaign is run in Prompt 03.

## Metrics and denominators

Let N be all frozen test submissions, V those with complete valid criterion scores,
and C those whose proposed overall band equals the archived band. Use the single
domain grade function. Teacher-edited final grades are not model predictions.

| Metric | Definition / denominator | Gate or interpretation |
|---|---|---|
| Primary same-band agreement | C / N; errors, abstentions, unusable/partial responses count as nonmatches | Pitch target ≥66%; no claim of achieved quality yet |
| Valid-only agreement | C / V, undefined if V=0 | Secondary only; always show coverage and N |
| Coverage / failure rate | V / N and (N−V) / N | Report counts and causes, including timeouts and validation failures |
| Per-criterion exact accuracy / MAE | Valid predicted/reference pairs for that criterion; report valid pairs and all eligible frozen opportunities | Also report criterion coverage; partial responses never disappear from primary failures |
| Raw fabricated evidence | Attempts with any non-verbatim excerpt / all evidence-producing attempts audited; also submission count and invalid-excerpt count | Pitch gate: zero fabricated excerpts in audited raw responses; filtering cannot hide attempts |
| Validated evidence / semantic support | Post-validator substring/offset check, plus criterion-support audit with explicit audited-case/excerpt denominators | Verbatim does not prove relevance; local_ml evidence is N/A |
| Model fee per submission | Total charged model fees across all attempts/retries / N; tokens, pricing/date, failed calls and caching disclosed | Pitch target ≤$0.05; local compute/hosting/payroll are separate operating costs |
| Latency | End-to-end per submitted case including retries; failures reported separately and in total counts | Median/p95 with sample size; no invented production SLA |

Macro/weighted class metrics, confidence intervals and model baselines may be added
before campaign registration, without changing primary metric/denominator after test.
Use group-aware uncertainty if implemented; do not pretend 539 works are independent
students. No precision estimate is reported without actually calculating it.

If primary agreement misses 66%, any audited quote is fabricated, another team cannot
rerun, or cost exceeds the declared target, report the failure and revise/stop live
plans. Do not change the held-out set, hide failure cases or relax gates after results.
Missing train support is a documented limitation requiring development handling.

Independent instructor disagreement (historical ~34%, company target <20%) differs
from AI/archive agreement and teacher correction rate. A future paired-human study
is needed for that goal. Turnaround, review-time saving, complaints and ROI need
separate measured user/live evidence; offline splits alone cannot establish them.
