# One explicit extension S before confirmation

During Q/R execution, Q passed controls and all 12 provenance checks. R failed the
missing-material control: it asserted a contradiction with an absent source and gave
1 instead of abstaining. Early R outputs still show unsupported rationale (including
"no specific figures" while another selected quote contains two figures). No additional
confirmation labels or predictions have been inspected; no selection is frozen yet.

Hypothesis from actual raw output: emitting score BEFORE observation/evidence may
anchor later rationales on a default grade. This is a hypothesis, not a proven cause.
The engine's structured grammar has ordered properties; our actual responses follow
criterion/score/rationale/evidence. Add ONE candidate S, then stop variant search.

S keeps Q's source quote selection, model/pin and all decoding settings. A separate
source_observation_first_v4 wire schema orders criterion, short_rationale, evidence,
status, score, warnings. Public JSON objects/validation remain unchanged. V6 gives
the assessability check priority: missing source is not evidence that a claim is false,
and even score 1 must be supported. It asks for a brief user-visible observation, not
private chain-of-thought, and explicitly checks that a rationale agrees with its quote.
It also keeps concise whole-text descriptor matching. No score adjustment or targets
are inserted into the prompt; no source-specific examples or control names are embedded.

Retain Q/R results and original manifest/protocol. Preserve pre-S provider sources
with hashes; a separate extension manifest records the updated code and S config.
Run all three existing synthetic controls first; if any fails, S is ineligible and
no S tuning run is needed. If all pass, run S on exactly the original 12 works. Select
among Q/R/S using the SAME eligibility/ranking rules in the main protocol. Freeze
selection before the SAME previously reserved 12-work confirmation. Do not modify
any settings after confirmation labels. No further prompt variants in this stage.

Potential annotation issue also observed in inspected dev S2511872: evidence target=1
(descriptor says no figures/details) although the essay includes required 40,000 versus
obtained 26,000 visitors. This is flagged for human review, never silently relabelled.
Archive agreement and rubric faithfulness are distinct; a more faithful assessment
can sometimes disagree with noisy reference labels. Do not inflate reported accuracy.
