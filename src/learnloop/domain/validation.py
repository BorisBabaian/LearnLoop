"""One context-aware validator for CLI/API; exact substrings, never fuzzy repair."""
from dataclasses import dataclass
from datetime import datetime, timezone
import html
import json
import time
from collections import Counter

from pydantic import ValidationError

from learnloop.domain.contracts import (
    AcceptedCriterion, CriterionSuggestion, EvidenceSpan, GradingInput, Latency, ModelResponse,
    OverallResult, SafeSegment, SourceVersions, Timestamps, Usage, ValidationIssue,
    ValidationOutcome, VerifiedEvidence, text_hash,
)
from learnloop.domain.grading import grade_band_from_scores
from learnloop.models.baseline import LocalPrediction


@dataclass(frozen=True)
class RunContext:
    run_id: str
    requested_mode: str
    effective_mode: str
    execution: str
    model_version: str
    prompt_version: str
    started_at: datetime
    completed_at: datetime
    latency_ms: float
    usage: Usage


@dataclass(frozen=True)
class ValidationAudit:
    raw_response: str | None
    response_format: str
    outcome: ValidationOutcome
    context: RunContext


def issue(code, path='', severity='error'):
    return ValidationIssue(code=code, path=path, severity=severity)


def strict_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError('duplicate_json_key')
            value[key] = item
        return value
    def no_constant(_):
        raise ValueError('nonfinite_json_number')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=no_constant)


def occurrences(text, quote):
    matches, pos = [], 0
    while True:
        start = text.find(quote, pos)
        if start < 0:
            return matches
        matches.append(EvidenceSpan(start=start, end=start + len(quote)))
        pos = start + 1  # Retain overlapping occurrences too.


def safe_segments(text, spans):
    boundaries = sorted({0, len(text), *(s.start for s in spans), *(s.end for s in spans)})
    return [SafeSegment(start=a, end=b, escaped_text=html.escape(text[a:b], quote=True),
                        highlighted=any(s.start <= a and b <= s.end for s in spans))
            for a, b in zip(boundaries, boundaries[1:]) if b > a]


def rejected(raw, context, issues, response_format):
    return ValidationAudit(raw, response_format, ValidationOutcome(run_id=context.run_id,
        validation_status='rejected', issues=issues, accepted_result=None), context)


def validate_response(value: GradingInput, raw: str, context: RunContext,
                      *, response_format='criterion_suggestions_v1') -> ValidationAudit:
    validation_clock = time.perf_counter()
    # Revalidate even objects built via model_copy/model_construct: no bypass of hashes.
    value = GradingInput.model_validate_json(value.model_dump_json())
    issues = []
    try:
        payload = strict_json(raw)
        if response_format == 'local_prediction_v0':
            if context.effective_mode != 'local_ml':
                raise ValueError('wrong_adapter_mode')
            legacy = LocalPrediction.model_validate(payload)
            if len(set(legacy.unsupported_criteria)) != len(legacy.unsupported_criteria):
                raise ValueError('duplicate_unsupported_criterion')
            suggestions = [CriterionSuggestion(criterion=c, score=s, short_rationale='', evidence=[],
                           status='scored', warnings=[]) for c, s in legacy.scores.items()]
            suggestions += [CriterionSuggestion(criterion=c, score=None, short_rationale='', evidence=[],
                            status='abstain', warnings=['unsupported_criterion']) for c in legacy.unsupported_criteria]
            response = ModelResponse(criteria=suggestions)
        elif response_format == 'criterion_suggestions_v1':
            response = ModelResponse.model_validate(payload)
        else:
            raise ValueError('unknown_response_format')
    except ValidationError as exc:
        # Do not echo arbitrary unknown field names, values, exception text or secrets.
        for error in exc.errors():
            path = '/'.join(str(p) if isinstance(p, int) or p in {'criteria', 'criterion', 'score', 'status', 'evidence', 'short_rationale', 'warnings', 'grade_band'} else 'field' for p in error['loc'])
            issues.append(issue('schema_violation:' + error['type'], path))
        return rejected(raw, context, issues, response_format)
    except (ValueError, TypeError, RecursionError):
        return rejected(raw, context, [issue('invalid_response_json_or_format')], response_format)
    required = {c.criterion for c in value.criteria}
    counts = Counter(c.criterion for c in response.criteria)
    issues += [issue('missing_criterion', c) for c in sorted(required - counts.keys())]
    issues += [issue('extra_criterion', c) for c in sorted(counts.keys() - required)]
    issues += [issue('duplicate_criterion', c) for c in sorted(c for c, n in counts.items() if n > 1)]
    accepted = {}
    for index, suggestion in enumerate(response.criteria):
        candidate, criterion_issues = validate_criterion(value, suggestion, context, index)
        issues.extend(criterion_issues)
        if candidate is not None:
            accepted[suggestion.criterion] = candidate
    if any(i.severity == 'error' for i in issues):
        return rejected(raw, context, issues, response_format)
    criteria = [accepted[c.criterion] for c in value.criteria]
    complete = all(c.status == 'scored' for c in criteria)
    state = 'accepted' if complete else 'needs_review'
    result = OverallResult(run_id=context.run_id, request_id=value.request_id, submission_id=value.submission_id,
        requested_mode=context.requested_mode, effective_mode=context.effective_mode, execution=context.execution,
        source_versions=SourceVersions(model=context.model_version, prompt=context.prompt_version,
            assignment_id=value.assignment_id, prompt_hash=text_hash(value.prompt), rubric_version=value.rubric_version,
            rubric_hash=value.rubric_hash, text_hash=value.text_hash), criteria=criteria,
        grade_band=grade_band_from_scores({c.criterion: c.score for c in criteria}) if complete else None,
        validation_status=state, issues=issues, usage=context.usage,
        latency=Latency(total_ms=context.latency_ms + (time.perf_counter()-validation_clock)*1000),
        timestamps=Timestamps(started_at=context.started_at, completed_at=max(context.completed_at, datetime.now(timezone.utc))))
    return ValidationAudit(raw, response_format, ValidationOutcome(run_id=context.run_id,
        validation_status=state, issues=issues, accepted_result=result), context)


