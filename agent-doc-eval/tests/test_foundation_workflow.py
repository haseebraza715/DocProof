"""Reject false successes and retain the evidence produced by offline workflows."""

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

from agent_doc_eval import cli

ROOT = Path(__file__).resolve().parent.parent


def _root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shutil.copytree(ROOT / "data", tmp_path / "data")
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))


def _lint(tmp_path: Path, benchmark: str = "notion_create_page", output: Path | None = None) -> int:
    args = ["lint", "--dry-run", "--ci", "--trials", "1", "--benchmark", benchmark,
            "--gate-on", "OPT", "--no-update-latest"]
    if output is not None:
        args += ["--out-dir", str(output)]
    return cli.cmd_lint(cli.build_parser().parse_args(args))


def test_historical_report_renders_without_granting_validity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))
    src = tmp_path / "legacy.json"
    shutil.copy2(ROOT / "reports/legacy/33a3811/latest.json", src)
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    args = cli.build_parser().parse_args([
        "report", "--input", str(src), "--out-dir", str(tmp_path / "render"), "--ci", "--gate-on", "OPT",
    ])
    assert cli.cmd_report(args) == 1
    text = (tmp_path / "render/report.txt").read_text()
    assert "opt=unavailable" in text
    assert "GATE_RESULTS=opt=UNAVAILABLE" in text
    assert "FINAL=FAIL" in text
    assert (tmp_path / "render/report.md").exists()
    assert hashlib.sha256(src.read_bytes()).hexdigest() == digest


@pytest.mark.parametrize("field,value", [
    ("invalid_count", 0.5), ("invalid_count", False), ("error_count", -1),
    ("avg_percent", float("inf")), ("perfect_percent", 101), ("results", "stale"),
])
def test_saved_report_refuses_malformed_or_inconsistent_evidence(
    field: str, value: object, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))
    payload = json.loads((ROOT / "reports/latest.json").read_text())
    if field == "results":
        payload["report"]["results"]["OPT"][0]["score"]["passed"] = 0
    else:
        payload["report"]["summary"]["OPT"][field] = value
    src = tmp_path / "invalid.json"
    src.write_text(json.dumps(payload))
    args = cli.build_parser().parse_args([
        "report", "--input", str(src), "--out-dir", str(tmp_path / "render"), "--ci", "--gate-on", "OPT",
    ])
    with pytest.raises(RuntimeError):
        cli.cmd_report(args)
    assert not (tmp_path / "render/report.txt").exists()


@pytest.mark.parametrize("payload", [
    {"meta": {"conditions_run": ["OPT"]}, "summary": {}},
    {"meta": {"conditions_run": ["OPT"]}, "summary": {
        "OPT": {"avg_percent": 100, "perfect_percent": 100, "n": 0, "error_count": 0, "invalid_count": 0},
    }},
])
def test_report_cannot_pass_without_trials_even_at_relaxed_thresholds(
    payload: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))
    src = tmp_path / "empty.json"
    src.write_text(json.dumps(payload))
    monkeypatch.setattr(sys, "argv", ["llm-doc-evaluator", *[
        "report", "--input", str(src), "--out-dir", str(tmp_path / "render"), "--gate-on", "OPT",
        "--min-score", "0", "--min-perfect", "0",
    ]])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 1
