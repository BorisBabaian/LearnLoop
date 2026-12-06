"""Frozen group splits and separate inference/target exports. No model execution."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import tempfile

from learnloop.data.grouping import GROUPING_VERSION, assert_disjoint, connected_groups, text_group
from learnloop.data.parsing import normalize_course
from learnloop.data.prepared import InputBuilder, PreparedData, build_target, load_prepared, sha256
from learnloop.data.prepare import encode
from learnloop.domain.inputs import InferenceRecord

SPLIT_POLICY_VERSION = "group-split-1"


@dataclass(frozen=True)
class SplitConfig:
    course: str = "AN"
    seed: int = 1729
    version: str = "split-v1"
    course_reason: str = "AN has the largest valid human main-candidate count in the audited source (539); no model performance used."
    test_group_fraction: float = 0.20
    dev_fraction_of_remaining_groups: float = 0.25
    demo_examples: int = 3
    min_train_examples_per_criterion: int = 20
    min_train_examples_per_class: int = 5

    def __post_init__(self):
        if self.course != normalize_course(self.course):
            raise ValueError("Use a canonical course code.")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("Seed must be an integer in [0, 2**32).")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", self.version):
            raise ValueError("Invalid split version name.")
        if not self.course_reason.strip():
            raise ValueError("Record course selection rationale before splitting.")
        if (self.test_group_fraction, self.dev_fraction_of_remaining_groups) != (0.20, 0.25):
            raise ValueError("This policy uses 20% test groups, then 25% of remaining groups for dev.")
        for value in (self.demo_examples, self.min_train_examples_per_criterion, self.min_train_examples_per_class):
            if type(value) is not int or value < 1:
                raise ValueError("Demo/support counts must be positive integers.")


def manifest_row(row, group, data, config, reason):
    n = row["normalized"]
    return {
        "submission_id": n["submission_id"], "student_id": n["student_id"],
        "row_ref": row["row_ref"], "group_id": group, "text_hash": n["text_sha256"],
        "text_group": text_group(n["text"]), "source_hash": data.source_hash,
        "preparation_version": data.metadata["audit_version"], "seed": config.seed,
        "course": config.course, "split_version": config.version, "inclusion_reason": reason,
    }


def split_components(groups: list[str], seed: int) -> dict[str, set[str]]:
    if len(groups) < 3:
        raise ValueError("At least three independent groups are required; do not break a component.")
    groups = sorted(set(groups))
    rng = random.Random(seed)
    rng.shuffle(groups)
    n_test = math.ceil(len(groups) * 0.20)
    test, remaining = groups[:n_test], groups[n_test:]
    rng.shuffle(remaining)
    n_dev = math.ceil(len(remaining) * 0.25)
    dev, train = remaining[:n_dev], remaining[n_dev:]
    if not train:
        raise ValueError("No training groups remain.")
    return {"train": set(train), "dev": set(dev), "test": set(test)}


def train_support(rows: list[dict], expected_criteria: set[str], config: SplitConfig) -> dict:
    support = {}
    for criterion in sorted(expected_criteria):
        counts = Counter(r["normalized"]["rubric_scores"][criterion] for r in rows if criterion in r["normalized"]["rubric_scores"])
        limits = []
        if sum(counts.values()) < config.min_train_examples_per_criterion:
            limits.append("insufficient_total_support")
        if any(counts[b] == 0 for b in range(1, 5)):
            limits.append("missing_train_class")
        if any(counts[b] < config.min_train_examples_per_class for b in range(1, 5)):
            limits.append("sparse_train_class")
        support[criterion] = {"examples": sum(counts.values()), "class_counts": {str(b): counts[b] for b in range(1, 5)}, "limitations": limits}
    return support


def render_summary(report: dict) -> str:
    lines = ["# Frozen LearnLoop split", "", f"Version: `{report['config']['version']}`; course `{report['config']['course']}`; seed `{report['config']['seed']}`.", "",
             report["config"]["course_reason"], "", "No model was trained and no held-out predictions were made.", "",
             "| Part | Works | Groups |", "|---|---:|---:|"]
    for part, values in report["parts"].items():
        lines.append(f"| {part} | {values['works']} | {values['groups']} |")
    g = report["grouping"]
    lines += ["", f"Selected candidate components: {g['selected_components']}; components joining multiple selected students: {g['multi_student_selected_components']}.",
              f"Largest selected component sizes: {g['largest_selected_sizes']}.",
              f"Largest full-graph component sizes touching the course: {g['largest_full_sizes']}.", "",
              f"Test manifest SHA-256: `{report['test_manifest_sha256']}`.", "",
              "## Training support (not held-out performance)", "", "| Criterion | Train examples | Bands 1 / 2 / 3 / 4 | Limitations |", "|---|---:|---|---|"]
    for c, s in report["train_support"].items():
        lines.append(f"| {c} | {s['examples']} | {' / '.join(str(s['class_counts'][str(b)]) for b in range(1, 5))} | {', '.join(s['limitations']) or 'none at predefined counts'} |")
    lines += ["", f"Reserved dev demo IDs: {', '.join(report['demo_submission_ids'])}.", "",
              f"Appeal challenge screened: {report['challenge']['screened']}; independent eligible rows: {report['challenge']['included']}; excluded: {report['challenge']['excluded']}.",
              "Detailed rejection reasons, including direct and transitive overlap, are in challenge_screening.json.", "",
              "## Pilot proxy", "", report["pilot_proxy"]["decision"], "",
              "No independent pilot-quality claim is authorized. A UI try-out is a UX check only. Challenge rows are appeal-enriched, not a representative live pilot.", "",
              "Inference and targets are separate local files. This is a procedural boundary, not cryptographic secrecy from the repository owner. Test is immutable within this version; changed data/seed/protocol requires an explicit new version and recorded rationale."]
    return "\n".join(lines) + "\n"


def build_split(data: PreparedData, config: SplitConfig) -> tuple[dict[str, str], dict[str, str], dict]:
    by_ref = data.by_ref
    candidates = [by_ref[x] for x in data.subsets["main_candidates"] if by_ref[x]["normalized"]["course"] == config.course]
    if not candidates:
        raise ValueError("No main candidates for the selected course.")
    # Include excluded rows and other courses as label-blind bridges; not as examples.
    graph_rows = [r for r in data.records if r["table"] == "submissions" and r["status"] != "exact_duplicate"]
    group_map = connected_groups(graph_rows, data.source_hash)
    selected_groups = {group_map[r["row_ref"]] for r in candidates}
    allocation = split_components(list(selected_groups), config.seed)
    parts = {p: sorted([manifest_row(r, group_map[r["row_ref"]], data, config, "validated_human_archive_main_candidate") for r in candidates if group_map[r["row_ref"]] in groups], key=lambda x: x["submission_id"]) for p, groups in allocation.items()}
    assert_disjoint(parts)
    if sum(map(len, parts.values())) != len(candidates):
        raise ValueError("Split does not conserve all selected candidates.")
    # Challenge is never silently added to training or a representative pilot proxy.
    used = {field: {r[field] for rows in parts.values() for r in rows} for field in ("submission_id", "student_id", "text_hash", "text_group", "group_id")}
    screening, challenge = [], []
    for ref in data.subsets["appeal_challenge"]:
        row = by_ref[ref]
        n = row["normalized"]
        if n["course"] != config.course:
            continue
        entry = manifest_row(row, group_map[ref], data, config, "human_appeal_extra_disjoint_from_entire_main_course")
        reasons = set(row["errors"])
        if row["status"] != "retained":
            reasons.add("not_validated")
        if n["is_pilot"]:
            reasons.add("legacy_pilot")
        if n["is_ungraded"]:
            reasons.add("ungraded")
        for field in used:
            if entry[field] in used[field]:
                reasons.add("overlap:" + field)
        screening.append({"submission_id": n["submission_id"], "row_ref": ref, "included": not reasons, "reasons": sorted(reasons)})
        if not reasons:
            challenge.append(entry)
    challenge.sort(key=lambda r: r["submission_id"])
    assert_disjoint(parts | {"challenge": challenge})
    demo, demo_groups = [], set()
    for row in sorted(parts["dev"], key=lambda r: sha256(f"{config.seed}:demo:{r['submission_id']}".encode())):
        if row["group_id"] not in demo_groups:
            demo.append(row)
            demo_groups.add(row["group_id"])
        if len(demo) == config.demo_examples:
            break
    manifests = {p + ".json": encode(rows) for p, rows in (parts | {"challenge": challenge}).items()}
    manifests["demo.json"] = encode(demo)
    manifests["challenge_screening.json"] = encode(sorted(screening, key=lambda x: x["row_ref"]))
    builder = InputBuilder(data)
    local = {}
    # Build inputs and targets in separate files; no label dictionary is passed to the input model.
    for part, rows in (parts | {"challenge": challenge}).items():
        inputs, targets = [], []
        for entry in rows:
            row = by_ref[entry["row_ref"]]
            value = builder.build(row)
            target = build_target(row)
            if set(target.rubric_scores) != {c.criterion for c in value.rubric}:
                raise ValueError("Input/target criteria mismatch.")
            inputs.append(InferenceRecord(submission_id=entry["submission_id"], input=value).model_dump())
            targets.append(target.model_dump())
        local[part + ".inputs.jsonl"] = "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in inputs)
        local[part + ".targets.jsonl"] = "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in targets)
    sizes = Counter(group_map[r["row_ref"]] for r in candidates)
    full_sizes = Counter(group_map[r["row_ref"]] for r in graph_rows if group_map[r["row_ref"]] in selected_groups)
    students = defaultdict(set)
    for r in candidates:
        students[group_map[r["row_ref"]]].add(r["normalized"]["student_id"])
    train_rows = [by_ref[r["row_ref"]] for r in parts["train"]]
    expected_criteria = {c for r in candidates for c in builder.assignments[r["normalized"]["assignment_id"]]["criteria"]}
    report = {
        "config": asdict(config), "source_hash": data.source_hash, "preparation_version": data.metadata["audit_version"],
        "grouping_version": GROUPING_VERSION, "split_policy_version": SPLIT_POLICY_VERSION,
        "candidate_count": len(candidates), "parts": {p: {"works": len(rows), "groups": len(allocation[p]), "work_fraction": len(rows) / len(candidates)} for p, rows in parts.items()},
        "grouping": {"graph_rows_all_courses": len(graph_rows), "selected_components": len(sizes), "multi_student_selected_components": sum(len(v) > 1 for v in students.values()), "largest_selected_sizes": sorted(sizes.values(), reverse=True)[:10], "largest_full_sizes": sorted(full_sizes.values(), reverse=True)[:10], "selected_size_histogram": dict(sorted(Counter(sizes.values()).items()))},
        "train_support": train_support(train_rows, expected_criteria, config),
        "train_grade_band_counts": dict(sorted(Counter(r["normalized"]["grade_band"] for r in train_rows).items())),
        "test_manifest_sha256": sha256(manifests["test.json"].encode()),
        "demo_submission_ids": [r["submission_id"] for r in demo],
        "challenge": {"screened": len(screening), "included": len(challenge), "excluded": len(screening) - len(challenge), "rejection_reasons": dict(sorted(Counter(reason for r in screening for reason in r["reasons"]).items()))},
        "pilot_proxy": {"enabled": False, "decision": "All eligible same-course human archive records are allocated to train/dev/test; zero unused representative labelled archive records remain. Other available rows are appeal-enriched, legacy AI pilot, ungraded/invalid, other courses, or calibration without student identifiers. No independent representative pilot proxy is available from this pack.", "unused_main_candidates": 0},
        "leakage_checks": {"submission_id": "passed", "student_id": "passed", "text_hash": "passed", "text_group": "passed", "connected_component": "passed"},
        "test_predictions_run": False,
    }
    manifests["summary.json"] = encode(report)
    manifests["summary.md"] = render_summary(report)
    manifests["pilot_proxy.json"] = encode(report["pilot_proxy"])
    return manifests, local, report


def file_hashes(directory: Path) -> dict:
    return {str(p.relative_to(directory)): sha256(p.read_bytes()) for p in directory.rglob("*") if p.is_file()}


def verify_frozen(directory: Path, local_directory: Path) -> dict:
    lock = json.loads((directory / "freeze.json").read_text())
    actual = file_hashes(directory)
    actual.pop("freeze.json")
    if actual != lock["manifest_sha256"]:
        raise ValueError("Frozen manifests changed. Do not repair/regenerate this version silently.")
    if file_hashes(local_directory) != lock["local_sha256"]:
        raise ValueError("Frozen inference/target exports changed or are missing.")
    if sha256((directory / "test.json").read_bytes()) != lock["test_manifest_sha256"]:
        raise ValueError("Frozen test checksum mismatch.")
    parts = {p: json.loads((directory / (p + ".json")).read_text()) for p in ("train", "dev", "test", "challenge")}
    assert_disjoint(parts)
    return lock


RESTORABLE_PARTS = ("train", "dev")


def restore_exports(prepared_dir: Path, config: SplitConfig, manifest_root: Path, local_root: Path,
                    protocol: Path, parts: tuple[str, ...] = ("dev",), *, authorized_test: bool = False) -> dict:
    """Recreate missing development exports of an existing frozen version on a new machine.

    The split is rebuilt deterministically from the canonical prepared archive and must
    reproduce every committed manifest byte-for-byte; each restored file must equal its
    frozen SHA-256. Only train/dev exports can be written. Test and challenge exports are
    never written by this path (their content exists only transiently in memory while the
    deterministic partition is rebuilt). Existing files are verified, never overwritten.
    """
    allowed = set(RESTORABLE_PARTS) | ({"test"} if authorized_test else set())
    if not parts or set(parts) - allowed:
        raise ValueError("Only train/dev exports can be restored; held-out test/challenge exports stay closed "
                         "(test only with a pre-registered final-campaign authorization).")
    destination, local_destination = manifest_root / config.version, local_root / config.version
    lock = json.loads((destination / "freeze.json").read_text())
    committed = file_hashes(destination)
    committed.pop("freeze.json")
    if committed != lock["manifest_sha256"]:
        raise ValueError("Frozen manifests changed. Do not repair/regenerate this version silently.")
    data = load_prepared(prepared_dir)
    protocol_bytes = protocol.read_bytes()
    request = {"config": asdict(config), "prepared_checksums": data.checksums, "source_hash": data.source_hash,
               "preparation_version": data.metadata["audit_version"], "grouping_version": GROUPING_VERSION,
               "split_policy_version": SPLIT_POLICY_VERSION, "protocol_sha256": sha256(protocol_bytes)}
    if lock["request"] != request:
        raise ValueError("Archive/preparation/config/protocol differ from the frozen version; refusing to restore.")
    manifests, local, _ = build_split(data, config)
    manifests["evaluation_protocol.md"] = protocol_bytes.decode("utf-8")
    rebuilt = {name: sha256(value.encode()) for name, value in manifests.items()}
    if rebuilt != lock["manifest_sha256"]:
        raise ValueError("Rebuilt split does not reproduce the frozen manifests; nothing restored.")
    report = {"version": config.version, "restored": [], "verified_existing": [], "parts": list(parts)}
    plan = []
    for part in parts:
        for kind in ("inputs", "targets"):
            name = f"{part}.{kind}.jsonl"
            content = local[name].encode("utf-8")
            if sha256(content) != lock["local_sha256"][name]:
                raise ValueError(f"Rebuilt {name} differs from its frozen checksum; nothing restored.")
            target = local_destination / name
            if target.exists():
                if sha256(target.read_bytes()) != lock["local_sha256"][name]:
                    raise ValueError(f"Existing {name} differs from its frozen checksum; it was not overwritten.")
                report["verified_existing"].append(name)
            else:
                plan.append((target, content))
    del local  # Held-out content is not kept or written.
    local_destination.mkdir(parents=True, exist_ok=True)
    for target, content in plan:
        temporary = target.with_name(target.name + ".restoring")
        temporary.unlink(missing_ok=True)
        temporary.write_bytes(content)
        os.replace(temporary, target)
        report["restored"].append(target.name)
    return report


def freeze_split(prepared_dir: Path, config: SplitConfig, manifest_root: Path, local_root: Path,
                 protocol: Path, *, new_version: bool = False, protocol_note: str = "") -> tuple[dict, bool]:
    data = load_prepared(prepared_dir)
    protocol_bytes = protocol.read_bytes()
    request = {"config": asdict(config), "prepared_checksums": data.checksums, "source_hash": data.source_hash,
               "preparation_version": data.metadata["audit_version"], "grouping_version": GROUPING_VERSION,
               "split_policy_version": SPLIT_POLICY_VERSION, "protocol_sha256": sha256(protocol_bytes)}
    destination, local_destination = manifest_root / config.version, local_root / config.version
    manifest_root.mkdir(parents=True, exist_ok=True)
    local_root.mkdir(parents=True, exist_ok=True)
    guard = manifest_root / ".split-create.lock"
    try:
        descriptor = os.open(guard, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError("Split creation already locked; inspect the active/stopped operation before retrying.") from None
    os.close(descriptor)
    staged = []
    try:
        if destination.exists():
            lock = verify_frozen(destination, local_destination)
            if lock["request"] != request:
                raise ValueError("Data/config/protocol changed for an existing version. Explicit new version and protocol rationale required.")
            return json.loads((destination / "summary.json").read_text()), False
        existing = sorted(p.name for p in manifest_root.iterdir() if p.is_dir() and (p / "freeze.json").exists())
        if existing and (not new_version or not protocol_note.strip()):
            raise ValueError("New versions require --new-version and a nonempty --protocol-note. Do not search seeds.")
        if local_destination.exists():
            raise ValueError("Local export version already exists without its manifest; inspect before recovery.")
        manifests, local, report = build_split(data, config)
        manifests["evaluation_protocol.md"] = protocol_bytes.decode("utf-8")
        lock = {"request": request, "test_manifest_sha256": report["test_manifest_sha256"],
                "manifest_sha256": {name: sha256(value.encode()) for name, value in manifests.items()},
                "local_sha256": {name: sha256(value.encode()) for name, value in local.items()},
                "previous_versions": existing, "protocol_note": protocol_note,
                "policy": "Never overwrite. Changed membership after result access requires a new protocol; original results remain reportable."}
        manifests["freeze.json"] = encode(lock)
        for root, payloads in ((manifest_root, manifests), (local_root, local)):
            temp = Path(tempfile.mkdtemp(prefix=".split-stage-", dir=root))
            staged.append(temp)
            for name, content in payloads.items():
                (temp / name).write_bytes(content.encode("utf-8"))
        # Both sets are complete before publication; an interrupted publish is refused on retry.
        staged[1].rename(local_destination)
        staged[0].rename(destination)
        verify_frozen(destination, local_destination)
        return report, True
    finally:
        for temp in staged:
            if temp.exists():
                shutil.rmtree(temp)  # Only temporary directories created by this invocation.
        guard.unlink()
