"""Bounded in-memory ZIP/CSV reader. Never extracts archive paths to disk."""

import csv
import gzip
import hashlib
import io
from pathlib import Path, PurePosixPath
import stat
import zipfile

REFERENCE_SHA256 = "0b08f019e3c3a24efafd788e363a4dd86eac0f6bdfecdac7cf481378eebb4129"
MAX_ARCHIVE = 64 * 1024 * 1024
MAX_MEMBER = 64 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024
KEYS = {
    "submissions": ("submission_id",), "assignments": ("assignment_id",),
    "rubrics": ("assignment_id", "criterion", "band"),
    "calibration": ("calibration_id",), "appeals": ("appeal_id",),
    "cohorts": ("cohort_id",), "instructors": ("instructor_id",),
    "platform_monthly": ("month",),
}
FILES = {name: name + ".csv" for name in KEYS}
FILES.update(submissions="submissions.csv.gz", calibration="calibration_pairs.csv")
COLUMNS = {
    "submissions": "submission_id sample_part student_id cohort_id course assignment_id module submitted_at text plagiarism_pct instructor_id feedback_at days_to_feedback grading_minutes rubric_scores grade_band feedback_text appeal_flag",
    "assignments": "assignment_id course course_name module title prompt criteria active_from active_to",
    "rubrics": "assignment_id criterion criterion_name band band_label descriptor",
    "calibration": "calibration_id course assignment_id submitted_at text instructor_a rubric_scores_a grade_band_a instructor_b rubric_scores_b grade_band_b",
    "appeals": "appeal_id submission_id filed_at appeal_text outcome resolved_at grade_band_before grade_band_after reviewer_note",
    "cohorts": "cohort_id course start_date end_date students_enrolled submissions median_days_to_feedback completion_rate satisfaction survey_responses",
    "instructors": "instructor_id course joined left in_archive_panel in_calibration_exercise submissions_graded_12m",
    "platform_monthly": "month submissions active_instructors median_days_to_feedback p90_days_to_feedback mean_grading_minutes appeals_filed appeals_resolved appeals_grade_changed",
}


class DataPackError(ValueError):
    """Archive cannot be safely or unambiguously interpreted; no success outputs."""


def load_archive(path: Path, *, only_tables: tuple[str, ...] | None = None) -> tuple[dict, str, dict[str, list[dict[str, str]]]]:
    if only_tables is not None and (not only_tables or len(set(only_tables)) != len(only_tables) or set(only_tables) - FILES.keys()):
        raise DataPackError("Select a nonempty set of known, unique tables.")
    with path.open("rb") as stream:
        blob = stream.read(MAX_ARCHIVE + 1)
    if len(blob) > MAX_ARCHIVE:
        raise DataPackError("Archive exceeds the 64 MiB limit.")
    digest = hashlib.sha256(blob).hexdigest()
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            members = archive.infolist()
            if len(members) > 100 or sum(m.file_size for m in members) > MAX_TOTAL:
                raise DataPackError("Archive has too many members or excessive expanded size.")
            names = set()
            for member in members:
                name = member.filename
                parts = name.rstrip("/").split("/")
                if (name in names or PurePosixPath(name).is_absolute() or "\\" in name
                    or any(p in ("", ".", "..") or ":" in p for p in parts)
                    or "\x00" in member.orig_filename or member.flag_bits & 1
                    or stat.S_ISLNK(member.external_attr >> 16)):
                    raise DataPackError("Unsafe, encrypted or duplicate ZIP member.")
                if member.file_size > MAX_MEMBER:
                    raise DataPackError("ZIP member exceeds expanded size limit.")
                names.add(name)
            readmes = [n for n in names if PurePosixPath(n).name == "README.md"]
            if len(readmes) != 1:
                raise DataPackError("Expected exactly one data-pack README.md.")
            parent = PurePosixPath(readmes[0]).parent
            manifest = {}
            expanded_total = 0

            def read(name: str, compressed: bool = False) -> str:
                nonlocal expanded_total
                if name not in names:
                    raise DataPackError(f"Missing required member: {PurePosixPath(name).name}")
                raw = archive.read(name)
                if compressed:
                    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                        raw = stream.read(MAX_MEMBER + 1)
                if len(raw) > MAX_MEMBER:
                    raise DataPackError("Expanded CSV exceeds size limit.")
                expanded_total += len(raw)
                if expanded_total > MAX_TOTAL:
                    raise DataPackError("Expanded tables exceed total size limit.")
                manifest[PurePosixPath(name).name] = {"sha256_decoded_bytes": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
                return raw.decode("utf-8-sig")

            readme = read(readmes[0])
            tables = {}
            schema_differences = {}
            for table, filename in FILES.items():
                if only_tables is not None and table not in only_tables:
                    continue
                content = read(str(parent / filename), filename.endswith(".gz"))
                reader = csv.DictReader(io.StringIO(content, newline=""), strict=True)
                fields = reader.fieldnames or []
                if len(fields) != len(set(fields)) or any(not f for f in fields):
                    raise DataPackError(f"Duplicate/empty CSV header in {table}.")
                missing = sorted(set(COLUMNS[table].split()) - set(fields))
                extra = sorted(set(fields) - set(COLUMNS[table].split()))
                if missing:
                    raise DataPackError(f"Schema differs in {table}; missing columns: {', '.join(missing)}")
                schema_differences[table] = {"extra_columns": extra}
                tables[table] = []
                for number, row in enumerate(reader, 1):
                    if None in row or any(v is None for v in row.values()):
                        raise DataPackError(f"Malformed CSV width in {table}, data row {number}.")
                    tables[table].append(row)
            expected_members = {str(parent / f) for f in FILES.values()} | {readmes[0]}
            metadata = {
                "sha256": digest, "reference_sha256": REFERENCE_SHA256,
                "matches_reference": digest == REFERENCE_SHA256,
                "readme_title": readme.splitlines()[0] if readme else "",
                "members": manifest, "schema_differences": schema_differences,
                "extra_members": sorted(n for n in names - expected_members if not n.endswith("/")),
            }
            if only_tables is not None:
                metadata["selected_tables"] = list(tables)
                metadata["selection_note"] = "Unselected CSV members were not decompressed or parsed."
            return metadata, readme, tables
    except (zipfile.BadZipFile, UnicodeError, csv.Error, EOFError, OSError) as exc:
        raise DataPackError(f"Cannot decode data pack ({type(exc).__name__}).") from exc
