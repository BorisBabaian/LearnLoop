> UI update 2026-12-08: the teacher cabinet now exposes only ML and manual review. Earlier hybrid economics below is a scenario, not the measured operating cost of this UI. No claim of live quote evidence is appropriate for local ML. Rehearse again with the current interface before presenting.

# Demo Day run of show — Case 13, Team 10

**Presentation: 7:30 maximum.** Slides 1–8. This is an honest technical
demonstration. The pilot figures are simulated and there were no real users.

| Slide | Time | Say and show |
|---|---:|---|
| 1 | 0:00–0:20 | “LearnLoop receives about 25,000 written submissions a month. Median feedback takes eight days, although a module lasts seven. Our assistant proposes rubric scores; an instructor still approves scores and writes feedback.” |
| 2 | 0:20–0:55 | “About 60% of feedback arrives after the next task is due. Timeliness and consistency are the problem. The model provides a starting point, and the instructor can inspect the rubric before making the final decision.” |
| 3 | 0:55–1:35 | “The product takes the essay, the assignment prompt and the applicable rubric. The current cabinet stores an ML suggestion, then records the teacher's edits and authored feedback. It never sends feedback to students.” |
| 4 | 1:35–4:35 | On the laptop, run `bash scripts/demo_day.sh` from the prepared release folder. The seeded list has `demo-typical`, `demo-hard`, `demo-provider-failure`. Typical: open `demo-typical`, click «Получить оценку», read one score with its rubric descriptor, start review, change a score with a reason, write own feedback and save. Hard: open `demo-hard`, click «Получить оценку», show the hedged text and compare 2/3 descriptors. Failure: open `demo-provider-failure`, show the manual path with «Проверить вручную». For an actual error demo, use a separate QA server with a deliberately missing trusted model, show the unavailable-scoring notice, and save a manual draft. Do not interrupt the main demo server or claim a simulated error is a live provider failure. These are synthetic inputs and outcomes from the actual program. Never imply that the optional v9 model is installed in the live cabinet. If a live step fails, switch immediately to the separately recorded same-run video, if available. |
| 5 | 4:35–5:40 | “On the frozen test, v8 matched 75 of 107 overall grade bands, or 70.1%, above our original 66% screening threshold. It covered all 107. Exact criterion scores matched 225 of 423, or 53.2%. This historical split had informed earlier development and is not a fresh independent test. Neither LLM nor hybrid inherits these numbers.” |
| 6 | 5:40–6:35 | “There has been no real pilot and no real teacher ratings or quotes. Our four-week, 600-work pilot is simulated from assumptions. At 25,000 works per month the cost model estimates $5,211–$10,508 monthly for a local LLM plus ML and human review. The original nine-minute target would imply 3,750 hours of monthly capacity if achieved, but time saved has not been measured and unchanged piece-rate pay means no automatic cash saving.” |
| 7 | 6:35–7:10 | “Our next change prioritizes teacher review of criteria where two models disagree. The experimental v9 matched teacher A on 55/98 scores and B on 54/98 in 26 selected borderline works, so we did not replace v8. The rubric descriptor is shown beside the score; the teacher retains the decision.” |
| 8 | 7:10–7:30 | “Next, verify deployment on another computer, adjudicate ordinary works in January, then measure actual teacher time in March. Ambiguous rubric labels and unmeasured review time are the key risks.” |

## Setup and contingency

From the release folder, run `bash scripts/demo_day.sh --check`, then
`bash scripts/demo_day.sh`; run `.venv/bin/python scripts/seed_demo_scenarios.py`
once **before** starting the demo (the release may already contain a seeded
demo database; check the catalog). The release package contains the trusted v8
runtime pack. Ollama is intentionally absent for the failure scenario.
Practice three exact inputs on the actual laptop. The PDF plays on the
presentation computer. A separate video of this same end-to-end UI run has
not yet been recorded. The course requires a separate submission for it.

## Questions, first sentence direct

- “Did the model meet the original 66% gate?” Yes, v8 matched 75/107 overall
  grade bands on the frozen test. Its exact criterion agreement was 225/423.
- “Did you reach 70% per criterion?” No. The closed v8 test is 53.2% and the
  separate selected borderline set is 50/98 versus A, 54/98 versus B.
- “Did six instructors use it?” No. The six instructors and 600 works belong
  to a labelled simulation; real pilot participants: zero.
- “How much money did you save?” Zero measured dollars. The cost model estimates
  $5,211–$10,508 per month to run; 3,750 hours is conditional capacity at
  the unmeasured nine-minute target.
- “Are the grades sent automatically?” No. The teacher edits/approves scores,
  authors feedback and the prototype has no student-send integration.
