"""Additive SQLite v6 schema and projections. Existing source rows are never rewritten."""
from datetime import datetime, timezone
import json

from learnloop.domain.contracts import GradingInput, OverallResult, from_legacy, text_hash, Usage
from learnloop.domain.inputs import GradingInput as ModelInput
from learnloop.domain.validation import RunContext, valid_parts
from learnloop.storage_sql import transactional_script

VERSION = 6


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def identity(value, data_version, source_hash):
    return 'sub_' + text_hash(canonical({'input': value.model_dump(mode='json', exclude={'request_id'}),
                                        'data_version': data_version, 'source_hash': source_hash}))


def register_review(db, review_id, value=None, *, data_version='runtime-unversioned', source_hash=None):
    linked = db.execute('SELECT submission_id FROM submission_reviews WHERE legacy_review_id=?', (review_id,)).fetchone()
    if linked: return linked[0]
    row = db.execute('SELECT * FROM reviews WHERE review_id=?', (review_id,)).fetchone()
    if value is None:
        value = (GradingInput.model_validate_json(row['contract_input_json']) if row['contract_input_json'] else
                 from_legacy(ModelInput.model_validate_json(row['input_json']), 'migrated-'+review_id))
    submission_id = identity(value, data_version, source_hash)
    assignment_hash = text_hash(canonical({'assignment_id': value.assignment_id, 'prompt': value.prompt,
                                         'rubric_hash': value.rubric_hash}))
    db.execute('INSERT OR IGNORE INTO rubric_snapshots VALUES (?,?,?)',
               (value.rubric_hash, value.rubric_version, canonical([c.model_dump(mode='json') for c in value.criteria])))
    db.execute('INSERT OR IGNORE INTO assignment_snapshots VALUES (?,?,?,?,?)',
               (assignment_hash, value.assignment_id, value.prompt, text_hash(value.prompt), value.rubric_hash))
    db.execute('INSERT OR IGNORE INTO submissions VALUES (?,?,?,?,?,?,?,?,?,?)',
               (submission_id, value.submission_id, assignment_hash, value.text, value.text_hash,
                value.model_dump_json(), data_version, source_hash, row['created_at'], review_id))
    db.execute('INSERT INTO submission_reviews VALUES (?,?)', (review_id, submission_id))
    return submission_id


def legacy_revision(db, review_id, kind, revision, saved_at, scores, feedback, grade_band=None):
    submission_id = register_review(db, review_id)
    session_id = 'legacy_' + text_hash(kind+':'+review_id)
    status = 'finalized' if kind == 'decisions' else 'draft'
    db.execute('INSERT OR IGNORE INTO review_sessions VALUES (?,?,?,?,?,?,?,?,?,?)',
               (session_id, submission_id, None, 'legacy-unknown', 'legacy_'+kind, saved_at, saved_at, revision, status, review_id))
    db.execute('INSERT OR IGNORE INTO review_revisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
               (session_id, revision, status, saved_at, canonical(scores), feedback, '{}', grade_band,
                0, None, None, 'legacy_unverified_authorship_and_run_link'))
    db.execute('UPDATE review_sessions SET revision=?,status=?,updated_at=? WHERE review_id=? AND revision<=?',
               (revision, status, saved_at, session_id, revision))


def normalize_audit(db, audit_id):
    row = db.execute('SELECT * FROM validation_runs WHERE run_id=?', (audit_id,)).fetchone()
    parts = []
    accepted = bool(row['accepted_result_json'])
    if accepted:
        result = OverallResult.model_validate_json(row['accepted_result_json'])
        parts, mode = result.criteria, result.effective_mode
    elif row['run_context_json'] and row['raw_response']:
        c = json.loads(row['run_context_json']); mode = c['effective_mode']
        if mode == 'llm':
            source = db.execute('SELECT contract_input_json FROM reviews WHERE review_id=?', (row['review_id'],)).fetchone()[0]
            if source:
                context = RunContext(c['run_id'], c['requested_mode'], mode, c['execution'], c['model_version'], c['prompt_version'],
                    datetime.fromisoformat(c['started_at']), datetime.fromisoformat(c['completed_at']),
                    c['response_latency_ms'], Usage.model_validate(c['usage']))
                parts = valid_parts(GradingInput.model_validate_json(source), row['raw_response'], context)
    else:
        mode = 'unknown'
    for part in parts:
        suggestion_id = text_hash(audit_id+':'+part.criterion)
        db.execute('INSERT OR IGNORE INTO criterion_suggestions VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                   (suggestion_id, audit_id, row['parent_run_id'], mode, part.criterion, part.score,
                    part.status, int(accepted), part.short_rationale, part.evidence_status, part.model_dump_json()))
        for qi, quote in enumerate(part.evidence):
            for oi, span in enumerate(quote.occurrences):
                db.execute('INSERT OR IGNORE INTO evidence_spans VALUES (?,?,?,?,?,?,?)',
                           (suggestion_id, qi, oi, span.start, span.end, quote.quote, 'python_code_points'))


