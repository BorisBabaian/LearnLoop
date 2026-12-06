"""Transactional run idempotency, append-only snapshots, drafts and event ledger."""
from datetime import datetime, timezone
import json
from uuid import uuid4

from learnloop.domain.contracts import text_hash
from learnloop.domain.runs import ComponentResult, RunResponse, TERMINAL
from learnloop.reviews import RevisionConflict


def now():
    return datetime.now(timezone.utc).isoformat()


class IdempotencyConflict(Exception):
    pass


def initialize_runs(db):
    from learnloop.storage_sql import transactional_script
    transactional_script(db, '''
        CREATE TABLE IF NOT EXISTS grading_runs (
            run_id TEXT PRIMARY KEY, review_id TEXT NOT NULL REFERENCES reviews(review_id),
            request_id TEXT NOT NULL UNIQUE, request_hash TEXT NOT NULL,
            requested_mode TEXT NOT NULL, effective_mode TEXT,
            state TEXT NOT NULL CHECK(state IN ('queued','running','succeeded','needs_manual_review','failed')),
            snapshot_json TEXT NOT NULL, result_json TEXT,
            created_at TEXT NOT NULL, started_at TEXT, completed_at TEXT
        );
        CREATE TABLE IF NOT EXISTS run_components (
            run_id TEXT NOT NULL REFERENCES grading_runs(run_id), mode TEXT NOT NULL,
            result_json TEXT NOT NULL, PRIMARY KEY(run_id,mode)
        );
        CREATE TABLE IF NOT EXISTS run_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL REFERENCES grading_runs(run_id),
            state TEXT NOT NULL, occurred_at TEXT NOT NULL, details_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS human_drafts (
            review_id TEXT NOT NULL REFERENCES reviews(review_id), revision INTEGER NOT NULL,
            saved_at TEXT NOT NULL, scores_json TEXT NOT NULL, feedback TEXT NOT NULL,
            PRIMARY KEY(review_id,revision)
        );
        CREATE TRIGGER IF NOT EXISTS immutable_run_snapshot
            BEFORE UPDATE OF run_id,review_id,request_id,request_hash,requested_mode,snapshot_json,created_at ON grading_runs
            BEGIN SELECT RAISE(ABORT,'immutable_run_snapshot'); END;
        CREATE TRIGGER IF NOT EXISTS immutable_terminal_run BEFORE UPDATE ON grading_runs
            WHEN OLD.state IN ('succeeded','needs_manual_review','failed')
            BEGIN SELECT RAISE(ABORT,'immutable_terminal_run'); END;
        CREATE TRIGGER IF NOT EXISTS retain_run_history BEFORE DELETE ON grading_runs
            BEGIN SELECT RAISE(ABORT,'retain_run_history'); END;
        CREATE TRIGGER IF NOT EXISTS immutable_run_component BEFORE UPDATE ON run_components
            BEGIN SELECT RAISE(ABORT,'immutable_run_component'); END;
    ''')
    columns = {r[1] for r in db.execute('PRAGMA table_info(validation_runs)')}
    if 'parent_run_id' not in columns:
        db.execute('ALTER TABLE validation_runs ADD COLUMN parent_run_id TEXT REFERENCES grading_runs(run_id)')
    # Single-process startup recovery. Never replay calls or discard human revisions.
    for row in db.execute("SELECT * FROM grading_runs WHERE state IN ('queued','running')").fetchall():
        components = {r['mode']: ComponentResult.model_validate_json(r['result_json']) for r in
                      db.execute('SELECT * FROM run_components WHERE run_id=?', (row['run_id'],))}
        result = response_from_row(row, components)
        result = result.model_copy(update={'state': 'needs_manual_review', 'effective_mode': 'manual',
                                           'completed_at': now(), 'warnings': ['processing_interrupted']})
        db.execute('UPDATE grading_runs SET state=?,effective_mode=?,completed_at=?,result_json=? WHERE run_id=?',
                   (result.state, result.effective_mode, result.completed_at, result.model_dump_json(), row['run_id']))
        event(db, result.run_id, result.state, {'reason': 'processing_interrupted'})
    db.execute('PRAGMA user_version=5')


def event(db, run_id, state, details):
    modes = db.execute('SELECT requested_mode,effective_mode FROM grading_runs WHERE run_id=?', (run_id,)).fetchone()
    details = dict(modes) | details
    db.execute('INSERT INTO run_events(run_id,state,occurred_at,details_json) VALUES (?,?,?,?)',
               (run_id, state, now(), json.dumps(details)))


