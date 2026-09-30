"""Unit coverage for the trial-loop orchestration in run_experiment."""

from typing import Any

import pytest

from agent_doc_eval.run_experiment import _normalize_error_reason, run


def test_unsupported_condition_is_rejected() -> None:
    with pytest.raises(RuntimeError, match="Unsupported condition"):
        run(
            trials=1,
            model_override=None,
            force_dry_run=True,
            benchmark_id="notion_create_page",
            conditions=["RAW", "BOGUS"],
        )


def test_summary_only_contains_active_conditions() -> None:
    artifacts = run(
        trials=2,
        model_override=None,
        force_dry_run=True,
        benchmark_id="notion_create_page",
        conditions=["OPT"],
    )
    assert set(artifacts.report["summary"]) == {"OPT"}
    assert artifacts.report["meta"]["conditions_run"] == ["OPT"]


def test_error_trials_are_counted_and_labeled(monkeypatch: pytest.MonkeyPatch) -> None:
    from agent_doc_eval import run_experiment

    def _boom(self: object, prompt: str, condition: str, trial_index: int, system_prompt: str) -> str:
        raise TimeoutError("request timed out")

    monkeypatch.setattr(run_experiment.LLMClient, "generate", _boom)
    artifacts = run(
        trials=3,
        model_override=None,
        force_dry_run=True,
        benchmark_id="notion_create_page",
        conditions=["RAW"],
    )
    summary = artifacts.report["summary"]["RAW"]
    assert summary["error_count"] == 3
    assert summary["top_error_reasons"] == [{"error": "request_timeout", "count": 3}]
    assert summary["avg_percent"] == 10.0, "the 'ERROR: ...' completion text still scores a base amount"
    for trial in artifacts.report["results"]["RAW"]:
        assert trial["error"] == "request_timeout"
        assert trial["completion"].startswith("ERROR: ")


def test_mixed_error_and_success_trials() -> None:
    from agent_doc_eval import run_experiment

    call = {"n": 0}

    def _flaky(self: object, prompt: str, condition: str, trial_index: int, system_prompt: str) -> str:
        call["n"] += 1
        if call["n"] == 2:
            raise RuntimeError("LLM output truncated (finish_reason=length)")
        return "payload = {}"

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(run_experiment.LLMClient, "generate", _flaky)
    artifacts = run(
        trials=3,
        model_override=None,
        force_dry_run=True,
        benchmark_id="notion_create_page",
        conditions=["RAW"],
    )
    monkeypatch.undo()
    summary = artifacts.report["summary"]["RAW"]
    assert summary["error_count"] == 1
    assert summary["top_error_reasons"] == [{"error": "output_truncated", "count": 1}]
    assert summary["n"] == 3


def test_provenance_fingerprints_are_present() -> None:
    artifacts = run(
        trials=1,
        model_override=None,
        force_dry_run=True,
        benchmark_id="k8s_deployment",
    )
    provenance = artifacts.report["meta"]["provenance"]
    assert provenance["run_type"] == "dry-run"
    assert len(provenance["implementation_sha256"]) == 64
    assert provenance["config_snapshot"]["trials"] == 1
    assert set(provenance["input_sha256"]) == {"task", "raw_doc", "opt_doc"}
    assert provenance["sample_output_sha256"]
    if provenance["git_available"]:
        assert isinstance(provenance["worktree_dirty_at_generation"], bool)
    else:
        assert provenance["worktree_dirty_at_generation"] == "unknown"


def test_metadata_carries_cli_args_when_provided() -> None:
    artifacts = run(
        trials=1,
        model_override=None,
        force_dry_run=True,
        benchmark_id="notion_create_page",
        conditions=["RAW"],
        cli_args={"command": "lint", "ci": True},
    )
    assert artifacts.report["meta"]["cli_args"] == {"command": "lint", "ci": True}


def test_condition_names_are_case_insensitive() -> None:
    artifacts = run(
        trials=1,
        model_override=None,
        force_dry_run=True,
        benchmark_id="notion_create_page",
        conditions=["raw", "opt"],
    )
    assert artifacts.report["meta"]["conditions_run"] == ["RAW", "OPT"]


def test_dry_run_results_are_deterministic() -> None:
    first = run(trials=2, model_override=None, force_dry_run=True, benchmark_id="notion_create_page")
    second = run(trials=2, model_override=None, force_dry_run=True, benchmark_id="notion_create_page")
    assert first.report["results"] == second.report["results"]


def test_error_reason_normalization() -> None:
    assert _normalize_error_reason(RuntimeError("429 Too Many Requests")) == "rate_limited_429"
    assert _normalize_error_reason(RuntimeError("status 503")) == "provider_unavailable_503"
    assert _normalize_error_reason(RuntimeError("502 Bad Gateway")) == "bad_gateway_502"
    assert _normalize_error_reason(RuntimeError("504 Gateway Timeout")) == "gateway_timeout_504"
    assert _normalize_error_reason(TimeoutError("timed out")) == "request_timeout"
    assert _normalize_error_reason(RuntimeError("finish_reason=length")) == "output_truncated"
    assert _normalize_error_reason(ValueError("weird")) == "other_runtime_error"


def test_report_shape_contract() -> None:
    artifacts = run(
        trials=1,
        model_override=None,
        force_dry_run=True,
        benchmark_id="notion_create_page",
        conditions=["RAW", "OPT"],
    )
    report = artifacts.report
    assert set(report) == {"meta", "summary", "results"}
    meta: dict[str, Any] = report["meta"]
    assert meta["benchmark"] == "notion_create_page"
    assert meta["dry_run"] is True
    assert meta["trials_per_condition"] == 1
    trial = report["results"]["RAW"][0]
    assert set(trial) == {"trial", "completion", "error", "score"}
    score = trial["score"]
    assert set(score) == {"total", "passed", "avg_score", "is_perfect", "failed_checks", "checks", "validity_failures"}
    summary = report["summary"]["RAW"]
    assert set(summary) == {
        "n",
        "avg_score",
        "avg_percent",
        "perfect_count",
        "perfect_percent",
        "top_failure_reasons",
        "invalid_count",
        "error_count",
        "top_error_reasons",
    }
