from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from . import __version__
from .benchmarks import available_benchmark_ids
from .config import AppConfig, load_config, resolve_root_dir
from .reporting import build_report_md, build_report_txt
from .run_experiment import run
from .saved_reports import validate_saved_report
from .thresholds import (
    BASELINE_CHOICES,
    evaluate_thresholds,
    gate_exit_code,
    gate_to_dict,
)
from .utils import resolve_run_dir, safe_write_json, safe_write_text, utc_timestamp_slug

DEFAULTS: dict[str, Any] = {
    "trials": 20,
    "baseline": "BOTH",
    "gate_on": "RAW",
    "benchmark": "notion_create_page",
    "min_score": 95.0,
    "min_perfect": 80.0,
    "max_errors": 0,
    "out_dir": None,
    "update_latest": True,
    "ci": False,
    "dry_run": False,
    "model": None,
}


def _load_optional_yaml(root_dir: Path) -> dict:
    config_path = root_dir / "agentdoclint.yaml"
    if not config_path.exists():
        return {}
    try:
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RuntimeError(f"Could not read {config_path}: {exc}") from exc
    except yaml.YAMLError as exc:
        raise RuntimeError(f"Invalid YAML in {config_path}: {exc}") from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise RuntimeError("agentdoclint.yaml must be a top-level mapping")
    return loaded


def _coerce(value: Any, key: str, convert: Callable[[Any], Any], expected: str) -> Any:
    try:
        return convert(value)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"Invalid value for '{key}' in agentdoclint.yaml or CLI args: expected {expected}, got {value!r}") from exc


def _merge_lint_config(args: argparse.Namespace, root_dir: Path) -> dict:
    merged = dict(DEFAULTS)
    file_cfg = _load_optional_yaml(root_dir)
    for key in ("trials", "min_score", "min_perfect", "baseline", "gate_on", "benchmark", "model", "max_errors"):
        if key in file_cfg:
            merged[key] = file_cfg[key]

    for key in (
        "trials",
        "model",
        "dry_run",
        "baseline",
        "gate_on",
        "benchmark",
        "min_score",
        "min_perfect",
        "max_errors",
        "out_dir",
        "ci",
    ):
        value = getattr(args, key, None)
        if value is not None:
            merged[key] = value

    if getattr(args, "update_latest", None) is not None:
        merged["update_latest"] = args.update_latest

    merged["baseline"] = str(merged["baseline"]).upper().strip()
    if merged["baseline"] not in BASELINE_CHOICES:
        raise RuntimeError(f"Invalid baseline '{merged['baseline']}'")
    merged["gate_on"] = str(merged["gate_on"]).upper().strip()
    if merged["gate_on"] not in BASELINE_CHOICES:
        raise RuntimeError(f"Invalid gate_on '{merged['gate_on']}'")
    merged["benchmark"] = str(merged["benchmark"]).strip()
    if merged["benchmark"] not in available_benchmark_ids():
        raise RuntimeError(f"Invalid benchmark '{merged['benchmark']}'")
    merged["trials"] = _coerce(merged["trials"], "trials", int, "an integer")
    if merged["trials"] < 1:
        raise RuntimeError("--trials must be >= 1")

    merged["min_score"] = _coerce(merged["min_score"], "min_score", float, "a number")
    merged["min_perfect"] = _coerce(merged["min_perfect"], "min_perfect", float, "a number")
    merged["max_errors"] = _coerce(merged["max_errors"], "max_errors", int, "an integer")
    for key, minimum, maximum in (
        ("min_score", 0.0, 100.0),
        ("min_perfect", 0.0, 100.0),
    ):
        if not minimum <= merged[key] <= maximum:
            raise RuntimeError(f"{key} must be within [{minimum:g}, {maximum:g}], got {merged[key]}")
    if merged["max_errors"] < 0:
        raise RuntimeError(f"max_errors must be >= 0, got {merged['max_errors']}")
    selected = set(_selected_conditions(merged["baseline"]))
    gated = set(_selected_conditions(merged["gate_on"]))
    missing = sorted(gated - selected)
    if missing:
        raise RuntimeError("Cannot gate on conditions that were not run: " + ", ".join(missing))
    return merged


