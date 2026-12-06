"""Bounded train/dev experiment; no held-out data access or target lookup."""
from datetime import datetime, timezone
import json
from pathlib import Path
import pickle
import platform
import shutil
import tempfile
import time
import tomllib

import numpy as np

from learnloop.data.model_exports import load_development_data
from learnloop.data.prepared import sha256
from learnloop.data.prepare import encode
from learnloop.models.artifacts import runtime_versions, validate_run_id
from learnloop.models.baseline import fit_baseline
from learnloop.models.metrics import score_predictions


def load_config(path):
    config = tomllib.loads(path.read_text())
    expected = {"version", "seed", "features", "selection", "max_iter", "tol", "max_features", "min_df", "candidates"}
    if set(config) != expected or config["version"] != "baseline-policy-1":
        raise ValueError("Unsupported training policy")
    # This bounded policy is deliberately fixed before results, not a free search API.
    candidates = [
        {"name": "word_1_2_c1", "analyzer": "word", "ngram_min": 1, "ngram_max": 2, "C": 1.0},
        {"name": "word_1_2_c4", "analyzer": "word", "ngram_min": 1, "ngram_max": 2, "C": 4.0},
        {"name": "char_3_5_c1", "analyzer": "char", "ngram_min": 3, "ngram_max": 5, "C": 1.0},
    ]
    fixed = {"seed": 1729, "features": "submission_text_only_v1", "selection": "dev_band_accuracy_then_criterion_accuracy_then_order",
             "max_iter": 1000, "tol": 0.0001, "max_features": 30000, "min_df": 1, "candidates": candidates}
    if any(config[key] != value for key, value in fixed.items()):
        raise ValueError("Changed search/settings require a new documented training policy")
    return config


def benchmark(model, rows):
    model.predict(rows[0][0])  # warm-up excluded
    samples = []
    for value, _ in rows:
        start = time.perf_counter()
        model.predict(value)
        samples.append((time.perf_counter() - start) * 1000)
    return {"unit": "ms", "scope": "warm single-work local prediction, including schema/aggregation; not HTTP",
            "samples": len(samples), "warmup_calls_excluded": 1,
            "median": float(np.median(samples)), "p95": float(np.percentile(samples, 95)),
            "min": min(samples), "max": max(samples)}


def render_report(report):
    lines = ["# Local baseline development results", "", f"Run: {report['run_id']}; selected ML: **{report['selected']}**.",
             "", "Selection uses dev; these are not test or live-pilot metrics. No test scoring was performed.", "",
             "| Attempt | Matches / dev works | Band accuracy | Coverage | Train seconds |",
             "|---|---:|---:|---:|---:|"]
    for attempt in report["attempts"]:
        m = attempt["dev_metrics"]
        lines.append(f"| {attempt['name']} | {m['band_matches']} / {m['works']} | {m['band_accuracy_all']:.2%} | {m['coverage']:.2%} | {attempt['training_seconds']:.3f} |")
    lines += ["", "## Per-criterion development scores", "", "| Model | Criterion | Matches / opportunities | Accuracy | MAE on valid pairs |", "|---|---|---:|---:|---:|"]
    for attempt in report["attempts"]:
        if attempt["name"] not in ("dummy_most_frequent", report["selected"]):
            continue
        for criterion, item in attempt["dev_metrics"]["criteria"].items():
            mae = f"{item['mae_valid']:.3f}" if item["mae_valid"] is not None else "N/A"
            lines.append(f"| {attempt['name']} | {criterion} | {item['matches']} / {item['opportunities']} | {item['accuracy_all']:.2%} | {mae} |")
    for kind in ("dummy", "selected"):
        latency = report["latency"][kind]
        lines += ["", f"{kind}: {report['artifact_bytes'][kind]} bytes; warm median {latency['median']:.3f} ms, p95 {latency['p95']:.3f} ms ({latency['samples']} works)."]
    lines += ["", "All modes require teacher review. local_ml has evidence=[] and evidence_status=unavailable_in_local_ml.",
              "No calibrated confidence is claimed. Sparse/unsupported criterion behavior and all candidate warnings are in the JSON report.",
              "The 66% pitch target is not a measured test result; poor development results are retained. No target lookup, downloads or pretrained model is used."]
    return "\n".join(lines) + "\n"


