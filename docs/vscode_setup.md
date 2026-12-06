# LearnLoop: VS Code setup

This stage checks Python tooling only. The product and ML model are not implemented yet.

## First-time setup

Use Python 3.12. Open the **LearnLoop folder itself** in VS Code.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

On Windows, activate with `.venv\Scripts\Activate.ps1` instead.

In the Command Palette, run **Python: Select Interpreter** and choose the project's
`.venv`. Then open a new integrated terminal.

```sh
python --version
python -c 'import sys; print(sys.executable)'
python -m pip --version
python scripts/check_environment.py
python -m pytest -q tests
```

The diagnostic should print `PASS`; the three environment tests should pass.

## Run from the editor

Open `scripts/check_environment.py`. Use **Python: Run Python File in Terminal**
from the Command Palette. Avoid the separate Code Runner extension's **Run Code**
button: it may select a different interpreter.

The workspace uses the standard Python environment handling
(`python.useEnvironmentsExtension: false`) and disables the Python extension's
preview terminal shell integration. With the preview handling, the editor sent
double-quoted paths containing spaces and sometimes tried to execute the `.venv`
directory. After applying these settings, reloading the window, and selecting
`.venv/bin/python`, the editor command ran successfully. These are workspace-only
settings; normal terminal activation and Python execution remain enabled.

The supplied Run and Debug configuration runs this existing diagnostic script.
The two `LearnLoop:` tasks run the diagnostic and the environment tests.
There is no app/server configuration until an app exists. Live Server is not needed.

The recommended extensions are Microsoft Python, Pylance and Python Debugger.
Check that they are enabled in the current VS Code profile.

On macOS, if `code` is missing from PATH, you may use **Shell Command: Install
'code' command in PATH**, then open a new terminal. This is optional; File → Open
Folder works without it. No global setting changes are required.

`environment_check.txt` is a local report and is excluded from Git because it
contains machine-specific paths. `.venv` and caches are also excluded.

## Prompt 01 package

After installing `requirements-dev.txt`, run:

```sh
python -m pip install --no-build-isolation --no-deps -e .
python -m learnloop doctor
python -m pytest -q
```

The original diagnostic remains useful for the editor setup. The package now also
has a local grading/manual-review FastAPI server; see the repository README for its real command.
The API works; the teacher website remains pending. Open `/docs` after launching
Uvicorn for interactive requests, and see `docs/api.md`. Prompt 02 now implements `prepare`; see README
for the archive parameter. Prompt 03 implements `python -m learnloop split` to create
or verify frozen grouped manifests. With the prepared pack present, run it from the
repository terminal with `.venv` active. Prompt 04 now implements `python -m learnloop train`; the default run already
exists locally. Use `python scripts/verify_baseline.py` to check the two completed
runs and new-text inference. The frozen test remains reserved for the final campaign.
