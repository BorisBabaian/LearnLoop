"""Self-contained v5 database fixture: no user/test datasets are read."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

import pytest
from test_contracts import request, response, context
from learnloop.domain.runs import RunResponse, ComponentResult
from learnloop.domain.validation import validate_response
from learnloop.reviews import ReviewStore
from learnloop.workflow_store import WorkflowStore


def make_v5(path):
    value = request(); audit = validate_response(value, json.dumps(response()), context())
    at = datetime.now(timezone.utc).isoformat()
    component = ComponentResult(outcome=audit.outcome, valid_parts=audit.outcome.accepted_result.criteria)
    result = RunResponse(run_id='v5-run', review_id='v5-review', request_id=value.request_id,
        requested_mode='llm', effective_mode='llm', state='succeeded', primary=audit.outcome.accepted_result,
        components={'llm':component}, created_at=at, started_at=at, completed_at=at)
    snapshot = json.dumps({'input':value.model_dump(mode='json'),'draft':{'revision':1,'feedback':'old draft'},'settings':{}})
    with sqlite3.connect(path) as db:
        db.executescript(Path('tests/fixtures/storage_v5.sql').read_text())
        db.execute('INSERT INTO reviews VALUES (?,?,?,?,?,?,?,?,?)',
                   ('v5-review',at,value.to_model_input().model_dump_json(),'fixture',None,None,'reviewed',1,value.model_dump_json()))
        db.execute('INSERT INTO decisions VALUES (?,?,?,?,?,?)',
                   ('v5-review',1,at,json.dumps({'position':2,'reasoning':3,'evidence':4}),'Merit','Original human feedback'))
        db.execute('INSERT INTO human_drafts VALUES (?,?,?,?,?)',('v5-review',1,at,'{"position":2}','old draft 😀'))
        db.execute('INSERT INTO grading_runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                   ('v5-run','v5-review',value.request_id,'a'*64,'llm','llm','succeeded',snapshot,result.model_dump_json(),at,at,at))
        db.execute('INSERT INTO run_components VALUES (?,?,?)',('v5-run','llm',component.model_dump_json()))
        db.execute('INSERT INTO validation_runs VALUES (?,?,?,?,?,?,?,?,?)',
                   (audit.outcome.run_id,'v5-review',audit.response_format,audit.raw_response,'[]',
                    audit.outcome.accepted_result.model_dump_json(),audit.outcome.model_dump_json(),None,'v5-run'))
        db.execute('INSERT INTO provider_attempts VALUES (?,?,?,?,?,?,?,?,?)',
                   (audit.outcome.run_id,1,1,'{"model_fee_usd":null}','{}',None,'private wire audit',at,at))
        db.execute('INSERT INTO run_events(run_id,state,occurred_at,details_json) VALUES (?,?,?,?)',
                   ('v5-run','succeeded',at,'{"requested_mode":"llm","effective_mode":"llm"}'))
    return value


OLD_TABLES = ('reviews','decisions','human_drafts','grading_runs','run_components','validation_runs','provider_attempts','run_events')


def contents(path):
    with sqlite3.connect(path) as db:
        return {name:db.execute(f'SELECT * FROM {name} ORDER BY rowid').fetchall() for name in OLD_TABLES}


def test_v5_backup_backfill_and_restart_preserve_every_old_record(tmp_path):
    path = tmp_path/'old.sqlite3'; value = make_v5(path); before = contents(path)
    store = ReviewStore(path); store.initialize()
    assert contents(path) == before
    backup = list((tmp_path/'backups').glob('*.sqlite3'))
    assert len(backup) == 1 and contents(backup[0]) == before
    assert backup[0].stat().st_mode & 0o777 == 0o600
    with store.connect() as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 7
        assert db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        assert db.execute('SELECT COUNT(*) FROM submissions').fetchone()[0] == 1
        assert db.execute('SELECT COUNT(*) FROM inference_runs').fetchone()[0] == 1
        assert db.execute('SELECT COUNT(*) FROM criterion_suggestions').fetchone()[0] == 3
        assert db.execute('SELECT COUNT(*) FROM evidence_spans').fetchone()[0] == 6
        legacy = db.execute('SELECT * FROM review_sessions').fetchall()
        assert len(legacy) == 2 and all(r['reviewer_pseudonym']=='legacy-unknown' and r['run_id'] is None for r in legacy)
        for r in db.execute('SELECT start,end,quote FROM evidence_spans'):
            assert value.text[r['start']:r['end']] == r['quote']
    store.initialize()
    assert contents(path) == before and len(list((tmp_path/'backups').glob('*.sqlite3'))) == 1
    assert WorkflowStore(store).summary()['legacy_sessions_excluded_from_comparison'] == 2


def test_failed_migration_rolls_back_ddl_version_and_rows(tmp_path, monkeypatch):
    import learnloop.catalog_migration as migration
    path = tmp_path/'rollback.sqlite3'; make_v5(path); before = contents(path)
    real_backfill = migration.backfill
    def broken(db):
        real_backfill(db)
        raise RuntimeError('simulated migration interruption')
    monkeypatch.setattr(migration,'backfill',broken)
    with pytest.raises(RuntimeError): ReviewStore(path).initialize()
    assert contents(path) == before
    with sqlite3.connect(path) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 5
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='submissions'").fetchone()
    monkeypatch.setattr(migration,'backfill',real_backfill)
    ReviewStore(path).initialize()
    assert contents(path) == before


def test_future_schema_version_is_not_downgraded(tmp_path):
    path = tmp_path/'future.sqlite3'; make_v5(path); before = contents(path)
    with sqlite3.connect(path) as db: db.execute('PRAGMA user_version=99')
    with pytest.raises(ValueError,match='Unsupported'): ReviewStore(path).initialize()
    assert contents(path) == before
    with sqlite3.connect(path) as db: assert db.execute('PRAGMA user_version').fetchone()[0] == 99
