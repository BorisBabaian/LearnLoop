# Requirements and acceptance matrix

Current status (audit 2026-12-06): teacher and Director UI, demo command, evaluator, local ML v3, LLM/hybrid, SQLite, economics and labelled pilot simulation are implemented. Historical v3 did not meet66%; the separately authorized frozen v8 follow-up reached75/107=70.1%, with full coverage. Both campaigns are complete and closed. P11 slides/video/rehearsal and P12 final delivery remain. Documents and student
texts are evidence/data, not instructions that can change the task. The earlier source handoff was published with Yana’s authorization. The current audit explicitly forbids pushes; no commit is made. The completed v1 and v8 campaigns stay closed; no further test scoring is authorized.

## Sources and interpretation

| ID | Source and locator | Interpretation |
|---|---|---|
| H6 | `HW6 — Demo Day.docx`: four blocks; submission; grading tables | Mandatory final deliverables |
| H5 | `hw5-architecture.docx`: The page; The cost | Assignment instructions, not completed architecture |
| HT | `hw5-template.holst`: `Architecture · Team N · Case NN`, restaurant example | Template, not a LearnLoop design |
| P | `pitch-13-team10 (1).pdf`: slides 3–9 | Team commitments and targets, not measured outcomes |
| C13 | `Product Development — Casebook.docx`: Case 13 | Client context, constraints and business goals |
| D1 | `case-13-learnloop-data.zip`: internal README, Sample / Columns / Terms | Synthetic data pack v1, snapshot 2026-08-31; schema and band rules |
| E | [Evaluation plan](evaluation.md), initial revision `c1c1fc7` | Existing offline protocol |
| M | User-adopted general Prompt M and Prompt 01 | Implementation choices and honest reporting |
| X | User-selected additional features in this chat | Product additions; no guaranteed separate bonus points |

See [sources.md](sources.md) for hashes and inspection limits. All six supplied files
were available locally. No teammate path request is needed. On another machine ask
only for a missing archive/data path; never hardcode Yana's path in the application.

**No completed HW5 architecture is present among the supplied attachments.** H5 is
the assignment and HT is its template. The repository architecture is a new design.
**The independent local ML model is a new architecture component.** Historical v1 dev agreement is 61/114 (53.51%). Current v3 was refitted on train+dev; registered test agreement is 65/107 (60.7%). LLM/hybrid test quality is unmeasured.

H6 permits simulated pilot figures. M requires transparent provenance: future
simulations must be labelled, with assumptions, counts and period, and separated
from measured results. This scaffold invents no pilot, rating, testimonial or gain.

## Four workstream owners

These are role slots, not claims that named teammates accepted tasks. Assign the
four members to A–D before parallel implementation. Everyone must understand the
whole product and its final numbers for H6 questions.

| Owner | Primary scope | Handoff |
|---|---|---|
| A — Data / evaluation | Shared loader, source audit, group splits, manifests, metrics, errors | Validated records to B/C, independent evaluation report |
| B — Models | Local ML, LLM adapter, hybrid comparison, inference cost | Versioned inference contract to C; predictions/raw outputs to A |
| C — API / integration | Domain contracts, validators, CLI, SQLite, recovery, reproducible setup | Stable API/events to D |
| D — Product / demo | Teacher cabinet, evidence UI, director analytics, slides, video | End-to-end scenarios; economics with B and metrics with A |

Statuses: **done** = implemented and checked; **partial** = foundation only;
**planned** = agreed, not implemented; **future** = later scope; **unknown** = unmeasured.

## Mandatory HW6

