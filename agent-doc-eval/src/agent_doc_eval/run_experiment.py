from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .benchmarks import get_benchmark
from .config import load_config
from .llm_client import LLMClient
from .scorer import summarize_condition, to_serializable_score


@dataclass
class RunArtifacts:
    report: dict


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


def run(
    trials: int,
    model_override: str | None,
    force_dry_run: bool,
    benchmark_id: str = "notion_create_page",
    reports_dir_override: Path | None = None,
    conditions: Iterable[str] = ("RAW", "OPT"),
    cli_args: dict[str, Any] | None = None,
) -> RunArtifacts:
    config = load_config(model_override=model_override, trials_override=trials, force_dry_run=force_dry_run)
    del reports_dir_override  # CLI owns all artifact writes.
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

    results: dict[str, list] = {key: [] for key in prompt_by_condition.keys()}

    for condition in active_conditions:
        prompt = prompt_by_condition[condition]
        for trial in range(1, config.n_trials + 1):
            error_reason: str | None = None
            try:
                completion = client.generate(
                    prompt=prompt,
                    condition=condition,
                    trial_index=trial,
                    system_prompt=benchmark.system_prompt,
                )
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

    return RunArtifacts(report=report)
