# Dev improvement round 3 — frozen before generation

User authorizes further dev tuning, never test access. The previous 24 inspected dev
works now constitute a tuning pool. Prior confirmation reports remain historical;
those works are not a fresh confirmation in this round. Archive labels are immutable.
Potential annotation disagreements are flags for a human, never relabelled targets.

Incumbent S is the active v6 / source_observation_first_v4 configuration. Candidate T
keeps v6 and adds source_layout_v3: original text plus its exact blank-line paragraphs,
and rubric presentation order evidence/language/structure/position/reasoning/independent
thinking. Candidate U uses the same layout and a new v7 prompt emphasizing independent
observable findings, low performance versus unassessability, and real paragraph roles.
Both candidates use a 16384 context budget to accommodate duplicated source paragraphs.
No source truncation, grade postprocessing, labels, ML outputs or answer lookup.
Same pinned Qwen2.5 7B, temperature=0, seed=1729, output=1024, two attempts total.
This compares packages of changes; it cannot isolate each change's causal contribution.

Freeze all configurations, prompts, executable sources, controls and input hashes
before generation. Run the existing weak/strong/missing-source controls for both T/U.
Any failed control disqualifies that candidate. Eligible candidates run on all 24 known
works, retaining every failure in denominators. Stop variant search after T and U.
Candidate selection requires at least 16/24 band matches, at least 23/24 full results,
and zero fabricated-quote validation errors across ALL attempts. Rank by band matches,
then full-result count, then lower criterion MAE, then prefer T for a deterministic tie.
Historical S tuning results (15/24 matches, 23/24 full) are the declared comparator.
Do not rerun or replace unfavorable predictions. If no candidate qualifies, retain S.

Before any generation, draw 24 fresh dev groups disjoint from all known tuning groups:
sorted remaining group IDs, one Random(1729).shuffle, first 24, lexicographically first
submission in each group. No target-based selection or seed search. Freeze IDs and hash.
Freeze the chosen candidate before running BOTH it and S on exactly those 24 works.
Do not read their labels for evaluation until both complete. All 24 remain denominator;
abstention/error is a nonmatch. Require every scoped prediction exactly once.
Promotion requires candidate >=16/24 matches, strictly more matches than S, full-result
count >= S, zero fabricated quotations across attempts, and passing controls. Otherwise
keep S. If there is no eligible candidate, no confirmation inference is necessary.
No tuning on this round's confirmation and no further prompt extension in this round.

Report canonical band accuracy_all, coverage, criterion accuracy/MAE, failures, retries
and latency. A 24-work dev confirmation is small and not an independent test; the full
dev was also used for local ML selection previously. 16/24 does not establish a general
66% guarantee. Test remains unopened/unscored. No commits/push or weight downloads.
