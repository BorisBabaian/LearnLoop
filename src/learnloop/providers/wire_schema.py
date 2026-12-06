"""Provider grammar mirrors existing scored/evidence rules; public schema unchanged."""
from copy import deepcopy

from learnloop.domain.contracts import ModelResponse
from learnloop.providers.evidence_catalog import quote_candidates


def response_schema(value, version='contract_v1'):
    schema=deepcopy(ModelResponse.model_json_schema())
    if version=='contract_v1': return schema
    if version not in ('scored_or_abstained_v2','source_quotes_v3','source_observation_first_v4'):
        raise ValueError('Unknown provider schema version')
    suggestion=schema['$defs'].pop('CriterionSuggestion')
    # Replace conditional if/then/else with two complete alternatives. The response
    # remains subject to Pydantic and exact-text/context validation on the server.
    suggestion.pop('allOf',None)
    suggestion['properties']['criterion']['enum']=[c.criterion for c in value.criteria]
    scored=deepcopy(suggestion);abstained=deepcopy(suggestion)
    integer=next(s for s in scored['properties']['score']['anyOf'] if s.get('type')=='integer')
    scored['title']='ScoredSuggestion'
    scored['properties']['score']=integer
    scored['properties']['status']={'type':'string','const':'scored'}
    scored['properties']['evidence']['minItems']=1
    if version in ('source_quotes_v3','source_observation_first_v4'):
        # The model generates the selected verbatim strings itself. No fabricated
        # answer is repaired or silently replaced by an excerpt after generation.
        scored['properties']['evidence']['items'] = {'type':'string','enum':quote_candidates(value.text)}
        scored['properties']['evidence']['maxItems'] = 2
    abstained['title']='AbstainedSuggestion'
    abstained['properties']['score']={'type':'null'}
    abstained['properties']['status']={'type':'string','const':'abstain'}
    abstained['properties']['evidence']['maxItems']=0
    if version == 'source_observation_first_v4':
        order = ('criterion','short_rationale','evidence','status','score','warnings')
        for variant in (scored, abstained):
            variant['properties'] = {key:variant['properties'][key] for key in order}
            variant['required'] = [key for key in order if key in variant['required']]
    schema['$defs']['ScoredSuggestion']=scored
    schema['$defs']['AbstainedSuggestion']=abstained
    schema['properties']['criteria'].update(minItems=len(value.criteria),maxItems=len(value.criteria),
        items={'anyOf':[{'$ref':'#/$defs/ScoredSuggestion'},{'$ref':'#/$defs/AbstainedSuggestion'}]})
    return schema
