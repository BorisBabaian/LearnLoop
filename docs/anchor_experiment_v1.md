# Existing-teacher-anchor experiment, exploratory protocol

Written before running the candidate on 7 December 2026. Objective: test
whether comparison with previously teacher-scored examples helps criterion
scoring without collecting data or accessing the closed split-v1 test.

Use verified AN train only (318 works) as anchors and the previously reused
AN dev (114) for exploratory comparison. For each dev work and applicable
criterion, retrieve the three closest train texts *from the same assignment*
using word 1–2 and character 3–5 TF-IDF with cosine similarity; break equal
similarities by training order. Predict the modal teacher score of three
anchors; for a three-way tie use the closest. Never include IDs, teacher scores,
archived feedback or targets in the query text or model input. Report exact
criterion and overall band matches for all dev cases, plus per-criterion
counts. No search over k, similarity weights or new candidates after seeing
dev outcomes. Compare against previously recorded v8 dev: 233/428 criteria,
76/114 overall bands. If there is no improvement, stop. Dev has been reused
many times; any result here is hypothesis-generating only, never a new test
or a reason to promote a production model.

This lightweight nearest-anchor baseline tests the core idea of scored
examples without setting up the deferred local LLM judge. A subsequent LLM
few-shot or comparative-scoring experiment needs an available, pinned local
provider, fixed prompts and a genuinely fresh evaluation sample. Current
Luna/Sol/Astra synthetic judgments are not teacher-scored training data.

## Result and decision

On the reused dev: 172/428 = 40.2% exact criteria and 50/114 = 43.9%
overall bands. The existing v8 references are 233/428 = 54.4% and
76/114 = 66.7%. This nearest-anchor approach is rejected; no blending,
LLM label training or production change follows. Exact counts by criterion
are in `reports/anchor_experiment_v1/results.json`. No local Ollama process
or model is available in this environment, so a live LLM comparative-grading
experiment cannot be claimed. This is a completed non-LLM proxy experiment,
not a demonstration that a few-shot LLM would also fail.
