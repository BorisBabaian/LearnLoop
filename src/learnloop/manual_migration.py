"""Version 7: allow native review sessions without an inference run."""
from learnloop.catalog_migration import SQL as CATALOG_SQL, timestamp
from learnloop.domain.contracts import text_hash
from learnloop.storage_sql import transactional_script

SQL = '''
CREATE TABLE review_sessions_v7 (
 review_id TEXT PRIMARY KEY, submission_id TEXT NOT NULL REFERENCES submissions(submission_id),
 run_id TEXT REFERENCES grading_runs(run_id), reviewer_pseudonym TEXT NOT NULL,
 origin TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 revision INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('draft','finalized')),
 legacy_review_id TEXT REFERENCES reviews(review_id)
);
INSERT INTO review_sessions_v7 SELECT * FROM review_sessions;
DROP TABLE review_sessions;
ALTER TABLE review_sessions_v7 RENAME TO review_sessions;
'''


def migrate_manual(db, previous_version, backup_path):
    if previous_version < 7:
        transactional_script(db, SQL)
        # Recreate the index and immutable-identity/finalized-session triggers.
        transactional_script(db, CATALOG_SQL)
        db.execute('INSERT INTO schema_migrations VALUES (?,?,?,?,?,?)',
                   (7, 6, timestamp(), 'manual_review_without_run_v7', text_hash(SQL),
                    backup_path.name if backup_path else None))
    else:
        recorded = db.execute('SELECT ddl_sha256 FROM schema_migrations WHERE version=7').fetchone()
        if recorded is None or recorded[0] != text_hash(SQL):
            raise ValueError('Published migration differs; create a new schema version')
    db.execute('PRAGMA user_version=7')
