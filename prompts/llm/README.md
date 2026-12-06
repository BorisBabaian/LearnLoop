# LearnLoop L1/L2 — active learnloop-rubric-v6

Active paths: configs/provider.toml selects learnloop-rubric-v6/L1.txt and L2.txt.
Root L1/L2 remain historical v1; all v1–v6 manifests/texts and failed runs are retained.
No labels, annotated examples, teacher feedback, IDs or ML predictions enter these prompts.

L1 prioritizes assessability: missing external material is not evidence that a claim
is wrong, and even band 1 must be supported. L2 asks for whole-essay, criterion-specific
comparison with actual descriptors. Short rationale and original evidence precede
status/score in native source_observation_first_v4; public 1.0.0 contracts are unchanged.
Instructions stay in system, untrusted assignment/rubric/essay stay in JSON user data.

The native grammar lets the LLM select 1–2 exact source strings from a deterministic
catalog built before generation. No semantic heuristic invents or selects evidence
post hoc. Common provenance validation still runs; raw/accepted outputs remain separate.
Source quote selection does not prove semantic support or truthful explanations.
All-absent-source and weak/strong synthetic controls passed; Russian explanations are
still not reliable. Teacher approval and human semantic audit remain necessary.

Dev results: original 12 tuning works 2/12 → 8/12 band matches; another 12 group-disjoint
dev works after configuration freeze 3/12 → 7/12, coverage 7/12 → 11/12. One criterion
abstained; it is not replaced with a score. All 24 selected S dev runs had zero raw
nonverbatim quotes, but semantic mistakes remain. No test access, post-confirmation
prompt tuning, reference-label edits or weight training. The 66% goal is not met on
the additional sample. See reports/llm_quality_v2/final_report.md and protocols.
