# Supplied synthetic pilot v2 — no real participants

600 synthetic rows, 6 simulated instructors, 50 manual and 50 assisted rows each. Four-week period is a scenario assumption (no row dates). Source files preserved byte-for-byte, no rows regenerated. Historical v1 remains unchanged.

| Measure | Result |
|---|---|
| Assisted band match flags | 203/300 = 67.7% |
| Assisted exact criterion flags | 595/1186 = 50.2% |
| Mean manual minutes | 19.079333 |
| Mean assisted minutes | 12.899333 |
| Difference of unrounded means | 6.180000 minutes |
| Monthly capacity from unrounded means | 2575.000000 h |
| Slide rounding convention | 19.08 - 12.90 = 6.18, 25000*6.18/60 = 2575 h (approximation) |
| Synthetic usefulness ratings | 22/6 = 3.666667/5, displayed 3.7/5 |

Reproduce: `.venv/bin/python scripts/verify_pilot_v2.py`.

The 67.7% statistic aggregates supplied synthetic indicators, it is not measured performance of v8 on new texts. Its nominal definition is overall-band agreement, but the CSV cannot independently establish matching labels. Do not infer real deterioration versus 70.1% offline. Ratings and quotes are generated classroom scenarios, not interviews. Cost remains a separate assumption: local ML $5,100–10,300/month, optional hybrid $5,211–10,508/month. Source notes retain the older hybrid estimate for provenance.
