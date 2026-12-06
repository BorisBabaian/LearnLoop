"""Read verified train/dev exports from the canonical preparation/split pipeline."""
import json
from pathlib import Path

from learnloop.data.grouping import assert_disjoint
from learnloop.data.prepared import sha256
from learnloop.domain.inputs import InferenceRecord, GradingTarget


def load_dev_inputs(manifest_dir=Path('data/manifests/split-v1'), local_dir=Path('data/local/evaluation/split-v1')):
    """Label-blind development reader. Never opens train/test exports or targets."""
    lock = json.loads((manifest_dir/'freeze.json').read_bytes())
    blobs = {}
    for name in ('dev.json', 'demo.json'):
        blob = (manifest_dir/name).read_bytes()
        if sha256(blob) != lock['manifest_sha256'][name]:
            raise ValueError('Frozen dev manifest checksum mismatch')
        blobs[name] = blob
    name = 'dev.inputs.jsonl'
    blob = (local_dir/name).read_bytes()
    if sha256(blob) != lock['local_sha256'][name]:
        raise ValueError('Frozen dev input checksum mismatch')
    blobs[name] = blob
    rows = [InferenceRecord.model_validate_json(line) for line in blob.splitlines()]
    inputs = {r.submission_id:r for r in rows}
    manifest = json.loads(blobs['dev.json'])
    if len(inputs) != len(rows) or set(inputs) != {r['submission_id'] for r in manifest}:
        raise ValueError('Dev membership mismatch')
    for entry in manifest:
        if entry['source_hash'] != lock['request']['source_hash'] or sha256(inputs[entry['submission_id']].input.text.encode()) != entry['text_hash']:
            raise ValueError('Dev provenance mismatch')
    demos = [r['submission_id'] for r in json.loads(blobs['demo.json'])]
    if len(set(demos)) != len(demos) or not set(demos) <= inputs.keys():
        raise ValueError('Demo membership mismatch')
    return inputs, demos, {name:sha256(data) for name,data in blobs.items()}


def dev_grading_input(row, request_id):
    """Convert a verified, label-free dev export to the public provider contract."""
    from learnloop.domain.contracts import GradingInput, from_legacy, rubric_hash, text_hash
    value = from_legacy(row.input, request_id)
    version = 'split-v1-export'
    return GradingInput.model_validate(value.model_dump() | {'submission_id':row.submission_id,
        'assignment_id':'dev-prompt-sha256:'+text_hash(row.input.assignment.prompt),
        'rubric_version':version,'rubric_hash':rubric_hash(version,value.criteria)})


def load_dev_targets(manifest_dir=Path('data/manifests/split-v1'), local_dir=Path('data/local/evaluation/split-v1')):
    """Evaluator-only target reader; never called by provider/inference code."""
    lock = json.loads((manifest_dir/'freeze.json').read_bytes())
    blobs = {'dev.json':(manifest_dir/'dev.json').read_bytes(),
             'dev.targets.jsonl':(local_dir/'dev.targets.jsonl').read_bytes()}
    if sha256(blobs['dev.json']) != lock['manifest_sha256']['dev.json']:
        raise ValueError('Frozen dev manifest checksum mismatch')
    if sha256(blobs['dev.targets.jsonl']) != lock['local_sha256']['dev.targets.jsonl']:
        raise ValueError('Frozen dev target checksum mismatch')
    rows = [GradingTarget.model_validate_json(line) for line in blobs['dev.targets.jsonl'].splitlines()]
    targets = {row.submission_id:row for row in rows}
    if len(targets)!=len(rows) or set(targets)!={r['submission_id'] for r in json.loads(blobs['dev.json'])}:
        raise ValueError('Dev target membership mismatch')
    return targets, {name:sha256(data) for name,data in blobs.items()}


def load_development_data(manifest_dir: Path, local_dir: Path, parts=("train", "dev")):
    # Deliberately do not use verify_frozen: it reads held-out export bytes as well.
    lock_bytes = (manifest_dir / "freeze.json").read_bytes()
    lock = json.loads(lock_bytes)
    manifests, loaded, hashes = {}, {}, {}
    if not parts or set(parts) - {"train", "dev"}:
        raise ValueError("Development data parts are train and/or dev only")
    for part in parts:
        name = f"{part}.json"
        blob = (manifest_dir / name).read_bytes()
        if sha256(blob) != lock["manifest_sha256"][name]:
            raise ValueError(f"Frozen {part} manifest checksum mismatch")
        manifests[part] = json.loads(blob)
        hashes[name] = sha256(blob)
        tables = []
        for kind, schema in (("inputs", InferenceRecord), ("targets", GradingTarget)):
            name = f"{part}.{kind}.jsonl"
            blob = (local_dir / name).read_bytes()
            if sha256(blob) != lock["local_sha256"][name]:
                raise ValueError(f"Frozen {part} {kind} checksum mismatch")
            hashes[name] = sha256(blob)
            rows = [schema.model_validate_json(line) for line in blob.splitlines()]
            table = {r.submission_id: r for r in rows}
            if len(table) != len(rows):
                raise ValueError("Duplicate exported ID")
            tables.append(table)
        inputs, targets = tables
        ids = [r["submission_id"] for r in manifests[part]]
        if not ids or set(ids) != inputs.keys() or set(ids) != targets.keys():
            raise ValueError("Manifest/input/target membership mismatch")
        for entry in manifests[part]:
            sid = entry["submission_id"]
            if entry["source_hash"] != lock["request"]["source_hash"]:
                raise ValueError("Source hash mismatch")
            if sha256(inputs[sid].input.text.encode()) != entry["text_hash"]:
                raise ValueError("Input text hash mismatch")
            if {r.criterion for r in inputs[sid].input.rubric} != set(targets[sid].rubric_scores):
                raise ValueError("Input/target criteria mismatch")
        loaded[part] = [(inputs[sid].input, targets[sid]) for sid in ids]
    assert_disjoint(manifests)
    hashes["freeze.json"] = sha256(lock_bytes)
    return loaded, {"source_hash": lock["request"]["source_hash"], "split_version": lock["request"]["config"]["version"], "hashes": hashes}
