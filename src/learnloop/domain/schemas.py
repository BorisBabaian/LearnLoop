"""Deterministic, immutable JSON Schema publication for team integration."""
import json
from pathlib import Path
from typing import Union

from pydantic import TypeAdapter
from learnloop.domain.contracts import (
    CONTRACT_VERSION, GradingInput, CriterionSuggestion, ModelResponse, OverallResult,
    ValidationOutcome, ValidationRequest, GradingResponse, SemanticAudit, text_hash,
)

MODELS = (GradingInput, CriterionSuggestion, ModelResponse, OverallResult,
          ValidationOutcome, ValidationRequest, GradingResponse, SemanticAudit)


def schema_documents():
    documents = {}
    for model in MODELS:
        schema = model.model_json_schema(mode='validation')
        schema['$schema'] = 'https://json-schema.org/draft/2020-12/schema'
        schema['$id'] = f'urn:learnloop:contracts:{CONTRACT_VERSION}:{model.__name__}'
        documents[model.__name__ + '.schema.json'] = schema
    bundle = TypeAdapter(Union[tuple(MODELS)]).json_schema()
    bundle['$schema'] = 'https://json-schema.org/draft/2020-12/schema'
    bundle['$id'] = f'urn:learnloop:contracts:{CONTRACT_VERSION}'
    documents['contracts.schema.json'] = bundle
    return {name: json.dumps(schema, ensure_ascii=False, sort_keys=True, indent=2)+'\n' for name, schema in documents.items()}


def export_schemas(root: Path):
    destination = root / CONTRACT_VERSION
    files = schema_documents()
    files['manifest.json'] = json.dumps({'contract_version': CONTRACT_VERSION,
        'sha256': {name: text_hash(content) for name, content in files.items()},
        'semantic_validation': 'learnloop.domain.validation.validate_response; JSON Schema alone cannot verify hashes, essay membership or aggregate grades'}, sort_keys=True, indent=2)+'\n'
    if destination.exists():
        actual = {p.name: p.read_bytes().decode('utf-8') for p in destination.iterdir() if p.is_file()}
        if actual != files:
            raise ValueError('Published schema differs: create a new contract version, do not overwrite')
        return destination, False
    destination.mkdir(parents=True)
    for name, content in files.items():
        (destination/name).write_bytes(content.encode('utf-8'))
    return destination, True


def export_run_schemas(root: Path):
    """New orchestration envelope; never overwrite the existing 1.0.0 contracts."""
    from learnloop.domain.runs import RunRequest, RunResponse, DraftInput
    version = '1.1.0'
    files = {}
    for model in (RunRequest, RunResponse, DraftInput):
        schema = model.model_json_schema(mode='validation')
        schema.update({'$schema': 'https://json-schema.org/draft/2020-12/schema',
                       '$id': f'urn:learnloop:contracts:{version}:{model.__name__}'})
        files[model.__name__+'.schema.json'] = json.dumps(schema, ensure_ascii=False, sort_keys=True, indent=2)+'\n'
    files['manifest.json'] = json.dumps({'contract_version': version,
        'component_contract_version': '1.0.0', 'sha256': {name:text_hash(content) for name,content in files.items()},
        'semantic_validation': 'learnloop.domain.runs and learnloop.domain.validation; JSON Schema alone does not validate provenance or mode consistency'}, sort_keys=True, indent=2)+'\n'
    destination = root/version
    if destination.exists():
        if {p.name:p.read_text() for p in destination.iterdir() if p.is_file()} != files:
            raise ValueError('Published schema differs: create a new contract version, do not overwrite')
        return destination, False
    destination.mkdir(parents=True)
    for name, content in files.items(): (destination/name).write_text(content)
    return destination, True


def export_workflow_schemas(root: Path):
    """Publish the frontend write contracts separately from immutable model contracts."""
    from learnloop.domain.workflow import SubmissionCreate, AnalysisStart, ReviewStart, ReviewDraft, ReviewFinalize
    version = '1.3.0'
    files = {}
    for model in (SubmissionCreate, AnalysisStart, ReviewStart, ReviewDraft, ReviewFinalize):
        schema = model.model_json_schema(mode='validation')
        schema.update({'$schema': 'https://json-schema.org/draft/2020-12/schema',
                       '$id': f'urn:learnloop:contracts:{version}:{model.__name__}'})
        files[model.__name__+'.schema.json'] = json.dumps(schema, ensure_ascii=False, sort_keys=True, indent=2)+'\n'
    files['manifest.json'] = json.dumps({'contract_version': version,
        'component_contract_version': '1.0.0', 'sha256': {name:text_hash(content) for name,content in files.items()},
        'semantic_validation': 'WorkflowStore enforces revision, full applicable criteria, human confirmation, correction reasons and idempotency; JSON Schema alone is insufficient'}, sort_keys=True, indent=2)+'\n'
    destination = root/version
    if destination.exists():
        if {p.name:p.read_text() for p in destination.iterdir() if p.is_file()} != files:
            raise ValueError('Published schema differs: create a new contract version, do not overwrite')
        return destination, False
    destination.mkdir(parents=True)
    for name, content in files.items():
        (destination/name).write_text(content)
    return destination, True
