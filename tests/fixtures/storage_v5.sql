CREATE TABLE reviews (
                    review_id TEXT PRIMARY KEY, created_at TEXT NOT NULL,
                    input_json TEXT NOT NULL, model_id TEXT,
                    prediction_json TEXT, error_json TEXT,
                    status TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0
                , contract_input_json TEXT);

CREATE TABLE decisions (
                    review_id TEXT NOT NULL REFERENCES reviews(review_id),
                    revision INTEGER NOT NULL, decided_at TEXT NOT NULL,
                    scores_json TEXT NOT NULL, grade_band TEXT NOT NULL,
                    feedback TEXT NOT NULL, PRIMARY KEY (review_id, revision)
                );

CREATE TABLE validation_runs (
                    run_id TEXT PRIMARY KEY, review_id TEXT NOT NULL REFERENCES reviews(review_id),
                    response_format TEXT NOT NULL, raw_response TEXT,
                    issues_json TEXT NOT NULL, accepted_result_json TEXT, outcome_json TEXT NOT NULL
                , run_context_json TEXT, parent_run_id TEXT REFERENCES grading_runs(run_id));

CREATE TABLE semantic_audits (
                    audit_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES validation_runs(run_id),
                    form_json TEXT NOT NULL
                );

CREATE TABLE provider_attempts (
                    run_id TEXT PRIMARY KEY REFERENCES validation_runs(run_id),
                    attempt_number INTEGER NOT NULL, request_sent INTEGER NOT NULL,
                    usage_json TEXT NOT NULL, metadata_json TEXT NOT NULL,
                    error_code TEXT, wire_response TEXT,
                    started_at TEXT NOT NULL, completed_at TEXT NOT NULL
                );

CREATE TABLE grading_runs (
            run_id TEXT PRIMARY KEY, review_id TEXT NOT NULL REFERENCES reviews(review_id),
            request_id TEXT NOT NULL UNIQUE, request_hash TEXT NOT NULL,
            requested_mode TEXT NOT NULL, effective_mode TEXT,
            state TEXT NOT NULL CHECK(state IN ('queued','running','succeeded','needs_manual_review','failed')),
            snapshot_json TEXT NOT NULL, result_json TEXT,
            created_at TEXT NOT NULL, started_at TEXT, completed_at TEXT
        );

CREATE TABLE run_components (
            run_id TEXT NOT NULL REFERENCES grading_runs(run_id), mode TEXT NOT NULL,
            result_json TEXT NOT NULL, PRIMARY KEY(run_id,mode)
        );

CREATE TABLE run_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL REFERENCES grading_runs(run_id),
            state TEXT NOT NULL, occurred_at TEXT NOT NULL, details_json TEXT NOT NULL
        );

CREATE TABLE human_drafts (
            review_id TEXT NOT NULL REFERENCES reviews(review_id), revision INTEGER NOT NULL,
            saved_at TEXT NOT NULL, scores_json TEXT NOT NULL, feedback TEXT NOT NULL,
            PRIMARY KEY(review_id,revision)
        );

CREATE TRIGGER immutable_run_snapshot
            BEFORE UPDATE OF run_id,review_id,request_id,request_hash,requested_mode,snapshot_json,created_at ON grading_runs
            BEGIN SELECT RAISE(ABORT,'immutable_run_snapshot'); END;

CREATE TRIGGER immutable_terminal_run BEFORE UPDATE ON grading_runs
            WHEN OLD.state IN ('succeeded','needs_manual_review','failed')
            BEGIN SELECT RAISE(ABORT,'immutable_terminal_run'); END;

CREATE TRIGGER retain_run_history BEFORE DELETE ON grading_runs
            BEGIN SELECT RAISE(ABORT,'retain_run_history'); END;

CREATE TRIGGER immutable_run_component BEFORE UPDATE ON run_components
            BEGIN SELECT RAISE(ABORT,'immutable_run_component'); END;
PRAGMA user_version=5;
