"""Synthetic packs exercise integrity and eligibility independently of source counts."""

from copy import deepcopy
import csv
from datetime import datetime
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import zipfile

import pytest

from learnloop.data import audit_archive, prepare_archive
from learnloop.data.archive import COLUMNS, FILES, DataPackError
from learnloop.data.parsing import normalize_course, normalize_grade_band, parse_date, parse_scores

CRITERIA = ["position", "reasoning", "evidence"]


@pytest.fixture
def pack():
    def row(table, **values):
        return dict.fromkeys(COLUMNS[table].split(), "") | values
    return {
        "assignments": [row("assignments", assignment_id="AN1", course="AN", module="1", prompt="Explain a metric.", criteria=";".join(CRITERIA), active_from="2025-01-01", active_to="2025-12-31")],
        "rubrics": [row("rubrics", assignment_id="AN1", criterion=c, band=str(b), descriptor="A descriptor") for c in CRITERIA for b in range(1, 5)],
        "cohorts": [row("cohorts", cohort_id="C1", course="AN", start_date="2025-01-01", end_date="2025-12-31")],
        "instructors": [row("instructors", instructor_id=t, course="AN", joined="before 2024-07") for t in ("T1", "T2")],
        "submissions": [row("submissions", submission_id="S1", sample_part="archive", student_id="U1", cohort_id="C1", course="AN", assignment_id="AN1", module="1", submitted_at="2025-03-01 10:00:00", text="  Exact\r\ntext with café 🐍  ", instructor_id="T1", feedback_at="2025-03-02 10:00:00", rubric_scores=json.dumps(dict.fromkeys(CRITERIA, 3)), grade_band="Merit", appeal_flag="1")],
        "calibration": [row("calibration", calibration_id="K1", course="AN", assignment_id="AN1", submitted_at="2025-03-01 10:00:00", text="Calibration text", instructor_a="T1", instructor_b="T2", rubric_scores_a=json.dumps(dict.fromkeys(CRITERIA, 3)), rubric_scores_b=json.dumps(dict.fromkeys(CRITERIA, 2)), grade_band_a="Merit", grade_band_b="Pass")],
        "appeals": [row("appeals", appeal_id="P1", submission_id="S1", filed_at="2025-03-03 10:00:00", resolved_at="2025-03-04 10:00:00", outcome="grade_unchanged", grade_band_before="Merit", grade_band_after="Merit")],
        "platform_monthly": [row("platform_monthly", month="2025-03")],
    }


def write_pack(path, tables, extra=None):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("pack/README.md", "# LearnLoop data pack v1 (synthetic)\nSynthetic test fixture, not the provided archive.\n")
        for table, rows in tables.items():
            s = io.StringIO(newline="")
            writer = csv.DictWriter(s, COLUMNS[table].split())
            writer.writeheader()
            writer.writerows(rows)
            payload = s.getvalue().encode()
            if FILES[table].endswith(".gz"):
                payload = gzip.compress(payload, mtime=0)
            z.writestr("pack/" + FILES[table], payload)
        if extra:
            z.writestr(*extra)
    return path


def run(tmp_path, pack):
    return audit_archive(write_pack(tmp_path / "pack.zip", pack))


@pytest.mark.parametrize("value,expected", [
    ("2025-03-01 10:00:00", datetime(2025, 3, 1, 10)),
    ("01.03.2025 10:00", datetime(2025, 3, 1, 10)),
    ("2025-03-01", datetime(2025, 3, 1)),
])
def test_date_formats_are_typed_and_timezone_unspecified(value, expected):
    assert parse_date(value) == expected
    assert parse_date(value).tzinfo is None


def test_explicit_offset_is_preserved_and_unsupported_locale_rejected():
    value = parse_date("2025-03-01T10:00:00+02:00")
    assert value.isoformat() == "2025-03-01T10:00:00+02:00"
    with pytest.raises(ValueError):
        parse_date("03/01/2025")


