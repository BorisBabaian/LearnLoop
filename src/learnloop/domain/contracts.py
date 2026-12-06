"""Public contracts v1.0.0. Model-only legacy payloads remain in inputs.py."""
from datetime import datetime
import hashlib
import html
import json
from typing import Annotated, Literal

from pydantic import AwareDatetime, BeforeValidator, Field, StrictInt, StringConstraints, model_validator

from learnloop.domain.grading import GradeBand, grade_band_from_scores
from learnloop.domain.inputs import Band, CriterionName, GradingInput as ModelInput, StrictRecord

CONTRACT_VERSION = '1.0.0'
Text = Annotated[str, StringConstraints(min_length=1, pattern=r'\S')]
Hash = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{64}$')]
NonnegativeInt = Annotated[StrictInt, Field(ge=0)]
NonnegativeFloat = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Mode = Literal['local_ml', 'llm', 'hybrid', 'replay']


def as_tuple(value):
    return tuple(value) if isinstance(value, list) else value


def iso_datetime(value):
    # FastAPI validates parsed JSON in Python mode; allow ISO strings explicitly,
    # never numeric timestamps or naive-zone assumptions.
    return datetime.fromisoformat(value) if isinstance(value, str) else value


ISODateTime = Annotated[AwareDatetime, BeforeValidator(iso_datetime)]


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


class Descriptor(StrictRecord):
    band: Band
    descriptor: Text


class ApplicableCriterion(StrictRecord):
    criterion: CriterionName
    name: Text
    descriptors: Annotated[tuple[Descriptor, ...], BeforeValidator(as_tuple), Field(min_length=4, max_length=4)]

    @model_validator(mode='after')
    def complete(self):
        if {d.band for d in self.descriptors} != {1, 2, 3, 4}:
            raise ValueError('Exactly four distinct bands are required')
        return self


def rubric_hash(version: str, criteria) -> str:
    # Ordered criteria/descriptors are part of the versioned representation.
    data = {'rubric_version': version, 'criteria': [c.model_dump(mode='json') if isinstance(c, ApplicableCriterion) else c for c in criteria]}
    return text_hash(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':')))


class GradingInput(StrictRecord):
    schema_version: Literal['1.0.0'] = CONTRACT_VERSION
    request_id: Text
    submission_id: Text
    text: Text
    text_hash: Hash
    assignment_id: Text
    prompt: Text
    rubric_version: Text
    rubric_hash: Hash
    criteria: Annotated[tuple[ApplicableCriterion, ...], BeforeValidator(as_tuple), Field(min_length=3, max_length=5)]

    @model_validator(mode='after')
    def verify_integrity(self):
        if len({c.criterion for c in self.criteria}) != len(self.criteria):
            raise ValueError('Duplicate applicable criterion')
        if text_hash(self.text) != self.text_hash:
            raise ValueError('Text checksum mismatch; do not normalize the original text')
        if rubric_hash(self.rubric_version, self.criteria) != self.rubric_hash:
            raise ValueError('Rubric checksum mismatch')
        return self

    def to_model_input(self) -> ModelInput:
        # Request/submission/assignment IDs and hashes never reach the model.
        return ModelInput.model_validate({'text': self.text, 'assignment': {'title': 'Assignment', 'prompt': self.prompt},
            'rubric': [{'criterion': c.criterion, 'name': c.name, 'levels': [
                {'band': d.band, 'label': str(d.band), 'descriptor': d.descriptor} for d in c.descriptors]} for c in self.criteria]})


def from_legacy(value: ModelInput, request_id: str) -> GradingInput:
    criteria = [ApplicableCriterion(criterion=c.criterion, name=c.name,
                 descriptors=tuple(Descriptor(band=d.band, descriptor=d.descriptor) for d in c.levels)) for c in value.rubric]
    return GradingInput(request_id=request_id, submission_id='legacy-' + request_id, text=value.text,
        text_hash=text_hash(value.text), assignment_id='legacy-unversioned', prompt=value.assignment.prompt,
        rubric_version='legacy-unversioned', rubric_hash=rubric_hash('legacy-unversioned', criteria), criteria=tuple(criteria))


class CriterionSuggestion(StrictRecord):
    model_config = {'json_schema_extra': {'allOf': [
        {'if': {'properties': {'status': {'const': 'abstain'}}},
         'then': {'properties': {'score': {'type': 'null'}}},
         'else': {'properties': {'score': {'type': 'integer', 'minimum': 1, 'maximum': 4}}}}
    ]}}
    criterion: CriterionName
    score: Band | None
    short_rationale: str = Field(max_length=2000)
    evidence: list[Text] = Field(max_length=20)
    status: Literal['scored', 'abstain']
    warnings: list[str] = Field(max_length=20)

    @model_validator(mode='after')
    def abstention(self):
        if (self.status == 'abstain') != (self.score is None):
            raise ValueError('Null score is required exactly when abstaining')
        return self


class ModelResponse(StrictRecord):
    criteria: list[CriterionSuggestion] = Field(min_length=1, max_length=6)
    # LLM does NOT return offsets, overall band, mode, usage or source versions.


