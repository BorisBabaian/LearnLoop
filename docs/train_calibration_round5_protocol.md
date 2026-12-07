# Round 5 — one bounded train-calibrated Qwen3.5 follow-up

Registered after round4 confirmation failed (new direct 6/24; incumbent10/24), and structural-v5 dev66/114. Round4D was conditional on initial screening failure and therefore not run. This NEW experiment makes that previously specified recipe the sole candidate: no prompt edits, three matching-rubric train examples, Qwen3.5-9B Q4_K_M native think=false, context24576, output1024,temp0,seed1729,deadline180,one attempt. Uses the identical frozen train bank/selection algorithm and response checks. No target lookup, new labels or pseudo-label training. No test access, commits or push.

First three synthetic controls, then only if all pass, all12 previously seen round4 screening works (explicitly reused tuning, not independent). Qualify at >=8/12 band matches, >=11/12 full coverage and zero nonverbatim quotes. If it fails, STOP this follow-up. No other candidates, seeds or prompt variants.

Before generation select one work from each of the 14 remaining dev groups deterministically by SHA256('round5-1729:'+group_id), excluding every known round3 tuning ID and round4 confirmation ID and their groups. This is new to the LLM campaigns, but dev was previously used for ML development: not held-out test. Do not select by labels. Freeze IDs, sources and configuration in a new manifest. Do not inspect those labels for selection.

Only if the candidate qualifies, freeze selection then run both unchanged incumbent S and candidate D on these14 works. Read/use matching targets only after every prediction. Promotion requires >=10/14 correct bands (ceil(0.66*14)), strictly more than S, full coverage >=S, zero quote failures, controls passed. Otherwise leave product config unchanged. Report all attempts/failures, criterion accuracy, Wilson intervals and paired differences. No new search after confirmation.

Historical gold-candidate rows are NOT supplied. Machine outputs are only silver candidates; no human gold claims. End this bounded quality investigation with a complete results report even if the66% goal is not met.

Pre-generation inventory:114 dev works in58 groups; prior LLM campaigns cover44 groups, leaving28 works in14 groups. The initial proposed24-group reservation failed before any generation/target access. Use one deterministic lowest-ID work per each remaining group, N=14; this small confirmation cannot establish population66%. No replacement after results.