def test_case_normalization_and_raw_text_preservation(tmp_path, pack):
    raw = pack["submissions"][0]
    raw.update(course=" an ", grade_band="mERIt ", submitted_at="01.03.2025 10:00")
    result = run(tmp_path, pack)
    row = result.tables["submissions"][0]
    assert row.raw == raw
    assert row.normalized["course"] == "AN"
    assert row.normalized["grade_band"] == "Merit"
    assert row.normalized["text"] == raw["text"]
    assert row.normalized["text_sha256"] == hashlib.sha256(raw["text"].encode()).hexdigest()
    assert result.subsets["main_candidates"] == ["submissions:1"]
    assert result.report["main_archive_appealed_retained"] == 1
    assert normalize_course("Mk ") == "MK"
    assert normalize_grade_band(" NOT YET ") == "Not yet"
    with pytest.raises(ValueError):
        normalize_grade_band("Excellent")


def test_exact_duplicate_all_tables_use_full_keys(tmp_path, pack):
    for rows in pack.values():
        rows.append(deepcopy(rows[0]))
    result = run(tmp_path, pack)
    for name, stats in result.report["tables"].items():
        assert stats["exact_duplicates_removed"] == 1
        assert stats["quarantine_rows"] == 0
        assert stats["accounted_for"]
        assert result.tables[name][-1].duplicate_of == f"{name}:1"
    assert result.report["tables"]["rubrics"]["after_exact_dedup"] == 12


def test_conflicting_duplicates_quarantine_all_variants(tmp_path, pack):
    conflict = deepcopy(pack["submissions"][0])
    conflict["text"] = "Different work under same ID"
    pack["submissions"].append(conflict)
    result = run(tmp_path, pack)
    assert not result.subsets["main_candidates"]
    assert all(r.status == "quarantine" for r in result.tables["submissions"])
    assert result.report["tables"]["submissions"]["conflicting_rows"] == 2
    assert "submission_id:missing_join" in result.tables["appeals"][0].errors


@pytest.mark.parametrize("raw,reason", [
    ("{'position': 3}", "invalid_scores_json"),
    ('{"position":true,"reasoning":3,"evidence":3}', "invalid_score_type_or_range"),
    ('{"position":3.0,"reasoning":3,"evidence":3}', "invalid_score_type_or_range"),
    ('{"position":5,"reasoning":3,"evidence":3}', "invalid_score_type_or_range"),
    ('{"position":3,"reasoning":3,"wrong":3}', "criterion_mismatch"),
    ('{"position":3,"position":4,"reasoning":3,"evidence":3}', "invalid_scores_json"),
    ('{"position":NaN}', "invalid_scores_json"),
])
def test_invalid_scores_are_quarantined_without_repair(tmp_path, pack, raw, reason):
    pack["submissions"][0]["rubric_scores"] = raw
    result = run(tmp_path, pack)
    row = result.tables["submissions"][0]
    assert f"rubric_scores:{reason}" in row.errors
    assert row.raw["rubric_scores"] == raw
    assert row.normalized["rubric_scores"] is None
    assert not result.subsets["main_candidates"]


def test_empty_and_ungraded_rows_survive_with_reasons(tmp_path, pack):
    pack["submissions"][0]["text"] = " \n\t"
    second = deepcopy(pack["submissions"][0])
    second.update(submission_id="S2", text="Ungraded source", rubric_scores="", grade_band="", instructor_id="", feedback_at="")
    pack["submissions"].append(second)
    result = run(tmp_path, pack)
    assert len(result.tables["submissions"]) == 2
    assert "empty_text" in result.tables["submissions"][0].errors
    assert result.subsets["ungraded"] == ["submissions:2"]
    assert result.tables["submissions"][1].status == "retained"
    assert "ungraded" in result.tables["submissions"][1].main_exclusion_reasons


