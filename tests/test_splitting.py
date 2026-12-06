from copy import deepcopy
from dataclasses import replace
import json
import shutil

import pytest
from pydantic import ValidationError

from test_data import pack, write_pack  # Reuse the canonical synthetic ZIP fixture.
from learnloop.data import prepare_archive
from learnloop.data.grouping import assert_disjoint, connected_groups, text_group
from learnloop.data.prepared import InputBuilder, load_prepared
from learnloop.data.splitting import SplitConfig, build_split, file_hashes, freeze_split, split_components, verify_frozen
from learnloop.domain.inputs import GradingInput, InferenceRecord


@pytest.fixture
def prepared(tmp_path, pack):
    pack['assignments'][0]['title'] = 'Synthetic assignment'
    for row in pack['rubrics']:
        row['criterion_name'] = row['criterion'].title()
        row['band_label'] = 'Synthetic rubric level'
    base = pack['submissions'][0]
    pack['submissions'] = [base | {'submission_id': f'S{i:02}', 'student_id': f'U{i//2:02}', 'text': f'Complete independent source text {i}.'} for i in range(20)]
    # One independent challenge and one connected through an excluded bridge.
    pack['submissions'] += [
        base | {'submission_id': 'C1', 'student_id': 'UC1', 'text': 'Separate challenge', 'sample_part': 'appeal_extra'},
        base | {'submission_id': 'C2', 'student_id': 'UC2', 'text': 'Shared bridge text', 'sample_part': 'appeal_extra'},
        base | {'submission_id': 'X', 'student_id': 'U00', 'text': 'Shared bridge text', 'rubric_scores': '', 'grade_band': '', 'instructor_id': '', 'feedback_at': ''},
    ]
    archive = write_pack(tmp_path / 'fixture.zip', pack)
    result = prepare_archive(archive, tmp_path / 'prepared', tmp_path / 'reports')
    path = tmp_path / 'prepared' / result.metadata['sha256'] / 'data-audit-1'
    return path


def graph_row(ref, student, text):
    return {'row_ref': ref, 'normalized': {'student_id': student, 'text': text}}


def test_transitive_student_and_full_text_components():
    rows = [graph_row('1', 'A', 'first'), graph_row('2', 'A', 'same   whole\ntext'),
            graph_row('3', 'B', 'same whole text'), graph_row('4', 'B', 'different'),
            graph_row('5', 'C', 'same phrase; unique work one'), graph_row('6', 'D', 'same phrase; unique work two')]
    groups = connected_groups(rows, 'source')
    assert len({groups[x] for x in ('1', '2', '3', '4')}) == 1
    assert groups['5'] != groups['6']
    assert groups == connected_groups(list(reversed(rows)), 'source')
    assert text_group(' TEXT\nwith\tspaces ') == text_group('TEXT with spaces')
    assert text_group('TEXT') != text_group('text')


@pytest.mark.parametrize('field', ['submission_id', 'student_id', 'text_hash', 'text_group', 'group_id'])
def test_any_leakage_key_overlap_fails(field):
    a = {k: k + '-a' for k in ('submission_id', 'student_id', 'text_hash', 'text_group', 'group_id')}
    b = {k: k + '-b' for k in a}
    b[field] = a[field]
    with pytest.raises(ValueError, match=field):
        assert_disjoint({'train': [a], 'test': [b]})


def test_sequential_group_fractions_and_minimum():
    allocation = split_components([str(x) for x in range(100)], 1729)
    assert {k: len(v) for k, v in allocation.items()} == {'train': 60, 'dev': 20, 'test': 20}
    assert allocation == split_components([str(x) for x in reversed(range(100))], 1729)
    with pytest.raises(ValueError):
        split_components(['a', 'b'], 1729)


@pytest.mark.parametrize('field', ['rubric_scores', 'grade_band', 'feedback_text', 'student_id', 'instructor_id', 'appeal_flag', 'grading_minutes', 'days_to_feedback'])
def test_grading_input_rejects_forbidden_fields(prepared, field):
    data = load_prepared(prepared)
    row = data.by_ref[data.subsets['main_candidates'][0]]
    value = InputBuilder(data).build(row).model_dump()
    value[field] = 'forbidden'
    with pytest.raises(ValidationError):
        GradingInput.model_validate(value)


@pytest.mark.parametrize('where', ['assignment', 'criterion', 'level'])
def test_nested_target_injection_fails(prepared, where):
    data = load_prepared(prepared)
    value = InputBuilder(data).build(data.by_ref[data.subsets['main_candidates'][0]]).model_dump()
    target = value['assignment'] if where == 'assignment' else value['rubric'][0] if where == 'criterion' else value['rubric'][0]['levels'][0]
    target['rubric_scores'] = {'position': 4}
    with pytest.raises(ValidationError):
        GradingInput.model_validate(value)


def test_builder_is_independent_of_label_values(prepared):
    data = load_prepared(prepared)
    row = deepcopy(data.by_ref[data.subsets['main_candidates'][0]])
    builder = InputBuilder(data)
    before = builder.build(row)
    row['normalized'].update(rubric_scores={'position': 1}, grade_band='Not yet', feedback_text='A secret target', instructor_id='new-id')
    assert builder.build(row) == before