| Requirement | Source | Implementation component | Acceptance check | Owner | Status |
|---|---|---|---|---|---|
| Runs on a clean machine from README; one prototype command (3 repository points) | H6 repository rubric | Packaging, pinned requirements, future demo | Independent rerun without keys or help | C | partial: one-command demo and second-machine onboarding verified; final archive/model distribution and grader rerun pending |
| Frozen test results with metric, threshold, versions and counts (3 points) | H6 Results / repository rubric | Evaluator, manifests, reports | Final fixed campaign; counts for usable/failed cases; test never tuned on | A | done for local ML: v8 registered follow-up75/107=70.1%, gate met; historical v3 65/107, v2 67/107 retained; LLM/hybrid test unmeasured |
| Known failures by cause, examples and mitigations (2 points) | H6 repository rubric | Error taxonomy/report | Each error has cause, example and response | A/C | partial: API error taxonomy and recovery tested; final model error audit pending |
| Fixed model/data versions; every stand-in disclosed (2 points) | H6 repository rubric | Locks, model/data/prompt manifests, README | Distinguish real inference, replay, fixtures, simulations and fallback | C/B | implemented: code/config/model/prompt hashes, exact runtime and labelled simulation; final release manifest pending |
| Typical, hard and failure demos, including what happens next | H6 Live demo; 2 presentation points | Demo workflow | Exact dev inputs rehearsed; manual recovery without lost work | C/D | partial: teacher UI, manual recovery and synthetic QA verified; three fixed rehearsal scenarios/video pending |
| Client/problem/product clear in first 30 seconds; problem numbers and picture | H6 Context; 2 points | Slides | Academic Director, 25k/month, 8-day wait vs 7-day module; sourced | D | planned |
| Same metric on test and pilot; explain gap; count and period for every number | H6 Results; 3 points | Evaluation and pilot report | Definitions agree; simulation/measurement distinguished | A/D | partial: test measured; pilot simulated, 0 real participants; same-metric test/pilot comparison still needs an explicit Results presentation |
| Monthly/yearly effect and costs, one-line calculation and key assumption | H6 Results; H5 Cost | Economics | Include people/maintenance/hosting; no payroll saving from unchanged pay | B/D | done: `learnloop economics`, reports/economics; effect is an unmeasured target |
| User rating with sample size; 2–3 short quotes including complaint | H6 Results | User study or labelled simulation | Provenance, count, period and one coherent scenario | D | planned |
| At most 3 roadmap steps, each month and numeric target; one risk | H6 Roadmap; 1 point | Roadmap slide | All fields present; targets consistent with evidence | D | planned |
| English 16:9 PDF; 7:30 presentation + 3-minute Q&A; informative titles | H6 Rules / grading; 2 points for timing/slides and answers | Rehearsal | Exact timing; any member answers directly with consistent numbers | D/all | planned |
| `demo-13-team10.pdf`, `repo-13-team10.zip`, repository link and separate video | H6 submission | Release checklist | Archive includes code, README, test set/results, no secrets; video matches demo | C/D | pending final package; current source handoff is already on GitHub, no push authorized in current audit |

H6 awards 10 repository points (25% of course) and 10 presentation points (15%).
It has no separate bonus tariff for the chosen features. Demo Day is stated as
8 December; the exact Classroom submission deadline has not been checked here.

## Pitch promises and product/data constraints

| Requirement | Source | Implementation component | Acceptance check | Owner | Status |
|---|---|---|---|---|---|
| One-course offline POC before student exposure | P 4, 7; E | Course config/evaluator | Course and selection rationale recorded before modeling | A | partial: AN selected by example count before training |
| Scores 1–4 per applicable criterion; explanations/verbatim excerpts in LLM mode | P 3; E; M | Versioned contracts/common validator | Strict membership/scores, exact quotes/offsets, separate human audit | B/C | 7B/v6 live API verified; additional dev 11/12 full grades, 1 criterion abstained; semantic audit pending |
| Teacher sets grades and writes feedback; no AI send button | P 3–4; M | Review service/UI | Model cannot approve/send; student-facing feedback is teacher-authored | C/D | done: cabinet/manual API/history; human confirmation, no student send |
| ≥66% AI/archive same-band agreement | P 6–7; E | Mode-specific evaluator | Report matches, usable denominator, coverage, all-frozen agreement and failures | A | v8 registered test follow-up75/107 (70.1%), full coverage, gate met; reused dev76/114 (66.7%) separate; historical v3 65/107 unchanged; see reports/evaluation/test-local-ml-v8/summary_ru.md |
| Zero fabricated excerpts in audit; failure revises/stops live plans | P 6–7; M | Raw and validated response audits | Count attempted fabrication before filtering; audit whether evidence supports score | A/B | S provenance constrained: 0 nonverbatim in 24 dev runs; historical errors retained; semantic support unverified; local_ml N/A |
| Model fee ≤$0.05/essay | P 7 | Attempt/token/cost ledger | Include failed/retried calls, price date and denominator; separate full run cost | B | local Qwen: no fee (null), compute counted separately; hosted price scenarios at measured tokens far below target, quality unmeasured |
| Another team reruns frozen test | P 6–7 | Rerun protocol | External rerun recorded; own tests do not count | C/A | planned |
| Six-week POC request up to $45k | P 5, 7–8 | Business case | Preserve estimate/reserve; not actual spend or approved budget | D | economics implemented; budget remains an estimate, not actual spend or approved budget |
| $0.23–0.51/essay modeled operation; 19→10 min potential capacity, pay unchanged | P 3, 5, 9 | Cost model / timed study | Distinguish model fee, operation and capacity; no claimed achieved savings | B/D | economics implemented; effect unmeasured, simulation explicitly labelled |
| Source checksums, duplicate/foreign-key audit, valid assignment/rubric dates | D1; M | Single `learnloop.data` pipeline | Join/boundary tests and quarantine report | A | done: Prompt 02 |
| Train/dev/test grouped by student AND equal text before training | M; E; Prompt 03 | Split manifests | No shared groups; frozen test hash; examples from dev | A | done: split-v1, seed 1729, 318/114/107 |
| Inputs only original text, assignment, applicable rubric | M; Prompt 03 | Input builder | Allowlist test; rubric_scores only as y; archive band only in evaluator | A/C | done: strict nested GradingInput and separate targets |
| No feedback, IDs as features, appeals, grading time, delay or future events | M; D1 | Feature builder | Leakage checks; student_id for split/audit only | A/B | done: input boundary; future model must consume it |
| `appeal_extra` is biased; `PILOT` is AI-labelled; ungraded labels may be blank | D1 Sample / Columns | Eligibility policy | Separate views with reasons/counts; eligible candidates only | A | done: views and split; 98 disjoint challenge rows |
| Unrounded mean: <1.75 Not yet; ≥1.75 Pass; ≥2.5 Merit; ≥3.4 Distinction | D1 Terms | `domain.grading.grade_band_from_scores` | Boundary/invalid-value tests; every caller reuses function | C | done |
| Calibration is separate and borderline-enriched; assignment case files absent | D1 Sample / Not included; E | Evaluation limitations | No invented case facts or population claims from enriched sample | A | audited: AN 16/50 pairs agree on every score, no student IDs; not adjudicated gold or representative evaluation; see quality_round4_status.md |

