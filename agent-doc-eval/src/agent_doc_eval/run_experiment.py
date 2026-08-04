from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable

from .benchmarks import available_benchmark_ids, get_benchmark
from .config import load_config
from .llm_client import LLMClient
from .scorer import format_markdown_report, summarize_condition, to_serializable_score


@dataclass
class RunArtifacts:
    report: dict
    latest_json: Path | None
    latest_md: Path | None
    custom_json: Path | None
    custom_md: Path | None


def _normalize_error_reason(error: Exception) -> str:
    text = str(error)
    lowered = text.lower()
    if "429" in lowered:
        return "rate_limited_429"
    if "503" in lowered:
        return "provider_unavailable_503"
    if "502" in lowered:
        return "bad_gateway_502"
    if "504" in lowered:
        return "gateway_timeout_504"
    if "timeout" in lowered:
        return "request_timeout"
    if "truncated" in lowered or "finish_reason=length" in lowered:
        return "output_truncated"
    return "other_runtime_error"


def _write_reports(
    report: dict,
    reports_dir: Path,
    out_prefix: str | None,
    update_latest: bool,
) -> tuple[Path | None, Path | None, Path | None, Path | None]:
    reports_dir.mkdir(parents=True, exist_ok=True)

    latest_json: Path | None = None
    latest_md: Path | None = None
    custom_json: Path | None = None
    custom_md: Path | None = None

    if update_latest:
        latest_json = reports_dir / "latest.json"
        latest_md = reports_dir / "latest.md"
        latest_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        latest_md.write_text(format_markdown_report(report), encoding="utf-8")

    if out_prefix:
        custom_json = Path(f"{out_prefix}.json")
        custom_md = Path(f"{out_prefix}.md")
        custom_json.parent.mkdir(parents=True, exist_ok=True)
        custom_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
        custom_md.write_text(format_markdown_report(report), encoding="utf-8")

    return latest_json, latest_md, custom_json, custom_md


def run(
    trials: int,
    model_override: str | None,
    force_dry_run: bool,
    benchmark_id: str = "notion_create_page",
    out_prefix: str | None = None,
    update_latest: bool = True,
    reports_dir_override: Path | None = None,
    conditions: Iterable[str] = ("RAW", "OPT"),
    cli_args: Dict[str, Any] | None = None,
) -> RunArtifacts:
    config = load_config(model_override=model_override, trials_override=trials, force_dry_run=force_dry_run)
    reports_dir = reports_dir_override or config.reports_dir
    benchmark = get_benchmark(benchmark_id)
    loaded = benchmark.load_inputs(config.data_dir)
    task = loaded["task"]
    raw_doc = loaded["raw_doc"]
    opt_doc = loaded["opt_doc"]

    prompt_by_condition = benchmark.build_prompts(task=task, raw_doc=raw_doc, opt_doc=opt_doc)
    config.sample_outputs_dir = benchmark.sample_outputs_dir(config.data_dir)

    client = LLMClient(config)
    active_conditions = [c.upper().strip() for c in conditions]
    invalid_conditions = [c for c in active_conditions if c not in prompt_by_condition]
    if invalid_conditions:
        raise RuntimeError(f"Unsupported condition(s): {', '.join(invalid_conditions)}")

    results: Dict[str, list] = {key: [] for key in prompt_by_condition.keys()}

    for condition in active_conditions:
        prompt = prompt_by_condition[condition]
        for trial in range(1, config.n_trials + 1):
            error_reason: str | None = None
            try:
                completion = client.generate(prompt=prompt, condition=condition, trial_index=trial)
            except Exception as exc:
                completion = f"ERROR: {exc}"
                error_reason = _normalize_error_reason(exc)

            score = benchmark.score_output(condition=condition, output_text=completion)
            results[condition].append(
                {
                    "trial": trial,
                    "completion": completion,
                    "error": error_reason,
                    "score": to_serializable_score(score),
                }
            )

            print(
                f"[{condition}] trial={trial}/{config.n_trials} "
                f"score={score.passed}/{score.total}"
            )

    summary = {key: summarize_condition(results[key]) for key in prompt_by_condition.keys()}
    report = {
        "meta": {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "model": config.model,
            "dry_run": config.dry_run,
            "trials_per_condition": config.n_trials,
            "benchmark": benchmark.benchmark_id,
            "conditions_run": active_conditions,
            "benchmark_suggestions": benchmark.suggestions_map,
        },
        "summary": summary,
        "results": results,
    }
    if cli_args:
        report["meta"]["cli_args"] = cli_args

    latest_json, latest_md, custom_json, custom_md = _write_reports(
        report,
        reports_dir=reports_dir,
        out_prefix=out_prefix,
        update_latest=update_latest,
    )
    if latest_json and latest_md:
        print(f"Saved JSON report: {latest_json}")
        print(f"Saved Markdown report: {latest_md}")
    if custom_json and custom_md:
        print(f"Saved custom JSON report: {custom_json}")
        print(f"Saved custom Markdown report: {custom_md}")

    return RunArtifacts(
        report=report,
        latest_json=latest_json,
        latest_md=latest_md,
        custom_json=custom_json,
        custom_md=custom_md,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run RAW vs OPT agent-doc evaluation experiment.")
    parser.add_argument("--trials", type=int, default=5, help="Number of trials per condition (default: 5)")
    parser.add_argument("--model", type=str, default=None, help="Optional model name override")
    parser.add_argument("--dry-run", action="store_true", help="Force dry-run mode using sample outputs")
    parser.add_argument(
        "--benchmark",
        type=str,
        choices=available_benchmark_ids(),
        default="notion_create_page",
        help="Benchmark id to run",
    )
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help="Optional output prefix (writes <prefix>.json and <prefix>.md in addition to reports/latest.*)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.trials < 1:
        raise SystemExit("--trials must be >= 1")
    run(
        trials=args.trials,
        model_override=args.model,
        force_dry_run=args.dry_run,
        benchmark_id=args.benchmark,
        out_prefix=args.out,
    )


if __name__ == "__main__":
    main()
