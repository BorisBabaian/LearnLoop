# LearnLoop Demo Day — Team 10

**Speaking script for the nine-slide PDF. Total: 7:30.** The spoken language is English. The pilot figures and instructor quotations are simulated for the assignment; the historical test results come from the repository. Keep the live demonstration on the prepared inputs and show the instructor's saved correction.

## Slide 1 — Context in one sentence (0:00–0:20)

LearnLoop handles around 25,000 written submissions every month. Feedback is often too late for students to use in their next assignment. Our product suggests rubric scores inside an instructor's review workflow. The instructor makes the final decision and writes the feedback.

## Slide 2 — The problem in numbers (0:20–0:50)

The median feedback wait is eight days, while a module lasts seven days. About 60% of feedback arrives after the next assignment is due. This makes feedback less useful at the point when students need it. We focus on instructor handling time and safe review rather than automatic messages to students.

## Slide 3 — The product in one picture (0:50–1:20)

The instructor opens a student submission with its assignment and rubric. Our local ML model proposes a score for each criterion. The instructor checks the work, edits any wrong score, and writes the feedback. The prototype saves the suggestion and the instructor's decision. It never sends machine-written feedback directly to a student.

## Slide 4 — Live demo (1:20–4:20)

**Typical case, about 55 seconds.** Open the prepared typical submission. Show the student text, rubric and proposed scores. Click Accept all scores & add feedback, write your own feedback, confirm authorship and finalize the review. Point to the saved final decision.

**Hard case, about 55 seconds.** Open the prepared borderline submission. Read the two adjacent rubric descriptors aloud. Explain why the answer is difficult to score, inspect the model suggestion and show the instructor's correction or confirmation. Save the reviewed result.

**Failure and handoff, about 70 seconds.** Open the separate server configured with an unavailable local ML model. Show the explicit error and the manual review path. Complete and save the work as an instructor. A wrong suggested score in the earlier cases is corrected by the instructor, while this scenario demonstrates service failure. In both cases, the student never receives an unchecked result.

## Slide 5 — Repository test (4:20–5:00)

On the historical frozen test, the local ML model matched the archived instructor's overall grade band on 75 of 107 submissions, or 70.1%. It returned a usable result for all 107. Exact criterion scores matched on 225 of 423 opportunities, or 53.2%. The 66% band screening gate passed, but criterion accuracy remains below our proposed 75% pilot gate. Earlier development had already informed this split, so we do not present it as a fully independent final test.

## Slide 6 — Simulated pilot (5:00–5:45)

For the assignment, we modelled a four-week pilot in one AN-like course, with six instructors and 600 submissions. Three hundred submissions used manual review and three hundred used the assistant. The simulated assisted group matched the reference overall grade band on 203 of 300 submissions, or 67.7%. This uses the same definition as the 70.1% historical test result. Simulated mean active review time was 12.90 minutes with the assistant versus 19.08 minutes manually, a difference of 6.18 minutes. These are generated pilot values, not observations from real instructors, and the proposed 75% band gate was not met.

## Slide 7 — Money (5:45–6:25)

At LearnLoop's monthly volume, the simulated time difference would release 25,000 times 6.18 divided by 60, or about 2,575 instructor hours each month. Our modelled monthly operating cost is between 5,100 and 10,300 dollars for local ML, including hosting, maintenance and human quality checks. We have measured zero cash savings. Instructors are paid per graded submission, so fewer minutes per work do not automatically lower payments. The main business value to test is whether freed capacity shortens feedback turnaround without reducing quality.

## Slide 8 — Users (6:25–7:00)

The six synthetic ratings average 3.7 out of 5. One simulated instructor said the rubric suggestion helped them find the relevant criterion faster. In the current interface, instructors still write their own feedback before saving. The complaint was that a borderline score looked plausible but was wrong. This is why the instructor must inspect the work, correct scores and author feedback. These are simulated quotations, not interviews with LearnLoop staff.

## Slide 9 — Roadmap and close (7:00–7:30)

In December, we will rehearse all three demo cases on another machine and require all three to pass. By January, we need independently adjudicated new submissions and at least 75% exact criterion-score agreement. By March, we would repeat the instructor pilot and target a median of no more than ten active minutes per submission. Ambiguous rubric labels could increase corrections and erase the time benefit. Our decision today is to continue supervised development, not to release automatic grading.

## Rehearsal notes

- The slides run from the submitted PDF; the laptop is connected only during the live demo.
- The chair stops at 7:30. Switch to slide 5 by 4:20 even if the demo runs long.
- Keep the same definitions in questions: overall grade-band agreement is different from exact criterion-score agreement.
- The assignment describes a separate demo video as fallback. This script assumes live demo only, as requested; absence of a video creates a presentation risk if the laptop or app fails.

## Verified source notes, not spoken

Reproduce the supplied synthetic pilot: `.venv/bin/python scripts/verify_pilot_v2.py`. Sources: reports/pilot_simulation_v2/source.csv and source_notes.json, preserved unchanged. Exact mean active minutes: manual19.079333, assisted12.899333, difference6.18. Synthetic criterion agreement595/1186=50.2%. Synthetic ratings22/6=3.6667. There are zero real participants. The four-week period is a scenario assumption, since rows have no dates. CSV match indicators do not include reference/predicted band pairs. Nominal metric matches offline band agreement, but the synthetic percentage is not measured model performance or evidence of real degradation. The previous synthetic quote about rewriting explanations is not used as a claim about this local-ML interface.

Current-mode cost: $100–300 hosting + $2,400–4,800 maintenance + $2,600–5,200 human quality checks = $5,100–10,300 monthly. The optional hybrid costs $5,211–10,508, not the current demo mode. No measured cash savings.
