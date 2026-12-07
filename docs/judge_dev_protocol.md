# Dev self-judge v1: registered before generation

User request: investigate gold/silver data and LLM-as-a-judge; no Git push. This is
one bounded local experiment, not a new product mode and not a test campaign.

## Question and fixed comparison

Does one second-pass rubric audit by the installed Qwen2.5-7B Q4_K_M improve its
direct assessment on the same 12 already-seen dev works? The IDs are taken without
looking at their labels from `reports/llm_quality_v2/manifest.json:confirmation_ids`.
They were used in earlier development and are NOT independent confirmation now.
Local ML v3 was refitted on train+dev: do not compare its dev score as held-out quality.
No test inputs/labels, new weights, training, reference changes or production changes.

A: current v6 prompt, direct Qwen generation, one attempt. B: same model/settings and
original input plus A's validated criterion assessment as untrusted JSON data; one
audit attempt. Both use the native pinned Ollama adapter, unchanged output schema,
strict shared validator and server-side grade function. Max two generations total per
work, no hidden retries. If A is rejected, B is recorded unavailable (not dropped).
If B fails/abstains, count failure in B; do not silently select A's better answer.
The production ProviderRunner and its retry rules are unchanged.

Settings: current provider.toml (temperature 0, seed 1729, context 12288, output 1024,
90-second timeout per stage). No silent truncation. Exact model/template/server pin,
inputs, prompts, protocol and code hashes are frozen before generation. Outputs are
append-only per work, with raw response, accepted result, errors, token usage, latency
and candidate provenance. Targets are loaded only by evaluation after all 12 pairs.

Primary: complete overall category agreement C/12 with archived human labels, failures
as nonmatches. Also per-criterion accuracy/MAE/coverage, full response coverage, raw
quote failures, paired improvements/regressions and full two-stage latency/token cost.
External model fee stays null. Current archive labels are reference labels, not adjudicated
gold. No seed search or prompt edits after results. A promising signal requires at least
2 more band matches out of 12, no lower full coverage and no extra invented quotes;
even then do not auto-promote this small seen-dev experiment into production.

## Gold, silver and independent review

Silver = machine-generated suggested labels with provenance and validation; two passes
of one model do not make gold or independent agreement. Keep these records separate
from original labels and final teacher decisions. No pseudo-label training in this run.
Gold requires two independent human rubric assessments, then documented adjudication
of disagreements. Export a blind local review package with original inputs and empty
R1/R2 score forms (no archived/model scores visible); actual humans must fill it.
Preserve original references unchanged. A future revised-gold evaluation needs its own
version, overlap checks and protocol; it cannot replace the existing test result.

The current LLM already acts as a rubric-based judge of student text. This experiment
tests an additional self-review, not the claim that judge architecture guarantees gain.
Position, verbosity and self-preference biases exist; reasoning self-correction can
degrade quality. These research findings motivate checking, not assuming improvement.

Sources: [Zheng et al., MT-Bench / LLM-as-a-Judge](https://arxiv.org/abs/2306.05685),
[Huang et al., self-correction](https://arxiv.org/abs/2310.01798),
[Ratner et al., weak supervision](https://arxiv.org/abs/1711.10160).