class EvidenceSpan(StrictRecord):
    start: NonnegativeInt
    end: NonnegativeInt
    exact_match: Literal[True] = True

    @model_validator(mode='after')
    def positive_length(self):
        if self.end <= self.start:
            raise ValueError('Empty/reversed evidence span')
        return self


class VerifiedEvidence(StrictRecord):
    quote: Text
    occurrences: list[EvidenceSpan] = Field(min_length=1)
    ambiguous: bool
    offset_unit: Literal['python_code_points'] = 'python_code_points'


class SafeSegment(StrictRecord):
    start: NonnegativeInt
    end: NonnegativeInt
    escaped_text: str
    highlighted: bool


class AcceptedCriterion(StrictRecord):
    model_config = CriterionSuggestion.model_config
    criterion: CriterionName
    score: Band | None
    short_rationale: str  # HTML-escaped display text; raw rationale remains in audit.
    evidence: list[VerifiedEvidence]
    status: Literal['scored', 'abstain']
    warnings: list[str]  # HTML-escaped.
    evidence_status: Literal['verified', 'not_provided', 'unavailable_in_local_ml']
    segments: list[SafeSegment]

    @model_validator(mode='after')
    def score_status(self):
        if (self.status == 'abstain') != (self.score is None):
            raise ValueError('Score/status mismatch')
        return self


class ValidationIssue(StrictRecord):
    code: str
    severity: Literal['error', 'warning']
    path: str


class SourceVersions(StrictRecord):
    contract: Literal['1.0.0'] = CONTRACT_VERSION
    model: str
    prompt: str
    assignment_id: str
    prompt_hash: Hash
    rubric_version: str
    rubric_hash: Hash
    text_hash: Hash


class Usage(StrictRecord):
    input_tokens: NonnegativeInt | None = None
    output_tokens: NonnegativeInt | None = None
    model_fee_usd: NonnegativeFloat | None = None


class Latency(StrictRecord):
    total_ms: NonnegativeFloat


class Timestamps(StrictRecord):
    started_at: ISODateTime
    completed_at: ISODateTime

    @model_validator(mode='after')
    def chronological(self):
        if self.completed_at < self.started_at:
            raise ValueError('Timestamps out of order')
        return self


class OverallResult(StrictRecord):
    schema_version: Literal['1.0.0'] = CONTRACT_VERSION
    run_id: Text
    request_id: Text
    submission_id: Text
    requested_mode: Mode
    effective_mode: Mode
    execution: Literal['inference', 'validation_only']
    source_versions: SourceVersions
    criteria: list[AcceptedCriterion] = Field(min_length=3, max_length=5)
    grade_band: GradeBand | None
    validation_status: Literal['accepted', 'needs_review']
    issues: list[ValidationIssue]
    usage: Usage
    latency: Latency
    timestamps: Timestamps
    manual_review_required: Literal[True] = True

    @model_validator(mode='after')
    def consistent_overall(self):
        if not self.criteria or len({c.criterion for c in self.criteria}) != len(self.criteria):
            raise ValueError('Missing or duplicate criterion')
        complete = all(c.status == 'scored' for c in self.criteria)
        expected = grade_band_from_scores({c.criterion: c.score for c in self.criteria}) if complete else None
        if self.grade_band != expected:
            raise ValueError('Overall label disagrees with scores')
        if any(i.severity == 'error' for i in self.issues):
            raise ValueError('An accepted result cannot hide validation errors')
        if not complete and self.validation_status != 'needs_review':
            raise ValueError('Abstention needs manual review')
        return self


class ValidationOutcome(StrictRecord):
    run_id: Text
    validation_status: Literal['accepted', 'needs_review', 'rejected']
    issues: list[ValidationIssue]
    accepted_result: OverallResult | None

    @model_validator(mode='after')
    def accepted_or_rejected(self):
        if self.validation_status == 'rejected':
            if self.accepted_result is not None or not any(i.severity == 'error' for i in self.issues):
                raise ValueError('Rejected response cannot have an accepted result')
        elif self.accepted_result is None or self.accepted_result.validation_status != self.validation_status:
            raise ValueError('Outcome/result status mismatch')
        return self


class ValidationRequest(StrictRecord):
    input: GradingInput
    raw_response: str = Field(max_length=200000)
    # This is explicitly external, unverified response validation, not an LLM call.


class GradingResponse(StrictRecord):
    review_id: Text
    outcome: ValidationOutcome


class SemanticAudit(StrictRecord):
    schema_version: Literal['1.0.0'] = CONTRACT_VERSION
    run_id: Text
    reviewer: Text
    audited_at: ISODateTime
    criterion: CriterionName
    judgment: Literal['supports_score', 'insufficient', 'contradicts_score', 'not_assessable']
    reviewed_full_essay: bool
    absence_claim_checked: bool
    notes: Text

    @model_validator(mode='after')
    def absence_needs_whole_essay(self):
        if self.absence_claim_checked and not self.reviewed_full_essay:
            raise ValueError('Checking global absence requires reviewing the whole essay')
        return self
