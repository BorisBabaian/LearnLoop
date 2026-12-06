"""Smoke checks of the development environment, not model-quality tests."""

import json
import sqlite3
import sys
from pathlib import Path


def test_project_python() -> None:
    root = Path(__file__).resolve().parents[1]
    assert sys.version_info[:2] == (3, 12)
    assert Path(sys.prefix).resolve() == (root / ".venv").resolve()


def test_utf8_json_round_trip(tmp_path: Path) -> None:
    payload = {"text": "Работа студента — проверка Python 🐍", "scores": [1, 2, 3, 4]}
    path = tmp_path / "sample.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    assert json.loads(path.read_text(encoding="utf-8")) == payload


def test_sqlite_persists_after_reopening(tmp_path: Path) -> None:
    path = tmp_path / "sample.sqlite"
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE reviews (id INTEGER PRIMARY KEY, feedback TEXT)")
        connection.execute("INSERT INTO reviews (feedback) VALUES (?)", ("Teacher's feedback",))
        connection.commit()
    finally:
        connection.close()
    connection = sqlite3.connect(path)
    try:
        assert connection.execute("SELECT feedback FROM reviews").fetchone() == (
            "Teacher's feedback",
        )
    finally:
        connection.close()
