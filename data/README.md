# Data setup

Keep the original Case 13 ZIP anywhere locally (or in ignored `data/raw/`). Run
`python -m learnloop prepare --data-archive <local-path>` from the repository folder.
The source ZIP is read-only and never extracted. Output goes to ignored
`data/local/prepared/<archive-sha256>/data-audit-1/`. Reports go to `reports/`.
See [data policy](../docs/data_policy.md) for all validation and eligibility rules.

All eight source tables are now audited, including `calibration_pairs.csv`,
`assignments.csv` and `instructors.csv`. The supplied calibration exercise is a
separate borderline-enriched dataset. Main candidates and challenge/pilot/ungraded
views refer to one lossless local ledger. Do not feed that ledger's raw post-grading
fields into a model. `InputBuilder` now constructs the strict `GradingInput` allowlist
from original text, assignment and rubric; labels are exported separately.

Run `python -m learnloop split` after preparation. AN / seed 1729 / `split-v1` are
frozen: train 318, dev 114, test 107; 288 connected student/text groups. Three dev
examples are reserved for demos; 98 disjoint AN appeals form a separate challenge.
See [summary](manifests/split-v1/summary.md) and
[protocol](../docs/evaluation_protocol.md). Repeated runs verify hashes without
rewriting files. Changed inputs/config/protocol require an explicit new version.

`manifests/split-v1/` contains IDs/hashes and the protocol snapshot, not student text
or target scores. Full inference inputs and targets are separate JSONL files under
ignored `local/evaluation/split-v1/`. `evaluation/` is still reserved for future
evaluation deliverables. No model or test predictions exist yet; no test-set
tuning/training is authorized. There is no independent representative pilot proxy.
