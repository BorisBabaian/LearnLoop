# Team handoff — 6 December 2026

Current code branch: `main` in
https://github.com/BorisBabaian/LearnLoop . This is a development handoff, not the
final HW6 submission. Yana explicitly requested publication to `main`; existing remote commits must be preserved.

## Start without the dataset or Ollama

1. Clone the handoff branch (or fetch it in your existing clean checkout):

   `git clone --branch main https://github.com/BorisBabaian/LearnLoop.git`

2. Use CPython 3.12.0 for the supplied trained artifact; create/activate `.venv`.
   Install `requirements-dev.txt`, then editable install:

   `python -m pip install -r requirements-dev.txt`

   `python -m pip install --no-build-isolation --no-deps -e .`

3. Ask Yana for the separate `LearnLoop-local-ml-v1.zip` runtime pack. SHA-256 and
   contents: `runtime_model_manifest.json`. Copy its files into the matching ignored
   `artifacts/` directories in this checkout only if they do not already exist. Do
   not overwrite another model registry. The original source/archive and any SQLite
   records are not needed for this UI workflow. Use only a trusted team-delivered pack.

4. `python -m learnloop doctor`

   `python -c "from learnloop.models.artifacts import load_trusted; load_trusted('local-ml-v1'); print('Model verified')"`

5. `python -m uvicorn learnloop.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1`

6. Open http://127.0.0.1:8000/ and use **Add learning example / Добавить учебный пример**.
   Select **local_ml**. No keys, dataset, Ollama or training are needed.

A bare clone without the separate model pack still opens the cabinet and manual
review; it cannot provide local ML scores. Do not describe that as a fully bundled,
independently verified HW6 release. The artifact loader deliberately requires exact
runtime versions; don't remove checks to hide a mismatch. A portable release is a
remaining task. `python -m learnloop demo` and `evaluate` are not implemented yet.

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
