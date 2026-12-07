"""One registered train-CV and reused-dev experiment; never reads test."""
import json
from pathlib import Path

from learnloop.data.model_exports import load_development_data, load_dev_inputs, load_dev_targets
from learnloop.models.improvement import folds_for, load_policy
from learnloop.models.metrics import score_predictions
from learnloop.models.prompt_aware import fit


root = Path("data/manifests/split-v1")
local = Path("data/local/evaluation/split-v1")
out = Path("data/local/prompt-v9")
out.mkdir(parents=True, exist_ok=False)
config = load_policy(Path("configs/baseline-v2.toml"))
train, _ = load_development_data(root, local, parts=("train",))
rows = train["train"]
folds = folds_for(json.loads((root / "train.json").read_text()), 5, 1729)
predictions = [None] * len(rows)
for fold in range(5):
    model = fit([r for r in rows if folds[r[1].submission_id] != fold], config)
    for index, (value, target) in enumerate(rows):
        if folds[target.submission_id] == fold:
            predictions[index] = model.predict(value)
cv = score_predictions(rows, predictions)
model = fit(rows, config)
dev, _, _ = load_dev_inputs()
ids = list(dev)
predictions = [model.predict(dev[i].input) for i in ids]
(out / "dev_predictions.jsonl").write_text(
    "".join(json.dumps({"submission_id": i, "prediction": p.model_dump()}) + "\n"
            for i, p in zip(ids, predictions, strict=True)))
targets, _ = load_dev_targets()
metrics = score_predictions([(dev[i].input, targets[i]) for i in ids], predictions)
(out / "metrics.json").write_text(json.dumps({"cv": cv, "dev": metrics, "test_read": False}, indent=2))
print("train CV", cv["criterion_accuracy_all"], cv["band_accuracy_all"])
print("reused dev", metrics["criterion_accuracy_all"], metrics["band_accuracy_all"])
