"""Local SQLite review storage. Suggestions and teacher decisions stay separate."""
from datetime import datetime, timezone
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from typing import Literal

from pydantic import Field

from learnloop.domain.grading import GradeBand, grade_band_from_scores
from learnloop.domain.inputs import Band, CriterionName, GradingInput, StrictRecord
from learnloop.models.baseline import LocalPrediction
from learnloop.domain.contracts import GradingInput as ContractInput, SemanticAudit, ValidationOutcome


class DecisionInput(StrictRecord):
    scores: dict[CriterionName, Band]
    feedback: str = Field(min_length=1, max_length=20000, pattern=r'\S')
    expected_revision: int = Field(ge=0)


class DecisionRecord(StrictRecord):
    revision: int
    decided_at: str
    scores: dict[CriterionName, Band]
    grade_band: GradeBand
    feedback: str


class ReviewError(StrictRecord):
    code: str
    message: str


class ReviewResponse(StrictRecord):
    review_id: str
    created_at: str
    input: GradingInput
    model_id: str | None
    status: Literal['processing', 'awaiting_review', 'reviewed']
    revision: int
    prediction: LocalPrediction | None
    error: ReviewError | None
    manual_review_required: bool
    decisions: list[DecisionRecord]


class RevisionConflict(Exception):
    pass


