"""Offline integration: the full lint pipeline driven by a scripted LLM client.

No network and no bundled sample outputs are involved: a fake client returns
scripted completions, and we verify the whole chain config -> trials -> scoring
-> thresholds -> report files -> exit code behaves as a unit.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from agent_doc_eval.cli import build_parser, cmd_lint, cmd_report
from agent_doc_eval.run_experiment import run

RAW_OUTPUT = """import requests
headers = {"Authorization": "Bearer token"}
payload = {"properties": {"Status": {"select": {"name": "In Progress"}}}}
requests.post("https://api.notion.com/v1/pages", headers=headers, json=payload)
"""

OPT_OUTPUT = """import os
import requests

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID")
NOTION_VERSION = os.getenv("NOTION_VERSION", "2022-06-28")

url = "https://api.notion.com/v1/pages"
headers = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": NOTION_VERSION,
    "Content-Type": "application/json",
}
payload = {
    "parent": {"database_id": NOTION_DATABASE_ID},
    "properties": {
        "Name": {"title": [{"text": {"content": "Test Page"}}]},
        "Status": {"status": {"name": "In Progress"}},
        "Tags": {"multi_select": [{"name": "qa"}, {"name": "urgent"}]},
        "Due": {"date": {"start": "2026-02-13"}},
        "Effort": {"number": 3},
        "Spec": {"url": "https://example.com"},
        "Notes": {"rich_text": [{"text": {"content": "Line 1\\nLine 2"}}]},
        "Owner": {"people": [{"id": "<USER_ID>"}]},
    },
}
requests.post(url, headers=headers, json=payload, timeout=30)
"""


class ScriptedClient:
    def __init__(self, config: object) -> None:
        self.config = config
        self.sample_output_sha256: dict[str, str] = {}

    def generate(self, prompt: str, condition: str, trial_index: int, system_prompt: str) -> str:
        return OPT_OUTPUT if condition == "OPT" else RAW_OUTPUT


@pytest.fixture
def scripted_client(monkeypatch: pytest.MonkeyPatch) -> None:
    import agent_doc_eval.run_experiment as run_experiment

    monkeypatch.setattr(run_experiment.LLMClient, "__init__", ScriptedClient.__init__)
    monkeypatch.setattr(run_experiment.LLMClient, "generate", ScriptedClient.generate)


def test_pipeline_with_mocked_client_scores_and_gates(scripted_client: None, tmp_path: Path) -> None:
    args = build_parser().parse_args(
        [
            "lint",
            "--dry-run",
            "--trials",
            "3",
            "--baseline",
            "BOTH",
            "--gate-on",
            "RAW",
            "--benchmark",
            "notion_create_page",
            "--out-dir",
            str(tmp_path),
            "--no-update-latest",
        ]
    )
    exit_code = cmd_lint(args)
    assert exit_code == 1, "RAW condition with status-shape errors must fail the RAW gate"

    payload = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    raw = payload["report"]["summary"]["RAW"]
    opt = payload["report"]["summary"]["OPT"]
    assert raw["n"] == 3
    assert opt["n"] == 3
    assert opt["avg_percent"] == 100.0
    assert opt["perfect_percent"] == 100.0
    assert raw["avg_percent"] < 100.0
    raw_failures = {item["check"] for item in raw["top_failure_reasons"]}
    assert "status_uses_status_shape_exactly" in raw_failures
    assert "status_does_not_use_select_shape" in raw_failures

    gate = payload["gate"]
    assert gate["passed"] is False
    assert gate["conditions_checked"] == ["RAW"]

    report_txt = (tmp_path / "report.txt").read_text(encoding="utf-8")
    assert "FINAL=FAIL" in report_txt
    assert "RAW_TOP_FAILS=due_date_shape:3,effort_number_shape:3,headers_notion_version:3" in report_txt
    report_md = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "## Recommended Doc Fixes" in report_md


def test_pipeline_with_mocked_client_passes_opt_gate(scripted_client: None, tmp_path: Path) -> None:
    args = build_parser().parse_args(
        [
            "lint",
            "--dry-run",
            "--trials",
            "2",
            "--baseline",
            "BOTH",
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
    assert payload["gate"]["passed"] is True
    assert payload["gate"]["per_condition"]["OPT"]["passed"] is True


def test_run_api_with_scripted_client(scripted_client: None) -> None:
    artifacts = run(
        trials=2,
        model_override=None,
        force_dry_run=True,
        benchmark_id="notion_create_page",
        conditions=["OPT"],
    )
    trials = artifacts.report["results"]["OPT"]
    assert all(t["score"]["is_perfect"] for t in trials)
    assert artifacts.report["summary"]["OPT"]["perfect_percent"] == 100.0


def test_scripted_client_errors_flow_through_gate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import agent_doc_eval.run_experiment as run_experiment

    def _error_generate(self: object, prompt: str, condition: str, trial_index: int, system_prompt: str) -> str:
        raise RuntimeError("429 Too Many Requests")

    monkeypatch.setattr(run_experiment.LLMClient, "generate", _error_generate)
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
    assert cmd_lint(args) == 1, "all-errored trials must fail max_errors=0"
    payload = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    summary = payload["report"]["summary"]["OPT"]
    assert summary["error_count"] == 2
    assert summary["top_error_reasons"] == [{"error": "rate_limited_429", "count": 2}]
    failed_rules = payload["gate"]["per_condition"]["OPT"]["failed_rules"]
    assert "max_errors" in failed_rules


def test_report_command_renders_pipeline_output(scripted_client: None, tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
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
            "--out-dir",
            str(run_dir),
            "--no-update-latest",
        ]
    )
    assert cmd_lint(args) == 0

    render_dir = tmp_path / "render"
    report_args = build_parser().parse_args(
        [
            "report",
            "--input",
            str(run_dir / "results.json"),
            "--out-dir",
            str(render_dir),
            "--gate-on",
            "OPT",
            "--ci",
        ]
    )
    assert cmd_report(report_args) == 0
    rendered = (render_dir / "report.txt").read_text(encoding="utf-8")
    assert "FINAL=PASS" in rendered
    assert "OPT_AVG=100" in rendered


def test_pipeline_metadata_includes_cli_args(scripted_client: None, tmp_path: Path) -> None:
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
            "--out-dir",
            str(tmp_path),
            "--no-update-latest",
        ]
    )
    cmd_lint(args)
    payload: dict[str, Any] = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    cli_args = payload["report"]["meta"]["cli_args"]
    assert cli_args["command"] == "lint"
    assert cli_args["benchmark"] == "notion_create_page"
    assert cli_args["gate_on"] == "OPT"
