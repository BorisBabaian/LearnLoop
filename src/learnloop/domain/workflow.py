"""Frontend workflow request contracts 1.3.0; never contain archive labels/config paths."""
from typing import Annotated
from pydantic import Field, StrictBool, StrictInt, StringConstraints, model_validator
from learnloop.domain.contracts import GradingInput, Hash
from learnloop.domain.inputs import Band, CriterionName, StrictRecord
from learnloop.domain.runs import RequestedMode

Key = Annotated[str, StringConstraints(min_length=1, max_length=128, pattern=r'^[A-Za-z0-9_.:-]+$')]
Pseudonym = Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r'^[\w.-]+$')]
Reason = Annotated[str, StringConstraints(min_length=1, max_length=2000, pattern=r'\S')]


class SubmissionCreate(StrictRecord):
    input: GradingInput
    data_version: Annotated[str, StringConstraints(min_length=1, max_length=128)] = 'manual-input-v1'
    source_hash: Hash | None = None


class AnalysisStart(StrictRecord):
    idempotency_key: Key
    requested_mode: RequestedMode = 'local_ml'


class ReviewStart(StrictRecord):
    idempotency_key: Key
    reviewer_pseudonym: Pseudonym
    run_id: Key | None = None


class ReviewDraft(StrictRecord):
    expected_revision: Annotated[StrictInt, Field(ge=0)]
    scores: dict[CriterionName, Band] = Field(default_factory=dict)
    feedback: str = Field(default='', max_length=20000)
    correction_reasons: dict[CriterionName, Reason] = Field(default_factory=dict)


class ReviewFinalize(StrictRecord):
    idempotency_key: Key
    expected_revision: Annotated[StrictInt, Field(ge=0)]
    human_feedback_confirmed: StrictBool

    @model_validator(mode='after')
    def explicit_human_action(self):
        if not self.human_feedback_confirmed:
            raise ValueError('Explicit confirmation of human-authored feedback is required')
        return self
