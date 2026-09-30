"""Unit coverage for CLI argument merging, config-file parsing, and error paths."""

import json
import sys
from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from agent_doc_eval.cli import _merge_lint_config, build_parser, cmd_lint, cmd_report, main
from agent_doc_eval.config import resolve_root_dir


def _args(**overrides: Any) -> Namespace:
    defaults: dict[str, Any] = {
        "trials": None,
        "model": None,
        "dry_run": None,
        "baseline": None,
        "gate_on": None,
        "benchmark": None,
        "min_score": None,
        "min_perfect": None,
        "max_errors": None,
        "out_dir": None,
        "ci": None,
        "update_latest": None,
    }
    defaults.update(overrides)
    return Namespace(**defaults)


def test_gate_condition_must_have_run(tmp_path: Path) -> None:
    args = _args(baseline="OPT", gate_on="RAW")
    with pytest.raises(RuntimeError, match="were not run"):
        _merge_lint_config(args, tmp_path)


def test_lint_writes_versioned_result_shape(tmp_path: Path) -> None:
    args = build_parser().parse_args([
        "lint", "--dry-run", "--trials", "1", "--baseline", "OPT",
        "--gate-on", "OPT", "--out-dir", str(tmp_path), "--no-update-latest",
    ])
    assert cmd_lint(args) == 0
    payload = json.loads((tmp_path / "results.json").read_text())
    assert set(payload) == {"meta", "report", "gate"}


def test_config_file_values_are_merged(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text(
        "trials: 3\nbenchmark: k8s_deployment\nmin_score: 99\nbaseline: OPT\ngate_on: OPT\n",
        encoding="utf-8",
    )
    merged = _merge_lint_config(_args(), tmp_path)
    assert merged["trials"] == 3
    assert merged["benchmark"] == "k8s_deployment"
    assert merged["min_score"] == 99.0
    assert merged["baseline"] == "OPT"


def test_cli_args_override_config_file(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("trials: 3\nmin_score: 99\n", encoding="utf-8")
    merged = _merge_lint_config(_args(trials=7, min_score=90.0), tmp_path)
    assert merged["trials"] == 7
    assert merged["min_score"] == 90.0


def test_config_file_values_are_normalized(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("baseline: both\ngate_on: opt\n", encoding="utf-8")
    merged = _merge_lint_config(_args(), tmp_path)
    assert merged["baseline"] == "BOTH"
    assert merged["gate_on"] == "OPT"


def test_missing_config_file_yields_defaults(tmp_path: Path) -> None:
    merged = _merge_lint_config(_args(), tmp_path)
    assert merged["trials"] == 20
    assert merged["benchmark"] == "notion_create_page"
    assert merged["baseline"] == "BOTH"
    assert merged["gate_on"] == "RAW"
    assert merged["min_score"] == 95.0
    assert merged["min_perfect"] == 80.0
    assert merged["max_errors"] == 0


def test_invalid_yaml_config_raises(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("trials: [unclosed\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Invalid YAML"):
        _merge_lint_config(_args(), tmp_path)


def test_non_mapping_yaml_config_raises(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("- a\n- b\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="top-level mapping"):
        _merge_lint_config(_args(), tmp_path)


def test_invalid_baseline_in_config_raises(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("baseline: SOMETIMES\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Invalid baseline"):
        _merge_lint_config(_args(), tmp_path)


def test_invalid_numeric_config_raises_helpful_error(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("trials: many\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Invalid value for 'trials'"):
        _merge_lint_config(_args(), tmp_path)


def test_min_score_out_of_range_raises(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("min_score: 101\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="min_score must be within"):
        _merge_lint_config(_args(), tmp_path)


def test_negative_max_errors_raises(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("max_errors: -1\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="max_errors must be >= 0"):
        _merge_lint_config(_args(), tmp_path)


def test_zero_trials_raises(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("trials: 0\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="trials must be >= 1"):
        _merge_lint_config(_args(), tmp_path)


def test_unknown_benchmark_raises(tmp_path: Path) -> None:
    (tmp_path / "agentdoclint.yaml").write_text("benchmark: made_up\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Invalid benchmark"):
        _merge_lint_config(_args(), tmp_path)


def test_version_flag_prints_version(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser()
    with pytest.raises(SystemExit) as excinfo:
        parser.parse_args(["--version"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    assert "llm-doc-evaluator" in out
    assert "0.1.0" in out


def test_report_command_requires_existing_input(tmp_path: Path) -> None:
    args = build_parser().parse_args(["report", "--input", str(tmp_path / "missing.json")])
    with pytest.raises(RuntimeError, match="does not exist"):
        cmd_report(args)


def test_report_command_rejects_invalid_json(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    args = build_parser().parse_args(["report", "--input", str(bad)])
    with pytest.raises(RuntimeError, match="Invalid JSON"):
        cmd_report(args)


def test_report_command_accepts_plain_report_payload(tmp_path: Path) -> None:
    plain = {
        "summary": {
            "RAW": {"avg_percent": 100.0, "perfect_percent": 100.0, "error_count": 0, "top_failure_reasons": []}
        },
        "meta": {"model": "m", "trials_per_condition": 1, "conditions_run": ["RAW"]},
    }
    src = tmp_path / "plain.json"
    src.write_text(json.dumps(plain), encoding="utf-8")
    args = build_parser().parse_args(["report", "--input", str(src), "--out-dir", str(tmp_path)])
    assert cmd_report(args) == 1
    assert "GATE_RESULTS=raw=UNAVAILABLE" in (tmp_path / "report.txt").read_text()
    assert (tmp_path / "report.txt").exists()
    assert (tmp_path / "report.md").exists()


def test_dry_run_env_flag_bypasses_fail_closed_check(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("DRY_RUN", "true")
    args = build_parser().parse_args(
        [
            "lint",
            "--trials",
            "1",
            "--benchmark",
            "k8s_deployment",
            "--baseline",
            "OPT",
            "--gate-on",
            "OPT",
            "--out-dir",
            str(tmp_path),
            "--no-update-latest",
        ]
    )
    assert cmd_lint(args) == 0


def test_main_returns_fail_exit_code_for_failed_gate(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "llm-doc-evaluator",
            "lint",
            "--dry-run",
            "--trials",
            "2",
            "--baseline",
            "BOTH",
            "--gate-on",
            "RAW",
            "--benchmark",
            "k8s_deployment",
            "--out-dir",
            str(tmp_path),
            "--no-update-latest",
            "--ci",
        ],
    )
    with pytest.raises(SystemExit) as excinfo:
        main()
    monkeypatch.undo()
    assert excinfo.value.code == 1


def test_main_prints_errors_to_stderr(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(
        sys,
        "argv",
        ["llm-doc-evaluator", "lint", "--dry-run", "--baseline", "OPT", "--gate-on", "RAW"],
    )
    with pytest.raises(SystemExit) as excinfo:
        main()
    monkeypatch.undo()
    captured = capsys.readouterr()
    assert excinfo.value.code == 1
    assert "ERROR:" in captured.err
    assert "were not run" in captured.err


def test_module_entry_point_runs() -> None:
    from agent_doc_eval import __main__

    assert __main__.main is main


def test_root_dir_resolution_walks_up_from_module() -> None:
    root = resolve_root_dir()
    assert (root / "data" / "task.txt").exists()
    assert (root / "src" / "agent_doc_eval").is_dir()
