"""Verified reader for the canonical prepared artifacts; never reparses raw CSV."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from learnloop.data.audit import AUDIT_VERSION
from learnloop.domain.inputs import GradingInput, GradingTarget

PREPARED_FILES = {"records.jsonl", "subsets.json", "quarantine.json", "source_README.md", "metadata.json"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class PreparedData:
    records: list[dict]
    subsets: dict
    metadata: dict
    checksums: dict

    @property
    def by_ref(self):
        return {r["row_ref"]: r for r in self.records}

    @property
    def source_hash(self):
        return self.metadata["archive"]["sha256"]


def load_prepared(directory: Path) -> PreparedData:
    checksums = json.loads((directory / "checksums.json").read_text())
    if set(checksums) != PREPARED_FILES:
        raise ValueError("Unexpected prepared manifest files; rerun the canonical prepare command.")
    payloads = {name: (directory / name).read_bytes() for name in sorted(PREPARED_FILES)}
    for name, blob in payloads.items():
        if sha256(blob) != checksums[name]:
            raise ValueError(f"Prepared checksum mismatch: {name}")
    metadata = json.loads(payloads["metadata.json"])
    if metadata["audit_version"] != AUDIT_VERSION:
        raise ValueError("Unsupported preparation version; review before splitting.")
    records = [json.loads(line) for line in payloads["records.jsonl"].splitlines()]
    by_ref = {r["row_ref"]: r for r in records}
    if len(by_ref) != len(records):
        raise ValueError("Repeated prepared row_ref.")
    subsets = json.loads(payloads["subsets.json"])
    for refs in subsets.values():
        if len(set(refs)) != len(refs) or not set(refs) <= by_ref.keys():
            raise ValueError("Invalid prepared subset references.")
    for row in records:
        if "text" in row["raw"]:
            n = row["normalized"]
            if n["text"] != row["raw"]["text"] or sha256(n["text"].encode()) != n["text_sha256"]:
                raise ValueError("Prepared text was modified.")
    for ref in subsets["main_candidates"]:
        row = by_ref[ref]
        n = row["normalized"]
        if (row["status"] != "retained" or row["errors"] or row["main_exclusion_reasons"]
            or n["sample_part"] != "archive" or n["is_pilot"] or n["is_ungraded"]):
            raise ValueError("Invalid main-candidate membership.")
    return PreparedData(records, subsets, metadata, checksums)


class InputBuilder:
    """The only builder from audited records into the model allowlist."""

    def __init__(self, data: PreparedData):
        self.assignments = {r["normalized"]["assignment_id"]: r["normalized"] for r in data.records if r["table"] == "assignments" and r["status"] == "retained"}
        self.rubrics = [r["normalized"] for r in data.records if r["table"] == "rubrics" and r["status"] == "retained"]

    def build(self, row: dict) -> GradingInput:
        if row["status"] != "retained" or row["errors"]:
            raise ValueError("Cannot build model input from quarantined/duplicate row.")
        n = row["normalized"]
        assignment = self.assignments[n["assignment_id"]]
        rubric = []
        for criterion in assignment["criteria"]:
            levels = sorted((r for r in self.rubrics if r["assignment_id"] == n["assignment_id"] and r["criterion"] == criterion), key=lambda r: r["band"])
            rubric.append({"criterion": criterion, "name": levels[0]["criterion_name"] if levels else "", "levels": [{"band": r["band"], "label": r["band_label"], "descriptor": r["descriptor"]} for r in levels]})
        return GradingInput.model_validate({"text": n["text"], "assignment": {"title": assignment["title"], "prompt": assignment["prompt"]}, "rubric": rubric})


def build_target(row: dict) -> GradingTarget:
    if row["status"] != "retained" or row["errors"]:
        raise ValueError("Cannot export invalid labels.")
    n = row["normalized"]
    return GradingTarget(submission_id=n["submission_id"], rubric_scores=n["rubric_scores"], grade_band=n["grade_band"])
