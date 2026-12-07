# Quality round 4 — bounded train calibration and a different LLM judge

User requests further attempts toward 66%, no publication. Test inputs, labels and scoring stay closed. Existing results never change. No new gold labels are invented.

## Data and decision rules fixed before generation

Tuning: the 12 already-seen IDs of `reports/judge_dev_v1/manifest.json`; incumbent A0 is that immutable direct run (7/12, 11/12 full). Use its exact outputs as candidate assessments for cross-model judging. Confirmation: the 24 previously reserved group-disjoint IDs in `reports/llm_quality_v3/manifest.json`. Labels for confirmation are used only after all confirmation predictions are complete and the selected candidate is frozen. It is still dev, not a held-out test certificate; previous ML tuning used dev.

Train calibration: canonical 318 AN train examples only. Assert disjoint train/dev ID, student, group, exact and whitespace-normalized text. Fit char_wb TF-IDF(3,5), min_df=2, max_features=40000 only on train text. For each query, require identical assignment prompt and criterion descriptors, exclude equal normalized text; take nearest cosine example per archived grade band, then the three most similar bands, ties by submission ID. Send complete original example texts and criterion scores only; no human feedback, source IDs, query targets or overall labels. Train labels are archived human references, NOT adjudicated gold. Log all example IDs/hashes privately. Empty bank for unseen assignment is explicit in the metadata; never substitute a different rubric.

Candidates, fixed order:

- A: current Qwen2.5-7B + three train calibration examples.
- B: Qwen3.5-9B Q4_K_M direct, same v6 rubric instructions, explicit native `think=false`.
- C: Qwen3.5-9B Q4_K_M cross-model judge of the immutable Qwen2.5 direct candidate, original input/rubric, no train examples or reference scores. This is a different model version, not independent human judgment.
- D, conditional only if A/B/C do not qualify: Qwen3.5-9B + the same train calibration scheme. No additional candidate/seed search in this round.

All: temperature 0, seed 1729, max output 1024, deadline 180 s per stage, one attempt per stage, no hidden retries; full request/response validation and exact evidence checks. Context 24576 for A, 16384 for B/C, 24576 for D. Conservative preflight may reject oversized inputs; no shortening and no removal from denominator. Candidate pin/template/server/digest, code, input and prompt hashes are frozen. New model: official Ollama qwen3.5:9b-q4_K_M, Apache-2.0, ~6.6 GB. One model loaded at a time; no external API/data transfer.

First run the three existing synthetic controls (weak, strong, unavailable material) for each candidate. C uses a fresh, stored actual incumbent assessment of each control, not a fabricated correct answer. Any failed control disqualifies a candidate from tuning. Retain every failed control and its cost. These controls are not training examples or quality estimates.

Qualified-control candidates run on all 12 tuning works, retaining failures/abstentions. A candidate is eligible only with >=8/12 category matches, >=11/12 complete results and zero fabricated-quote validation failures across controls+tuning. Rank by category matches, full coverage, criterion accuracy, then lower median full-pipeline latency; fixed A/B/C/D order breaks ties. Freeze selection before confirmation. Do not select based on the confirmation outcome.

If selected, run both incumbent and chosen candidate on the same 24 reserved dev works. For C, use that work's stored incumbent answer; account for BOTH generation stages and dependencies. Confirmation promotion gate: >=16/24 band matches, strictly more than incumbent, full coverage no lower, zero quote failures across all attempts, controls passed. Otherwise do not promote. Report Wilson intervals and paired changes; neither 16/24 nor a small gain proves generalization >=66%.

Inference saves immutable raw/accepted outputs/usage/config and selection provenance. Evaluator reads labels only after all required scoped generations. Public reports have aggregates; raw texts, targets and train-example bank stay private. Any interruption is resumed only with the same frozen spec and saved outcomes; no repeat of completed outputs. Record unknown usage/cost as null. No pseudo-label training yet: unvalidated machine labels are silver candidates, not reliable targets.

## Human gold and follow-up

Existing blind R1/R2 package remains awaiting people. If reviewers are available, obtain independent rubric scores and resolve disagreements in a separate version, preserving old reference labels. Without people, report 0 gold reviewers. Never replace labels to improve agreement.

A different follow-up method is allowed by the user but must have a new preregistered protocol before its results, rather than extending this candidate search silently. The product keeps the incumbent until a candidate passes the stated gates and integration checks. Local ML remains a key-free independent baseline.

Sources: https://ollama.com/library/qwen3.5:9b-q4_K_M ; https://huggingface.co/Qwen/Qwen3.5-9B ; https://docs.ollama.com/capabilities/thinking . Native support is smoke-tested separately; benchmark claims are not LearnLoop quality.
