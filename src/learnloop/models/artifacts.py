"""Integrity-checked loading from a controlled local registry, never web uploads."""
from importlib.metadata import version
import json
from pathlib import Path
import pickle
import platform
import re

from learnloop.data.prepared import sha256
from learnloop.models.baseline import LocalBaseline

DEFAULT_ROOT = Path(__file__).resolve().parents[3] / "artifacts" / "local_ml"
# Primary model of the registered test campaign (reports/evaluation/test-campaign-v1); v1 stays loadable.
DEFAULT_MODEL_ID = "local-ml-v3"


def runtime_versions():
    return {"python": platform.python_version(), **{name: version(name) for name in
            ("learnloop", "scikit-learn", "numpy", "scipy", "threadpoolctl", "pydantic")}}


def validate_run_id(run_id):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", run_id):
        raise ValueError("Invalid artifact ID")


def load_trusted(run_id: str, *, kind: str = "selected", trusted_root: Path = DEFAULT_ROOT) -> LocalBaseline:
    """trusted_root is deployment configuration, never a request parameter.

    SHA256 is checked against the locally controlled registry before unpickling.
    A registry delivered with an untrusted upload does not establish trust.
    """
    validate_run_id(run_id)
    if kind not in {"selected", "dummy"}:
        raise ValueError("Unknown model kind")
    root = trusted_root.resolve()
    entry = json.loads((root / "registry.json").read_text())[run_id]
    folder = root / run_id
    metadata_path, model_path = folder / "metadata.json", folder / f"{kind}.pkl"
    if folder.is_symlink() or metadata_path.is_symlink() or model_path.is_symlink():
        raise ValueError("Artifact symlinks are not allowed")
    metadata_bytes = metadata_path.read_bytes()
    if sha256(metadata_bytes) != entry["metadata_sha256"]:
        raise ValueError("Untrusted model metadata checksum")
    metadata = json.loads(metadata_bytes)
    if metadata["runtime_versions"] != runtime_versions():
        raise ValueError("Artifact runtime versions differ; reproduce in its fixed environment")
    blob = model_path.read_bytes()
    if sha256(blob) != metadata["model_sha256"][kind]:
        raise ValueError("Untrusted model checksum; refusing deserialization")
    model = pickle.loads(blob)  # Only after the controlled registry and integrity checks.
    if not isinstance(model, LocalBaseline):
        raise ValueError("Unexpected artifact type")
    return model
