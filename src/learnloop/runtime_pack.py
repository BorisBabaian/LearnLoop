"""Install the separately delivered trusted runtime pack and explain model readiness.

Trust rule: a pack is accepted only when its SHA-256 and size, and every member's
SHA-256, equal the manifest committed in this repository. Nothing is downloaded,
nothing existing is overwritten, and the strict runtime/checksum checks of
``load_trusted`` are never relaxed. Model files are never uploaded through the web.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / 'docs/handoff/runtime_model_manifest.json'
REGISTRY = 'artifacts/local_ml/registry.json'
PYTHON_FIX = ('Install the exact interpreter without changing PATH and recreate .venv:\n'
              '  uv python install 3.12.0 --no-bin\n'
              '  "$(uv python find 3.12.0)" -m venv .venv  (then reinstall requirements)')


class PackError(Exception):
    """A user-facing reason; never contains file contents."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_manifest(path: Path = MANIFEST) -> dict:
    manifest = json.loads(path.read_text())
    packs = manifest.get('packs')
    if not isinstance(packs, list) or not packs or any(not isinstance(p.get('files'), dict) or not p['files'] for p in packs):
        raise PackError('Runtime manifest has no packs with per-file checksums.')
    return manifest


def _member_path(name: str) -> PurePosixPath:
    path = PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name or not path.parts or path.parts[0] != 'artifacts':
        raise PackError(f'Unsafe path in runtime pack: {name!r}')
    return path


def _write_atomic(destination: Path, data: bytes) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + '.installing')
    temporary.unlink(missing_ok=True)
    with open(temporary, 'xb') as handle:
        handle.write(data)
    os.replace(temporary, destination)  # Readers never see a partially written model.


def install_runtime_pack(pack: Path, root: Path = ROOT, manifest_path: Path = MANIFEST) -> dict:
    """Verify then copy missing files. Returns {'installed': [...], 'unchanged': [...], 'merged': [...]}."""
    manifest = load_manifest(manifest_path)
    if not pack.is_file():
        raise PackError(f'Runtime pack not found: {pack}')
    blob = pack.read_bytes()
    digest = sha256(blob)
    entry = next((p for p in manifest['packs'] if p['sha256'] == digest and p['bytes'] == len(blob)), None)
    if entry is None:
        raise PackError('Runtime pack checksum differs from every pack in docs/handoff/runtime_model_manifest.json; '
                        'refusing an untrusted archive.')
    expected = entry['files']
    try:
        archive = zipfile.ZipFile(pack)
    except zipfile.BadZipFile:
        raise PackError('Runtime pack is not a readable ZIP archive.') from None
    with archive:
        members = [info for info in archive.infolist() if not info.is_dir()]
        names = [info.filename for info in members]
        if sorted(names) != sorted(expected) or len(set(names)) != len(names):
            raise PackError('Runtime pack contents differ from the manifest.')
        contents = {}
        for info in members:
            _member_path(info.filename)
            if stat.S_ISLNK(info.external_attr >> 16):
                raise PackError(f'Symlink in runtime pack: {info.filename!r}')
            data = archive.read(info)
            if sha256(data) != expected[info.filename]['sha256']:
                raise PackError(f'Checksum mismatch for {info.filename}.')
            contents[info.filename] = data
    report = {'installed': [], 'unchanged': [], 'merged': []}
    plan = []
    for name, data in sorted(contents.items()):
        destination = root / name
        if destination.is_symlink():
            raise PackError(f'Refusing to write through a symlink: {name}')
        if not destination.exists():
            plan.append((name, destination, data)); continue
        current = destination.read_bytes()
        if current == data:
            report['unchanged'].append(name)
        elif name == REGISTRY:
            plan.append((name, destination, _merged_registry(current, data)))
        else:
            raise PackError(f'{name} already exists with different content; it was not overwritten. '
                            'Resolve it with the team before installing this pack.')
    for name, destination, data in plan:  # Write only after every conflict check passed.
        report['merged' if destination.exists() else 'installed'].append(name)
        _write_atomic(destination, data)
    return report


def _merged_registry(current: bytes, delivered: bytes) -> bytes:
    """Add missing trusted entries; never change an existing entry."""
    existing, incoming = json.loads(current), json.loads(delivered)
    for run_id, entry in incoming.items():
        if run_id in existing and existing[run_id] != entry:
            raise PackError(f'Existing model registry has a different entry for {run_id}; it was not changed.')
        existing.setdefault(run_id, entry)
    return (json.dumps(existing, indent=2, sort_keys=True) + '\n').encode()


def model_status(run_id: str | None = None, trusted_root: Path | None = None) -> dict:
    """Load the trusted artifact exactly as the API does and explain any failure."""
    from learnloop.models.artifacts import DEFAULT_MODEL_ID, DEFAULT_ROOT, load_trusted, runtime_versions
    run_id = run_id or DEFAULT_MODEL_ID
    root = trusted_root or DEFAULT_ROOT
    folder = root / run_id
    if not (root / 'registry.json').exists() or not (folder / 'metadata.json').exists():
        return {'ready': False, 'reason': 'missing',
                'message': f'Trusted model {run_id} is not installed. Obtain the current runtime pack (see docs/handoff/runtime_model_manifest.json) from the team '
                           'and run: python -m learnloop demo --runtime-pack <path to zip>'}
    try:
        load_trusted(run_id, trusted_root=root)
        return {'ready': True, 'reason': None, 'message': f'Trusted model {run_id} verified.'}
    except (ValueError, KeyError, OSError) as exc:
        if 'runtime versions' in str(exc):
            try:
                required = json.loads((folder / 'metadata.json').read_text())['runtime_versions']
            except (OSError, ValueError, KeyError):
                required = {}
            current = runtime_versions()
            diff = {k: {'required': v, 'installed': current.get(k)} for k, v in required.items() if current.get(k) != v}
            hint = PYTHON_FIX if 'python' in diff else 'Reinstall the pinned requirements in the project .venv.'
            return {'ready': False, 'reason': 'runtime_mismatch', 'differences': diff,
                    'message': 'The model requires exact runtime versions: ' +
                               ', '.join(f"{k} {d['required']} (installed {d['installed']})" for k, d in diff.items()) +
                               '.\n' + hint}
        return {'ready': False, 'reason': 'integrity',
                'message': f'Trusted model {run_id} failed its integrity check ({exc}). Reinstall the team pack; '
                           'do not replace files by hand.'}
