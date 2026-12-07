# Second independent reviewer experiment — 7 December 2026

## Scope and chronology

The objective was exact rubric-criterion agreement of at least 70%, without
opening the closed split-v1 test or training on AI-created labels. First, a
prompt/rubric-aware Ridge candidate was specified in
`docs/training_protocol_v9.md` and evaluated by grouped train CV and reused
dev. It failed: 210/428 = 49.1% exact criteria and 64/114 = 56.1% overall
bands on reused dev, versus recorded v8 233/428 = 54.4% and 76/114 = 66.7%.
It was rejected. The subsequent criterion-focused candidate, frozen in
`docs/training_protocol_v9_criterion_focus.md`, reuses the previously specified
`selected_count_hgb` recipe from v7. The reason for choosing it is its
241/428 = 56.3% criterion agreement on *reused* dev, compared with v8's
233/428, despite lower band agreement (70/114 versus 76/114). This is
development-set selection, not independent evidence of improvement.

The same recipe was refitted on 318 AN train and 1,827 permitted auxiliary
works (2,145 total), with no new hyperparameter selection. Its predictions
and v8 predictions were recorded for all 26 previously untouched AN
calibration works before opening historical A/B grades or reviewer results.
The 26 works do not overlap the first blind round's 24 IDs. Text hashes after
case folding and whitespace normalization show zero exact overlaps with AN
train or auxiliary training texts, and zero duplicates among the 26. This
does not establish student-level disjointness: calibration lacks student IDs.

Luna and Sol each independently graded the same essays from text, prompt and
rubric descriptors only, without either model's predictions or archived grades.
They agreed on 58/98 scores; Astra received only their 40 disagreements across
21 works, plus the original text, prompt, rubrics and the two proposed scores.
The combined AI panel uses the common score when Luna/Sol agree, otherwise
Astra's score. These agents simulate reviewers: no new human grading occurred.
The later human A/B reference comes from the existing archive; it is not
ground truth or a blind new adjudication. All 26 were retained, with 98
applicable criteria and no abstentions. Scores are integers 1–4.

## Results on the 26 calibration works

| Exact criterion agreement | Against A, /98 | Against B, /98 |
|---|---:|---:|
| Human A versus B | 64 (65.3%) | 64 (65.3%) |
| Production v8 | 50 (51.0%) | 54 (55.1%) |
| Criterion-focused v9 candidate | 55 (56.1%) | 54 (55.1%) |
| Luna | 56 (57.1%) | 43 (43.9%) |
| Sol | 46 (46.9%) | 41 (41.8%) |
| AI panel after Astra | 50 (51.0%) | 41 (41.8%) |

Against A, v9 corrected 10 v8 errors and introduced 5 new errors (net +5
of 98). Against B, it corrected 7 and introduced 7 (net zero). The AI panel
agreed with v8 on 47/98 and v9 on 49/98; it is an additional sensitivity
comparison, not a substitute human gold standard. On the 64 scores where A
and B already agree, v8 matched 37/64 (57.8%) and v9 matched 39/64 (60.9%).
Astra chose Luna's score in 14 and Sol's in 26 of the 40 disputes. These
disagreements show that the AI panel itself does not provide a stable reference.

Overall-band agreement on these *selected borderline* works is v8 18/26
against A and 15/26 against B, versus v9 20/26 and 16/26. The historical
instructors agree on overall band for 20/26. These percentages cannot be
extrapolated to the full grading workload. Per-criterion counts and all 98
row-level comparisons are retained in the private experiment archive.

## Decision and business interpretation

The 70% criterion target means at least 69 of these 98 individual scores
would have to match one prespecified human reference (69/98 = 70.4%). The
candidate has 55 against A and 54 against B. Neither the attempted new
feature model nor the refitted criterion-focused candidate establishes a
70% criterion model. Do **not** replace the registered v8 runtime or claim
this gate was met. The v8 75/107 (70.1%) result on the closed split-v1 test
is **overall grade-band agreement**, a different denominator and metric; its
criterion result is 225/423 (53.2%). This round did not reopen that test.

The case's 34% band disagreement between two instructors illustrates why
one archival grade is an imperfect gold label. On these 26 deliberately
borderline calibration works even the A/B exact criterion match is 64/98.
For business use, a suggested criterion score must remain editable by a
teacher, with measured correction rate, review time, disagreements and harm
from wrong suggestions. Next quality step requires newly sampled ordinary
submissions and independent human adjudication of ambiguous criteria before
a release threshold or financial benefit can be validated. No actual pilot
users, saved time or cash return were measured here.

## Reproduction boundary

Private experiment archive contains the 26 blind inputs, historical A/B
reference, Luna/Sol/Astra raw score files and notes, frozen v8/v9 predictions,
98-row comparison, computed statistics and the aggregation script. The
criterion-focused model artifact is local and ignored by Git. The production
registry, default model and user interface were not changed. The 363 Python
tests passed after adding the experimental prompt-aware module. This round
uses no split-v1 test targets and makes no new test-set claims.
