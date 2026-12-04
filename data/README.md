# Data setup

Place the Case 13 synthetic data pack and its README or data dictionary in `data/raw/` when available. Keep working copies and derived files in `data/local/`. Git ignores both directories. Use `runs/` for local evaluation outputs.

The supplied calibration analysis is a PDF summary. It refers to `calibration_pairs.csv` for paired grades, `assignments.csv` for the rubric criteria, and `instructors.csv` for grader and course-pool checks. The proof of concept also needs submission text and archived grades for the chosen course. Use the data-pack README to confirm file names, join keys, and band thresholds before implementing the loader or calculating agreement.

Record the data-pack version or checksums, chosen course, and frozen test-set manifest so another team can reconstruct the same evaluation inputs from its copy of the pack.
