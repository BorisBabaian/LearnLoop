"""Leakage-screened auxiliary training works from other courses (baseline-policy-2).

Reads the canonical prepared archive, rebuilds the split-v1 connected components and
returns other-course main candidates whose component contains no AN dev/test/challenge
work. Held-out manifests are read for IDs/group ids only; no held-out text or label is
built or returned. Inputs come from the shared InputBuilder; targets from build_target.
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

from learnloop.data.grouping import connected_groups
from learnloop.data.prepared import InputBuilder, build_target, load_prepared, sha256

HELD_OUT_MANIFESTS = ('dev.json', 'test.json', 'challenge.json')


def load_auxiliary(prepared_dir: Path, manifest_dir: Path, courses: list[str], *, primary_course: str = 'AN', include_group_map: bool = False):
    """Return ([(GradingInput, GradingTarget, course)], provenance)."""
    lock = json.loads((manifest_dir / 'freeze.json').read_bytes())
    data = load_prepared(prepared_dir)
    if data.source_hash != lock['request']['source_hash'] or data.checksums != lock['request']['prepared_checksums']:
        raise ValueError('Prepared archive differs from the frozen split source; refusing auxiliary data.')
    if primary_course in courses:
        raise ValueError('The primary course is not auxiliary data.')
    manifests = {}
    for name in ('train.json', *HELD_OUT_MANIFESTS):
        blob = (manifest_dir / name).read_bytes()
        if sha256(blob) != lock['manifest_sha256'][name]:
            raise ValueError(f'Frozen manifest {name} checksum mismatch.')
        manifests[name] = json.loads(blob)  # IDs and group ids only are used below.
    graph_rows = [r for r in data.records if r['table'] == 'submissions' and r['status'] != 'exact_duplicate']
    group_map = connected_groups(graph_rows, data.source_hash)
    by_ref = data.by_ref
    if any(group_map[e['row_ref']] != e['group_id'] for e in manifests['train.json']):
        raise ValueError('Grouping does not reproduce the frozen train group ids; stopping.')
    held_out = {e['group_id'] for name in HELD_OUT_MANIFESTS for e in manifests[name]}
    builder = InputBuilder(data)
    rows, excluded, auxiliary_groups = [], Counter(), {}
    for ref in data.subsets['main_candidates']:
        row = by_ref[ref]
        course = row['normalized']['course']
        if course not in courses:
            continue
        if group_map[ref] in held_out:
            excluded[course] += 1
            continue
        value, target = builder.build(row), build_target(row)
        if set(target.rubric_scores) != {c.criterion for c in value.rubric}:
            raise ValueError('Auxiliary input/target criteria mismatch.')
        rows.append((value, target, course))
        auxiliary_groups[target.submission_id] = group_map[ref]
    rows.sort(key=lambda r: r[1].submission_id)
    provenance = {'source_hash': data.source_hash, 'courses': courses,
                  'included_by_course': dict(sorted(Counter(c for _, _, c in rows).items())),
                  'excluded_linked_to_held_out_by_course': dict(sorted(excluded.items())),
                  'held_out_groups_screened': len(held_out), 'grouping_reproduced_train_group_ids': True,
                  'aux_ids_sha256': sha256('\n'.join(t.submission_id for _, t, _ in rows).encode())}
    if include_group_map:
        provenance['aux_group_by_submission'] = dict(sorted(auxiliary_groups.items()))
    return rows, provenance