def validate_criterion(value, suggestion, context, index):
    """One criterion's provenance checks, shared by full and partial validation."""
    issues = []
    verified, warnings = [], list(suggestion.warnings)
    if context.effective_mode == 'local_ml' and (suggestion.evidence or suggestion.short_rationale):
        issues.append(issue('unsupported_local_ml_evidence_or_rationale', f'criteria/{index}'))
    if context.effective_mode != 'local_ml' and suggestion.status == 'scored' and not suggestion.evidence:
        # Model can explicitly abstain instead of manufacturing a quote.
        issues.append(issue('missing_evidence_use_abstain', f'criteria/{index}/evidence'))
    for q_index, quote in enumerate(suggestion.evidence):
        spans = occurrences(value.text, quote)
        if not spans:
            issues.append(issue('quote_not_in_essay', f'criteria/{index}/evidence/{q_index}'))
            continue  # Entire response rejected below; never a pruned accepted result.
        ambiguous = len(spans) > 1
        verified.append(VerifiedEvidence(quote=quote, occurrences=spans, ambiguous=ambiguous))
        if ambiguous:
            issues.append(issue('ambiguous_quote_all_occurrences_retained', f'criteria/{index}/evidence/{q_index}', 'warning'))
            warnings.append('ambiguous_quote_all_occurrences_retained')
    if context.effective_mode == 'local_ml':
        warnings.append('evidence_unavailable_in_local_ml')
        evidence_status = 'unavailable_in_local_ml'
    else:
        evidence_status = 'verified' if verified else 'not_provided'
        if verified:
            warnings.append('provenance_only_human_semantic_audit_required')
            warnings.append('fragment_does_not_prove_global_absence')
    candidate = AcceptedCriterion(criterion=suggestion.criterion,
        score=suggestion.score, short_rationale=html.escape(suggestion.short_rationale, quote=True),
        evidence=verified, status=suggestion.status, warnings=[html.escape(w, quote=True) for w in warnings],
        evidence_status=evidence_status,
        segments=safe_segments(value.text, [s for q in verified for s in q.occurrences]))
    return (None if any(i.severity == 'error' for i in issues) else candidate), issues


def valid_parts(value, raw, context):
    """Salvage only independently valid scored criteria, never an overall grade.

    Keep the original rejected audit and every error. A criterion with ANY invalid
    quote is entirely excluded, even if its other quote is genuine.
    """
    value = GradingInput.model_validate_json(value.model_dump_json())
    try:
        payload = strict_json(raw)
        if not isinstance(payload, dict) or set(payload) != {'criteria'}:
            return []
        rows = payload['criteria']
        if not isinstance(rows, list) or not 1 <= len(rows) <= 6:
            return []
        counts = Counter(r.get('criterion') for r in rows if isinstance(r, dict) and isinstance(r.get('criterion'), str))
        required = {c.criterion for c in value.criteria}
        accepted = {}
        for index, row in enumerate(rows):
            try:
                suggestion = CriterionSuggestion.model_validate(row)
            except (ValueError, TypeError):
                continue
            if suggestion.criterion not in required or counts[suggestion.criterion] != 1 or suggestion.status != 'scored':
                continue
            candidate, _ = validate_criterion(value, suggestion, context, index)
            if candidate is not None:
                accepted[suggestion.criterion] = candidate
        return [accepted[c.criterion] for c in value.criteria if c.criterion in accepted]
    except (ValueError, TypeError, RecursionError):
        return []
