"""Verify the local Python setup; this is not the LearnLoop application."""

import json
import platform
import sqlite3
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    problems: list[str] = []
    if sys.version_info[:2] != (3, 12):
        problems.append("Select Python 3.12 for this project.")
    if Path(sys.prefix).resolve() != (root / ".venv").resolve():
        problems.append("Select this project's .venv interpreter in VS Code.")

    try:
        pytest_version = version("pytest")
    except PackageNotFoundError:
        pytest_version = "not installed"
        problems.append("Install requirements-dev.txt into .venv.")

    payload = {"message": "LearnLoop: Python работает", "ready": True}
    with TemporaryDirectory(prefix="learnloop-check-") as temporary:
        file_path = Path(temporary) / "sample.json"
        file_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        assert json.loads(file_path.read_text(encoding="utf-8")) == payload
        connection = sqlite3.connect(Path(temporary) / "sample.sqlite")
        try:
            connection.execute("CREATE TABLE environment (message TEXT)")
            connection.execute("INSERT INTO environment VALUES (?)", (payload["message"],))
            connection.commit()
            assert connection.execute("SELECT message FROM environment").fetchone() == (
                payload["message"],
            )
        finally:
            connection.close()

    print(f"Workspace: {root}")
    print(f"Python: {platform.python_version()}")
    print(f"Interpreter: {sys.executable}")
    print(f"Environment: {sys.prefix}")
    print(f"pytest: {pytest_version}")
    print(f"SQLite: {sqlite3.sqlite_version}")
    print("UTF-8, JSON, temporary file I/O and SQLite: OK")
    if problems:
        for problem in problems:
            print(f"ERROR: {problem}")
        return 1
    print("PASS: LearnLoop Python environment is ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