def train_experiment(manifest_dir, local_dir, config_path, protocol_path, artifact_root, report_root, run_id):
    validate_run_id(run_id)
    config = load_config(config_path)
    protocol_bytes = protocol_path.read_bytes()
    destination = artifact_root / run_id
    if destination.exists() or (report_root / f"{run_id}.json").exists():
        raise ValueError("Run exists; preserve it. For reproducibility use a distinct run ID with the same fixed policy.")
    data, provenance = load_development_data(manifest_dir, local_dir)
    started = datetime.now(timezone.utc).isoformat()
    attempts, models, prediction_exports = [], {}, {}
    for candidate in [None, *config["candidates"]]:
        name = "dummy_most_frequent" if candidate is None else candidate["name"]
        start = time.perf_counter()
        model = fit_baseline(data["train"], config, candidate)
        elapsed = time.perf_counter() - start
        predictions = [model.predict(value) for value, _ in data["dev"]]
        metrics = score_predictions(data["dev"], predictions)
        attempts.append({"name": name, "configuration": candidate, "training_seconds": elapsed,
                         "criterion_training": model.support, "dev_metrics": metrics})
        models[name] = model
        prediction_exports[name] = [{"submission_id": target.submission_id, "prediction": p.model_dump()} for (_, target), p in zip(data["dev"], predictions, strict=True)]
    # max returns the first candidate on exact ties; declared candidate order is stable.
    best = max(attempts[1:], key=lambda x: (x["dev_metrics"]["band_accuracy_all"], x["dev_metrics"]["criterion_accuracy_all"]))
    selected = best["name"]
    bundles = {"dummy": models["dummy_most_frequent"], "selected": models[selected]}
    blobs = {name: pickle.dumps(model, protocol=5) for name, model in bundles.items()}
    latency = {name: benchmark(model, data["dev"]) for name, model in bundles.items()}
    code_root = Path(__file__).resolve().parents[1]
    code_hashes = {str(p.relative_to(code_root)): sha256(p.read_bytes()) for p in sorted(code_root.rglob("*.py"))}
    metadata = {"schema_version": 1, "run_id": run_id, "training_started_utc": started,
                "training_seconds": sum(a["training_seconds"] for a in attempts), "config": config,
                "config_sha256": sha256(config_path.read_bytes()), "training_protocol_sha256": sha256(protocol_bytes),
                "provenance": provenance, "runtime_versions": runtime_versions(), "code_sha256": code_hashes,
                "platform": {"system": platform.system(), "machine": platform.machine(), "numeric_threads": 1},
                "selected": selected, "selected_hyperparameters": best["configuration"], "criterion_training": bundles["selected"].support,
                "model_sha256": {name: sha256(blob) for name, blob in blobs.items()},
                "artifact_bytes": {name: len(blob) for name, blob in blobs.items()},
                "dev_prediction_sha256": {name: sha256(encode(rows).encode()) for name, rows in prediction_exports.items()},
                "test_scoring_performed": False}
    report = {**metadata, "attempts": attempts, "latency": latency, "limitations": ["dev used for selection", "synthetic source archive", "no test or pilot scoring", "evidence unavailable", "uncalibrated; no confidence exposed"]}
    artifact_root.mkdir(parents=True, exist_ok=True)
    report_root.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".training-", dir=artifact_root))
    try:
        for name, blob in blobs.items():
            (stage / f"{name}.pkl").write_bytes(blob)
        (stage / "metadata.json").write_text(encode(metadata))
        (stage / "config.toml").write_bytes(config_path.read_bytes())
        (stage / "training_protocol.md").write_bytes(protocol_bytes)
        (stage / "dev_predictions.json").write_text(encode(prediction_exports))
        stage.rename(destination)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    registry_path = artifact_root / "registry.json"
    registry = json.loads(registry_path.read_text()) if registry_path.exists() else {}
    registry[run_id] = {"metadata_sha256": sha256((destination / "metadata.json").read_bytes())}
    temp_registry = artifact_root / ".registry.tmp"
    temp_registry.write_text(encode(registry))
    temp_registry.replace(registry_path)
    (report_root / f"{run_id}.json").write_text(encode(report))
    (report_root / f"{run_id}.md").write_text(render_report(report))
    return report
