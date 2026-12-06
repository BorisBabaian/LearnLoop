"""Separate offline label database. Never imported by inference or catalogue listing."""
import json
from pathlib import Path
import sqlite3

from learnloop.domain.inputs import GradingTarget


class ArchiveLabelStore:
    def __init__(self, path):
        self.path = Path(path)

    def put(self, catalog_submission_id, target: GradingTarget, *, data_version):
        """Explicit offline import only; no HTTP write endpoint and no automatic dataset scan."""
        target = GradingTarget.model_validate_json(target.model_dump_json())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute('''CREATE TABLE IF NOT EXISTS archive_labels (
                submission_id TEXT PRIMARY KEY, target_json TEXT NOT NULL, data_version TEXT NOT NULL)''')
            db.execute('INSERT INTO archive_labels VALUES (?,?,?)', (catalog_submission_id, target.model_dump_json(), data_version))

    def get(self, catalog_submission_id):
        if not self.path.exists(): return None
        with sqlite3.connect(self.path.resolve().as_uri()+'?mode=ro', uri=True) as db:
            row = db.execute('SELECT target_json,data_version FROM archive_labels WHERE submission_id=?', (catalog_submission_id,)).fetchone()
        if row is None: return None
        target = GradingTarget.model_validate_json(row[0])
        return {'rubric_scores':target.rubric_scores, 'grade_band':target.grade_band, 'data_version':row[1],
                'interpretation':'Archive reference, not independently established ground truth'}
