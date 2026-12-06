"""Run the project-local Ollama CLI; no automatic installation or model pull."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION = '0.40.21'


def main():
    binary = ROOT / 'artifacts' / 'ollama' / 'runtime' / VERSION / 'ollama'
    if not binary.is_file():
        print('Project-local Ollama is not installed. See docs/providers.md.',file=sys.stderr)
        return 2
    environment = os.environ.copy()
    environment.update(OLLAMA_HOST='127.0.0.1:11434',
        OLLAMA_MODELS=str(ROOT/'artifacts'/'ollama'/'models'),
        OLLAMA_NO_CLOUD='1',OLLAMA_NUM_PARALLEL='1',OLLAMA_MAX_LOADED_MODELS='1')
    os.execve(str(binary),[str(binary),*(sys.argv[1:] or ['--help'])],environment)


if __name__ == '__main__':
    raise SystemExit(main())
