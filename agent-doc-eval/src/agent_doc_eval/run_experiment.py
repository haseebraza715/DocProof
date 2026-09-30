from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .benchmarks import get_benchmark
from .config import AppConfig, load_config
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
    if "timeout" in lowered or "timed out" in lowered:
        return "request_timeout"
    if "truncated" in lowered or "finish_reason=length" in lowered:
        return "output_truncated"
    return "other_runtime_error"


def _git_head(root_dir: Path) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    commit = proc.stdout.strip()
    return commit or None


def _git_worktree_dirty(root_dir: Path) -> bool | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(root_dir), "status", "--porcelain", "--untracked-files=normal"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return bool(proc.stdout.strip())


def _git_provenance(root_dir: Path) -> dict[str, Any]:
    """Git state, with an explicit unknown form when no usable checkout exists."""
    dirty = _git_worktree_dirty(root_dir)
    return {
        "git_base_commit": _git_head(root_dir),
        "git_available": dirty is not None,
        "worktree_dirty_at_generation": "unknown" if dirty is None else dirty,
    }


def _content_sha256(value: Any) -> str:
    if isinstance(value, str):
        encoded = value.encode("utf-8")
    else:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _implementation_sha256(root_dir: Path) -> str:
    """Fingerprint executable sources, tests, config, and deterministic fixtures."""
    files = [path for base in ("src", "tests") for path in (root_dir / base).rglob("*.py") if path.is_file()]
    files.extend(path for path in (root_dir / "data").rglob("*") if path.is_file())
    files.extend(path for path in (root_dir / "pyproject.toml", root_dir / "agentdoclint.yaml") if path.is_file())
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.relative_to(root_dir).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _provenance(config: AppConfig, loaded_inputs: dict[str, Any]) -> dict:
    config_snapshot: dict[str, Any] = {
        "model": None if config.dry_run else config.model,
        "requested_model": config.model,
        "trials": config.n_trials,
    }
    if not config.dry_run:
        config_snapshot.update(
            {
                "temperature": config.temperature,
                "max_tokens": config.max_tokens,
                "max_retries": config.max_retries,
                "timeout_seconds": config.timeout_seconds,
            }
        )
    return {
        "run_type": "dry-run" if config.dry_run else "live",
        **_git_provenance(config.root_dir),
        "implementation_sha256": _implementation_sha256(config.root_dir),
        "config_snapshot": config_snapshot,
        "input_sha256": {key: _content_sha256(loaded_inputs[key]) for key in ("task", "raw_doc", "opt_doc")},
        "sample_output_sha256": {},
    }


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
    del reports_dir_override  # Legacy no-op: CLI owns all artifact writes.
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

    provenance = _provenance(config, loaded)

    if config.dry_run:
        print("DRY_RUN: scoring hand-written fixtures; no model was called.")

    results: dict[str, list] = {key: [] for key in prompt_by_condition}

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

            print(f"[{condition}] trial={trial}/{config.n_trials} score={score.passed}/{score.total}")

    summary = {key: summarize_condition(results[key]) for key in active_conditions}
    provenance["sample_output_sha256"] = client.sample_output_sha256
    report: dict[str, Any] = {
        "meta": {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "model": None if config.dry_run else config.model,
            "requested_model": config.model,
            "output_source": "hand-written fixtures; no model called" if config.dry_run else "model completions",
            "input_protocol": "legacy fixture demonstration",
            "scoring_contract": "v2",
            "dry_run": config.dry_run,
            "trials_per_condition": config.n_trials,
            "benchmark": benchmark.benchmark_id,
            "conditions_run": active_conditions,
            "benchmark_suggestions": benchmark.suggestions_map,
            "provenance": provenance,
        },
        "summary": summary,
        "results": results,
    }
    if cli_args:
        report["meta"]["cli_args"] = cli_args

    return RunArtifacts(report=report)
