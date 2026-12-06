"""Lossless-source normalization. No inferred labels or assumed timezone."""

from datetime import datetime
import json
import re

COURSES = {"AN", "MK", "UX", "PM", "FN", "PL"}
CRITERIA = {"position", "reasoning", "evidence", "independent_thinking", "structure", "language"}
GRADE_BANDS = {"not yet": "Not yet", "pass": "Pass", "merit": "Merit", "distinction": "Distinction"}


def normalize_course(value: str) -> str:
    result = value.strip().upper()
    if result not in COURSES:
        raise ValueError("unknown_course")
    return result


def normalize_grade_band(value: str) -> str | None:
    if not value.strip():
        return None
    try:
        return GRADE_BANDS[value.strip().casefold()]
    except KeyError:
        raise ValueError("unknown_grade_band") from None


def parse_date(value: str) -> datetime | None:
    """ISO calendar date/timestamp or DD.MM.YYYY HH:MM; preserve explicit offset.

    Naive input stays naive. Month-only values have a separate parser.
    ISO basic/week dates and arbitrary locale formats are deliberately rejected.
    """
    value = value.strip()
    if not value:
        return None
    if re.fullmatch(r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}", value):
        return datetime.strptime(value, "%d.%m.%Y %H:%M")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?)?", value):
        return datetime.fromisoformat(value)
    raise ValueError("unsupported_date_format")


def parse_month(value: str) -> datetime | None:
    if not value.strip():
        return None
    if not re.fullmatch(r"\d{4}-\d{2}", value.strip()):
        raise ValueError("unsupported_month_format")
    return datetime.strptime(value.strip(), "%Y-%m")


def parse_scores(value: str, criteria: list[str] | None = None) -> dict[str, int]:
    def object_pairs(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = item
        return result

    def invalid_constant(_):
        raise ValueError("nonfinite_json_number")

    try:
        result = json.loads(value, object_pairs_hook=object_pairs, parse_constant=invalid_constant)
    except (ValueError, RecursionError):
        raise ValueError("invalid_scores_json") from None
    if not isinstance(result, dict) or not result:
        raise ValueError("invalid_scores_object")
    if any(type(v) is not int or not 1 <= v <= 4 for v in result.values()):
        raise ValueError("invalid_score_type_or_range")
    if criteria is not None and set(result) != set(criteria):
        raise ValueError("criterion_mismatch")
    return result


def outside_window(moment: datetime, boundary: datetime, raw_boundary: str, *, end: bool) -> bool:
    # Date-only validity includes the entire source calendar day, including active_to.
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_boundary.strip()):
        return moment.date() > boundary.date() if end else moment.date() < boundary.date()
    if (moment.tzinfo is None) != (boundary.tzinfo is None):
        raise ValueError("incomparable_timezones")
    return moment > boundary if end else moment < boundary
