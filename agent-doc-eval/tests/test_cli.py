from argparse import Namespace
from pathlib import Path

import pytest

from agent_doc_eval.cli import _merge_lint_config, build_parser, cmd_lint


def test_gate_condition_must_have_run(tmp_path: Path) -> None:
    args = Namespace(baseline="OPT", gate_on="RAW")
    with pytest.raises(RuntimeError, match="were not run"):
        _merge_lint_config(args, tmp_path)


def test_lint_writes_versioned_result_shape(tmp_path: Path) -> None:
    args = build_parser().parse_args([
        "lint", "--dry-run", "--trials", "1", "--baseline", "OPT",
        "--gate-on", "OPT", "--out-dir", str(tmp_path), "--no-update-latest",
    ])
    assert cmd_lint(args) == 0
    payload = __import__("json").loads((tmp_path / "results.json").read_text())
    assert set(payload) == {"meta", "report", "gate"}
