"""Legacy model-only allowlist; public versioned GradingInput is in contracts.py.

The historical class name stays stable for frozen exports and existing callers.
Routing identifiers and targets never enter this model payload.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from learnloop.domain.grading import GradeBand, grade_band_from_scores

Band = Annotated[StrictInt, Field(ge=1, le=4)]
Nonempty = Annotated[str, Field(min_length=1)]
CriterionName = Literal["position", "reasoning", "evidence", "independent_thinking", "structure", "language"]


class StrictRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class AssignmentInput(StrictRecord):
    title: Nonempty
    prompt: Nonempty


class RubricLevel(StrictRecord):
    band: Band
    label: Nonempty
    descriptor: Nonempty


class RubricCriterion(StrictRecord):
    criterion: CriterionName
    name: Nonempty
    levels: list[RubricLevel]

    @model_validator(mode="after")
    def complete_levels(self):
        if len(self.levels) != 4 or {x.band for x in self.levels} != {1, 2, 3, 4}:
            raise ValueError("Exactly four unique rubric levels are required.")
        return self


class GradingInput(StrictRecord):
    text: Nonempty
    assignment: AssignmentInput
    rubric: list[RubricCriterion]

    @model_validator(mode="after")
    def complete_rubric(self):
        if not self.text.strip():
            raise ValueError("Source text must not be blank.")
        if not 3 <= len(self.rubric) <= 5 or len({c.criterion for c in self.rubric}) != len(self.rubric):
            raise ValueError("Three to five distinct criteria are required.")
        return self


class InferenceRecord(StrictRecord):
    """Storage envelope; model adapters receive only .input, never this envelope."""

    submission_id: Nonempty
    input: GradingInput


class GradingTarget(StrictRecord):
    submission_id: Nonempty
    rubric_scores: dict[CriterionName, Band]
    grade_band: GradeBand

    @model_validator(mode="after")
    def consistent_band(self):
        if grade_band_from_scores(self.rubric_scores) != self.grade_band:
            raise ValueError("Target band disagrees with criterion scores.")
        return self

# Preferred descriptive name for new model-adapter code.
ModelInput = GradingInput
