"""Service envelope 1.1.0; component contracts 1.0.0 remain immutable."""
from typing import Literal
from pydantic import Field, StrictInt, model_validator
from learnloop.domain.contracts import GradingInput, OverallResult, ValidationOutcome, AcceptedCriterion, Text
from learnloop.domain.inputs import StrictRecord, CriterionName, Band

RequestedMode = Literal['local_ml', 'llm', 'hybrid']
EffectiveMode = Literal['local_ml', 'llm', 'hybrid', 'local_ml_fallback', 'manual']
RunState = Literal['queued', 'running', 'succeeded', 'needs_manual_review', 'failed']
TERMINAL = ('succeeded', 'needs_manual_review', 'failed')
DISAGREEMENT_POLICY = 'criterion_delta_gte_2_or_different_band_v1'


class DraftInput(StrictRecord):
    scores: dict[CriterionName, Band] = Field(default_factory=dict)
    feedback: str = Field(default='', max_length=20000)
    expected_revision: StrictInt = Field(default=0, ge=0)


class RunRequest(StrictRecord):
    schema_version: Literal['1.1.0'] = '1.1.0'
    input: GradingInput
    requested_mode: RequestedMode = 'local_ml'
    review_id: Text | None = None
    draft: DraftInput | None = None

    @model_validator(mode='after')
    def applicable_draft(self):
        if self.draft and not set(self.draft.scores) <= {c.criterion for c in self.input.criteria}:
            raise ValueError('Draft scores must belong to applicable criteria')
        return self


class ComponentResult(StrictRecord):
    outcome: ValidationOutcome
    # Individually validated, not an accepted overall response; never aggregate.
    valid_parts: list[AcceptedCriterion] = Field(default_factory=list)


class RunResponse(StrictRecord):
    schema_version: Literal['1.1.0'] = '1.1.0'
    run_id: Text
    review_id: Text
    request_id: Text
    requested_mode: RequestedMode
    effective_mode: EffectiveMode | None
    state: RunState
    primary: OverallResult | None = None
    components: dict[Literal['local_ml', 'llm'], ComponentResult] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    disagreement: bool = False
    disagreement_criteria: list[CriterionName] = Field(default_factory=list)
    disagreement_policy: Literal['criterion_delta_gte_2_or_different_band_v1'] = DISAGREEMENT_POLICY
    manual_review_required: Literal[True] = True
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None

    @model_validator(mode='after')
    def complete_primary(self):
        allowed = {'local_ml': {'local_ml', 'manual'}, 'llm': {'llm', 'manual'},
                   'hybrid': {'hybrid', 'llm', 'local_ml_fallback', 'manual'}}
        if self.state in TERMINAL:
            if self.effective_mode not in allowed[self.requested_mode] or self.completed_at is None:
                raise ValueError('Terminal run needs an honest effective mode and completion timestamp')
        elif self.effective_mode is not None or self.primary is not None or self.completed_at is not None:
            raise ValueError('Pending run cannot claim a completed result')
        if self.primary is not None and (self.primary.grade_band is None or self.primary.validation_status != 'accepted'):
            raise ValueError('Partial responses cannot be the primary full grade')
        if self.state == 'succeeded' and self.primary is None:
            raise ValueError('Success needs a complete suggestion')
        if self.effective_mode == 'manual' and self.primary is not None:
            raise ValueError('Manual mode has no numerical primary')
        if self.primary is not None:
            selected = 'local_ml' if self.effective_mode in ('local_ml', 'local_ml_fallback') else 'llm'
            component = self.components.get(selected)
            if component is None or component.outcome.accepted_result != self.primary:
                raise ValueError('Primary must identify an actual validated component result')
        if self.effective_mode == 'hybrid' and not all(
            mode in self.components and self.components[mode].outcome.accepted_result is not None
            and self.components[mode].outcome.accepted_result.grade_band is not None for mode in ('local_ml', 'llm')
        ):
            raise ValueError('Hybrid requires both full component results')
        if self.effective_mode == 'local_ml_fallback':
            if self.requested_mode != 'hybrid' or self.primary is None or self.primary.effective_mode != 'local_ml':
                raise ValueError('Fallback must explicitly identify local ML')
            if 'llm_unavailable_local_ml_fallback' not in self.warnings:
                raise ValueError('Fallback cannot be silent')
        return self
