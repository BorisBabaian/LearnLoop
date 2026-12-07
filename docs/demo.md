# Local demo and runtime delivery

**New v8 handoff:** use `python -m learnloop demo --model-id local-ml-v8 --runtime-pack ../LearnLoop-local-ml-v8.zip --open`. Separate pack5,660,364bytes, registered checksums, test75/107=70.1%, criterion225/423=53.2%. Default remainsv3; no implicit selection of v8. See docs/handoff/START_HERE.md.

`python -m learnloop demo` is the single command that starts the teacher cabinet with
the trusted local ML model on `http://127.0.0.1:8000/`. It never trains, downloads,
contacts Ollama during startup, asks for keys or reads datasets.

## Delivery audit and decision

| Part | Where it comes from | Trust rule |
|---|---|---|
| Code, configs, prompts, schemas, manifests, docs | Git (`main` or a reviewed branch) | Git history |
| Default `local-ml-v3` (selected + Dummy), metadata, config, protocol, registry, Qwen pin | Separate team file `LearnLoop-local-ml-v3.zip` (4 665 009 bytes; built by `scripts/build_runtime_pack.py` into ignored `dist/`). The older v1-only pack (979 088 bytes) is still accepted | ZIP SHA-256/size and every member SHA-256 must equal one pack in `docs/handoff/runtime_model_manifest.json` |
| Python | CPython **3.12.0** exactly | `load_trusted` compares exact runtime versions |
| Packages | `requirements-dev.txt` pins | Installed into the project `.venv` |

Model files stay out of Git (repository rule). A Git LFS pointer, a personal folder of
an author or a web upload is never treated as the model. The pack is installed only from
a local file the operator passes on the command line (or `LEARNLOOP_RUNTIME_PACK`).

**Open for the final HW6 package (P12):** a GitHub "Download ZIP" of the repository does
not contain the model. The team must decide how graders receive the pack (for example a
release asset or a file next to `repo-13-team10.zip`) and keep the manifest as the trust
anchor. Until then the independent-launch gate needs the separately delivered pack.

## What the command does

1. Refuses on Windows (the migration lock uses `fcntl`; verified macOS arm64 only,
   Linux untested).
2. With `--runtime-pack PATH`: verifies the archive and every member, rejects unsafe or
   unexpected paths and symlinks, copies only missing files into `artifacts/`, merges a
   missing registry entry and refuses to overwrite any different existing file.
3. Loads the model through `load_trusted` (same checks as the API). On failure it names
   the reason: missing pack, exact-version differences (with the `uv python install
   3.12.0` fix) or integrity failure. Checks are never weakened.
4. Refuses the regular database (`data/local/reviews.sqlite3` or
   `LEARNLOOP_DATABASE_PATH`); default demo DB `data/local/demo/learnloop-demo.sqlite3`.
5. Checks that the port on 127.0.0.1 is free (clear message and `--port` hint).
6. Initializes/migrates the demo DB with the shared `ReviewStore` (backup + rollback on
   failure; newer unknown schema refused) and adds the synthetic example through
   `WorkflowStore.create_submission` with the same identity as the cabinet button, so it
   is never duplicated. Existing drafts and decisions are preserved.
7. Starts Uvicorn with `create_app(db_path=...)`, one worker, `127.0.0.1` only.

Options: `--port`, `--db`, `--model-id`, `--open` (opens the default browser),
`--check` (all preflight steps, including database preparation, without starting the
server; the port check is skipped because nothing is bound).

## Modes during the demo

- `local_ml`: real trusted model; scores without quotes (`unavailable_in_local_ml`).
- `llm` / `hybrid`: use `configs/provider.toml`. If no local Ollama is running, LLM ends
  in manual review and hybrid in an explicit `local_ml_fallback`. These are real
  provider failures, not a simulation. No controlled failure injection exists.

## Readiness signals

- `python -m learnloop doctor` reports `local_ml_model: ok | missing | runtime_mismatch |
  integrity` with the fix; the runtime check itself does not depend on the model.
- `GET /health` keeps `application_ready: false` and adds per-component `readiness`:
  storage, local ML model (and load error type), cabinet, Director view; LLM provider
  is `not_checked_by_health`; `final_evaluation` is a legacy false readiness flag, not a live reader of evaluation reports. The registered local-ML campaign has completed below its target; final release and LLM/hybrid evaluation are not certified. Use the committed campaign report for the measured result.

## Verification

`tests/test_demo.py` (pack verification, idempotency, tampering, unsafe paths, bad ZIP,
no overwrite, registry merge/conflict, model-status explanations, demo DB preservation,
missing model, busy port, unavailable storage, regular-DB refusal, newer schema, untrusted
pack, Windows). Clean-checkout launch: `reports/demo/verification.json`.
