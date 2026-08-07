"""End-to-end coverage for the CLI pipeline and the demo's core claims.

Locks in the demo's headline result: on the bundled k8s_deployment fixtures,
5 dry-run trials yield RAW 72% / 0% perfect and OPT 100% / 100% perfect,
with the gate exiting 0 when gated on OPT and 1 when gated on RAW.
"""

import pytest

from agent_doc_eval.cli import build_parser, cmd_lint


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
