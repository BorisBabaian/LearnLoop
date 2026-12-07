# One registered evaluation of the frozen local-ml-v8

Registered 7 December 2026 (Moscow), before opening test inputs/targets in this campaign. Explicit user authorization: freeze v8 and evaluate once on test to check >=66%, no tuning and no GitHub push. No commit is needed.

Question: does the already fitted local-ml-v8 match at least 71/107 archived overall bands on the full existing split-v1 test? Primary metric C/N; every failure, abstention, missing criterion or timeout stays in N as a nonmatch. Require full membership107; show coverage separately, exact criterion scores, MAE, confusion and latency. Single model, local_ml only; no LLM, no fallback to another candidate, no retraining, thresholds/rounding/labels unchanged. Training remains AN318 plus screened auxiliary where applicable; dev114 was used repeatedly for development.

This test was already evaluated in the historical v2/v3 campaign. It is an explicitly authorized follow-up on the same held-out split, not a pristine new independent sample. Historical aggregate test results were known before v8 development. Preserve all earlier results; do not claim a population lower bound above66% from a point estimate alone. No human-adjudicated gold exists.

Freeze model selected.pkl/metadata/config/protocol, source hashes and manifest hashes in configs/test_campaign_v8.json. Use existing registered evaluator and GradingService: save all107 predictions before evaluator reads targets. No selected IDs, subset, seed search, alternative rounds or results-based changes. Completed campaign cannot be rerun under another output directory: close its registration immediately after reports exist. A process interruption can only resume missing outcomes of the identical frozen spec; never regenerate completed outcomes.

Report either success or failure honestly. No automatic global-default change or shipping decision is tied to the result. Model metadata describes its original training time and remains immutable; evaluation status lives in separate reports. After scoring, no further model/prompt/scoring changes. No commit or push.
