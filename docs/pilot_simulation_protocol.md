# Simulated pilot protocol v1 (P9) — SIMULATION, not a field study

Registered 2026-12-06 before any simulation was run. The protocol file and
`configs/pilot_simulation_v1.json` are SHA-256 hashed in code; the simulator refuses to run
if either changes. A changed design needs a new version (v2), not an edit.

## Why a simulation

No real instructors took part. HW6 allows a simulated pilot if it is clearly labelled.
The team chose simulation on 2026-12-06. Every output file and field carries the label
`SIMULATED`. No simulated number may share a table with measured results unless it has
a provenance column.

## Question

The pitch targets 19 → 10 minutes per essay. Suppose the model suggests criterion scores
with its **measured** accuracy. How many minutes would an instructor save on average,
under explicit assumptions about how long checking and correcting take? How much does
the answer depend on those assumptions?

## Design

- **Scope:** one course, 6 instructors, 100 essays each, 4 weeks (assumptions).
- **Fair manual baseline:** within-instructor crossover. Each essay is randomly manual or
  assisted (p = 0.5), so speed differences between instructors cancel.
- **Manual time:** lognormal with mean 19 min, essay noise σ = 0.35, and an instructor speed
  factor with σ = 0.2. The 19 min comes from the case; the spread is an assumption.
- **Assisted time:**

  `base + check × criteria + correction × wrong criteria`

  - base = 8 min (reading, own feedback, confirmation);
  - check = 0.5 min per criterion;
  - correction = 1.5 min per wrong criterion;
  - the same noise and instructor factor as manual time.
  - If the model gives no suggestion, the essay takes manual time + 1 min.
- **Model behaviour (measured, read from reports):**
  - **local ML:** criterion accuracy, criteria per essay and failure rate come from the
    frozen test run (local-ml-v3).
  - **local LLM:** criterion accuracy and failure rate come from 24 already-seen dev works.
    That source is not independent.
  - A wrong criterion is drawn independently with probability 1 − accuracy. This ignores
    correlation between criteria and is a simplification.
- **Run:** 2,000 replications, seed 1729.

## Pre-declared outputs

- Minutes saved per essay: median and 90% interval across replications.
- Share of the 9-minute target reached.
- Released hours per month if scaled to 25,000 essays.
- Share of criteria the instructor corrects.
- Sensitivity grid:
  - base ∈ {6, 8, 10, 12} min;
  - correction ∈ {1, 1.5, 3} min.

## Not simulated (explicitly)

- **Usability ratings and testimonials.** Generating them would fabricate user evidence. The
  real UX protocol and form are in `docs/ux/ux_protocol.md`; results stay pending until people
  take part.
- **Turnaround days and course completion.**
- **Anchoring:** teachers accepting wrong suggestions.
- **Agreement between instructors.**

## Interpretation rule

The result shows what the assumptions imply. It is not evidence that LearnLoop saves time.
The main assumption is `assisted_base_minutes`. Only a timed study with real instructors and
a manual baseline can replace it.