def test_full_split_demo_support_and_challenge_bridge(prepared):
    data = load_prepared(prepared)
    manifests, local, report = build_split(data, SplitConfig())
    parts = {p: json.loads(manifests[p + '.json']) for p in ('train', 'dev', 'test', 'challenge')}
    assert_disjoint(parts)
    assert sum(len(parts[p]) for p in ('train', 'dev', 'test')) == 20
    assert [r['submission_id'] for r in parts['challenge']] == ['C1']
    screening = {r['submission_id']: r for r in json.loads(manifests['challenge_screening.json'])}
    assert 'overlap:group_id' in screening['C2']['reasons']
    dev_ids = {r['submission_id'] for r in parts['dev']}
    assert set(report['demo_submission_ids']) <= dev_ids
    assert report['train_support']['position']['limitations']
    assert not report['pilot_proxy']['enabled']
    for part in parts:
        inputs = [InferenceRecord.model_validate_json(line) for line in local[part + '.inputs.jsonl'].splitlines()]
        targets = [json.loads(line) for line in local[part + '.targets.jsonl'].splitlines()]
        assert [x.submission_id for x in inputs] == [x['submission_id'] for x in targets]
        assert all(set(x.input.model_dump()) == {'text', 'assignment', 'rubric'} for x in inputs)


def freeze_args(tmp_path, prepared):
    protocol = tmp_path / 'protocol.md'
    protocol.write_text('Prespecified synthetic test protocol. No models evaluated.\n')
    return (prepared, SplitConfig(), tmp_path / 'manifests', tmp_path / 'exports', protocol)


def test_freeze_is_idempotent_and_rejects_seed_or_protocol_changes(tmp_path, prepared):
    args = freeze_args(tmp_path, prepared)
    report, created = freeze_split(*args)
    assert created
    before = (file_hashes(args[2]), file_hashes(args[3]))
    _, created = freeze_split(*args)
    assert not created
    assert before == (file_hashes(args[2]), file_hashes(args[3]))
    with pytest.raises(ValueError, match='changed'):
        freeze_split(args[0], replace(args[1], seed=2), *args[2:])
    args[4].write_text('Changed protocol')
    with pytest.raises(ValueError, match='changed'):
        freeze_split(*args)
    assert before == (file_hashes(args[2]), file_hashes(args[3]))


@pytest.mark.parametrize('target', ['manifest', 'local'])
def test_existing_content_is_never_silently_regenerated(tmp_path, prepared, target):
    args = freeze_args(tmp_path, prepared)
    freeze_split(*args)
    path = args[2] / 'split-v1' / 'test.json' if target == 'manifest' else args[3] / 'split-v1' / 'test.inputs.jsonl'
    path.write_text('tampered')
    with pytest.raises(ValueError, match='changed'):
        freeze_split(*args)
    assert path.read_text() == 'tampered'


def test_new_version_requires_explicit_flag_and_note(tmp_path, prepared):
    args = freeze_args(tmp_path, prepared)
    freeze_split(*args)
    old = file_hashes(args[2] / 'split-v1')
    new_args = (args[0], replace(args[1], version='split-v2'), *args[2:])
    with pytest.raises(ValueError, match='New versions'):
        freeze_split(*new_args)
    with pytest.raises(ValueError, match='New versions'):
        freeze_split(*new_args, new_version=True)
    freeze_split(*new_args, new_version=True, protocol_note='Synthetic fixture tests version guards only.')
    assert old == file_hashes(args[2] / 'split-v1')
    verify_frozen(args[2] / 'split-v1', args[3] / 'split-v1')


def test_prepared_corruption_is_detected_before_freeze(tmp_path, prepared):
    with (prepared / 'records.jsonl').open('a') as f:
        f.write('{}\n')
    with pytest.raises(ValueError, match='checksum'):
        freeze_split(*freeze_args(tmp_path, prepared))


def test_restore_exports_writes_only_verified_dev_and_never_test(tmp_path, prepared):
    from learnloop.data.splitting import restore_exports
    args = freeze_args(tmp_path, prepared)
    freeze_split(*args)
    frozen = file_hashes(args[3] / 'split-v1')
    shutil.rmtree(args[3] / 'split-v1')  # A new machine: manifests committed, local exports absent.
    report = restore_exports(*args, parts=('dev',))
    restored = file_hashes(args[3] / 'split-v1')
    assert set(restored) == {'dev.inputs.jsonl', 'dev.targets.jsonl'}
    assert all(restored[name] == frozen[name] for name in restored)
    assert sorted(report['restored']) == ['dev.inputs.jsonl', 'dev.targets.jsonl']
    again = restore_exports(*args, parts=('dev',))
    assert again['restored'] == [] and sorted(again['verified_existing']) == sorted(restored)
    for forbidden in (('test',), ('dev', 'challenge'), ()):
        with pytest.raises(ValueError, match='Only train/dev'):
            restore_exports(*args, parts=forbidden)
    assert not (args[3] / 'split-v1' / 'test.inputs.jsonl').exists()


def test_restore_refuses_changed_inputs_or_tampered_files(tmp_path, prepared):
    from learnloop.data.splitting import restore_exports
    args = freeze_args(tmp_path, prepared)
    freeze_split(*args)
    shutil.rmtree(args[3] / 'split-v1')
    with pytest.raises(ValueError, match='differ from the frozen version'):
        restore_exports(args[0], replace(args[1], seed=2), *args[2:])
    restore_exports(*args)
    (args[3] / 'split-v1' / 'dev.inputs.jsonl').write_text('tampered')
    with pytest.raises(ValueError, match='not overwritten'):
        restore_exports(*args)
    assert (args[3] / 'split-v1' / 'dev.inputs.jsonl').read_text() == 'tampered'
    (args[2] / 'split-v1' / 'dev.json').write_text('[]')
    with pytest.raises(ValueError, match='Frozen manifests changed'):
        restore_exports(*args)