@pytest.mark.parametrize("field", ["assignment_id", "cohort_id", "instructor_id"])
def test_missing_join_is_explained(tmp_path, pack, field):
    pack["submissions"][0][field] = "MISSING"
    result = run(tmp_path, pack)
    assert f"{field}:missing_join" in result.tables["submissions"][0].errors
    assert not result.subsets["main_candidates"]


@pytest.mark.parametrize("table,field", [("assignments", "assignment_id"), ("cohorts", "cohort_id"), ("instructors", "instructor_id")])
def test_course_disagreement_is_rejected(tmp_path, pack, table, field):
    pack[table][0]["course"] = "MK"
    result = run(tmp_path, pack)
    assert f"{field}:course_mismatch" in result.tables["submissions"][0].errors


def test_incomplete_rubric_propagates_to_work(tmp_path, pack):
    pack["rubrics"].pop()
    result = run(tmp_path, pack)
    assert "rubric:incomplete_four_levels" in result.tables["assignments"][0].errors
    assert "assignment_id:invalid_reference" in result.tables["submissions"][0].errors


@pytest.mark.parametrize("timestamp,valid", [("2025-12-31 23:59:59", True), ("01.01.2026 00:01", False), ("31.12.2024 23:59", False)])
def test_assignment_dates_are_compared_as_dates(tmp_path, pack, timestamp, valid):
    pack["submissions"][0].update(submitted_at=timestamp, feedback_at="")
    result = run(tmp_path, pack)
    assert bool(result.subsets["main_candidates"]) is valid


def test_mixed_timezone_comparison_is_not_guessed(tmp_path, pack):
    pack["assignments"][0]["active_from"] = "2025-01-01T00:00:00+03:00"
    result = run(tmp_path, pack)
    assert "assignment:incomparable_timezones" in result.tables["submissions"][0].errors


def test_grade_mismatch_is_not_silently_overwritten(tmp_path, pack):
    pack["submissions"][0]["grade_band"] = "Pass"
    result = run(tmp_path, pack)
    row = result.tables["submissions"][0]
    assert row.normalized["grade_band"] == "Pass"
    assert row.normalized["computed_grade_band"] == "Merit"
    assert "grade_band:recomputed_mismatch" in row.errors
    assert result.report["tables"]["submissions"]["label_checks"]["rubric_scores"]["mismatches_archive"] == 1


def test_special_views_overlap_but_do_not_enter_main(tmp_path, pack):
    base = pack["submissions"][0]
    for i, change in enumerate([{"sample_part": "appeal_extra"}, {"instructor_id": "PILOT"}, {"sample_part": "appeal_extra", "rubric_scores": "", "grade_band": ""}], 2):
        pack["submissions"].append(base | {"submission_id": f"S{i}"} | change)
    result = run(tmp_path, pack)
    assert result.subsets["main_candidates"] == ["submissions:1"]
    assert result.subsets["appeal_challenge"] == ["submissions:2", "submissions:4"]
    assert result.subsets["legacy_pilot"] == ["submissions:3"]
    assert result.subsets["ungraded"] == ["submissions:4"]
    assert result.report["main_exclusions"]["pairwise_intersections"]["not_main_archive & ungraded"] == 1


@pytest.mark.parametrize("name", ["../escape.txt", "/absolute.txt", "C:/drive.txt", "pack/../../escape", "pack\\escape", "pack/README.md"])
def test_unsafe_or_duplicate_zip_paths_rejected(tmp_path, pack, name):
    path = write_pack(tmp_path / "unsafe.zip", pack, (name, "bad"))
    with pytest.raises(DataPackError):
        audit_archive(path)
    assert not (tmp_path / "escape.txt").exists()


def test_symlink_zip_rejected(tmp_path, pack):
    member = zipfile.ZipInfo("pack/link")
    member.create_system = 3
    member.external_attr = (stat.S_IFLNK | 0o777) << 16
    path = write_pack(tmp_path / "symlink.zip", pack, (member, "../../target"))
    with pytest.raises(DataPackError):
        audit_archive(path)


