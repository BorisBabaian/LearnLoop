# LearnLoop

A localhost teaching assistant: create a submission, request rubric scores, accept or edit them, write your own feedback and finalize a review. The Instructor cabinet retains drafts and history. The Director page summarizes review activity. Nothing is sent to students automatically.

## Install and run

Use CPython **3.12.0** for the separately supplied trusted model. Node is needed only for frontend tests.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
.venv/bin/python -m learnloop doctor
```

Place the separately transferred `LearnLoop-local-ml-v8.zip` in the repository root, then:

```sh
bash scripts/demo_day.sh --check
bash scripts/demo_day.sh
```

The launcher prints the localhost URL. To use a different pack location, set `LEARNLOOP_RUNTIME_PACK`. SHA-256 of the approved v8 ZIP: `22858b42390ceaa7d3824d4478447405cc84f467373074c15c7b09c265c45104`. The launcher explicitly selects v8; the legacy generic registry default remains v3 for compatibility. The exact size and individual member hashes are in [the trusted manifest](docs/handoff/runtime_model_manifest.json). Do not load arbitrary pickle files or upload weights through the web UI.

For manual review without a model:

```sh
LEARNLOOP_MODEL_ID=local-ml-v8 .venv/bin/python -m uvicorn learnloop.api:create_app --factory --host 127.0.0.1 --port 8014
```

An unavailable model must leave manual grading available. No API key or Ollama installation is required for local ML. Runtime and development dependencies are separately pinned in `requirements.txt` and `requirements-dev.txt`.

## Data and model handoff

The source ZIP excludes trained weights, databases, secrets, student texts and the course assignment catalog. Keep these transfers separate. Course data has no explicit public redistribution permission in the supplied README, including its prompts and rubrics. See [data provenance and distribution](docs/distribution.md).

The public Add work dialog uses an authored demonstration assignment. Authorized teams may generate the private course catalog with `scripts/export_assignment_catalog.py --help`; its output `web/static/assignment-catalog.json` is ignored by Git and takes precedence locally. Training manifests and the original archive are also supplied privately. Existing local copies are preserved. No production data is needed to exercise the demonstration.

## Evidence and limits

The current model is **local-ml-v8**, not an LLM. Its closed historical test result is **75/107 (70.1%)** overall-band agreement, with coverage 107/107 and criterion agreement 225/423 (53.2%). The test split had been used in earlier campaigns: this is not a new independent holdout. See [v8 protocol](docs/test_v8_protocol.md) and [historical results](reports/evaluation/test-local-ml-v8/report.md). Do not rerun or tune on the closed test.

Local ML does not produce evidence quotes. The LLM/hybrid interfaces remain optional and separate. A model suggestion is not a final assessment. All scores and human feedback are validated on the server.

[The supplied synthetic pilot v2](reports/pilot_simulation_v2/README.md) contains 600 simulated rows, not real participants or v8 predictions. Its 6.18-minute difference implies approximately 2,575 hours/month at 25,000 submissions. Cash savings were not measured. The local-ML operating-cost scenario is $5,100–10,300/month, under documented assumptions, not an observed bill. Original row generation cannot be reproduced because no generator/seed was supplied; the calculations can.

## Verification

```sh
.venv/bin/python -m pytest -q
node --test tests/frontend_*.mjs
.venv/bin/python scripts/verify_pilot_v2.py
.venv/bin/python scripts/check_final_handoff.py
```

The last command requires installed v8 artifacts and checks acceptance, correction and manual fallback using synthetic inputs and temporary databases. It does not evaluate model accuracy. Run commands from the repository root.

## File map

| Path | Purpose |
|---|---|
| `src/learnloop/` | API, validated contracts, grading, SQLite migrations, data/training utilities |
| `web/` | Instructor and Director interfaces, authored demo catalog |
| `configs/`, `prompts/`, `schemas/` | Versioned configuration, optional LLM prompts, exported contracts |
| `tests/`, `examples/` | Unit/integration/frontend tests and synthetic examples |
| `scripts/` | Launch, handoff checks, historical experiment reproduction utilities |
| `reports/` | Aggregate quality, economics and synthetic-pilot evidence |
| `docs/` | Requirements, architecture, protocols and limitations |
| `docs/handoff/runtime_model_manifest.json` | Trusted archive/member hashes, no weights |

This MVP is localhost-only. The Instructor/Director switch and demo reviewer names are navigation, not authentication. Public deployment requires separate security work. Historical experimental documents describe earlier versions and are not launch instructions. README is the entry point.
