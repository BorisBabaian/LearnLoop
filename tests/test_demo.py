"""Runtime-pack installation and demo preflight on synthetic fixtures (no real model needed)."""
import hashlib
import json
from pathlib import Path
import pickle
import socket
import zipfile

import pytest

from learnloop import demo
from learnloop.cli import main
from learnloop.runtime_pack import PackError, install_runtime_pack, model_status

FILES = {'artifacts/local_ml/m1/model.pkl': b'fixture-model-bytes',
         'artifacts/local_ml/registry.json': b'{"m1": {"metadata_sha256": "abc"}}\n'}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def make_pack(tmp_path, files=FILES, manifest_files=None):
    pack = tmp_path / 'pack.zip'
    with zipfile.ZipFile(pack, 'w') as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    blob = pack.read_bytes()
    manifest = {'packs': [{'sha256': digest(blob), 'bytes': len(blob),
                'files': manifest_files or {n: {'sha256': digest(d), 'bytes': len(d)} for n, d in files.items()}}]}
    path = tmp_path / 'manifest.json'
    path.write_text(json.dumps(manifest))
    root = tmp_path / 'checkout'; root.mkdir()
    return pack, path, root


def test_install_is_verified_and_idempotent(tmp_path):
    pack, manifest, root = make_pack(tmp_path)
    first = install_runtime_pack(pack, root, manifest)
    assert sorted(first['installed']) == sorted(FILES) and not first['merged']
    assert all((root / n).read_bytes() == d for n, d in FILES.items())
    again = install_runtime_pack(pack, root, manifest)
    assert again['installed'] == [] and sorted(again['unchanged']) == sorted(FILES)


def test_untrusted_archive_checksum_rejected_before_writing(tmp_path):
    pack, manifest, root = make_pack(tmp_path)
    with zipfile.ZipFile(pack, 'a') as archive:
        archive.writestr('artifacts/extra.txt', b'x')
    with pytest.raises(PackError, match='checksum differs'):
        install_runtime_pack(pack, root, manifest)
    assert not any(root.iterdir())


def test_member_checksum_and_unsafe_paths_rejected(tmp_path):
    bad = {n: {'sha256': '0' * 64, 'bytes': 1} for n in FILES}
    pack, manifest, root = make_pack(tmp_path, manifest_files=bad)
    with pytest.raises(PackError, match='Checksum mismatch'):
        install_runtime_pack(pack, root, manifest)
    other = tmp_path / 'unsafe'; other.mkdir()
    pack, manifest, root = make_pack(other, files={'artifacts/../evil.py': b'print(1)'})
    with pytest.raises(PackError, match='Unsafe path'):
        install_runtime_pack(pack, root, manifest)
    assert not (other / 'evil.py').exists()
    with pytest.raises(PackError, match='not a readable ZIP'):
        broken = tmp_path / 'broken.zip'; broken.write_bytes(b'not a zip')
        manifest_data = json.loads(manifest.read_text())
        manifest_data['packs'][0] |= {'sha256': digest(b'not a zip'), 'bytes': 9}
        manifest.write_text(json.dumps(manifest_data))
        install_runtime_pack(broken, root, manifest)


def test_existing_different_file_is_never_overwritten(tmp_path):
    pack, manifest, root = make_pack(tmp_path)
    target = root / 'artifacts/local_ml/m1/model.pkl'
    target.parent.mkdir(parents=True); target.write_bytes(b'someone else\'s model')
    with pytest.raises(PackError, match='not overwritten'):
        install_runtime_pack(pack, root, manifest)
    assert target.read_bytes() == b'someone else\'s model'
    assert not (root / 'artifacts/local_ml/registry.json').exists()  # Nothing written after a conflict.


def test_registry_entries_are_merged_never_changed(tmp_path):
    pack, manifest, root = make_pack(tmp_path)
    registry = root / 'artifacts/local_ml/registry.json'
    registry.parent.mkdir(parents=True); registry.write_text('{"other": {"metadata_sha256": "def"}}')
    report = install_runtime_pack(pack, root, manifest)
    assert report['merged'] == ['artifacts/local_ml/registry.json']
    assert json.loads(registry.read_text()) == {'m1': {'metadata_sha256': 'abc'}, 'other': {'metadata_sha256': 'def'}}
    registry.write_text('{"m1": {"metadata_sha256": "changed"}}')
    (root / 'artifacts/local_ml/m1/model.pkl').unlink()
    with pytest.raises(PackError, match='different entry'):
        install_runtime_pack(pack, root, manifest)
    assert json.loads(registry.read_text()) == {'m1': {'metadata_sha256': 'changed'}}


