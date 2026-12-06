"""Grade-band aggregation from the source pack v1 README, Terms section."""

from collections.abc import Mapping
from fractions import Fraction
from typing import Literal

GradeBand = Literal["Not yet", "Pass", "Merit", "Distinction"]


def grade_band_from_scores(scores: Mapping[str, int]) -> GradeBand:
    """Aggregate validated criterion bands without rounding the mean.

    Criterion membership/completeness belongs to the rubric validator, not here.
    Strict integers prevent bool, numeric strings and continuous predictions from
    silently becoming valid rubric bands. Model adapters must discretize first.
    """
    if not scores:
        raise ValueError("At least one criterion score is required.")
    if any(not isinstance(key, str) or not key.strip() for key in scores):
        raise ValueError("Criterion identifiers must be non-empty strings.")
    if any(type(value) is not int or not 1 <= value <= 4 for value in scores.values()):
        raise ValueError("Criterion scores must be integers from 1 to 4.")
    mean = Fraction(sum(scores.values()), len(scores))
    if mean < Fraction(7, 4):
        return "Not yet"
    if mean < Fraction(5, 2):
        return "Pass"
    if mean < Fraction(17, 5):
        return "Merit"
    return "Distinction"
