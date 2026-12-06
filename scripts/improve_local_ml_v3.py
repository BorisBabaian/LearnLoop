"""Run baseline-policy-3 once: grouped CV over AN train+dev, then refit local-ml-v3.

Usage: python scripts/improve_local_ml_v3.py   (protocol: docs/training_protocol_v3.md)
"""
import glob
from pathlib import Path

from learnloop.models.improvement_v3 import run

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    prepared = [Path(p) for p in glob.glob(str(ROOT / 'data/local/prepared/*/data-audit-1'))]
    if len(prepared) != 1:
        raise SystemExit('Expected exactly one prepared archive under data/local/prepared.')
    record = run(prepared[0], ROOT / 'data/manifests/split-v1', ROOT / 'data/local/evaluation/split-v1',
                 ROOT / 'configs/baseline-v3.toml', ROOT / 'docs/training_protocol_v3.md',
                 ROOT / 'reports/local_ml_v3', ROOT / 'artifacts/local_ml', progress=lambda line: print(line, flush=True))
    print(f"best: {record['best']} (gain {record['gain_over_reference']} over reference); "
          f"chosen recipe: {record['chosen_recipe']}; decision: {record['decision']}")
    print('local-ml-v3 written (trained on AN train+dev+auxiliary).')
