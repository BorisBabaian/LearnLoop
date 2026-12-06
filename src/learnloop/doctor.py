"""Read-only runtime diagnostics. Never call a model or inspect secret values."""

import importlib
from importlib.metadata import version
import platform
import sqlite3
import sys


def inspect_environment() -> dict:
    checks: dict[str, str] = {}
    healthy = sys.version_info[:2] == (3, 12) and sys.prefix != sys.base_prefix
    checks["python_3_12"] = "ok" if sys.version_info[:2] == (3, 12) else "error"
    checks["virtual_environment"] = "ok" if sys.prefix != sys.base_prefix else "error"
    for distribution, module in (
        ("learnloop", "learnloop"),
        ("fastapi", "fastapi"),
        ("uvicorn", "uvicorn"),
        ("jinja2", "jinja2"),
        ("pydantic", "pydantic"),
        ("scikit-learn", "sklearn"),
    ):
        try:
            importlib.import_module(module)
            checks[distribution] = version(distribution)
        except Exception as exc:
            # Report the exception type only; dependency messages may contain local data.
            checks[distribution] = f"error: {type(exc).__name__}"
            healthy = False
    connection = None
    try:
        connection = sqlite3.connect(":memory:")
        assert connection.execute("SELECT 1").fetchone() == (1,)
        checks["sqlite"] = sqlite3.sqlite_version
    except sqlite3.Error as exc:
        checks["sqlite"] = f"error: {type(exc).__name__}"
        healthy = False
    finally:
        if connection is not None:
            connection.close()
    try:
        from learnloop.runtime_pack import model_status
        model = model_status()  # Informational: the cabinet and manual review work without it.
    except Exception as exc:
        model = {"ready": False, "reason": f"error: {type(exc).__name__}", "message": "Model check failed."}
    return {
        "status": "ok" if healthy else "error",
        "local_ml_model": model,
        "python": platform.python_version(),
        "executable": sys.executable,
        "checks": checks,
        "application_ready": False,
        "stage": "scaffold",
    }
