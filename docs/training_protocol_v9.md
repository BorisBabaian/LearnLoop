# Prompt-aware rubric model v9: development experiment

Frozen before fitting on 7 December 2026. The existing local-ml-v8 remains the production model. Hypothesis: using the assignment prompt and the criterion's band descriptors, alongside the submission text, may improve exact criterion scores compared with text-only v8.

Candidate: for each applicable criterion, concatenate the student text, assignment prompt and that criterion's four band descriptors as a feature string. Fit one word 1–2 plus character 3–5 TF-IDF Ridge regressor per criterion on the 318 AN train works, round and clip predictions to 1–4. No IDs, targets, archived feedback, instructor, appeals or future fields at inference. Five-fold CV uses frozen student/text groups and seed 1729; all vectorizers fit inside each training fold.

Run one full-train fit and one evaluation on the reused 114-work dev. Report exact criterion matches and overall-band agreement with all works in denominators. Compare with recorded v8 dev (233/428 criterion, 76/114 band), but this reused dev is not independent confirmation. Do not change v8 or claim 70% unless criterion agreement improves and a separate new set supports it. The 26 calibration AN works not selected in the earlier blind exercise remain untouched until this candidate and its predictions are frozen. No split-v1 test reading, tuning or scoring.
