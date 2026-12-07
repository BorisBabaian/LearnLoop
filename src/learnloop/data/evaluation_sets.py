"""Label-blind campaign inputs and evaluator-only targets for registered datasets.

Datasets: ``dev`` (frozen split-v1 exports through the shared dev readers) and
``fixture`` (authored synthetic sets with a checksum manifest). The held-out test
set is refused here until a separately authorized final campaign (P8) adds it.
Inputs are strict ``GradingInput`` values; targets are read by a separate function
that inference code never calls.
"""
from __future__ import annotations

import json
from pathlib import Path

from learnloop.data.model_exports import dev_grading_input, load_dev_inputs, load_dev_targets
from learnloop.data.prepared import sha256
from learnloop.domain.contracts import GradingInput
from learnloop.domain.inputs import GradingTarget, InferenceRecord

DATASETS = ('dev', 'fixture')
TEST_REGISTRATION_SHA256 = {
    'a5955196b8df84c6a5860a4f70ee76642dc401f67ac3a197a38f370994697b6a',  # historical v1
    '8487ae68d845167d2a2edb5be03ed26e87a008cf38432b907efed03a2b473b43',  # explicitly authorized v8 follow-up
}
# Both authorized campaigns (historical v1 and v8 follow-up) are complete.
# New output directories must not reopen either registration.
CLOSED_TEST_REGISTRATION_SHA256 = frozenset(TEST_REGISTRATION_SHA256)
ROOT = Path(__file__).resolve().parents[3]
DEV_MANIFESTS = ROOT / 'data/manifests/split-v1'
DEV_LOCAL = ROOT / 'data/local/evaluation/split-v1'
PLACEHOLDER_REQUEST = 'campaign-input'


class EvaluationSetError(ValueError):
    pass


def load_registration(path: Path | None, manifest_dir: Path = DEV_MANIFESTS) -> dict:
    """The only door to the frozen test: a registration file whose hash is committed in code."""
    if path is None:
        raise EvaluationSetError('The frozen test set is closed. A final campaign needs the accepted freeze (P7) '
                                 'and an explicit team authorization (P8); no test inputs or targets were opened.')
    blob = Path(path).read_bytes()
    registration_hash = sha256(blob)
    if registration_hash not in TEST_REGISTRATION_SHA256:
        raise EvaluationSetError('Test registration is not one of the authorized, pre-registered campaigns.')
    if registration_hash in CLOSED_TEST_REGISTRATION_SHA256:
        raise EvaluationSetError('This test campaign is completed and closed. Read its committed reports; '
                                 'new output directories do not authorize a rerun. A new question needs '
                                 'separate authorization and registration. No test inputs or targets were opened.')
    registration = json.loads(blob)
    lock = json.loads((manifest_dir / 'freeze.json').read_bytes())
    if registration['test_manifest_sha256'] != lock['test_manifest_sha256']:
        raise EvaluationSetError('Registration does not match the frozen test manifest.')
    return registration


def _test_part(manifest_dir: Path) -> tuple[list[str], dict]:
    lock_bytes = (manifest_dir / 'freeze.json').read_bytes()
    lock = json.loads(lock_bytes)
    blob = (manifest_dir / 'test.json').read_bytes()
    if sha256(blob) != lock['test_manifest_sha256'] or sha256(blob) != lock['manifest_sha256']['test.json']:
        raise EvaluationSetError('Frozen test manifest checksum mismatch.')
    return [e['submission_id'] for e in json.loads(blob)], lock


def _read_test_export(local_dir: Path, lock: dict, name: str) -> bytes:
    path = local_dir / name
    if not path.is_file():
        raise EvaluationSetError(f'Test export {name} not found; restore it with the registered authorization.')
    blob = path.read_bytes()
    if sha256(blob) != lock['local_sha256'][name]:
        raise EvaluationSetError(f'Frozen test export {name} checksum mismatch.')
    return blob


