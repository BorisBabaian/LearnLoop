#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -x .venv/bin/python ]]; then
  if ! command -v uv >/dev/null 2>&1; then
    echo 'Install uv or CPython 3.12.0, then rerun this script.' >&2
    exit 2
  fi
  uv python install 3.12.0 --no-bin
  "$(uv python find 3.12.0)" -m venv .venv
fi
if [[ "$(.venv/bin/python -V)" != 'Python 3.12.0' ]]; then
  echo 'The trusted model needs CPython 3.12.0 exactly.' >&2
  exit 2
fi
if ! .venv/bin/python -c 'import learnloop,sklearn,fastapi' >/dev/null 2>&1; then
  .venv/bin/python -m pip install -r requirements-dev.txt
  .venv/bin/python -m pip install --no-build-isolation --no-deps -e .
fi
exec .venv/bin/python -m learnloop demo --runtime-pack LearnLoop-local-ml-v8.zip --model-id local-ml-v8 "$@"