def response_from_row(row, components):
    return RunResponse(run_id=row['run_id'], review_id=row['review_id'], request_id=row['request_id'],
                       requested_mode=row['requested_mode'], effective_mode=row['effective_mode'], state=row['state'],
                       components=components, created_at=row['created_at'], started_at=row['started_at'],
                       completed_at=row['completed_at'])


def draft_record(row):
    return {'revision': row['revision'], 'saved_at': row['saved_at'],
            'scores': json.loads(row['scores_json']), 'feedback': row['feedback']} if row else None


class RunStore:
    def __init__(self, reviews):
        self.reviews = reviews

    def _draft(self, db, review_id, draft, required):
        previous = db.execute('SELECT * FROM human_drafts WHERE review_id=? ORDER BY revision DESC LIMIT 1', (review_id,)).fetchone()
        revision = previous['revision'] if previous else 0
        if draft is None and previous:
            return draft_record(previous)
        if draft is not None:
            if not set(draft.scores) <= required: raise ValueError('Draft criterion not applicable')
            if draft.expected_revision != revision: raise RevisionConflict()
        scores, feedback = (draft.scores, draft.feedback) if draft is not None else ({}, '')
        saved = now()
        db.execute('INSERT INTO human_drafts VALUES (?,?,?,?,?)', (review_id, revision+1, saved, json.dumps(scores), feedback))
        if draft is not None:
            # Mirror only drafts a human actually submitted through /v1. The empty
            # placeholder created with a first run is not a review session; mirroring
            # it produced phantom legacy sessions in catalog history and analytics.
            from learnloop.catalog_migration import legacy_revision
            legacy_revision(db, review_id, 'drafts', revision+1, saved, scores, feedback)
        return {'revision': revision+1, 'saved_at': saved, 'scores': scores, 'feedback': feedback}

    def create(self, request, settings):
        # Repeated identical request_id returns the original run even after restart.
        digest = text_hash(json.dumps(request.model_dump(mode='json'), sort_keys=True, separators=(',', ':')))
        with self.reviews.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT * FROM grading_runs WHERE request_id=?', (request.input.request_id,)).fetchone()
            if old:
                if old['request_hash'] != digest:
                    raise IdempotencyConflict()
                return old['run_id'], False
            value = request.input
            review_id = request.review_id or str(uuid4())
            if request.review_id:
                existing = db.execute('SELECT contract_input_json FROM reviews WHERE review_id=?', (review_id,)).fetchone()
                if not existing:
                    raise KeyError(review_id)
                original = json.loads(existing[0]) if existing[0] else None
                current = value.model_dump(mode='json')
                if original is None or {k:v for k,v in original.items() if k != 'request_id'} != {k:v for k,v in current.items() if k != 'request_id'}:
                    raise IdempotencyConflict()
            else:
                db.execute('INSERT INTO reviews(review_id,created_at,input_json,status,contract_input_json) VALUES (?,?,?,?,?)',
                           (review_id, now(), value.to_model_input().model_dump_json(), 'awaiting_review', value.model_dump_json()))
            from learnloop.catalog_migration import register_review
            register_review(db, review_id, value)
            draft = self._draft(db, review_id, request.draft, {c.criterion for c in value.criteria})
            run_id, created = str(uuid4()), now()
            snapshot = {'input': value.model_dump(mode='json'), 'draft': draft, 'settings': settings,
                        'requested_mode': request.requested_mode}
            db.execute('INSERT INTO grading_runs(run_id,review_id,request_id,request_hash,requested_mode,state,snapshot_json,created_at) VALUES (?,?,?,?,?,?,?,?)',
                       (run_id, review_id, value.request_id, digest, request.requested_mode, 'queued', json.dumps(snapshot), created))
            event(db, run_id, 'queued', {'requested_mode': request.requested_mode})
        return run_id, True

    def get(self, run_id):
        with self.reviews.connect() as db:
            row = db.execute('SELECT * FROM grading_runs WHERE run_id=?', (run_id,)).fetchone()
            if row is None:
                raise KeyError(run_id)
            if row['result_json']:
                return RunResponse.model_validate_json(row['result_json'])
            components = {r['mode']: ComponentResult.model_validate_json(r['result_json']) for r in
                          db.execute('SELECT * FROM run_components WHERE run_id=?', (run_id,))}
            return response_from_row(row, components)

    def snapshot(self, run_id):
        with self.reviews.connect() as db:
            row = db.execute('SELECT snapshot_json FROM grading_runs WHERE run_id=?', (run_id,)).fetchone()
        if row is None: raise KeyError(run_id)
        return json.loads(row[0])

    def mark_running(self, run_id):
        with self.reviews.connect() as db:
            changed = db.execute("UPDATE grading_runs SET state='running',started_at=? WHERE run_id=? AND state='queued'", (now(), run_id)).rowcount
            if changed: event(db, run_id, 'running', {})
        return bool(changed)

    def component(self, run_id, mode, result):
        with self.reviews.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT state FROM grading_runs WHERE run_id=?', (run_id,)).fetchone()
            if row['state'] in TERMINAL: return False  # A late result cannot alter the terminal snapshot.
            db.execute('INSERT INTO run_components VALUES (?,?,?)', (run_id, mode, result.model_dump_json()))
        return True

    def finish(self, result):
        # Atomic compare-and-set: timeout, shutdown and worker cannot overwrite one another.
        result = RunResponse.model_validate_json(result.model_dump_json())
        if result.state not in TERMINAL: raise ValueError('Terminal result required')
        with self.reviews.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            original = db.execute('SELECT * FROM grading_runs WHERE run_id=?', (result.run_id,)).fetchone()
            if original is None: raise KeyError(result.run_id)
            for key in ('review_id', 'request_id', 'requested_mode', 'created_at', 'started_at'):
                if getattr(result, key) != original[key]:
                    raise ValueError('Run identity/mode metadata cannot change')
            changed = db.execute("UPDATE grading_runs SET state=?,effective_mode=?,result_json=?,completed_at=? WHERE run_id=? AND state IN ('queued','running')",
                (result.state, result.effective_mode, result.model_dump_json(), result.completed_at, result.run_id)).rowcount
            if changed:
                event(db, result.run_id, result.state, {'requested_mode': result.requested_mode,
                    'effective_mode': result.effective_mode, 'warnings': result.warnings,
                    'disagreement': result.disagreement})
        return bool(changed)

    def save_draft(self, review_id, draft):
        with self.reviews.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT input_json FROM reviews WHERE review_id=?', (review_id,)).fetchone()
            if row is None: raise KeyError(review_id)
            return self._draft(db, review_id, draft, {c['criterion'] for c in json.loads(row[0])['rubric']})

    def get_draft(self, review_id):
        with self.reviews.connect() as db:
            if not db.execute('SELECT 1 FROM reviews WHERE review_id=?', (review_id,)).fetchone(): raise KeyError(review_id)
            row = db.execute('SELECT * FROM human_drafts WHERE review_id=? ORDER BY revision DESC LIMIT 1', (review_id,)).fetchone()
        return draft_record(row)

    def history(self, review_id):
        with self.reviews.connect() as db:
            ids = [r[0] for r in db.execute('SELECT run_id FROM grading_runs WHERE review_id=? ORDER BY rowid', (review_id,))]
        return [self.get(run_id) for run_id in ids]

    def events(self, run_id):
        self.get(run_id)
        with self.reviews.connect() as db:
            rows = db.execute('SELECT * FROM run_events WHERE run_id=? ORDER BY event_id', (run_id,)).fetchall()
        return [{'event_id': r['event_id'], 'run_id': r['run_id'], 'state': r['state'],
                 'occurred_at': r['occurred_at'], **json.loads(r['details_json'])} for r in rows]

    def evaluation_rows(self):
        """One row per run INCLUDING failures. No labels or mode-based filtering."""
        with self.reviews.connect() as db:
            rows = db.execute('SELECT run_id,snapshot_json FROM grading_runs ORDER BY rowid').fetchall()
        for row in rows:
            run = self.get(row['run_id']); snapshot = json.loads(row['snapshot_json'])
            yield {'run_id': run.run_id, 'submission_id': snapshot['input']['submission_id'],
                   'requested_mode': run.requested_mode, 'effective_mode': run.effective_mode, 'state': run.state,
                   'grade_band': run.primary.grade_band if run.primary else None,
                   'scores': {c.criterion: c.score for c in run.primary.criteria} if run.primary else {},
                   'disagreement': run.disagreement, 'warnings': run.warnings,
                   'created_at': run.created_at, 'started_at': run.started_at, 'completed_at': run.completed_at}