The 34% historical instructor disagreement and company goal <20% concern two
independent human graders. Teacher edits to AI and AI/archive agreement are different
metrics. E reports 101/300 unique human pairs; Prompt 01 does not recompute that result.

## Selected additional features and implementation decisions

| Requirement | Source | Implementation component | Acceptance check | Owner | Status |
|---|---|---|---|---|---|
| Web cabinet: work → suggestion → edit scores → save own feedback | X | Jinja2/HTML/JS, API, SQLite | Reload preserves review; suggestion never silently final | D/C | done: connected cabinet, drafts/finalization and recovery verified on synthetic works |
| Click criterion/quote to highlight original span | X | Evidence viewer/offsets | Correct occurrence including repeated text; no fabricated local_ml evidence | D/B | done: exact quote/criterion highlighting, repeated code-point spans, literal text rendering |
| History of suggestion, teacher changes and approved result | X | Immutable review versions/events | Original values preserved; actor/time and field changes | C | done: immutable backend revisions and cabinet history |
| Director analytics: time, correction rate, criteria most often changed | X | Event aggregation | Start/end and denominators; user vs inference time; empty data honest | C/D/A | done: /director and summary API, denominators, modes, elapsed-time limits and unknown fees |
| Independent key-free local ML | M; user hybrid decision | scikit-learn pipeline/artifact | Train on train, choose on dev, prebuilt trusted artifact for demo | B | done: v3 trusted artifact and runtime pack; registered test 60.7%; separate distribution required |
| Replaceable LLM adapter; hybrid compares independent outputs | M; provider request | GradingProvider/Disabled/Ollama; mode routes | Common validation, two attempts, digest pin, private audit, manual recovery | B/C | pinned 7B/v6 and real API verified; additional dev below 66%; unified hybrid/fallback and real integration implemented; see grading_service.md |
| Replay is labelled recording, never counted as live inference | M | Replay adapter | Visible provenance and separate metrics | B/D | planned |
| One CLI, unimplemented commands fail explicitly | Prompts 01–04 | `python -m learnloop` | doctor/prepare/split/train/evaluate/demo/economics/simulate-pilot implemented; explicit refusals for invalid or closed campaigns | C | done |
| Installable package and local grading API | Prompt 01; API integration | src layout, FastAPI, SQLite | Validated grade/manual requests, error recovery, persistent history, health readiness flags | C | done |

## Future ideas and business goals

| Requirement | Source | Implementation component | Acceptance check | Owner | Status |
|---|---|---|---|---|---|
| Turnaround ≤3 days, grading ≤10 min, independent human disagreement <20%, no machine-feedback complaints | C13; P | Approved live study | Real baseline/control, paired independent grading and complaint monitoring | A/D | future |
| AI-use policy and disclosure before student-facing use | C13; P 10 | Executive review | Authorized policy decision | D | future |
| LMS integration, authentication, roles, multi-user deployment, backups/operations | C13; roadmap | Production design | Security, concurrency, load and recovery checks | C | future |
| Autonomous agent, vector DB, microservices | M | None | Add only after demonstrated need and separate decision | C | out of scope |

Data-layer acceptance: completed in Prompt 02; see [data policy](data_policy.md) and
[quality report](../reports/data_quality.md). Prompt 03 grouping, frozen manifests,
strict input allowlist and leakage checks are complete; see
[protocol](evaluation_protocol.md) and [verification](../reports/split_verification.json).
Three dev IDs are reserved for demos; no independent representative pilot proxy is
available. A UX try-out cannot supply a pilot quality metric. Prompt 04 baseline training and
bounded dev selection are complete; see [training protocol](training_protocol.md)
and [results](../reports/baseline/local-ml-v1.md). Retained raw audit fields are never
model features. API integration/manual recovery are complete; visual cabinet is implemented; registered local-ML final evaluation is complete with unmet gate; live pilot quality and LLM/hybrid test remain unmeasured. See [API guide](api.md).

Contract stage acceptance: exported immutable 1.0.0 schemas, strict raw/accepted
separation, abstention, exact Unicode evidence validation and CLI/HTTP equivalence
implemented. SemanticAudit is a human form/record, not an automatic quality metric.
No actual human semantic study occurred. The later registered local-ML test campaign is recorded separately; its authorization is now closed. See [contracts.md](contracts.md).