def test_bounded_gzip_expansion(tmp_path, pack, monkeypatch):
    import learnloop.data.archive as archive
    path = write_pack(tmp_path / "bounded.zip", pack)
    # Allow compressed ZIP members, but forbid the larger inflated submissions CSV.
    with zipfile.ZipFile(path) as z:
        limit = max(i.file_size for i in z.infolist())
    pack["submissions"][0]["text"] = "x" * (limit * 10)
    write_pack(path, pack)
    monkeypatch.setattr(archive, "MAX_MEMBER", limit + 100)
    with pytest.raises(DataPackError):
        audit_archive(path)


def tree_hashes(path):
    return {str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest() for p in path.rglob("*") if p.is_file()}


def test_repeatable_lossless_artifacts_and_reference_differences(tmp_path, pack):
    pack["submissions"].append(deepcopy(pack["submissions"][0]))
    path = write_pack(tmp_path / "source.zip", pack)
    before = path.read_bytes()
    out, reports = tmp_path / "out", tmp_path / "reports"
    result = prepare_archive(path, out, reports)
    first = (tree_hashes(out), tree_hashes(reports))
    prepare_archive(path, out, reports)
    assert first == (tree_hashes(out), tree_hashes(reports))
    assert path.read_bytes() == before
    assert result.metadata["sha256"] == hashlib.sha256(before).hexdigest()
    assert not result.metadata["matches_reference"]
    assert result.report["reference_comparison"]["submissions"]["raw_delta"] != 0
    ledger = next(out.rglob("records.jsonl"))
    records = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert len(records) == sum(map(len, pack.values()))
    assert [r["raw"] for r in records if r["table"] == "submissions"] == pack["submissions"]
    assert all(v["accounted_for"] for v in result.report["tables"].values())
    assert result.report["main_exclusions"]["reconciles"]


def test_cli_env_and_argument_precedence(tmp_path, pack):
    path = write_pack(tmp_path / "pack.zip", pack)
    env = os.environ | {"LEARNLOOP_DATA_ARCHIVE": str(path)}
    command = [sys.executable, "-m", "learnloop", "prepare", "--output-dir", str(tmp_path / "out"), "--report-dir", str(tmp_path / "reports")]
    assert subprocess.run(command, env=env, capture_output=True).returncode == 0
    env["LEARNLOOP_DATA_ARCHIVE"] = "missing.zip"
    assert subprocess.run(command + ["--data-archive", str(path)], env=env, capture_output=True).returncode == 0
    assert subprocess.run(command, env=env, capture_output=True).returncode == 1
    env.pop("LEARNLOOP_DATA_ARCHIVE")
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    assert result.returncode == 2
    assert "LEARNLOOP_DATA_ARCHIVE" in result.stderr


def test_selective_archive_reader_never_reads_unselected_csv(tmp_path, pack, monkeypatch):
    from learnloop.data.archive import load_archive
    path=write_pack(tmp_path/'selected.zip',pack)
    original=zipfile.ZipFile.read
    opened=[]
    def guarded(self,name,*args,**kwargs):
        opened.append(str(name))
        assert not str(name).endswith(('submissions.csv.gz','appeals.csv'))
        return original(self,name,*args,**kwargs)
    monkeypatch.setattr(zipfile.ZipFile,'read',guarded)
    metadata,_,tables=load_archive(path,only_tables=('calibration','assignments','rubrics','instructors'))
    assert set(tables)=={'calibration','assignments','rubrics','instructors'}
    assert len(tables['calibration'])==1
    assert set(metadata['selected_tables'])==set(tables)
    assert len(opened)==5


def test_selective_archive_reader_refuses_invalid_selection(tmp_path):
    from learnloop.data.archive import load_archive
    for tables in [(),('calibration','calibration'),('unknown',)]:
        with pytest.raises(DataPackError,match='known, unique'):
            load_archive(tmp_path/'never-opened.zip',only_tables=tables)
