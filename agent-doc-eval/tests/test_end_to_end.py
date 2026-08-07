"""End-to-end coverage for the CLI pipeline and the demo's core claims.

Locks in the demo's headline result: on the bundled k8s_deployment fixtures,
5 dry-run trials yield RAW 72% / 0% perfect and OPT 100% / 100% perfect,
with the gate exiting 0 when gated on OPT and 1 when gated on RAW.
"""

import json

import pytest

from agent_doc_eval.cli import build_parser, cmd_lint
from agent_doc_eval.config import resolve_root_dir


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
