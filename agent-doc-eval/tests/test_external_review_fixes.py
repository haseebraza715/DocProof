"""Regression tests for external-review findings DVX-01 (Git provenance) and DVX-02 (report overwrite)."""

import shutil
import subprocess
from pathlib import Path

import pytest

from agent_doc_eval import run_experiment
from agent_doc_eval.cli import build_parser, cmd_lint, cmd_report
from agent_doc_eval.run_experiment import run

ROOT = Path(__file__).resolve().parent.parent


def _no_git_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A source-archive style root: fixtures present, no .git, and no Git discovery above it."""
    root = tmp_path / "archive"
    root.mkdir()
    shutil.copytree(ROOT / "data", root / "data")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(root))
    return root


def test_run_without_git_records_unknown_provenance_in_the_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _no_git_root(tmp_path, monkeypatch)
    report = run(trials=1, model_override=None, force_dry_run=True, benchmark_id="k8s_deployment").report
    provenance = report["meta"]["provenance"]
    assert provenance["git_available"] is False
    assert provenance["worktree_dirty_at_generation"] == "unknown"
    assert provenance["git_base_commit"] is None
    assert len(provenance["implementation_sha256"]) == 64


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_git_provenance_records_the_bool_when_git_is_available(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    clean = run_experiment._git_provenance(tmp_path)
    assert clean["git_available"] is True
    assert clean["worktree_dirty_at_generation"] is False
    (tmp_path / "untracked.txt").write_text("x", encoding="utf-8")
    dirty = run_experiment._git_provenance(tmp_path)
    assert dirty["git_available"] is True
    assert dirty["worktree_dirty_at_generation"] is True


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