SQL = '''
CREATE TABLE IF NOT EXISTS schema_migrations (
 version INTEGER PRIMARY KEY, migrated_from INTEGER NOT NULL, applied_at TEXT NOT NULL,
 name TEXT NOT NULL, ddl_sha256 TEXT NOT NULL, backup_filename TEXT
);
CREATE TABLE IF NOT EXISTS rubric_snapshots (
 rubric_hash TEXT PRIMARY KEY, rubric_version TEXT NOT NULL, criteria_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assignment_snapshots (
 snapshot_id TEXT PRIMARY KEY, assignment_id TEXT NOT NULL, prompt TEXT NOT NULL,
 prompt_hash TEXT NOT NULL, rubric_hash TEXT NOT NULL REFERENCES rubric_snapshots(rubric_hash)
);
CREATE TABLE IF NOT EXISTS submissions (
 submission_id TEXT PRIMARY KEY, source_submission_id TEXT NOT NULL,
 assignment_snapshot_id TEXT NOT NULL REFERENCES assignment_snapshots(snapshot_id),
 text TEXT NOT NULL, text_hash TEXT NOT NULL, input_json TEXT NOT NULL,
 data_version TEXT NOT NULL, source_hash TEXT, created_at TEXT NOT NULL,
 anchor_review_id TEXT NOT NULL REFERENCES reviews(review_id)
);
CREATE TABLE IF NOT EXISTS submission_reviews (
 legacy_review_id TEXT PRIMARY KEY REFERENCES reviews(review_id),
 submission_id TEXT NOT NULL REFERENCES submissions(submission_id)
);
CREATE INDEX IF NOT EXISTS submission_reviews_submission ON submission_reviews(submission_id);
CREATE VIEW IF NOT EXISTS inference_runs AS
 SELECT g.*, s.submission_id AS catalog_submission_id, s.text_hash, s.data_version, s.source_hash
 FROM grading_runs g JOIN submission_reviews l ON l.legacy_review_id=g.review_id
 JOIN submissions s ON s.submission_id=l.submission_id;
CREATE TABLE IF NOT EXISTS criterion_suggestions (
 suggestion_id TEXT PRIMARY KEY, validation_run_id TEXT NOT NULL REFERENCES validation_runs(run_id),
 inference_run_id TEXT REFERENCES grading_runs(run_id), component TEXT NOT NULL,
 criterion TEXT NOT NULL, score INTEGER CHECK(score IS NULL OR (typeof(score)='integer' AND score BETWEEN 1 AND 4)),
 status TEXT NOT NULL, response_accepted INTEGER NOT NULL, rationale TEXT NOT NULL,
 evidence_status TEXT NOT NULL, suggestion_json TEXT NOT NULL,
 UNIQUE(validation_run_id,criterion)
);
CREATE TABLE IF NOT EXISTS evidence_spans (
 suggestion_id TEXT NOT NULL REFERENCES criterion_suggestions(suggestion_id),
 quote_index INTEGER NOT NULL, occurrence_index INTEGER NOT NULL,
 start INTEGER NOT NULL CHECK(start>=0), end INTEGER NOT NULL CHECK(end>start),
 quote TEXT NOT NULL, offset_unit TEXT NOT NULL CHECK(offset_unit='python_code_points'),
 PRIMARY KEY(suggestion_id,quote_index,occurrence_index)
);
CREATE TABLE IF NOT EXISTS review_sessions (
 review_id TEXT PRIMARY KEY, submission_id TEXT NOT NULL REFERENCES submissions(submission_id),
 run_id TEXT REFERENCES grading_runs(run_id), reviewer_pseudonym TEXT NOT NULL,
 origin TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 revision INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('draft','finalized')),
 legacy_review_id TEXT REFERENCES reviews(review_id),
 CHECK(origin!='native' OR run_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS review_sessions_submission ON review_sessions(submission_id);
CREATE TABLE IF NOT EXISTS review_revisions (
 review_id TEXT NOT NULL REFERENCES review_sessions(review_id), revision INTEGER NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('draft','finalized')), saved_at TEXT NOT NULL,
 scores_json TEXT NOT NULL, feedback TEXT NOT NULL, correction_reasons_json TEXT NOT NULL,
 grade_band TEXT, human_feedback_confirmed INTEGER NOT NULL,
 comparison_json TEXT, finalized_from_revision INTEGER, provenance_note TEXT,
 PRIMARY KEY(review_id,revision)
);
CREATE TABLE IF NOT EXISTS idempotency_receipts (
 scope TEXT NOT NULL, key TEXT NOT NULL, request_hash TEXT NOT NULL,
 resource_id TEXT NOT NULL, result_revision INTEGER, PRIMARY KEY(scope,key)
);
CREATE TABLE IF NOT EXISTS events (
 event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, occurred_at TEXT NOT NULL,
 submission_id TEXT REFERENCES submissions(submission_id), run_id TEXT REFERENCES grading_runs(run_id),
 review_id TEXT REFERENCES review_sessions(review_id), reviewer_pseudonym TEXT, payload_json TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS catalog_run_event AFTER INSERT ON run_events BEGIN
 INSERT INTO events(event_id,event_type,occurred_at,submission_id,run_id,payload_json)
 SELECT 'run:'||NEW.event_id, 'run_'||NEW.state, NEW.occurred_at, l.submission_id,
 NEW.run_id, NEW.details_json FROM grading_runs g JOIN submission_reviews l
 ON l.legacy_review_id=g.review_id WHERE g.run_id=NEW.run_id;
END;
CREATE TRIGGER IF NOT EXISTS immutable_review_identity
 BEFORE UPDATE OF review_id,submission_id,run_id,reviewer_pseudonym,origin,created_at,legacy_review_id ON review_sessions
 BEGIN SELECT RAISE(ABORT,'immutable_review_identity'); END;
CREATE TRIGGER IF NOT EXISTS immutable_native_finalized_review BEFORE UPDATE ON review_sessions
 WHEN OLD.origin='native' AND OLD.status='finalized'
 BEGIN SELECT RAISE(ABORT,'immutable_finalized_review'); END;
'''


