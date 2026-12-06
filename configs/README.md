# Configuration contract

`split.toml` is active for `python -m learnloop split`: AN, seed 1729, split-v1,
20% test groups followed by 25% of the remaining groups for dev. Course rationale
and training-support thresholds were fixed before training. The frozen request
records these settings; editing them cannot silently replace an existing version.
To select another course, use `--course` with `--course-reason` and follow the
explicit new-version protocol. No seed search or test-result-driven selection.

`baseline.toml` now fixes three ML candidates, text-only features and seed 1729.
See `docs/training_protocol.md`. The CLI rejects edits under baseline-policy-1 rather
than allowing silent extra tuning; artifacts include the complete config and hash.
The environment variable
names in `.env.example` reserve later interfaces except the active archive/model/database settings.
`LEARNLOOP_DATA_ARCHIVE` is the archive variable,
which prepare reads from the exported shell environment. `--data-archive` overrides
it. The API also reads LEARNLOOP_MODEL_ID and LEARNLOOP_DATABASE_PATH for its trusted
local model and review storage; these cannot be supplied in request payloads.
The API and doctor do not consume dataset settings. Never put personal absolute paths or secrets
in shared configuration. The prepare CLI resolves one archive path centrally.

Course, dataset checksums, seed, protocol and split hashes are now frozen under
`data/manifests/split-v1/`. Model features/hyperparameters and mode-specific
evaluation settings must be frozen after development and before the final test.
