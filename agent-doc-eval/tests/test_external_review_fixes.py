"""Regression tests for external-review findings DVX-01 (Git provenance) and DVX-02 (report overwrite)."""

import shutil
from pathlib import Path

import pytest

from agent_doc_eval.cli import build_parser, cmd_lint, cmd_report

ROOT = Path(__file__).resolve().parent.parent


def _lint_into(out_dir: Path) -> Path:
    args = ["lint", "--dry-run", "--ci", "--trials", "1", "--benchmark", "k8s_deployment",
            "--gate-on", "OPT", "--no-update-latest", "--out-dir", str(out_dir)]
    assert cmd_lint(build_parser().parse_args(args)) == 0
    return out_dir / "results.json"


def _report(*extra: str) -> int:
    return cmd_report(build_parser().parse_args(["report", "--ci", "--gate-on", "OPT", *extra]))


def test_report_refuses_to_replace_existing_rendering_by_default(tmp_path: Path) -> None:
    results = _lint_into(tmp_path / "run")
    original = {name: (results.parent / name).read_bytes() for name in ("report.md", "report.txt")}
    with pytest.raises(RuntimeError, match=r"report\.md"):
        _report("--input", str(results), "--min-score", "0")
    assert {name: (results.parent / name).read_bytes() for name in original} == original


def test_report_names_the_txt_file_when_only_it_exists(tmp_path: Path) -> None:
    results = _lint_into(tmp_path / "run")
    (results.parent / "report.md").unlink()
    with pytest.raises(RuntimeError, match=r"report\.txt"):
        _report("--input", str(results))
    assert not (results.parent / "report.md").exists(), "a refused render must not write the other file"


def test_report_overwrite_flag_replaces_existing_rendering(tmp_path: Path) -> None:
    results = _lint_into(tmp_path / "run")
    (results.parent / "report.md").write_text("stale", encoding="utf-8")
    assert _report("--input", str(results), "--overwrite") == 0
    assert (results.parent / "report.md").read_text(encoding="utf-8") != "stale"


def test_report_default_writes_when_nothing_exists(tmp_path: Path) -> None:
    results = _lint_into(tmp_path / "run")
    copy = tmp_path / "fresh" / "results.json"
    copy.parent.mkdir()
    shutil.copy(results, copy)
    assert _report("--input", str(copy)) == 0
    assert (copy.parent / "report.md").exists() and (copy.parent / "report.txt").exists()