def test_model_status_explains_missing_and_runtime_mismatch(tmp_path):
    missing = model_status('m1', trusted_root=tmp_path)
    assert missing['ready'] is False and missing['reason'] == 'missing' and '--runtime-pack' in missing['message']
    from learnloop.models.artifacts import runtime_versions
    folder = tmp_path / 'm1'; folder.mkdir()
    metadata = json.dumps({'runtime_versions': runtime_versions() | {'python': '3.12.0-fixture'},
                           'model_sha256': {'selected': digest(pickle.dumps(None))}}).encode()
    (folder / 'metadata.json').write_bytes(metadata)
    (tmp_path / 'registry.json').write_text(json.dumps({'m1': {'metadata_sha256': digest(metadata)}}))
    mismatch = model_status('m1', trusted_root=tmp_path)
    assert mismatch['reason'] == 'runtime_mismatch'
    assert mismatch['differences']['python']['required'] == '3.12.0-fixture'
    assert 'uv python install 3.12.0' in mismatch['message']


@pytest.fixture
def ready(monkeypatch):
    monkeypatch.setattr(demo, 'model_status', lambda run_id: {'ready': True, 'reason': None, 'message': 'fixture model ok'})


def test_demo_check_creates_separate_db_and_preserves_records_on_rerun(tmp_path, ready, capsys):
    db = tmp_path / 'demo.sqlite3'
    assert main(['demo', '--check', '--db', str(db)]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])['submissions'] == 1
    from learnloop.reviews import ReviewStore
    from learnloop.workflow_store import WorkflowStore
    from learnloop.domain.workflow import SubmissionCreate
    from test_contracts import request
    WorkflowStore(ReviewStore(db)).create_submission(SubmissionCreate(input=request(), data_version='kept-by-rerun'))
    assert main(['demo', '--check', '--db', str(db)]) == 0
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])['submissions'] == 2  # Not reset, no duplicate.


def test_demo_refuses_missing_model_busy_port_storage_and_user_db(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(demo, 'model_status', lambda run_id: {'ready': False, 'reason': 'missing', 'message': 'install the pack'})
    assert main(['demo', '--check', '--db', str(tmp_path / 'a.sqlite3')]) == 2
    assert 'DEMO NOT STARTED: install the pack' in capsys.readouterr().err
    monkeypatch.setattr(demo, 'model_status', lambda run_id: {'ready': True, 'reason': None, 'message': 'ok'})
    with socket.socket() as busy:
        busy.bind(('127.0.0.1', 0)); busy.listen(1)
        assert main(['demo', '--port', str(busy.getsockname()[1]), '--db', str(tmp_path / 'b.sqlite3')]) == 2
    assert 'already in use' in capsys.readouterr().err
    blocker = tmp_path / 'file'; blocker.write_text('x')
    assert main(['demo', '--check', '--db', str(blocker / 'c.sqlite3')]) == 2
    assert 'unavailable' in capsys.readouterr().err
    assert main(['demo', '--check', '--db', str(demo.USER_DB)]) == 2
    assert 'regular review database' in capsys.readouterr().err
    newer = tmp_path / 'newer.sqlite3'
    import sqlite3
    with sqlite3.connect(newer) as db: db.execute('PRAGMA user_version=99')
    assert main(['demo', '--check', '--db', str(newer)]) == 2
    assert 'could not be migrated' in capsys.readouterr().err


def test_demo_rejects_untrusted_pack_and_unsupported_windows(tmp_path, ready, monkeypatch, capsys):
    fake = tmp_path / 'LearnLoop-local-ml-v1.zip'; fake.write_bytes(b'not the team pack')
    assert main(['demo', '--check', '--runtime-pack', str(fake), '--db', str(tmp_path / 'd.sqlite3')]) == 2
    assert 'runtime pack rejected' in capsys.readouterr().err
    monkeypatch.setattr(demo.os, 'name', 'nt')
    assert main(['demo', '--check', '--db', str(tmp_path / 'e.sqlite3')]) == 2
    assert 'Windows is not supported' in capsys.readouterr().err


def test_committed_manifest_accepts_team_packs_and_defaults_to_v3():
    from learnloop.runtime_pack import load_manifest
    from learnloop.models.artifacts import DEFAULT_MODEL_ID
    manifest = load_manifest()
    names = {p['filename']: p['models'] for p in manifest['packs']}
    assert names == {'LearnLoop-local-ml-v1.zip': ['local-ml-v1'], 'LearnLoop-local-ml-v3.zip': ['local-ml-v3'],
                     'LearnLoop-local-ml-v8.zip': ['local-ml-v8']}
    assert manifest['default_model'] == DEFAULT_MODEL_ID == 'local-ml-v3'
