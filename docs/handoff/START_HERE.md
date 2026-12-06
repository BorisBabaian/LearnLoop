# Team handoff — 6 December 2026

Current code branch: `main` in
https://github.com/BorisBabaian/LearnLoop . This is a development handoff, not the
final HW6 submission. Yana explicitly requested publication to `main`; existing remote commits must be preserved.

## Start without the dataset or Ollama

1. Clone `main` (or fetch it in your existing clean checkout):

   `git clone --branch main https://github.com/BorisBabaian/LearnLoop.git`

2. Ask the team for `LearnLoop-local-ml-v3.zip` (about 4.7 MB; the default model local-ml-v3,
   test 65/107 = 60.7%). Its SHA-256 and every
   file's SHA-256 are in `runtime_model_manifest.json`; the demo command verifies them.

3. Create `.venv` on **CPython 3.12.0 exactly** — the trusted model rejects any other
   patch release (3.12.6 was rejected on a teammate's Mac). With `uv`, PATH unchanged:

   `uv python install 3.12.0 --no-bin`

   `"$(uv python find 3.12.0)" -m venv .venv && source .venv/bin/activate`

   `python -m pip install -r requirements-dev.txt`

   `python -m pip install --no-build-isolation --no-deps -e .`

4. `python -m learnloop demo --runtime-pack /path/to/LearnLoop-local-ml-v3.zip --open`

   It installs only missing files into the ignored `artifacts/` folder, verifies the
   model, uses a separate demo database and opens http://127.0.0.1:8000/. The catalog
   already contains the synthetic example; select **local_ml**. Later runs:
   `python -m learnloop demo`. No keys, dataset, Ollama or training are needed.

A bare clone without the pack still opens the cabinet and manual review; it cannot
provide local ML scores. Do not remove the exact-version checks to hide a mismatch.
Verified on macOS arm64 only; Linux untested; Windows unsupported (fcntl lock).
`python -m learnloop evaluate` is not implemented yet. See `docs/demo.md`.

## Documents and ownership

Read `Project_Status.docx`, then `Remaining_Work_Prompts.docx`. Source authority:
current user request > repository rules > applicable assignment sources. Read
`docs/project_state.md`, `docs/requirements.md`, `docs/architecture.md` and the
frontend/storage guides before editing. The frozen held-out test is still unopened
for scoring. The permission to publish this handoff is not permission to evaluate it.

Work in a separate `codex/<task>` branch. This publication was explicitly authorized
by Yana on 6 December 2026; it supersedes the earlier prohibition for this handoff.
Future publication/test campaigns must follow the team's current instructions.

No new user study, cost savings or 66% test achievement is claimed. The Director UI,
portable demo/release, final evaluator/campaign, evidence audit, economics and Demo Day
slides/video remain. The prompt pack assigns each remaining block and its acceptance.
