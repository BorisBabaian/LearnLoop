"""The single public command-line entry point."""

import argparse
import json
import os
from pathlib import Path
import sys
import tomllib

from learnloop.doctor import inspect_environment
from learnloop.models.artifacts import DEFAULT_MODEL_ID


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LearnLoop development scaffold")
    commands = parser.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="Check the installed runtime, not model readiness")
    doctor.add_argument("--json", action="store_true", help="Emit a machine-readable report")
    for name in ('provider-doctor', 'provider-pin'):
        command = commands.add_parser(name, help='Inspect local Ollama; never download or generate')
        command.add_argument('--config', type=Path, default=Path('configs/provider.toml'))
    commands.choices['provider-doctor'].add_argument('--output', type=Path, default=Path('reports/provider_environment.json'))
    schemas = commands.add_parser('export-schemas', help='Publish/verify immutable versioned JSON Schema')
    schemas.add_argument('--output-dir', type=Path, default=Path('schemas'))
    validate = commands.add_parser('validate-response', help='Validate external JSON; no LLM call or model scoring')
    validate.add_argument('--input', type=Path, required=True)
    validate.add_argument('--response', type=Path, required=True)
    validate.add_argument('--db', type=Path, default=Path('data/local/validation.sqlite3'))
    prepare = commands.add_parser("prepare", help="Audit all eight source tables without modifying the ZIP")
    prepare.add_argument("--data-archive", type=Path, help="ZIP path; overrides LEARNLOOP_DATA_ARCHIVE")
    prepare.add_argument("--output-dir", type=Path, default=Path("data/local/prepared"))
    prepare.add_argument("--report-dir", type=Path, default=Path("reports"))
    split = commands.add_parser("split", help="Freeze label-blind student/text group splits and separate inputs/targets")
    split.add_argument("--prepared-dir", type=Path)
    split.add_argument("--config", type=Path, default=Path("configs/split.toml"))
    split.add_argument("--course")
    split.add_argument("--course-reason")
    split.add_argument("--seed", type=int)
    split.add_argument("--version")
    split.add_argument("--manifest-root", type=Path, default=Path("data/manifests"))
    split.add_argument("--local-root", type=Path, default=Path("data/local/evaluation"))
    split.add_argument("--protocol", type=Path, default=Path("docs/evaluation_protocol.md"))
    split.add_argument("--new-version", action="store_true")
    split.add_argument("--protocol-note", default="")
    split.add_argument("--restore-exports", nargs="+", choices=["train", "dev", "test"],
                       help="Recreate missing exports of the existing frozen version; test needs --test-registration")
    split.add_argument("--test-registration", type=Path, help="Pre-registered final test campaign file")
    train = commands.add_parser("train", help="Fit the bounded local baseline on train and select on dev only")
    train.add_argument("--manifest-dir", type=Path, default=Path("data/manifests/split-v1"))
    train.add_argument("--local-dir", type=Path, default=Path("data/local/evaluation/split-v1"))
    train.add_argument("--config", type=Path, default=Path("configs/baseline.toml"))
    train.add_argument("--protocol", type=Path, default=Path("docs/training_protocol.md"))
    train.add_argument("--artifact-root", type=Path, default=Path("artifacts/local_ml"))
    train.add_argument("--report-root", type=Path, default=Path("reports/baseline"))
    train.add_argument("--run-id", default="local-ml-v1")
    demo = commands.add_parser("demo", help="Start the local teacher cabinet with the trusted local ML model")
    demo.add_argument("--runtime-pack", type=Path, help="Team-delivered runtime pack ZIP; verified against the committed manifest")
    demo.add_argument("--port", type=int, default=8000)
    demo.add_argument("--db", type=Path, default=None, help="Separate demo database (default data/local/demo/learnloop-demo.sqlite3)")
    demo.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    demo.add_argument("--open", action="store_true", help="Open the cabinet in the default browser")
    demo.add_argument("--check", action="store_true", help="Run every preflight step without starting the server")
    evaluate = commands.add_parser("evaluate", help="Registered, resumable campaign on dev or synthetic fixtures (test is closed)")
    evaluate.add_argument("--campaign", required=True, help="Campaign name; its spec is frozen and never overwritten")
    evaluate.add_argument("--dataset", required=True, choices=["dev", "fixture", "test"])
    evaluate.add_argument("--modes", required=True, help="Comma-separated: local_ml,llm,hybrid")
    evaluate.add_argument("--fixture-dir", type=Path, help="Synthetic fixture directory (dataset=fixture)")
    evaluate.add_argument("--ids-file", type=Path, help="Optional subset: one submission id per line (manifest order kept)")
    evaluate.add_argument("--limit", type=int, help="Optional: first K works in manifest order")
    evaluate.add_argument("--work-dir", type=Path, help="Private outputs (default data/local/evaluation/campaigns/<campaign>)")
    evaluate.add_argument("--report-dir", type=Path, help="Shareable aggregates (default reports/evaluation/<campaign>)")
    evaluate.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    evaluate.add_argument("--provider-config", type=Path)
    evaluate.add_argument("--run-timeout", type=float, default=100.0)
    evaluate.add_argument("--allow-unavailable-provider", action="store_true",
                          help="Register LLM modes even if the server/pinned model is unavailable; failures are counted")
    evaluate.add_argument("--dry-run", action="store_true", help="Preflight only: no writes, no inputs or targets read")
    evaluate.add_argument("--resume", action="store_true", help="Continue missing outcomes of an identical frozen spec")
    evaluate.add_argument("--test-registration", type=Path, help="Pre-registered test campaign file (dataset=test only)")
    simulate = commands.add_parser("simulate-pilot", help="SIMULATED pilot under measured accuracy + registered assumptions (no real participants)")
    simulate.add_argument("--out", type=Path, default=Path("reports/pilot_simulation_v1"))
    economics = commands.add_parser("economics", help="Recompute the cost model and numbers registry from config + committed reports")
    economics.add_argument("--config", type=Path, default=Path("configs/economics_v1.json"))
    economics.add_argument("--out", type=Path, default=Path("reports/economics"))
    args = parser.parse_args(argv)
    if args.command in ('provider-doctor', 'provider-pin'):
        from learnloop.providers.base import load_config, ProviderError
        from learnloop.providers.diagnostics import diagnose
        from learnloop.providers.ollama import OllamaProvider, write_pin
        try:
            config = load_config(args.config)
            if args.command == 'provider-doctor':
                report = diagnose(config)
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
                print(json.dumps(report, indent=2, ensure_ascii=False))
                return 0  # Diagnostic completed; server readiness is a separate field.
            provider = OllamaProvider(config)
            try:
                metadata, created = write_pin(provider, Path(config.pin_path))
            finally:
                provider.close()
            print(json.dumps({'created':created,'model_digest':metadata['model_digest'],
                              'quantization':metadata['quantization']}, indent=2))
            return 0
        except ProviderError as exc:
            print('PROVIDER FAILED: '+exc.code, file=sys.stderr)
        except (ValueError, OSError):
            print('PROVIDER FAILED: invalid configuration or unavailable local storage', file=sys.stderr)
        return 2
    if args.command == 'export-schemas':
        from learnloop.domain.schemas import export_schemas, export_run_schemas, export_workflow_schemas
        try:
            directory, created = export_schemas(args.output_dir)
            run_directory, run_created = export_run_schemas(args.output_dir)
            workflow_directory, workflow_created = export_workflow_schemas(args.output_dir)
        except (ValueError, OSError):
            print('SCHEMA EXPORT FAILED: version differs or destination unavailable.', file=sys.stderr)
            return 1
        print(f"{'Created' if created else 'Verified without changes'}: {directory}")
        print(f"{'Created' if run_created else 'Verified without changes'}: {run_directory}")
        print(f"{'Created' if workflow_created else 'Verified without changes'}: {workflow_directory}")
        return 0
    if args.command == 'validate-response':
        import sqlite3
        from learnloop.domain.contracts import GradingInput, GradingResponse
        from learnloop.reviews import ReviewStore
        from learnloop.validation_service import validate_external
        try:
            value = GradingInput.model_validate_json(args.input.read_bytes())
            raw = args.response.read_bytes().decode('utf-8')
            store = ReviewStore(args.db)
            store.initialize()
            review_id, outcome = validate_external(store, value, raw)
        except (ValueError, TypeError, OSError, sqlite3.Error):
            print('VALIDATION FAILED: invalid input or unavailable storage.', file=sys.stderr)
            return 1
        print(GradingResponse(review_id=review_id, outcome=outcome).model_dump_json())
        return 2 if outcome.validation_status == 'rejected' else 0
    if args.command == "simulate-pilot":
        from learnloop.runtime_pack import ROOT
        from learnloop.simulation import run as run_simulation
        try:
            result = run_simulation(ROOT, ROOT / "configs/pilot_simulation_v1.json", ROOT / "docs/pilot_simulation_protocol.md",
                                    args.out if args.out.is_absolute() else ROOT / args.out)
        except (OSError, ValueError, KeyError) as exc:
            print(f"SIMULATION REFUSED: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 2
        for mode, m in result["modes"].items():
            s = m["minutes_saved"]
            print(f"SIMULATED {mode}: minutes saved/essay median {s['median']:.1f} [{s['p05']:.1f}-{s['p95']:.1f}]; "
                  f"{m['share_of_target']['median']:.0%} of the 9-min target")
        print(f"Written to {args.out} (label: SIMULATED; real participants: 0)")
        return 0
    if args.command == "economics":
        from learnloop.economics import run as run_economics
        from learnloop.runtime_pack import ROOT
        try:
            result = run_economics(ROOT, ROOT / args.config if not args.config.is_absolute() else args.config,
                                   ROOT / args.out if not args.out.is_absolute() else args.out)
        except (OSError, ValueError, KeyError) as exc:
            print(f"ECONOMICS FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        b = result["base"]
        print(f"Base (local LLM hybrid, 25k/month): ${b['monthly_low']:,.0f}-{b['monthly_high']:,.0f}/month; "
              f"${b['per_essay_low']:.2f}-{b['per_essay_high']:.2f}/essay. Registry rows: {len(result['registry'])}. "
              f"Written to {args.out}")
        return 0
    if args.command == "train":
        from learnloop.models.training import train_experiment

        try:
            report = train_experiment(args.manifest_dir, args.local_dir, args.config, args.protocol,
                                      args.artifact_root, args.report_root, args.run_id)
        except (ValueError, TypeError, KeyError, OSError) as exc:
            print(f"TRAIN FAILED: {exc}", file=sys.stderr)
            return 1
        print(f"Selected ML: {report['selected']}")
        for attempt in report["attempts"]:
            m = attempt["dev_metrics"]
            print(f"{attempt['name']}: dev {m['band_matches']}/{m['works']} = {m['band_accuracy_all']:.2%}")
        print(f"Report: {args.report_root / (args.run_id + '.md')}")
        print("No test scoring performed. Dev was used for selection; teacher review remains required.")
        return 0
    if args.command == "split":
        from learnloop.data.splitting import SplitConfig, freeze_split, restore_exports
        from learnloop.data.parsing import normalize_course

        try:
            settings = tomllib.loads(args.config.read_text())
            if args.course and normalize_course(args.course) != settings["course"] and not args.course_reason:
                raise ValueError("A course override requires --course-reason (not model quality).")
            for key in ("course", "course_reason", "seed", "version"):
                if getattr(args, key) is not None:
                    settings[key] = normalize_course(args.course) if key == "course" else getattr(args, key)
            prepared = args.prepared_dir
            if prepared is None:
                choices = sorted(Path("data/local/prepared").glob("*/data-audit-1"))
                if len(choices) != 1:
                    raise ValueError("Specify --prepared-dir: expected exactly one prepared source version.")
                prepared = choices[0]
            if args.restore_exports:
                authorized = False
                if "test" in args.restore_exports:
                    from learnloop.data.evaluation_sets import load_registration
                    load_registration(args.test_registration, args.manifest_root / settings["version"])
                    authorized = True
                restored = restore_exports(prepared, SplitConfig(**settings), args.manifest_root, args.local_root,
                                           args.protocol, parts=tuple(args.restore_exports), authorized_test=authorized)
                print(json.dumps(restored, indent=2))
                print("Frozen manifests reproduced byte-for-byte; restored files match freeze.json." +
                      ("" if authorized else " Test exports not written."))
                return 0
            report, created = freeze_split(prepared, SplitConfig(**settings), args.manifest_root, args.local_root,
                                           args.protocol, new_version=args.new_version, protocol_note=args.protocol_note)
        except (ValueError, TypeError, KeyError, OSError) as exc:
            print(f"SPLIT FAILED: {exc}", file=sys.stderr)
            return 1
        print("Created frozen split." if created else "Existing split verified; no files changed.")
        print(f"Course: {report['config']['course']}; seed: {report['config']['seed']}")
        print(f"Parts: {json.dumps(report['parts'], sort_keys=True)}")
        print(f"Test SHA-256: {report['test_manifest_sha256']}")
        print("No model fitting or test predictions performed.")
        return 0
    if args.command == "prepare":
        from learnloop.data.archive import DataPackError
        from learnloop.data.prepare import prepare_archive

        archive = args.data_archive or os.environ.get("LEARNLOOP_DATA_ARCHIVE")
        if not archive:
            parser.error("prepare requires --data-archive or LEARNLOOP_DATA_ARCHIVE")
        try:
            result = prepare_archive(Path(archive), args.output_dir, args.report_dir)
        except (DataPackError, OSError) as exc:
            print(f"PREPARE FAILED: {exc}", file=sys.stderr)
            return 1
        print(f"Archive SHA-256: {result.metadata['sha256']}")
        if not result.metadata["matches_reference"]:
            print("WARNING: archive differs from supplied v1; inspect reference_comparison and schema_differences.")
        print(f"Main candidates: {result.report['subsets']['main_candidates']['rows']}")
        print(f"By course: {json.dumps(result.report['main_candidates_by_course'], sort_keys=True)}")
        print("Audit completed; review quarantine and exclusions. No split or model created.")
        print(f"Reports: {args.report_dir / 'data_quality.json'} and data_quality.md")
        return 0
    if args.command == "demo":
        from learnloop.demo import DEMO_DB, run_demo
        args.db = args.db or DEMO_DB
        return run_demo(args)
    if args.command == "evaluate":
        return run_evaluate(args)
    result = inspect_environment()
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"LearnLoop doctor: {result['status']}")
        print(f"Python: {result['python']}")
        print(f"Interpreter: {result['executable']}")
        for name, check in result["checks"].items():
            print(f"{name}: {check}")
        model = result["local_ml_model"]
        print(f"local_ml_model: {'ok' if model['ready'] else model['reason']}")
        if not model["ready"]:
            print(model["message"])
        print("Application readiness: false (final evaluation and release gate pending; this is a runtime check).")
        print("Start the local demo: python -m learnloop demo")
    return 0 if result["status"] == "ok" else 1


def run_evaluate(args) -> int:
    from learnloop.data.evaluation_sets import EvaluationSetError
    from learnloop.evaluation import Campaign, CampaignError, CampaignIncomplete, run
    try:
        campaign = Campaign(name=args.campaign, dataset=args.dataset, modes=[m.strip() for m in args.modes.split(',') if m.strip()],
                            fixture_dir=args.fixture_dir, ids_file=args.ids_file, limit=args.limit, work_dir=args.work_dir,
                            report_dir=args.report_dir, model_id=args.model_id, run_timeout_seconds=args.run_timeout,
                            allow_unavailable_provider=args.allow_unavailable_provider, test_registration=args.test_registration,
                            **({'provider_config': args.provider_config} if args.provider_config else {}))
        result = run(campaign, dry_run=args.dry_run, resume=args.resume)
    except (CampaignError, EvaluationSetError) as exc:
        print(f"EVALUATION REFUSED: {exc}", file=sys.stderr)
        return 2
    except CampaignIncomplete as exc:
        print(f"EVALUATION INCOMPLETE: {exc}", file=sys.stderr)
        return 3
    except (OSError, ValueError) as exc:
        print(f"EVALUATION FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if args.dry_run:
        spec = result["spec"]
        print(json.dumps({"dry_run": "passed", "campaign": spec["campaign"], "dataset": spec["dataset"]["name"],
                          "N": spec["N"], "modes": spec["modes"], "code": spec["code"],
                          "local_model": (spec["local_model"] or {}).get("selected_sha256"),
                          "provider_digest": (spec["provider"] or {}).get("model_digest"),
                          "provider_server": spec["provider_server"],
                          "writes": "none", "inputs_read": False, "targets_read": False}, indent=2))
        return 0
    for mode, m in result["modes"].items():
        rate = "n/a" if m["primary_agreement_C_over_N"] is None else f"{m['primary_agreement_C_over_N']:.1%}"
        print(f"{mode}: C/N = {m['C']}/{m['N']} = {rate}; V/N = {m['V']}/{m['N']}; "
              f"gate >=66% {'achieved' if m['gate']['achieved'] else 'not achieved'}")
    print(f"Reports: {args.report_dir or 'reports/evaluation/' + args.campaign} "
          f"({'registered test campaign' if args.dataset == 'test' else 'no test data used'})")
    return 0
