"""One deterministic data audit shared by CLI and future pipeline consumers."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
from itertools import combinations
from pathlib import Path
import re

from learnloop.data.archive import KEYS, load_archive
from learnloop.data.parsing import (
    CRITERIA, normalize_course, normalize_grade_band, outside_window,
    parse_date, parse_month, parse_scores,
)
from learnloop.domain.grading import grade_band_from_scores

AUDIT_VERSION = "data-audit-1"
DATE_FIELDS = {
    "submissions": ("submitted_at", "feedback_at"),
    "assignments": ("active_from", "active_to"),
    "calibration": ("submitted_at",), "appeals": ("filed_at", "resolved_at"),
    "cohorts": ("start_date", "end_date"),
}
EXPECTED = {
    "submissions": (3011, 3003), "calibration": (302, 300), "appeals": (606, 600),
    "assignments": (44, 44), "rubrics": (644, 644), "cohorts": (127, 127),
    "instructors": (118, 118), "platform_monthly": (24, 24),
}


@dataclass
class Record:
    table: str
    source_row: int
    raw: dict[str, str]
    normalized: dict = field(default_factory=dict)
    errors: set[str] = field(default_factory=set)
    warnings: set[str] = field(default_factory=set)
    dedup_action: str = "retained"
    duplicate_of: str | None = None
    groups: list[str] = field(default_factory=list)
    main_exclusion_reasons: list[str] = field(default_factory=list)

    @property
    def ref(self) -> str:
        return f"{self.table}:{self.source_row}"

    @property
    def key(self) -> tuple:
        return tuple(self.normalized[k] if self.normalized.get(k) is not None else self.raw[k] for k in KEYS[self.table])

    @property
    def status(self) -> str:
        if self.dedup_action == "duplicate":
            return "exact_duplicate"
        return "quarantine" if self.errors else "retained"

    def export(self) -> dict:
        return {
            "row_ref": self.ref, "table": self.table, "source_row": self.source_row,
            "key": list(self.key), "raw": self.raw, "normalized": self.normalized,
            "status": self.status, "duplicate_of": self.duplicate_of,
            "errors": sorted(self.errors), "warnings": sorted(self.warnings),
            "groups": self.groups, "main_exclusion_reasons": self.main_exclusion_reasons,
        }


@dataclass
class AuditResult:
    metadata: dict
    readme: str
    tables: dict[str, list[Record]]
    subsets: dict[str, list[str]]
    report: dict


def normalize(record: Record) -> None:
    n = record.normalized = dict(record.raw)

    def convert(name, parser):
        try:
            n[name] = parser(record.raw[name])
        except ValueError as exc:
            n[name] = None
            record.errors.add(f"{name}:{exc}")

    if "course" in n:
        convert("course", normalize_course)
    for name in n.copy():
        if name.startswith("grade_band"):
            convert(name, normalize_grade_band)
    for name in DATE_FIELDS.get(record.table, ()):
        convert(name, parse_date)
    if record.table == "platform_monthly":
        convert("month", parse_month)
        if n["month"] is None:
            record.errors.add("month:required")
    if record.table == "instructors":
        for name in ("joined", "left"):
            value = record.raw[name].strip()
            n[name + "_precision"] = "before_month" if value.startswith("before ") else "month"
            try:
                n[name] = parse_month(value.removeprefix("before "))
            except ValueError as exc:
                n[name] = None
                record.errors.add(f"{name}:{exc}")
    for name in ("module", "band"):
        if name in n:
            value = record.raw[name].strip()
            if not re.fullmatch(r"[0-9]+", value):
                n[name] = None
                record.errors.add(f"{name}:invalid_integer")
            else:
                n[name] = int(value)
    if "text" in n:
        # Never strip, normalize Unicode, tokenize or rewrite source text.
        n["text_sha256"] = hashlib.sha256(record.raw["text"].encode("utf-8")).hexdigest()
        if not record.raw["text"].strip():
            record.errors.add("empty_text")
    for key in KEYS[record.table]:
        if not record.raw[key].strip():
            record.errors.add(f"{key}:missing_key")


def deduplicate(rows: list[Record]) -> None:
    groups = defaultdict(list)
    for row in rows:
        # Missing keys cannot safely identify one entity.
        key = row.key if all(row.raw[k].strip() for k in KEYS[row.table]) else (row.ref,)
        groups[key].append(row)
    for group in groups.values():
        if len(group) < 2:
            continue
        if all(r.raw == group[0].raw for r in group):
            for row in group[1:]:
                row.dedup_action = "duplicate"
                row.duplicate_of = group[0].ref
        else:
            for row in group:
                row.dedup_action = "conflict"
                row.errors.add("conflicting_duplicate_key")


def index_table(rows: list[Record]) -> dict:
    return {r.key[0]: r for r in rows if r.dedup_action == "retained" and r.key[0] is not None}


def compare_order(row: Record, first: str, second: str) -> None:
    a, b = row.normalized[first], row.normalized[second]
    if a is not None and b is not None:
        try:
            if a > b:
                row.errors.add(f"{first}:after_{second}")
        except TypeError:
            row.errors.add(f"{first}:{second}:incomparable_timezones")


def validate_references(tables: dict[str, list[Record]]) -> dict[str, dict]:
    indexes = {name: index_table(rows) for name, rows in tables.items() if name != "rubrics"}
    for row in tables["assignments"]:
        n = row.normalized
        criteria = [x.strip() for x in row.raw["criteria"].split(";")]
        n["criteria"] = criteria
        if not 3 <= len(criteria) <= 5 or len(set(criteria)) != len(criteria) or not set(criteria) <= CRITERIA:
            row.errors.add("invalid_assignment_criteria")
        if not n["prompt"].strip():
            row.errors.add("empty_assignment_prompt")
        compare_order(row, "active_from", "active_to")
    for row in tables["cohorts"]:
        if row.normalized["start_date"] is None:
            row.errors.add("start_date:required")
        compare_order(row, "start_date", "end_date")
    levels = defaultdict(lambda: defaultdict(set))
    for row in tables["rubrics"]:
        if row.dedup_action == "duplicate":
            continue
        n = row.normalized
        assignment = indexes["assignments"].get(n["assignment_id"])
        if assignment is None:
            row.errors.add("assignment:missing_join")
        elif n["criterion"] not in assignment.normalized["criteria"]:
            row.errors.add("rubric:unexpected_criterion")
        if n["band"] not in (1, 2, 3, 4):
            row.errors.add("rubric:invalid_band")
        if not n["descriptor"].strip():
            row.errors.add("rubric:empty_descriptor")
        if not row.errors:
            levels[n["assignment_id"]][n["criterion"]].add(n["band"])
    for assignment_id, row in indexes["assignments"].items():
        expected = set(row.normalized["criteria"])
        actual = levels[assignment_id]
        if set(actual) != expected or any(actual[c] != {1, 2, 3, 4} for c in expected):
            row.errors.add("rubric:incomplete_four_levels")
        # Even an extra invalid/conflicting descriptor is not silently discarded.
        if any(r.errors for r in tables["rubrics"] if r.raw["assignment_id"] == assignment_id and r.dedup_action != "duplicate"):
            row.errors.add("rubric:invalid_rows")
    return indexes


def join(row: Record, indexes: dict, table: str, field: str, *, optional: bool = False) -> Record | None:
    value = row.normalized[field]
    if optional and not value.strip():
        return None
    target = indexes[table].get(value)
    if target is None:
        row.errors.add(f"{field}:missing_join")
    else:
        if target.errors:
            row.errors.add(f"{field}:invalid_reference")
        if "course" in target.normalized and row.normalized.get("course") != target.normalized["course"]:
            row.errors.add(f"{field}:course_mismatch")
    return target


def validate_work(row: Record, indexes: dict) -> None:
    n = row.normalized
    assignment = join(row, indexes, "assignments", "assignment_id")
    criteria = assignment.normalized["criteria"] if assignment else None
    submitted = n["submitted_at"]
    if submitted is None:
        row.errors.add("submitted_at:required")
    if assignment:
        for name, end in (("active_from", False), ("active_to", True)):
            bound = assignment.normalized[name]
            if submitted is not None and bound is not None:
                try:
                    if outside_window(submitted, bound, assignment.raw[name], end=end):
                        row.errors.add(f"assignment:outside_{name}")
                except ValueError as exc:
                    row.errors.add(f"assignment:{exc}")
    if row.table == "submissions":
        n["is_ungraded"] = not row.raw["rubric_scores"].strip() or not row.raw["grade_band"].strip()
        n["is_pilot"] = n["instructor_id"] == "PILOT"
        if not n["student_id"].strip():
            row.errors.add("student_id:required")
        join(row, indexes, "cohorts", "cohort_id")
        if not n["is_pilot"]:
            join(row, indexes, "instructors", "instructor_id", optional=n["is_ungraded"])
        if assignment and n["module"] != assignment.normalized["module"]:
            row.errors.add("assignment:module_mismatch")
        if n["sample_part"] not in ("archive", "appeal_extra"):
            row.errors.add("unknown_sample_part")
        if n["appeal_flag"] not in ("0", "1"):
            row.errors.add("invalid_appeal_flag")
        compare_order(row, "submitted_at", "feedback_at")
        suffixes = ("",)
    else:
        join(row, indexes, "instructors", "instructor_a")
        join(row, indexes, "instructors", "instructor_b")
        if n["instructor_a"] == n["instructor_b"]:
            row.errors.add("calibration:same_instructor")
        suffixes = ("_a", "_b")
    for suffix in suffixes:
        scores_key, band_key = "rubric_scores" + suffix, "grade_band" + suffix
        raw_scores, raw_band = row.raw[scores_key], row.raw[band_key]
        n[scores_key] = None
        if not raw_scores.strip():
            if raw_band.strip() or row.table == "calibration":
                row.errors.add(f"{scores_key}:missing_label")
            continue
        try:
            scores = parse_scores(raw_scores, criteria)
            n[scores_key] = scores
            computed = grade_band_from_scores(scores)
            n["computed_grade_band" + suffix] = computed
            if not raw_band.strip():
                row.errors.add(f"{band_key}:missing_label")
            elif n[band_key] != computed:
                row.errors.add(f"{band_key}:recomputed_mismatch")
        except ValueError as exc:
            row.errors.add(f"{scores_key}:{exc}")


def classify(tables: dict[str, list[Record]]) -> dict[str, list[str]]:
    subsets = {name: [] for name in ("main_candidates", "appeal_challenge", "legacy_pilot", "ungraded", "calibration")}
    for row in tables["submissions"]:
        n = row.normalized
        reasons = set(row.errors)
        if row.dedup_action == "duplicate":
            reasons.add("exact_duplicate")
        if n["sample_part"] != "archive":
            reasons.add("not_main_archive")
        if n["is_pilot"]:
            reasons.add("legacy_pilot")
        if n["is_ungraded"]:
            reasons.add("ungraded")
        if not n["instructor_id"].strip():
            reasons.add("no_human_instructor")
        row.main_exclusion_reasons = sorted(reasons)
        if row.dedup_action != "duplicate":
            for flag, group in ((not reasons, "main_candidates"), (n["sample_part"] == "appeal_extra", "appeal_challenge"), (n["is_pilot"], "legacy_pilot"), (n["is_ungraded"], "ungraded")):
                if flag:
                    row.groups.append(group)
                    subsets[group].append(row.ref)
    for row in tables["calibration"]:
        if row.dedup_action != "duplicate":
            row.groups.append("calibration")
            subsets["calibration"].append(row.ref)
    return subsets


def reason_counts(rows: list[Record], attribute: str) -> dict:
    counts = Counter(reason for row in rows for reason in getattr(row, attribute))
    return {reason: {"count": count, "denominator": len(rows), "example_row_refs": [r.ref for r in rows if reason in getattr(r, attribute)][:5], "example_ids": [list(r.key) for r in rows if reason in getattr(r, attribute)][:5]} for reason, count in sorted(counts.items())}


def build_report(metadata: dict, tables: dict[str, list[Record]], subsets: dict) -> dict:
    statistics = {}
    differences = {}
    all_records = {r.ref: r for rows in tables.values() for r in rows}
    for name, rows in tables.items():
        status = Counter(r.status for r in rows)
        unique = [r for r in rows if r.dedup_action != "duplicate"]
        expected_raw, expected_dedup = EXPECTED[name]
        statistics[name] = {
            "raw_rows": len(rows), "exact_duplicates_removed": status["exact_duplicate"],
            "after_exact_dedup": len(unique), "quarantine_rows": status["quarantine"],
            "retained_rows": status["retained"],
            "conflicting_rows": sum(r.dedup_action == "conflict" for r in rows),
            "accounted_for": sum(status.values()) == len(rows),
            "errors_after_dedup": reason_counts(unique, "errors"),
            "warnings_after_dedup": reason_counts(unique, "warnings"),
            "duplicate_log": [{"row_ref": r.ref, "id": list(r.key), "duplicate_of": r.duplicate_of} for r in rows if r.duplicate_of],
            "normalizations": {k: sum(r.raw[k] != r.normalized.get(k) for r in rows) for k in ("course", "grade_band") if rows and k in rows[0].raw},
        }
        if name in ("submissions", "calibration"):
            statistics[name]["label_checks"] = {}
            for suffix in (("",) if name == "submissions" else ("_a", "_b")):
                scored = [r for r in unique if "computed_grade_band" + suffix in r.normalized]
                band = "grade_band" + suffix
                statistics[name]["label_checks"]["rubric_scores" + suffix] = {
                    "denominator_after_dedup": len(unique),
                    "source_scores_present": sum(bool(r.raw["rubric_scores" + suffix].strip()) for r in unique),
                    "recomputed": len(scored),
                    "matches_archive": sum(r.normalized[band] == r.normalized["computed_grade_band" + suffix] for r in scored),
                    "mismatches_archive": sum(r.normalized[band] != r.normalized["computed_grade_band" + suffix] for r in scored),
                }
        differences[name] = {"expected_raw": expected_raw, "actual_raw": len(rows), "raw_delta": len(rows) - expected_raw, "expected_after_exact_dedup": expected_dedup, "actual_after_exact_dedup": len(unique), "dedup_delta": len(unique) - expected_dedup}
    main = [all_records[ref] for ref in subsets["main_candidates"]]
    by_course = dict(sorted(Counter(r.normalized["course"] for r in main).items()))
    sub = [r for r in tables["submissions"] if r.dedup_action != "duplicate"]
    excluded = [r for r in sub if r.main_exclusion_reasons]
    intersection = Counter()
    signatures = Counter()
    for row in excluded:
        for pair in combinations(row.main_exclusion_reasons, 2):
            intersection[" & ".join(pair)] += 1
        signatures[" & ".join(row.main_exclusion_reasons)] += 1
    text_groups = defaultdict(list)
    for row in sub:
        if row.raw["text"].strip():
            text_groups[row.normalized["text_sha256"]].append(row.ref)
    return {
        "audit_version": AUDIT_VERSION, "archive": metadata,
        "time_semantics": "Naive source times stay timezone-unspecified; no Moscow/UTC attachment. Explicit offsets preserved. Date-only active_to includes the whole calendar day. Mixed naive/aware timestamp comparisons are quarantined. Months are first-day anchors with precision retained; 'before' is a bound, not a joined-at date.",
        "policies": {"exact_duplicates": "Equality of every raw CSV value within the full key; source-order first row represents identical copies only.", "conflicts": "All rows of a conflicting key quarantined; dependants fail reference validation.", "scores": "Strict JSON, no repair. Strict int 1..4 excluding bool; exact criterion set.", "subsets": "Reference views, possibly overlapping; challenge/pilot/ungraded/calibration can contain quarantined rows. Only main_candidates are validated human archive labels. Never use raw rows as feature dictionaries.", "reference_counts": "Advisory comparison only, not validation gates.", "text": "Exact CSV-decoded text preserved; SHA-256 of UTF-8 bytes; no strip/Unicode/newline rewriting."},
        "tables": statistics, "reference_comparison": differences,
        "subsets": {k: {"rows": len(v), "quarantine_rows": sum(all_records[x].status == "quarantine" for x in v)} for k, v in subsets.items()},
        "main_candidates_by_course": by_course,
        "AN_reference": {"expected_preliminary": 539, "actual": by_course.get("AN", 0), "delta": by_course.get("AN", 0) - 539},
        "main_archive_appealed_retained": sum(r.raw["appeal_flag"] == "1" for r in main),
        "main_exclusions": {"denominator_after_exact_dedup": len(sub), "included": len(main), "excluded_union": len(excluded), "reconciles": len(main) + len(excluded) == len(sub), "reasons": reason_counts(sub, "main_exclusion_reasons"), "pairwise_intersections": dict(sorted(intersection.items())), "exact_reason_combinations": dict(sorted(signatures.items()))},
        "duplicate_text_groups": {h: refs for h, refs in sorted(text_groups.items()) if len(refs) > 1},
        "splits_created": False, "model_trained": False,
    }


def audit_archive(path: Path) -> AuditResult:
    metadata, readme, raw_tables = load_archive(path)
    tables = {name: [Record(name, i, raw) for i, raw in enumerate(rows, 1)] for name, rows in raw_tables.items()}
    for rows in tables.values():
        for row in rows:
            normalize(row)
        deduplicate(rows)
    indexes = validate_references(tables)
    for name in ("submissions", "calibration"):
        for row in tables[name]:
            validate_work(row, indexes)
    for row in tables["appeals"]:
        # Existence only: a submission's bad labels do not erase its appeal record.
        if row.normalized["submission_id"] not in indexes["submissions"]:
            row.errors.add("submission_id:missing_join")
        if row.normalized["filed_at"] is None:
            row.errors.add("filed_at:required")
        compare_order(row, "filed_at", "resolved_at")
    appealed = {r.raw["submission_id"] for r in tables["appeals"] if r.dedup_action != "duplicate"}
    for row in tables["submissions"]:
        if row.raw["appeal_flag"] == "1" and row.raw["submission_id"] not in appealed:
            row.warnings.add("appeal_flag:missing_appeal_record")
    subsets = classify(tables)
    return AuditResult(metadata, readme, tables, subsets, build_report(metadata, tables, subsets))
