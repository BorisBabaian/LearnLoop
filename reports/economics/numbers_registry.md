# Numbers registry for slides and Q&A (generated — do not edit by hand)

Use only these figures on slides and in answers. `provenance`: measured = from a committed run/report; source_fact = client case/pitch context; pitch_estimate = team estimate; derived = computed from the rows and the config; target = goal, not achieved; pending = not available yet. Never present a target, estimate or simulation as a measurement.

| ID | Metric | Value | Provenance | Mode | Source | Limitation |
|---|---|---|---|---|---|---|
| `ctx.volume` | Essays per month | **25,000** | source_fact |  | Case 13 Exhibit 2 via pitch slide 2 (25,000 essays a month) |  |
| `ctx.instructors` | Instructors | **300** | source_fact |  | pitch slide 2 |  |
| `ctx.wait` | Median wait for feedback | **8 days** | source_fact |  | Case 13 Exhibits 2 and 5 via pitch slide 2 |  |
| `ctx.late` | Feedback arriving after next assignment is due | **60%** | source_fact |  | pitch slide 2 |  |
| `ctx.completion` | Course completion by feedback speed (<=3 / 4-7 / >7 days) | **71% / 61% / 52%** | source_fact |  | pitch slide 2 | Observational; not causal. |
| `ctx.human_disagreement_case` | Human grade pairs differing by >=1 band | **34%** | source_fact |  | Case 13 calibration exercise via pitch slide 4 | Company target <20%. |
| `ctx.human_agreement_data` | Two instructors agree on band (our data pack) | **AN 37/50; all courses 199/300 (66.3%)** | measured |  | reports/local_ml_v2/report.md | Calibration sample oversamples borderline work; context only, not a model metric. |
| `q.test_v3` | Test band agreement, primary model local-ml-v3 | **65/107 = 60.7%** | measured | local_ml | reports/evaluation/test-campaign-v1/record.json | Wilson 95% [0.513, 0.695]; gate 71/107 not met. |
| `q.test_v2` | Test band agreement, secondary local-ml-v2 | **67/107 = 62.6%** | measured | local_ml | reports/evaluation/test-campaign-v1/record.json | Paired vs v3: McNemar p = 0.804; no evidence of a difference. |
| `q.gate` | Offline gate (pitch) | **>= 66% = 71/107** | target |  | pitch slide 7; reports/evaluation/test-campaign-v1/record.json | Not achieved by local ML. |
| `q.dev_v1` | Dev band agreement, local-ml-v1 | **61/114 = 53.5%** | measured | local_ml | reports/evaluation/dev-local-ml-v1/metrics.json | Dev, not test. |
| `q.dev_v2` | Dev band agreement, local-ml-v2 | **67/114 = 58.8%** | measured | local_ml | reports/evaluation/dev-local-ml-v2/metrics.json | Dev used once for confirmation; not test. |
| `q.cv_v3` | Cross-validated band agreement, local-ml-v3 recipe | **261/432 = 60.4%** | measured | local_ml | reports/local_ml_v3/selection.json | Grouped 5-fold CV on train+dev; not test. |
| `q.llm_dev` | LLM band agreement on previously seen dev works | **15/24 = 62.5%** | measured | llm (Qwen2.5-7B, prompt S/v6) | reports/llm_quality_v3/tuning_metrics.json | 24 already-seen dev works used for tuning; NOT test, NOT independent. LLM never run on test. |
| `q.quotes_verbatim` | LLM quotes that are verbatim substrings (raw audit) | **0 errors in 157 quotes** | measured | llm | reports/llm_quality_v3/tuning_metrics.json | Verbatim provenance only. Human semantic audit (relevance/sufficiency) is pending. |
| `q.semantic_audit` | Human semantic audit of evidence | **protocol registered, 0 reviewers** | pending |  | docs/semantic_audit_protocol.md | No real reviewers yet; the pitch "0 fabricated excerpts" gate is only partly evidenced (verbatim check). |
| `op.llm_tokens` | LLM tokens per attempt (mean in / out) | **1,368 in / 370 out** | measured | llm | reports/llm_quality_v2/S-confirmation.json | n = 12 dev attempts; Qwen tokenizer. |
| `op.llm_attempts` | LLM attempts per work (retries included) | **24/24 = 1.00** | measured | llm | reports/llm_quality_v3/tuning_metrics.json |  |
| `op.llm_latency` | LLM median latency per accepted work | **27.4 s** | measured | llm | reports/llm_quality_v3/tuning_metrics.json | One author laptop, single stream; not a production SLA. |
| `op.local_ml_latency` | Local ML median latency per work | **15 ms** | measured | local_ml | reports/evaluation/test-local-ml-v3/metrics.json | Inference only; excludes UI and network. |
| `cost.model_fee_local` | External model fee per essay, local Qwen | **not applicable (null): no external fee; compute counted separately** | measured | llm | reports/llm_quality_v3/tuning_metrics.json | null is not zero total cost. |
| `cost.fee_hosted_haiku` | Hosted API fee per essay at measured tokens (Haiku 5.5 list price) | **$0.00032-0.00051** | derived | hosted price scenario | measured tokens x official price (retrieved 2026-12-06) | Quality with this model is not measured; tokenizer factor assumed 1.0-1.6. |
| `cost.fee_hosted_sonnet` | Hosted API fee per essay at measured tokens (Sonnet 5.5 list price) | **$0.0064-0.0103** | derived | hosted price scenario | measured tokens x official price (retrieved 2026-12-06) | Quality with this model is not measured; tokenizer factor assumed 1.0-1.6. |
| `cost.fee_target` | Model fee target per essay | **<= $0.05** | target |  | pitch slide 7 (<= $0.05 measured model fee/essay) |  |
| `cost.run_base` | Running cost, local LLM hybrid, per month | **$5,211-$10,508/month** | derived | local_llm_hybrid | reports/economics/economics.json | Mostly pitch estimates and assumptions; integration build excluded. |
| `cost.run_base_per_essay` | Running cost per essay, local LLM hybrid | **$0.21-0.42** | derived | local_llm_hybrid | reports/economics/economics.json |  |
| `cost.build_24` | POC cap + 24 months running, local LLM hybrid | **$170,053-$297,186** | derived |  | reports/economics/economics.json | $45k is an approval cap, not actual spend; production integration not included. |
| `cost.pitch_run` | Pitch running cost per essay (reproduced) | **$0.23-0.51** | pitch_estimate |  | pitch A2 |  |
| `cost.poc_cap` | POC approval cap | **$45,000** | pitch_estimate |  | pitch slides 5, 7, 8 (approval cap; not actual spend) | Not actual spend. |
| `effect.capacity` | Instructor capacity released at 19->10 min target | **0-3,750 hours/month** | target |  | pitch slides 3, 5: 25,000 x 9 min / 60 | Review time has NOT been measured; a live timed study with a manual baseline is required. |
| `effect.time_measured` | Measured review time with LearnLoop | **not measured** | pending |  | P9 / live study | Only the SIMULATED pilot (pilot.*) exists; it is not a measurement and must be labelled simulated. |
| `pilot.simulated` | SIMULATED minutes saved per essay (local ML accuracy) | **6.0 min [90%: 5.0-7.3] = 67% of 9-min target** | simulated | local_ml | reports/pilot_simulation_v1/simulated_results.json | SIMULATED: 6 simulated instructors, 600 essays, one course (AN-like), 4 weeks; assumed 8 min base + 1.5 min per wrong criterion; driven by assumptions, not evidence of time saved |
| `pilot.simulated_hours` | SIMULATED released hours/month at 25k | **2,519 h [90%: 2,064-3,059]** | simulated | local_ml | reports/pilot_simulation_v1/simulated_results.json | SIMULATED: 6 simulated instructors, 600 essays, one course (AN-like), 4 weeks; assumed 8 min base + 1.5 min per wrong criterion; driven by assumptions, not evidence of time saved |
| `pilot.simulated_corrections` | SIMULATED share of criteria the teacher corrects | **50%** | simulated | local_ml | reports/pilot_simulation_v1/simulated_results.json | Follows from measured criterion accuracy (test); ignores anchoring. |
| `ux.rating` | Usability rating (SUS) and user quotes | **not collected: 0 participants** | pending |  | docs/ux/ux_protocol.md | Ratings/testimonials are never simulated. Internal team tests must be labelled as such. |
