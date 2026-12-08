#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Resolve the explicitly supplied pack without silently substituting another file.
runtime_pack="${LEARNLOOP_RUNTIME_PACK:-LearnLoop-local-ml-v8.zip}"
if [[ -z "${LEARNLOOP_RUNTIME_PACK:-}" && ! -f "$runtime_pack" && -f dist/LearnLoop-local-ml-v8.zip ]]; then
  runtime_pack=dist/LearnLoop-local-ml-v8.zip
fi
if [[ ! -f "$runtime_pack" ]]; then
  echo 'DEMO NOT STARTED: the separately supplied LearnLoop-local-ml-v8.zip is missing.' >&2
  echo 'Place the verified ZIP in the repository root, or set LEARNLOOP_RUNTIME_PACK to its path.' >&2
  echo 'GitHub Download ZIP contains source code, not trained weights. See README.md.' >&2
  exit 2
fi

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
exec .venv/bin/python -m learnloop demo --runtime-pack "$runtime_pack" --model-id local-ml-v8 "$@"
