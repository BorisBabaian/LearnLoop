"""Build a deterministic runtime pack from verified local artifacts and register it in the manifest.

Usage: python scripts/build_runtime_pack.py LearnLoop-local-ml-v2 local-ml-v1 local-ml-v2
Writes dist/<name>.zip (git-ignored) and appends its checksums to
docs/handoff/runtime_model_manifest.json. Each model must pass load_trusted first.
Never includes essays, labels, databases, Ollama or LLM weights.
"""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

from learnloop.models.artifacts import DEFAULT_ROOT, load_trusted

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'docs/handoff/runtime_model_manifest.json'
MODEL_FILES = ('selected.pkl', 'dummy.pkl', 'metadata.json', 'config.toml', 'training_protocol.md')
EXTRA = ('artifacts/ollama/qwen2.5-7b-q4km.pin.json',)


def main(name, *models):
    if not models:
        raise SystemExit('Name at least one model id.')
    registry = json.loads((DEFAULT_ROOT / 'registry.json').read_text())
    for model in models:
        load_trusted(model)  # Integrity + exact runtime versions before packaging.
    files = {}
    for model in models:
        for item in MODEL_FILES:
            files[f'artifacts/local_ml/{model}/{item}'] = (DEFAULT_ROOT / model / item).read_bytes()
    files['artifacts/local_ml/registry.json'] = (json.dumps({m: registry[m] for m in sorted(models)}, indent=2, sort_keys=True) + '\n').encode()
    for extra in EXTRA:
        files[extra] = (ROOT / extra).read_bytes()
    out = ROOT / 'dist' / f'{name}.zip'
    out.parent.mkdir(exist_ok=True)
    if out.exists():
        raise SystemExit(f'{out} exists; never overwritten.')
    with zipfile.ZipFile(out, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(files):
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, files[path])
    blob = out.read_bytes()
    entry = {'filename': out.name, 'sha256': hashlib.sha256(blob).hexdigest(), 'bytes': len(blob), 'models': list(models),
             'files': {p: {'sha256': hashlib.sha256(d).hexdigest(), 'bytes': len(d)} for p, d in sorted(files.items())}}
    manifest = json.loads(MANIFEST.read_text())
    if any(p['filename'] == entry['filename'] for p in manifest['packs']):
        raise SystemExit('Manifest already lists this pack name.')
    manifest['packs'].append(entry)
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({k: entry[k] for k in ('filename', 'sha256', 'bytes', 'models')}, indent=2))


if __name__ == '__main__':
    main(*sys.argv[1:])
