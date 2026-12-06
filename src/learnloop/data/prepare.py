"""Deterministic local artifacts; original ZIP is read-only throughout."""

from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import tempfile

from learnloop.data.audit import AUDIT_VERSION, AuditResult, audit_archive


def json_default(value):
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def encode(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, default=json_default) + "\n"


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def summary(report: dict) -> str:
    lines = ["# LearnLoop data quality", "", f"Audit: `{report['audit_version']}`", "",
             f"Archive SHA-256: `{report['archive']['sha256']}`", "",
             f"Matches supplied v1 reference: **{report['archive']['matches_reference']}**.", "",
             "Reference counts are advisory; different data are not forced to match them.", "",
             "| Table | Raw | Exact duplicates | After dedup | Quarantine | Retained |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, s in report["tables"].items():
        lines.append(f"| {name} | {s['raw_rows']} | {s['exact_duplicates_removed']} | {s['after_exact_dedup']} | {s['quarantine_rows']} | {s['retained_rows']} |")
    lines += ["", "Raw = exact duplicates + quarantine + retained. Quarantine is a subset of after-dedup, not an additional subtraction.", "",
              "## Cohort views", "", "| View | Records | Quarantined within view |", "|---|---:|---:|"]
    for name, s in report["subsets"].items():
        lines.append(f"| {name} | {s['rows']} | {s['quarantine_rows']} |")
    lines += ["", "These are potentially overlapping views, not a partition. Only main_candidates are valid for future human-labelled modeling.", "",
              f"Main candidates by course: `{json.dumps(report['main_candidates_by_course'], sort_keys=True)}`.",
              f"AN advisory check: expected 539; observed {report['AN_reference']['actual']}; delta {report['AN_reference']['delta']}.",
              f"Ordinary archive records with appeal_flag=1 retained in main: {report['main_archive_appealed_retained']}.", "",
              "## Reasons for exclusion from main", "",
              f"Denominator: {report['main_exclusions']['denominator_after_exact_dedup']} submissions after exact dedup; included {report['main_exclusions']['included']}; excluded union {report['main_exclusions']['excluded_union']}.", "",
              "Reason counts overlap; summing them would double-count records. Full intersections/combinations and all-table errors are in data_quality.json.", "",
              "| Reason | Count | Example IDs |", "|---|---:|---|"]
    for reason, details in report["main_exclusions"]["reasons"].items():
        lines.append(f"| {reason} | {details['count']} | {', '.join('/'.join(str(x) for x in k) for k in details['example_ids'])} |")
    lines += ["", "## Reference differences", "", "| Table | Raw delta | After-dedup delta |", "|---|---:|---:|"]
    for name, d in report["reference_comparison"].items():
        lines.append(f"| {name} | {d['raw_delta']} | {d['dedup_delta']} |")
    lines += ["", "## Recomputed labels", "", "| Table / label | After-dedup denominator | Recomputed | Matches | Mismatches or missing band |", "|---|---:|---:|---:|---:|"]
    for name in ("submissions", "calibration"):
        for label, check in report["tables"][name]["label_checks"].items():
            lines.append(f"| {name} / {label} | {check['denominator_after_dedup']} | {check['recomputed']} | {check['matches_archive']} | {check['mismatches_archive']} |")
    lines += ["", "## Preservation and limitations", "", report["time_semantics"], "",
              "Every CSV data record, including duplicates and invalid records, remains in the local records.jsonl ledger with raw values, normalized values, row_ref, disposition and reasons. Source row is the 1-based data-record ordinal, not a physical CSV line number. quarantine.json and subsets.json reference that ledger.", "",
              "Texts retain exact CSV-decoded characters and SHA-256 of their UTF-8 bytes. The ZIP is never extracted or changed. Source README and per-file hashes are retained locally. No labels are repaired or guessed.", "",
              "Duplicate text groups are reported for the next split stage, not discarded now. No course is selected, no train/dev/test split is frozen, and no model is trained. Challenge/pilot/calibration views must not be used as representative main training data."]
    return "\n".join(lines) + "\n"


def prepare_archive(archive: Path, output_dir: Path, report_dir: Path) -> AuditResult:
    result = audit_archive(archive)
    destination = output_dir / result.metadata["sha256"] / AUDIT_VERSION
    records = [row for rows in result.tables.values() for row in rows]
    payloads = {
        "records.jsonl": "".join(json.dumps(row.export(), ensure_ascii=False, sort_keys=True, default=json_default) + "\n" for row in records),
        "subsets.json": encode(result.subsets),
        "quarantine.json": encode([row.ref for row in records if row.status == "quarantine"]),
        "source_README.md": result.readme,
        "metadata.json": encode({"audit_version": AUDIT_VERSION, "archive": result.metadata}),
    }
    manifest = {name: hashlib.sha256(text.encode("utf-8")).hexdigest() for name, text in payloads.items()}
    for name, text in payloads.items():
        atomic_write(destination / name, text)
    atomic_write(destination / "checksums.json", encode(manifest))
    atomic_write(report_dir / "data_quality.json", encode(result.report))
    atomic_write(report_dir / "data_quality.md", summary(result.report))
    return result
