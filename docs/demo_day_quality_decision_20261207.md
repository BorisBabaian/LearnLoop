# Demo Day quality decision — Case 13, Team 10

Status: 7 December 2026. This note uses committed reports; it does not rerun the closed test or claim live impact.

## The 66% gate

The gate counts exact overall grade-band matches with one archived instructor grade on every eligible work. Failures and abstentions remain in the denominator. It was motivated by approximately 34% disagreement between two human graders across six courses. That is a different comparison, and 66% is not a measured business break-even point. In AN's deliberately borderline-enriched calibration exercise, two human graders agreed on 37/50 overall bands (74%). This is context, not adjudicated gold or a representative target.

Frozen local-ml-v8 follow-up: 75/107 = 70.1% overall-band agreement (Wilson 95% interval about 60.8–77.9%), 107/107 coverage, and 225/423 = 53.2% exact criterion scores (about 48.4–57.9%). Thirty-two overall bands disagree with the archive. The same test split had already informed earlier development, so the interval does not account for model-selection bias. LLM/hybrid test quality and teacher time savings remain unmeasured.

## Proposed business gates, not achieved results

Before a supervised pilot, use a new group-disjoint, independently adjudicated AN sample. Require at least 75% exact overall-band agreement and 75% exact criterion-score agreement, with no criterion below 70%, and at least 95% complete usable suggestions; report all counts and coverage. These are proposed screening thresholds, not case facts. The overall-band target is near the AN human-pair point estimate but does not establish human equivalence. Every abstention or invalid suggestion goes to full manual review.

Audit at least 100 evidence items, including disagreements and hard cases: check both verbatim origin and whether the excerpt supports that particular criterion and score. One fabricated excerpt in the audit blocks progression; zero observed is not proof of zero risk. A teacher decides all final grades and writes feedback.

An authorised live pilot must measure median active instructor handling time against the 19-minute case estimate, target at most 10 minutes, and track corrections, appeals and complaints. The company's below-20% two-human disagreement target needs its own paired grading study. Offline agreement cannot establish completion or payroll savings.

The existing simulation assumes 8 minutes of reading/writing plus 1.5 minutes per incorrect criterion. With four criteria, assumed minutes = 8 + 4 × (1 − q) × 1.5. At q=225/423=53.2%, that is approximately 10.8 minutes; at q=75%, 9.5 minutes. The mathematical break-even for 10 minutes is q=66.7%. The assumptions are unvalidated, so this is a rationale for an initial 75% screening margin, not a prediction of measured handling time.

## Gold, silver and LLM-as-a-judge

Archived grades are references, not gold. The 16/50 AN calibration pairs with identical criterion scores are consensus candidates, but the exercise oversamples borderline work and lacks student IDs and adjudication. New gold requires two blinded independent human rubric judgments and resolution of disagreements by a third reviewer, retaining all decisions separately from the closed test.

Silver means versioned machine-generated labels or rationale with provenance and validation. It is a development hypothesis, not an independent accuracy estimate or automatic training truth. Existing self-judge on 12 reused dev works changed direct 7/12 to second-pass 6/12 at higher latency. A cross-model candidate reached 9/12 screening, but the separate direct confirmation was 6/24 versus incumbent 10/24; a calibrated candidate scored 9/14 and missed its predeclared 10/14 gate. These small dev experiments do not justify promotion or silver-label training. Exact quote matching does not establish semantic sufficiency.

Next quality experiment, only on new data: register sample, mode, metric and promotion rule; run incumbent and independent judge blind to targets; have humans audit all changed judgments and a random unchanged sample; report paired gains and regressions, coverage, latency and cost. Promote only after adjudicated criterion quality improves without more unsupported evidence or excess review time. Do not reopen the test split for tuning.

## Demo Day reporting boundary

Report 75/107 as local_ml, 225/423 criterion accuracy, 107/107 coverage and the reused-test caveat. Report zero real pilot users. Label the 600-work, six-instructor, four-week pilot SIMULATED and its time effect assumption-driven. Do not portray generated feedback as real user quotations or ratings. LLM/hybrid must not inherit local_ml metrics. A test/pilot comparison must use the same metric definition and denominator, or explicitly explain why it cannot be compared.
