"""SQLite DDL without executescript's implicit commit; consistent private backups."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import sqlite3
from uuid import uuid4


def transactional_script(db, script):
    statement = ''
    for character in script:
        statement += character
        if character == ';' and sqlite3.complete_statement(statement):
            db.execute(statement)
            statement = ''
    if statement.strip():
        raise ValueError('Incomplete migration SQL')


@contextmanager
def migration_lock(path):
    with Path(str(path)+'.migration.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try: yield
        finally: fcntl.flock(lock, fcntl.LOCK_UN)


def backup_before_migration(db, path, version):
    folder = path.parent/'backups'
    folder.mkdir(exist_ok=True, mode=0o700)
    destination = folder/f'{path.name}.v{version}.{uuid4().hex}.sqlite3'
    # Create privately before SQLite writes any student text.
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    with sqlite3.connect(destination) as backup:
        db.backup(backup)
        if backup.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
            raise ValueError('Backup integrity check failed')
    return destination