def refuse_unregistered(dataset: str, registration: dict | None = None) -> None:
    if dataset == 'test' and registration is not None:
        return
    if dataset == 'test':
        raise EvaluationSetError('The frozen test set is closed. A final campaign needs the accepted freeze (P7) '
                                 'and an explicit team authorization (P8); no test inputs or targets were opened.')
    if dataset not in DATASETS:
        raise EvaluationSetError(f'Unknown dataset {dataset!r}; registered: {", ".join(DATASETS)}.')


def _fixture_manifest(directory: Path) -> tuple[dict, dict]:
    manifest_bytes = (directory / 'manifest.json').read_bytes()
    manifest = json.loads(manifest_bytes)
    if manifest.get('kind') != 'synthetic_fixture':
        raise EvaluationSetError('Fixture manifest must declare kind "synthetic_fixture".')
    ids = manifest.get('ids')
    if not isinstance(ids, list) or not ids or len(set(ids)) != len(ids):
        raise EvaluationSetError('Fixture manifest needs a non-empty list of unique ids.')
    return manifest, {'manifest.json': sha256(manifest_bytes)}


def _read_verified(directory: Path, manifest: dict, name: str) -> bytes:
    blob = (directory / name).read_bytes()
    if sha256(blob) != manifest['files'][name]:
        raise EvaluationSetError(f'Fixture {name} checksum differs from its manifest.')
    return blob


def _select(ids: list[str], selected: list[str] | None, limit: int | None) -> list[str]:
    if selected is not None:
        unknown = [i for i in selected if i not in set(ids)]
        if unknown or len(set(selected)) != len(selected):
            raise EvaluationSetError('Selected ids must be unique members of the dataset manifest.')
        ids = [i for i in ids if i in set(selected)]  # Manifest order, not the caller's order.
    if limit is not None:
        if limit < 1:
            raise EvaluationSetError('--limit must be positive.')
        ids = ids[:limit]
    return ids


def describe(dataset: str, *, fixture_dir: Path | None = None, selected: list[str] | None = None,
             limit: int | None = None, manifest_dir: Path = DEV_MANIFESTS, registration: dict | None = None) -> dict:
    """Dry-run view: membership and manifest hashes only; reads no inputs or targets."""
    refuse_unregistered(dataset, registration)
    if dataset == 'test':
        if selected is not None or limit is not None:
            raise EvaluationSetError('The registered test campaign uses all frozen test works; no subset.')
        ids, lock = _test_part(manifest_dir)
        if len(ids) != registration['N']:
            raise EvaluationSetError('Test size differs from the registration.')
        return {'dataset': 'test', 'name': registration['dataset'], 'available': len(ids), 'ids': ids,
                'manifest_hashes': {'test.json': lock['test_manifest_sha256']},
                'expected_input_hashes': {'test.inputs.jsonl': lock['local_sha256']['test.inputs.jsonl']},
                'selection': {'ids_file_used': False, 'limit': None, 'order': 'manifest order (all works)'}}
    if dataset == 'fixture':
        manifest, hashes = _fixture_manifest(Path(fixture_dir))
        ids, files = manifest['ids'], manifest['files']
        name = manifest.get('name', Path(fixture_dir).name)
    else:
        lock_bytes = (manifest_dir / 'freeze.json').read_bytes()
        lock = json.loads(lock_bytes)
        blob = (manifest_dir / 'dev.json').read_bytes()
        if sha256(blob) != lock['manifest_sha256']['dev.json']:
            raise EvaluationSetError('Frozen dev manifest checksum mismatch.')
        ids = [entry['submission_id'] for entry in json.loads(blob)]
        hashes = {'freeze.json': sha256(lock_bytes), 'dev.json': sha256(blob)}
        files = {'dev.inputs.jsonl': lock['local_sha256']['dev.inputs.jsonl']}
        name = f"{lock['request']['config']['version']}/dev"
    chosen = _select(ids, selected, limit)
    return {'dataset': dataset, 'name': name, 'available': len(ids), 'ids': chosen,
            'manifest_hashes': hashes, 'expected_input_hashes': files, 'selection': {
                'ids_file_used': selected is not None, 'limit': limit, 'order': 'manifest order'}}