def _selected_conditions(baseline: str) -> tuple[str, ...]:
    if baseline == "BOTH":
        return ("RAW", "OPT")
    return (baseline,)


def _env_flag(name: str) -> bool:
    return (os.getenv(name) or "").strip().lower() in {"1", "true", "yes", "y", "on"}


def _fail_closed_key_check(cfg: dict, config: AppConfig) -> None:
    """Refuse to silently evaluate fake sample outputs when the user asked for a live run.

    Without an API key and without an explicit --dry-run (or DRY_RUN=true), load_config
    auto-enables dry-run. That would make a `lint --ci` green on fabricated data while the
    user believes a real model was evaluated, so we fail closed instead.
    """
    if config.dry_run and not bool(cfg["dry_run"]) and not _env_flag("DRY_RUN"):
        raise RuntimeError(
            "No OpenAI-compatible API key found (OPENAI_API_KEY / OPENROUTER_API_KEY) and --dry-run was not passed. "
            "Refusing to run a fake offline evaluation: pass --dry-run to evaluate the bundled sample outputs, "
            "or set an API key for a live model run."
        )


def cmd_lint(args: argparse.Namespace) -> int:
    root_dir = resolve_root_dir()
    cfg = _merge_lint_config(args, root_dir)
    _fail_closed_key_check(
        cfg,
        load_config(model_override=cfg["model"], trials_override=cfg["trials"], force_dry_run=bool(cfg["dry_run"])),
    )

    timestamp = utc_timestamp_slug()
    run_dir = resolve_run_dir(root_dir=root_dir, out_dir=cfg["out_dir"], timestamp=timestamp)
    try:
        recorded_run_dir = str(run_dir.relative_to(root_dir))
    except ValueError:
        recorded_run_dir = str(run_dir)

    artifacts = run(
        trials=cfg["trials"],
        model_override=cfg["model"],
        force_dry_run=bool(cfg["dry_run"]),
        benchmark_id=cfg["benchmark"],
        reports_dir_override=root_dir / "reports",
        conditions=_selected_conditions(cfg["baseline"]),
        cli_args={
            "command": "lint",
            "trials": cfg["trials"],
            "model": cfg["model"],
            "dry_run": bool(cfg["dry_run"]),
            "benchmark": cfg["benchmark"],
            "baseline": cfg["baseline"],
            "gate_on": cfg["gate_on"],
            "min_score": cfg["min_score"],
            "min_perfect": cfg["min_perfect"],
            "max_errors": cfg["max_errors"],
            "out_dir": recorded_run_dir,
            "update_latest": bool(cfg["update_latest"]),
            "ci": bool(cfg["ci"]),
        },
    )

    report = artifacts.report
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on=cfg["gate_on"],
        min_score=cfg["min_score"],
        min_perfect=cfg["min_perfect"],
        max_errors=cfg["max_errors"],
    )

    report_txt = build_report_txt(report, gate)
    report_md = build_report_md(report, gate)

    lint_results = {
        "meta": {
            "run_dir": recorded_run_dir,
            "timestamp": timestamp,
        },
        "report": report,
        "gate": gate_to_dict(gate),
    }

    results_json = run_dir / "results.json"
    report_md_path = run_dir / "report.md"
    report_txt_path = run_dir / "report.txt"

    safe_write_json(results_json, lint_results)
    safe_write_text(report_md_path, report_md)
    safe_write_text(report_txt_path, report_txt)

    if bool(cfg["update_latest"]):
        safe_write_json(root_dir / "reports" / "latest.json", lint_results)
        safe_write_text(root_dir / "reports" / "latest.md", report_md)

    if bool(cfg["ci"]):
        print(report_txt, end="")
    else:
        print(f"Wrote {results_json}")
        print(f"Wrote {report_md_path}")
        print(f"Wrote {report_txt_path}")
        print(f"FINAL={'PASS' if gate.passed else 'FAIL'}")

    return gate_exit_code(gate)