def backfill(db):
    for row in db.execute('SELECT review_id FROM reviews').fetchall(): register_review(db, row[0])
    for row in db.execute('SELECT run_id FROM validation_runs').fetchall(): normalize_audit(db, row[0])
    for row in db.execute('SELECT * FROM human_drafts ORDER BY review_id,revision').fetchall():
        legacy_revision(db, row['review_id'], 'drafts', row['revision'], row['saved_at'], json.loads(row['scores_json']), row['feedback'])
    for row in db.execute('SELECT * FROM decisions ORDER BY review_id,revision').fetchall():
        legacy_revision(db, row['review_id'], 'decisions', row['revision'], row['decided_at'], json.loads(row['scores_json']), row['feedback'], row['grade_band'])
    db.execute('''INSERT OR IGNORE INTO events(event_id,event_type,occurred_at,submission_id,run_id,payload_json)
                  SELECT 'run:'||e.event_id,'run_'||e.state,e.occurred_at,l.submission_id,e.run_id,e.details_json
                  FROM run_events e JOIN grading_runs g ON g.run_id=e.run_id
                  JOIN submission_reviews l ON l.legacy_review_id=g.review_id''')


def migrate_catalog(db, previous_version, backup_path):
    if previous_version == VERSION:
        recorded = db.execute('SELECT ddl_sha256 FROM schema_migrations WHERE version=?', (VERSION,)).fetchone()
        if recorded is None or recorded[0] != text_hash(SQL):
            raise ValueError('Published migration differs; create a new schema version')
    transactional_script(db, SQL)
    if previous_version < VERSION:
        backfill(db)
        db.execute('INSERT INTO schema_migrations VALUES (?,?,?,?,?,?)',
                   (VERSION, previous_version, timestamp(), 'catalog_and_review_sessions_v6', text_hash(SQL),
                    backup_path.name if backup_path else None))
    for table in ('submissions','assignment_snapshots','rubric_snapshots','criterion_suggestions',
                  'evidence_spans','review_revisions','events','idempotency_receipts'):
        transactional_script(db, f'''
            CREATE TRIGGER IF NOT EXISTS immutable_{table}_update BEFORE UPDATE ON {table}
            BEGIN SELECT RAISE(ABORT,'immutable_record'); END;
            CREATE TRIGGER IF NOT EXISTS immutable_{table}_delete BEFORE DELETE ON {table}
            BEGIN SELECT RAISE(ABORT,'retain_history'); END;
        ''')
    db.execute('PRAGMA user_version=6')