def load_inputs(dataset: str, ids: list[str], *, fixture_dir: Path | None = None,
                manifest_dir: Path = DEV_MANIFESTS, local_dir: Path = DEV_LOCAL,
                registration: dict | None = None) -> dict[str, GradingInput]:
    """Model inputs only. Never opens a target file."""
    refuse_unregistered(dataset, registration)
    if dataset == 'test':
        manifest_ids, lock = _test_part(manifest_dir)
        rows = [InferenceRecord.model_validate_json(line)
                for line in _read_test_export(local_dir, lock, 'test.inputs.jsonl').splitlines()]
        table = {r.submission_id: dev_grading_input(r, PLACEHOLDER_REQUEST) for r in rows}
        if len(table) != len(rows) or set(table) != set(manifest_ids):
            raise EvaluationSetError('Test input membership mismatch.')
    elif dataset == 'fixture':
        directory = Path(fixture_dir)
        manifest, _ = _fixture_manifest(directory)
        rows = [GradingInput.model_validate_json(line) for line in _read_verified(directory, manifest, 'inputs.jsonl').splitlines()]
        table = {row.submission_id: row for row in rows}
        if len(table) != len(rows) or set(table) != set(manifest['ids']):
            raise EvaluationSetError('Fixture input membership differs from its manifest.')
    else:
        if not (local_dir / 'dev.inputs.jsonl').is_file():
            raise EvaluationSetError(f'Dev input export not found in {local_dir}. Recreate it from the source archive with '
                                     '`python -m learnloop prepare` and `python -m learnloop split` (verifies the frozen hashes).')
        records, _, _ = load_dev_inputs(manifest_dir, local_dir)
        table = {sid: dev_grading_input(records[sid], PLACEHOLDER_REQUEST) for sid in ids if sid in records}
    missing = [sid for sid in ids if sid not in table]
    if missing:
        raise EvaluationSetError(f'{len(missing)} selected ids have no input record.')
    return {sid: table[sid] for sid in ids}


def load_targets(dataset: str, ids: list[str], *, fixture_dir: Path | None = None,
                 manifest_dir: Path = DEV_MANIFESTS, local_dir: Path = DEV_LOCAL,
                 registration: dict | None = None) -> tuple[dict[str, GradingTarget], dict]:
    """Evaluator-only. Call strictly after every prediction is recorded."""
    refuse_unregistered(dataset, registration)
    if dataset == 'test':
        manifest_ids, lock = _test_part(manifest_dir)
        blob = _read_test_export(local_dir, lock, 'test.targets.jsonl')
        rows = [GradingTarget.model_validate_json(line) for line in blob.splitlines()]
        table = {row.submission_id: row for row in rows}
        if len(table) != len(rows) or set(table) != set(manifest_ids):
            raise EvaluationSetError('Test target membership mismatch.')
        hashes = {'test.targets.jsonl': sha256(blob), 'test.json': lock['test_manifest_sha256']}
    elif dataset == 'fixture':
        directory = Path(fixture_dir)
        manifest, hashes = _fixture_manifest(directory)
        blob = _read_verified(directory, manifest, 'targets.jsonl')
        rows = [GradingTarget.model_validate_json(line) for line in blob.splitlines()]
        table = {row.submission_id: row for row in rows}
        if len(table) != len(rows) or set(table) != set(manifest['ids']):
            raise EvaluationSetError('Fixture target membership differs from its manifest.')
        hashes = hashes | {'targets.jsonl': sha256(blob)}
    else:
        table, hashes = load_dev_targets(manifest_dir, local_dir)
    missing = [sid for sid in ids if sid not in table]
    if missing:
        raise EvaluationSetError(f'{len(missing)} selected ids have no target.')
    return {sid: table[sid] for sid in ids}, hashes
