# LearnLoop

LearnLoop is an offline proof of concept for rubric-based grading assistance in cohort-based professional courses. The team pitch proposes testing one course from the synthetic Case 13 archive. The assistant will suggest a score for each rubric criterion and show supporting excerpts from the submission. Instructors retain authority over every grade and write all student-facing feedback.

## Why this project exists

In Case 13, LearnLoop receives about 25,000 written submissions a month. Feedback takes a median of eight days in a seven-day module, grading takes about 19 minutes per submission, and instructors disagreed by at least one overall grade band in roughly 34% of historical calibration pairs.

## First milestone

Build a reproducible offline evaluation that another team can run on a frozen set of submissions. The evaluation will check whether excerpts appear in the source, whether they support the relevant criteria, how often suggested grades match archived grades, and what model calls cost. See the [evaluation plan](docs/evaluation.md) and [data setup](data/README.md).

The team pitch defines the scope of this milestone. The individual research report describes a possible later live pilot with feedback drafts. Live testing requires separate approval and is where instructor time, turnaround, human grading consistency, and student complaints can be measured. Decisions about student AI use and disclosure belong to the executive team.

## Repository status

This is the project scaffold. The implementation and runnable evaluation command are pending. The source materials are the Case 13 brief, the team pitch script and Q&A, and the individual brief, research report, and calibration analysis.
