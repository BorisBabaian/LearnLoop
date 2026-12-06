"""Run baseline-policy-2 stages: `select` (AN train CV only) then `confirm` (dev once).

Usage: python scripts/improve_local_ml_v2.py select|confirm
Protocol: docs/training_protocol_v2.md. Never reads test or challenge data.
"""
import argparse
import glob
import json
from pathlib import Path

from learnloop.models.improvement import confirm, select

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['select', 'confirm'])
    stage = parser.parse_args().stage
    prepared = [Path(p) for p in glob.glob(str(ROOT / 'data/local/prepared/*/data-audit-1'))]
    if len(prepared) != 1:
        raise SystemExit('Expected exactly one prepared archive under data/local/prepared.')
    common = dict(prepared_dir=prepared[0], manifest_dir=ROOT / 'data/manifests/split-v1',
                  local_dir=ROOT / 'data/local/evaluation/split-v1', config_path=ROOT / 'configs/baseline-v2.toml',
                  protocol_path=ROOT / 'docs/training_protocol_v2.md', report_root=ROOT / 'reports/local_ml_v2')
    if stage == 'select':
        record = select(**common)
        for row in record['candidates']:
            m = row['cv_metrics']
            print(f"{row['name']:32s} CV {m['band_matches']}/{m['works']} = {m['band_accuracy_all']:.1%}  "
                  f"criteria {m['criterion_accuracy_all']:.1%}  ({row['seconds']:.0f}s)")
        print('CV winner:', record['winner'])
    else:
        record = confirm(**common, artifact_root=ROOT / 'artifacts/local_ml')
        print(json.dumps({k: record.get(k) for k in ('winner', 'decision', 'promoted')}, indent=2))
        if record.get('dev_read'):
            c, r = record['dev_metrics'], record['reference_local_ml_v1_dev_metrics']
            print(f"dev: candidate {c['band_matches']}/{c['works']} vs local-ml-v1 {r['band_matches']}/{r['works']}")


if __name__ == '__main__':
    main()
