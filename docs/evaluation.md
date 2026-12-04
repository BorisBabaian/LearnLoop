# Offline evaluation plan

## Prepare the evaluation set

Select one course from the Case 13 synthetic archive. Verify submission and rubric joins against the data dictionary. Freeze the held-out submission IDs and dataset version before tuning prompts or selecting examples. Use a separate development set for those changes and keep archived grades out of the model inputs for held-out submissions.

## Run and score

1. Generate a suggested score and one or more verbatim supporting excerpts for each rubric criterion. Check that the suggestion uses a valid rubric score and that each excerpt appears in the source submission. Audit whether the excerpts support the score for that criterion.
2. Derive the suggested overall grade band using the source pack's aggregation and band rules. Compare it with the archived overall band. Report same-band agreement as a count and percentage, along with the number of frozen submissions without a usable result.
3. Record the model and prompt versions, request attempts, token usage, and pricing assumptions. Report model cost per evaluated submission and record rerun instructions in the repository README.

## Interpret the results

The supplied calibration analysis reports 101 different-band outcomes across 300 unique human grading pairs (33.67%) after removing two duplicate records. The calibration exercise oversampled borderline work. Use the result as a historical human comparison and record a course-specific baseline separately if one becomes available.

The team pitch sets a provisional 66% same-band floor for AI suggestions versus archived grades. Its offline gate calls for revising or stopping plans for live use if an audited excerpt is fabricated, agreement falls below the floor, or another team cannot rerun the evaluation. The company target of below 20% disagreement refers to independently grading instructors and needs its own study.