class ReviewStore:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        from learnloop.storage_sql import migration_lock, backup_before_migration, transactional_script
        with migration_lock(self.path), self.connect() as db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1, 2, 3, 4, 5, 6, 7):
                raise ValueError('Unsupported review database schema')
            backup_path = None
            if version < 7 and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' LIMIT 1").fetchone():
                backup_path = backup_before_migration(db, self.path, version)
            # Table rebuild in v7 is transactional; validate all foreign keys before commit.
            if version < 7:
                db.execute('PRAGMA foreign_keys=OFF')
            db.execute('BEGIN IMMEDIATE')
            transactional_script(db, '''
                CREATE TABLE IF NOT EXISTS reviews (
                    review_id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
                    input_json TEXT NOT NULL, model_id TEXT,
                    prediction_json TEXT, error_json TEXT,
                    status TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS decisions (
                    review_id TEXT NOT NULL REFERENCES reviews(review_id),
                    revision INTEGER NOT NULL, decided_at TEXT NOT NULL,
                    scores_json TEXT NOT NULL, grade_band TEXT NOT NULL,
                    feedback TEXT NOT NULL, PRIMARY KEY (review_id, revision)
                );
            ''')
            columns = {r[1] for r in db.execute('PRAGMA table_info(reviews)')}
            if 'contract_input_json' not in columns:
                db.execute('ALTER TABLE reviews ADD COLUMN contract_input_json TEXT')
            transactional_script(db, '''
                CREATE TABLE IF NOT EXISTS validation_runs (
                    run_id TEXT PRIMARY KEY, review_id TEXT NOT NULL REFERENCES reviews(review_id),
                    response_format TEXT NOT NULL, raw_response TEXT,
                    issues_json TEXT NOT NULL, accepted_result_json TEXT, outcome_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS semantic_audits (
                    audit_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES validation_runs(run_id),
                    form_json TEXT NOT NULL
                );
            ''')
            run_columns = {r[1] for r in db.execute('PRAGMA table_info(validation_runs)')}
            if 'run_context_json' not in run_columns:
                db.execute('ALTER TABLE validation_runs ADD COLUMN run_context_json TEXT')
            transactional_script(db, '''
                CREATE TABLE IF NOT EXISTS provider_attempts (
                    run_id TEXT PRIMARY KEY REFERENCES validation_runs(run_id),
                    attempt_number INTEGER NOT NULL, request_sent INTEGER NOT NULL,
                    usage_json TEXT NOT NULL, metadata_json TEXT NOT NULL,
                    error_code TEXT, wire_response TEXT,
                    started_at TEXT NOT NULL, completed_at TEXT NOT NULL
                );
                PRAGMA user_version=4;
            ''')
            # Requests interrupted by a single-process restart remain reviewable.
            db.execute("UPDATE reviews SET status='awaiting_review', error_json=? WHERE status='processing'",
                       (json.dumps({'code': 'processing_interrupted', 'message': 'Обработка прервана перезапуском. Продолжите проверку вручную.'}),))
            from learnloop.run_store import initialize_runs
            initialize_runs(db)
            from learnloop.catalog_migration import migrate_catalog
            migrate_catalog(db, version, backup_path)
            from learnloop.manual_migration import migrate_manual
            migrate_manual(db, version, backup_path)
            if db.execute('PRAGMA foreign_key_check').fetchone() is not None:
                raise ValueError('Migration foreign-key check failed')
            if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('Migration integrity check failed')

    def create(self, value, model_id=None, *, contract_input=None):
        review_id = str(uuid4())
        with self.connect() as db:
            db.execute('INSERT INTO reviews (review_id,created_at,input_json,model_id,status,contract_input_json) VALUES (?,?,?,?,?,?)',
                       (review_id, datetime.now(timezone.utc).isoformat(), value.model_dump_json(), model_id,
                        'processing' if model_id else 'awaiting_review',
                        contract_input.model_dump_json() if contract_input else None))
            from learnloop.catalog_migration import register_review
            register_review(db, review_id, contract_input)
        return review_id

    def get_contract_input(self, review_id):
        with self.connect() as db:
            row = db.execute('SELECT contract_input_json FROM reviews WHERE review_id=?', (review_id,)).fetchone()
        if row is None:
            raise KeyError(review_id)
        if row[0] is None:
            raise ValueError('Legacy review has no versioned input')
        return ContractInput.model_validate_json(row[0])

    def get_run_input(self, run_id):
        with self.connect() as db:
            row = db.execute('SELECT snapshot_json FROM grading_runs WHERE run_id=?', (run_id,)).fetchone()
        if row is None: raise KeyError(run_id)
        return ContractInput.model_validate_json(json.dumps(json.loads(row[0])['input']))

    def finish_validation(self, review_id, audit, prediction=None, error=None, *, finalize=True, provider_record=None, parent_run_id=None):
        outcome = audit.outcome
        context = audit.context
        metadata = {'run_id': context.run_id, 'requested_mode': context.requested_mode,
            'effective_mode': context.effective_mode, 'execution': context.execution,
            'model_version': context.model_version, 'prompt_version': context.prompt_version,
            'started_at': context.started_at.isoformat(), 'completed_at': context.completed_at.isoformat(),
            'response_latency_ms': context.latency_ms, 'usage': context.usage.model_dump()}
        with self.connect() as db:
            db.execute('INSERT INTO validation_runs (run_id,review_id,response_format,raw_response,issues_json,accepted_result_json,outcome_json,run_context_json,parent_run_id) VALUES (?,?,?,?,?,?,?,?,?)',
                (outcome.run_id, review_id, audit.response_format, audit.raw_response,
                 json.dumps([i.model_dump() for i in outcome.issues]),
                 outcome.accepted_result.model_dump_json() if outcome.accepted_result else None,
                 outcome.model_dump_json(), json.dumps(metadata), parent_run_id))
            from learnloop.catalog_migration import normalize_audit
            normalize_audit(db, outcome.run_id)
            if provider_record is not None:
                p = provider_record
                db.execute('INSERT INTO provider_attempts VALUES (?,?,?,?,?,?,?,?,?)',
                    (outcome.run_id,p['attempt_number'],int(p['request_sent']),json.dumps(p['usage']),
                     json.dumps(p['provider_metadata'],ensure_ascii=False),p['error_code'],p['wire_response'],p['started_at'],p['completed_at']))
            if finalize:
                db.execute("UPDATE reviews SET prediction_json=?, error_json=?, status='awaiting_review' WHERE review_id=? AND status IN ('processing','awaiting_review')",
                    (prediction.model_dump_json() if prediction else None, json.dumps(error) if error else None, review_id))

    def get_outcome(self, review_id):
        with self.connect() as db:
            row = db.execute('SELECT outcome_json FROM validation_runs WHERE review_id=? ORDER BY rowid DESC LIMIT 1', (review_id,)).fetchone()
        return ValidationOutcome.model_validate_json(row[0]) if row else None

    def save_semantic_audit(self, form: SemanticAudit):
        with self.connect() as db:
            row = db.execute('SELECT r.contract_input_json FROM reviews r JOIN validation_runs v ON v.review_id=r.review_id WHERE v.run_id=?', (form.run_id,)).fetchone()
            if row is None:
                raise KeyError(form.run_id)
            value = ContractInput.model_validate_json(row[0])
            if form.criterion not in {c.criterion for c in value.criteria}:
                raise ValueError('Criterion not applicable')
            audit_id = str(uuid4())
            db.execute('INSERT INTO semantic_audits VALUES (?,?,?)', (audit_id, form.run_id, form.model_dump_json()))
        return audit_id

    def finish(self, review_id, prediction=None, error=None):
        with self.connect() as db:
            db.execute("UPDATE reviews SET prediction_json=?, error_json=?, status='awaiting_review' WHERE review_id=? AND status='processing'",
                       (prediction.model_dump_json() if prediction else None, json.dumps(error) if error else None, review_id))

    def get(self, review_id):
        with self.connect() as db:
            row = db.execute('SELECT * FROM reviews WHERE review_id=?', (review_id,)).fetchone()
            if row is None:
                raise KeyError(review_id)
            decisions = db.execute('SELECT * FROM decisions WHERE review_id=? ORDER BY revision', (review_id,)).fetchall()
        return {'review_id': row['review_id'], 'created_at': row['created_at'], 'input': json.loads(row['input_json']),
                'model_id': row['model_id'], 'status': row['status'], 'revision': row['revision'],
                'prediction': json.loads(row['prediction_json']) if row['prediction_json'] else None,
                'error': json.loads(row['error_json']) if row['error_json'] else None,
                'manual_review_required': row['status'] != 'reviewed',
                'decisions': [{'revision': d['revision'], 'decided_at': d['decided_at'], 'scores': json.loads(d['scores_json']),
                               'grade_band': d['grade_band'], 'feedback': d['feedback']} for d in decisions]}

    def decide(self, review_id, decision: DecisionInput):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM reviews WHERE review_id=?', (review_id,)).fetchone()
            if row is None:
                raise KeyError(review_id)
            if row['revision'] != decision.expected_revision or row['status'] == 'processing':
                raise RevisionConflict()
            criteria = {c['criterion'] for c in json.loads(row['input_json'])['rubric']}
            if set(decision.scores) != criteria:
                raise ValueError('Scores must exactly match the saved rubric criteria')
            band = grade_band_from_scores(decision.scores)
            revision = row['revision'] + 1
            db.execute('INSERT INTO decisions VALUES (?,?,?,?,?,?)',
                       (review_id, revision, datetime.now(timezone.utc).isoformat(), json.dumps(decision.scores), band, decision.feedback))
            db.execute("UPDATE reviews SET status='reviewed', revision=? WHERE review_id=?", (revision, review_id))
            from learnloop.catalog_migration import legacy_revision
            legacy_revision(db, review_id, 'decisions', revision, datetime.now(timezone.utc).isoformat(),
                            decision.scores, decision.feedback, band)
        return self.get(review_id)
