"""End-to-end coverage for the CLI pipeline and the demo's core claims.

Locks in the demo's headline result: on the bundled k8s_deployment fixtures,
5 dry-run trials yield RAW 72% / 0% perfect and OPT 100% / 100% perfect,
with the gate exiting 0 when gated on OPT and 1 when gated on RAW.
"""

import json

import pytest

from agent_doc_eval.cli import build_parser, cmd_lint
from agent_doc_eval.config import resolve_root_dir
from agent_doc_eval.run_experiment import run

EXPECTED_K8S_RAW_FAILURES = {
    "selector_match_labels",
    "readiness_probe_exact",
    "liveness_probe_exact",
    "strategy_rolling_update",
}


def _lint(tmp_path, benchmark: str, gate_on: str, trials: int = 5) -> tuple[int, dict]:
    args = build_parser().parse_args(
        [
            "lint",
            "--dry-run",
            "--trials",
            str(trials),
            "--baseline",
            "BOTH",
            "--gate-on",
            gate_on,
            "--benchmark",
            benchmark,
            "--out-dir",
            str(tmp_path),
            "--no-update-latest",
            "--ci",
        ]
    )
    exit_code = cmd_lint(args)
    payload = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    return exit_code, payload


def test_demo_core_claim_k8s_dry_run(tmp_path) -> None:
    exit_opt, payload = _lint(tmp_path / "opt", "k8s_deployment", "OPT")
    assert exit_opt == 0

    raw = payload["report"]["summary"]["RAW"]
    opt = payload["report"]["summary"]["OPT"]

    assert raw["avg_percent"] == 72.0, "RAW fixture must score 72% avg"
    assert raw["perfect_percent"] == 0.0, "RAW fixture must score 0% perfect"
    assert opt["avg_percent"] == 100.0, "OPT fixture must score 100% avg"
    assert opt["perfect_percent"] == 100.0, "OPT fixture must score 100% perfect"
    assert {f["check"] for f in raw["top_failure_reasons"]} == EXPECTED_K8S_RAW_FAILURES
    assert all(f["count"] == 5 for f in raw["top_failure_reasons"])
    assert payload["gate"]["passed"] is True

    exit_raw, payload_raw = _lint(tmp_path / "raw", "k8s_deployment", "RAW")
    assert exit_raw == 1, "Gating on RAW must fail with exit code 1"
    assert payload_raw["gate"]["passed"] is False
    assert payload_raw["gate"]["conditions_checked"] == ["RAW"]


def test_dry_run_is_deterministic() -> None:
    first = run(trials=3, model_override=None, force_dry_run=True, benchmark_id="k8s_deployment")
    second = run(trials=3, model_override=None, force_dry_run=True, benchmark_id="k8s_deployment")
    assert first.report["summary"] == second.report["summary"]
    assert first.report["results"] == second.report["results"]
    assert first.report["meta"]["dry_run"] is True


def test_notion_dry_run_also_lifts(tmp_path) -> None:
    exit_code, payload = _lint(tmp_path, "notion_create_page", "OPT")
    assert exit_code == 0
    assert payload["report"]["summary"]["OPT"]["avg_percent"] == 100.0
    assert payload["report"]["summary"]["RAW"]["avg_percent"] == 84.0


def test_lint_refuses_live_run_without_api_key(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("DRY_RUN", raising=False)
    args = build_parser().parse_args(
        [
            "lint",
            "--trials",
            "1",
            "--benchmark",
            "k8s_deployment",
            "--out-dir",
            str(tmp_path),
            "--no-update-latest",
        ]
    )
    with pytest.raises(RuntimeError, match="--dry-run"):
        cmd_lint(args)


def test_baseline_opt_report_does_not_fabricate_raw_numbers(tmp_path) -> None:
    args = build_parser().parse_args(
        [
            "lint",
            "--dry-run",
            "--trials",
            "2",
            "--baseline",
            "OPT",
            "--gate-on",
            "OPT",
            "--benchmark",
            "notion_create_page",
            "--out-dir",
            str(tmp_path),
            "--no-update-latest",
        ]
    )
    assert cmd_lint(args) == 0
    payload = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert set(payload["report"]["summary"]) == {"OPT"}, "summary must not fabricate unrun conditions"
    report_txt = (tmp_path / "report.txt").read_text(encoding="utf-8")
    assert "RAW_AVG=n/a RAW_PERFECT=n/a" in report_txt
    assert "raw=n/a opt=OK" in report_txt


def test_root_dir_resolution_honors_env_var(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))
    assert resolve_root_dir() == tmp_path.resolve()


def test_cli_uses_root_env_var_for_artifacts(monkeypatch, tmp_path) -> None:
    from pathlib import Path

    real_data = Path(__file__).resolve().parent.parent / "data"
    (tmp_path / "data").symlink_to(real_data, target_is_directory=True)
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))
    args = build_parser().parse_args(
        [
            "lint",
            "--dry-run",
            "--trials",
            "1",
            "--baseline",
            "OPT",
            "--gate-on",
            "OPT",
            "--benchmark",
            "notion_create_page",
            "--no-update-latest",
        ]
    )
    assert cmd_lint(args) == 0
    assert (tmp_path / "reports" / "latest.json").exists() is False  # --no-update-latest
    runs = list((tmp_path / "reports" / "runs").glob("*/results.json"))
    assert len(runs) == 1, "artifacts must land under the AGENT_DOC_EVAL_ROOT tree"
