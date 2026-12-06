"""`python -m learnloop demo`: one command for the local teacher cabinet with local ML.

Uses the same create_app, ReviewStore, WorkflowStore and trusted model loader as the
API. Never trains, never downloads, never requires Ollama or an API key, binds
127.0.0.1 only, and keeps its own database so the user's review database is untouched.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import sqlite3
import sys

from learnloop.runtime_pack import ROOT, PackError, install_runtime_pack, model_status

HOST = '127.0.0.1'
DEMO_DB = ROOT / 'data/local/demo/learnloop-demo.sqlite3'
USER_DB = ROOT / 'data/local/reviews.sqlite3'
EXAMPLE = ROOT / 'web/static/synthetic-example.json'
EXAMPLE_VERSION = 'synthetic-ui-example-v1'  # Same identity as the cabinet's example button.


def fail(message: str) -> int:
    print(f'DEMO NOT STARTED: {message}', file=sys.stderr)
    return 2


def port_available(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        # Same option uvicorn sets: connections lingering in TIME_WAIT after a restart are not
        # "in use", while a socket still listening on the port is.
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((HOST, port))
        except OSError:
            return False
    return True


def protected_paths() -> set[Path]:
    paths = {USER_DB.resolve()}
    if os.environ.get('LEARNLOOP_DATABASE_PATH'):
        paths.add(Path(os.environ['LEARNLOOP_DATABASE_PATH']).resolve())
    return paths


def prepare_database(path: Path) -> dict:
    """Non-destructive: initialize/migrate with the shared store, then add the synthetic example once."""
    from learnloop.domain.workflow import SubmissionCreate
    from learnloop.domain.contracts import GradingInput
    from learnloop.reviews import ReviewStore
    from learnloop.workflow_store import WorkflowStore
    store = ReviewStore(path)
    store.initialize()
    workflow = WorkflowStore(store)
    example = GradingInput.model_validate_json(EXAMPLE.read_text())
    created = workflow.create_submission(SubmissionCreate(input=example, data_version=EXAMPLE_VERSION))
    listing = workflow.submissions(limit=1)
    return {'submissions': listing['total'], 'example_submission_id': created['submission_id']}


def run_demo(args) -> int:
    if os.name == 'nt':
        return fail('Windows is not supported yet: the storage migration lock uses fcntl. '
                    'Verified platform: macOS arm64; Linux is untested.')
    pack = args.runtime_pack or (Path(os.environ['LEARNLOOP_RUNTIME_PACK']) if os.environ.get('LEARNLOOP_RUNTIME_PACK') else None)
    if pack is not None:
        try:
            report = install_runtime_pack(Path(pack))
        except (PackError, OSError, ValueError) as exc:
            return fail(f'runtime pack rejected: {exc}')
        print(f"Runtime pack verified: {len(report['installed'])} installed, {len(report['merged'])} merged, "
              f"{len(report['unchanged'])} already present.")
    status = model_status(args.model_id)
    if not status['ready']:
        return fail(status['message'])
    print(status['message'])
    db = Path(args.db).resolve()
    if db in protected_paths():
        return fail('the demo must not use the regular review database; choose a separate --db path.')
    if not args.check and not port_available(args.port):
        return fail(f'port {args.port} on {HOST} is already in use (is LearnLoop already running?). '
                    'Stop it or choose another port, e.g. --port 8010.')
    try:
        state = prepare_database(db)
    except ValueError as exc:
        return fail(f'demo database {db} could not be migrated ({exc}). It was not modified; '
                    'use another --db path or restore it from data/local/demo/backups.')
    except (OSError, sqlite3.Error) as exc:
        return fail(f'demo database {db} is unavailable ({type(exc).__name__}). Check that the folder is writable.')
    url = f'http://{HOST}:{args.port}/'
    print(f"Demo database: {db} ({state['submissions']} works; synthetic example included, not a quality measurement)")
    print('Local ML suggests scores without quotes. LLM/hybrid need a running local Ollama (configs/provider.toml);'
          ' without it they end in manual review or an explicit local_ml_fallback.')
    if args.check:
        print(json.dumps({'check': 'passed', 'url': url, 'database': str(db), **state}))
        return 0
    print(f'Open {url}  (Director view: {url}director). Press Ctrl+C to stop; decisions stay in the demo database.')
    import uvicorn
    from learnloop.api import create_app
    if args.open:
        import threading, webbrowser
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    uvicorn.run(create_app(db_path=db, model_id=args.model_id), host=HOST, port=args.port, workers=1, log_level='warning')
    return 0
