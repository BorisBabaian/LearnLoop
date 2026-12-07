import json
from types import SimpleNamespace
from test_contracts import request
from learnloop.data import auxiliary
from learnloop.data.prepared import sha256
from learnloop.domain.inputs import GradingTarget


def test_optional_group_map_preserves_default_and_excludes_held_out(tmp_path, monkeypatch):
    value = request().to_model_input()
    records = [{'row_ref': ref, 'table': 'submissions', 'status': 'retained',
                'normalized': {'course': course, 'submission_id': ref}}
               for ref, course in [('an_train', 'AN'), ('safe_aux', 'FN'), ('blocked_aux', 'FN')]]
    group_map = {'an_train': 'train-group', 'safe_aux': 'train-group', 'blocked_aux': 'held-group'}
    data = SimpleNamespace(records=records, source_hash='source-fixture', checksums={'fixture': 'checksum'},
                           by_ref={r['row_ref']: r for r in records}, subsets={'main_candidates': ['safe_aux', 'blocked_aux']})
    monkeypatch.setattr(auxiliary, 'load_prepared', lambda p: data)
    monkeypatch.setattr(auxiliary, 'connected_groups', lambda *args: group_map)
    monkeypatch.setattr(auxiliary, 'InputBuilder', lambda d: SimpleNamespace(build=lambda r: value))
    monkeypatch.setattr(auxiliary, 'build_target', lambda r: GradingTarget(submission_id=r['row_ref'],
        rubric_scores={c.criterion: 2 for c in value.rubric}, grade_band='Pass'))
    hashes = {}
    for name, entries in {'train.json': [{'row_ref': 'an_train', 'group_id': 'train-group'}],
                          'dev.json': [{'group_id': 'held-group'}], 'test.json': [], 'challenge.json': []}.items():
        blob = json.dumps(entries).encode()
        (tmp_path/name).write_bytes(blob)
        hashes[name] = sha256(blob)
    (tmp_path/'freeze.json').write_text(json.dumps({'request': {'source_hash': data.source_hash,
        'prepared_checksums': data.checksums}, 'manifest_sha256': hashes}))
    default_rows, default = auxiliary.load_auxiliary(tmp_path, tmp_path, ['FN'])
    grouped_rows, grouped = auxiliary.load_auxiliary(tmp_path, tmp_path, ['FN'], include_group_map=True)
    assert default_rows == grouped_rows and [r[1].submission_id for r in default_rows] == ['safe_aux']
    assert 'aux_group_by_submission' not in default
    assert grouped.pop('aux_group_by_submission') == {'safe_aux': 'train-group'}
    assert grouped == default
    assert default['excluded_linked_to_held_out_by_course'] == {'FN': 1}