def cmd_report(args: argparse.Namespace) -> int:
    input_path = Path(args.input).expanduser().resolve()
    try:
        data = json.loads(input_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(f"Report input does not exist: {input_path}") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not read report input {input_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON in report input {input_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise RuntimeError("Report input must be a JSON object")
    report = data.get("report", data)
    if not isinstance(report, dict):
        raise RuntimeError("Report wrapper must contain a report object")
    validate_saved_report(report)
    root_dir = resolve_root_dir()
    cfg = _merge_lint_config(args, root_dir)
    gate = evaluate_thresholds(
        summary=report.get("summary", {}),
        gate_on=cfg["gate_on"],
        min_score=cfg["min_score"],
        min_perfect=cfg["min_perfect"],
        max_errors=cfg["max_errors"],
    )

    out_dir = Path(args.out_dir).expanduser().resolve() if args.out_dir else input_path.parent
    if not args.out_dir and not args.overwrite:
        existing = [out_dir / name for name in ("report.md", "report.txt") if (out_dir / name).exists()]
        if existing:
            raise RuntimeError(
                f"Report output already exists: {', '.join(str(path) for path in existing)}. Refusing to replace an "
                "earlier rendering; pass --out-dir to write elsewhere or --overwrite to replace it."
            )
    safe_write_text(out_dir / "report.md", build_report_md(report, gate))
    safe_write_text(out_dir / "report.txt", build_report_txt(report, gate))

    if args.ci:
        print((out_dir / "report.txt").read_text(encoding="utf-8"), end="")
    else:
        print(f"Wrote {out_dir / 'report.md'}")
        print(f"Wrote {out_dir / 'report.txt'}")

    return gate_exit_code(gate)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="llm-doc-evaluator", description="CI-friendly documentation reliability evaluator"
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    lint = sub.add_parser("lint", help="Run evaluation and apply CI thresholds")
    lint.add_argument("--trials", type=int, default=None)
    lint.add_argument("--model", type=str, default=None)
    lint.add_argument("--dry-run", action="store_true", default=None)
    lint.add_argument("--benchmark", choices=available_benchmark_ids(), default=None)
    lint.add_argument("--baseline", choices=sorted(BASELINE_CHOICES), default=None)
    lint.add_argument("--gate-on", choices=sorted(BASELINE_CHOICES), default=None)
    lint.add_argument("--min-score", type=float, default=None)
    lint.add_argument("--min-perfect", type=float, default=None)
    lint.add_argument("--max-errors", type=int, default=None)
    lint.add_argument("--out-dir", type=str, default=None)
    lint.add_argument("--ci", action="store_true", default=None)
    lint.add_argument("--update-latest", dest="update_latest", action="store_true", default=None)
    lint.add_argument("--no-update-latest", dest="update_latest", action="store_false")
    lint.set_defaults(func=cmd_lint)

    report = sub.add_parser("report", help="Render report.md/report.txt from an existing results JSON")
    report.add_argument("--input", type=str, required=True)
    report.add_argument(
        "--out-dir",
        type=str,
        default=None,
        help="Directory for report.md/report.txt (default: beside --input; refuses to replace existing files)",
    )
    report.add_argument(
        "--overwrite",
        action="store_true",
        default=False,
        help="Replace report.md/report.txt that already exist beside --input",
    )
    report.add_argument("--gate-on", choices=sorted(BASELINE_CHOICES), default=None)
    report.add_argument("--min-score", type=float, default=None)
    report.add_argument("--min-perfect", type=float, default=None)
    report.add_argument("--max-errors", type=int, default=None)
    report.add_argument("--ci", action="store_true", default=None)
    report.set_defaults(func=cmd_report)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        exit_code = args.func(args)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
