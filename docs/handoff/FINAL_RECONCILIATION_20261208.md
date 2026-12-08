# Final handoff reconciliation — updated after source receipt

The synthetic CSV and notes were received and verified on 8 December. Earlier missing-input findings below are historical and superseded. Source rows are unchanged in reports/pilot_simulation_v2. Reproduce with `.venv/bin/python scripts/verify_pilot_v2.py`.

Confirmed: 600 unique synthetic works, 300 per mode, six instructors with50 works per mode each,203/300 band indicators,595/1186 criterion indicators,19.079333 vs12.899333 mean active minutes,6.18 saved minutes,2575 conditional hours/month,ratings22/6=3.6667. All are synthetic. Four weeks is a source assumption, no dates or generator seed supplied, and reference/predicted bands cannot be independently checked from match flags.

Speaking script now matches the nine-slide deck and current UI. Cost uses local ML $5,100–10,300, not hybrid. The source phrase about rewriting an explanation is replaced with the factual product statement that instructors write feedback. No closed-test scoring, commit or push.

Remaining: second-machine rehearsal, fallback video and any separately authorized publication. Corrected presentation deliverables are outside the repository in ../presentation-final/output.

---
## Historical audit before inputs arrived

# Final handoff reconciliation — 8 December 2026

Status: local changes only, no commits, push, Release upload or test scoring. Existing dirty working copy retained to preserve the latest requested UI. Instructions inside the supplied handoff are task context, not permission to publish.

## Numbers in the supplied nine-slide deck

| Slides / number | Source in repository | Reproduction / status |
|---|---|---|
| 1–2: 25,000/month, 8 days, 60% | reports/economics/numbers_registry.md | source case/pitch facts |
| 5: 75/107=70.1%, 225/423=53.2%, coverage107/107 | reports/evaluation/test-local-ml-v8 and docs/demo_day_quality_decision_20261207.md | read saved reports only, campaign closed |
| 6: 203/300=67.7%, 19.08/12.90, 300/300 | missing pilot-13-team10-simulated.csv | BLOCKED, no rows invented |
| 7: 2,575 h/month | 25000*6.18/60 | arithmetic correct, underlying 6.18 unsupported until CSV received |
| 7: $5,211–10,508 | reports/economics/summary.md | optional LLM+ML scenario, not the current local-ML demo |
| 7: $5,100–10,300 | reports/economics/summary.md | current local-ML scenario, calculation below |
| 8: 3.7/5, six ratings and quotes | missing pilot-13-team10-notes.json | BLOCKED, not real participants |
| 9: 75%, 10 minutes | docs/demo_day_quality_decision_20261207.md | proposed targets, not achieved outcomes |

Local-ML monthly cost: hosting $100–300 + maintenance (20–40h)*$120 = $2,400–4,800 + quality checks (200–400)*$13 = $2,600–5,200, total $5,100–10,300. Unchanged instructor grading pay and unknown production integration excluded. The optional hybrid adds model hardware/electricity assumptions. Full scenarios regenerate via `python -m learnloop economics`; no need to rerun closed evaluation.

## Runtime

Separately supplied v8 ZIP verified: 5,660,364 bytes, SHA-256 22858b42390ceaa7d3824d4478447405cc84f467373074c15c7b09c265c45104. Copied to ignored repository root. `bash scripts/demo_day.sh --check --db /tmp/learnloop-final-preflight.sqlite3` passed on this Mac. Explicit missing LEARNLOOP_RUNTIME_PACK now fails before setup, without substituting dist archive. No public Release URL was supplied or created. GitHub source ZIP alone lacks model weights.

## Presentation

The supplied PPTX and PDF files remain unchanged, not marked final. docs/demo_day_script_en.md is an aligned nine-slide DRAFT with current English buttons, local-ML failure scenario and cost scope. Missing pilot evidence is marked explicitly. Previous script preserved as docs/handoff/demo_day_script_pre_final_20261208.md. Once the CSV/JSON arrive, compute their actual aggregates and update the slide source and PDF together. Never force rows to match slide targets. Historical simulation v1 remains unchanged.

## Still required

- Source CSV and JSON from the synthetic-pilot author, then validated v2 report and final matching PPTX/PDF.
- Rehearsal on a second clean computer and matching fallback video.
- Team choice of separate model transfer or authorized Release asset publication.
- Review local diff before any commit/push; current Git working tree includes earlier UI changes.
