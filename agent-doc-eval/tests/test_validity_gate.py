"""Malformed prepared completions must fail the CLI gate and leave evidence."""

import ast
import json
import shutil
from pathlib import Path

import pytest
import yaml

from agent_doc_eval.benchmarks import get_benchmark
from agent_doc_eval.cli import build_parser, cmd_lint

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.mark.parametrize(
    "benchmark,mutation",
    [("notion_create_page", value) for value in (
        "empty", "comment", "wrong_host", "unattached", "string_effort", "plain_text", "literal_newline",
        *[f"missing_{key}" for key in ("Name", "Status", "Tags", "Due", "Effort", "Spec", "Notes", "Owner")],
    )] + [("k8s_deployment", value) for value in (
        "empty", "comment", "namespace", "boolean_env", "float_replicas", "float_port", "boolean_surge", "missing_spec",
    )],
)
def test_invalid_completion_cannot_pass_gate(
    benchmark: str, mutation: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    shutil.copytree(DATA, tmp_path / "data")
    monkeypatch.setenv("AGENT_DOC_EVAL_ROOT", str(tmp_path))
    sample_dir = get_benchmark(benchmark).sample_outputs_dir(tmp_path / "data")
    sample = sample_dir / "opt_1.txt"
    text = sample.read_text()
    if mutation == "empty":
        text = ""
    elif mutation == "comment":
        text = "# requests.post( /v1/pages Authorization Bearer Notion-Version json=\n"
    elif benchmark == "notion_create_page":
        # Repair the legacy escape first so each negative control has one cause.
        text = text.replace(r"Line 1\\nLine 2", r"Line 1\nLine 2")
        if mutation.startswith("missing_"):
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, ast.Dict):
                    for index, key in enumerate(node.keys):
                        if isinstance(key, ast.Constant) and key.value == mutation.removeprefix("missing_"):
                            del node.keys[index]
                            del node.values[index]
                            break
            text = ast.unparse(tree)
        elif mutation == "wrong_host":
            text = text.replace("https://api.notion.com/v1/pages", "https://wrong.example/v1/pages")
        elif mutation == "unattached":
            text = text.replace("json=payload", "json={}")
        elif mutation == "string_effort":
            text = text.replace('"number": 3', '"number": "3"')
        elif mutation == "plain_text":
            text = text.replace('{"text": {"content": "Test Page"}}', '{"plain_text": "Test Page"}')
        elif mutation == "literal_newline":
            text = text.replace(r"Line 1\nLine 2", r"Line 1\\nLine 2")
    else:
        doc = yaml.safe_load(text)
        if mutation == "namespace":
            del doc["metadata"]["namespace"]
        elif mutation == "missing_spec":
            del doc["spec"]
        elif mutation == "float_replicas":
            doc["spec"]["replicas"] = 3.0
        elif mutation == "boolean_surge":
            doc["spec"]["strategy"]["rollingUpdate"]["maxSurge"] = True
        else:
            container = doc["spec"]["template"]["spec"]["containers"][0]
            if mutation == "boolean_env":
                container["env"][1]["value"] = True
            elif mutation == "float_port":
                container["ports"][0]["containerPort"] = 8080.0
        text = yaml.safe_dump(doc)
    sample.write_text(text)
    output = tmp_path / "evidence"
    args = build_parser().parse_args([
        "lint", "--dry-run", "--benchmark", benchmark, "--baseline", "OPT", "--gate-on", "OPT",
        "--trials", "1", "--out-dir", str(output), "--no-update-latest",
        "--min-score", "0", "--min-perfect", "0", "--max-errors", "99",
    ])
    assert cmd_lint(args) == 1
    payload = json.loads((output / "results.json").read_text())
    score = payload["report"]["results"]["OPT"][0]["score"]
    assert score["is_perfect"] is False
    assert score["validity_failures"]
    assert payload["report"]["summary"]["OPT"]["invalid_count"] == 1
    assert "mandatory_validity" in payload["gate"]["per_condition"]["OPT"]["failed_rules"]
