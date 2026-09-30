"""Reject false successes and retain the evidence produced by offline workflows."""

import ast
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

from agent_doc_eval import cli
from agent_doc_eval.llm_client import LLMClient
from agent_doc_eval.utils import safe_write_text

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


@pytest.mark.parametrize("mutation", ["date", "serialized", "form", "later"])
def test_notion_scores_call_time_json_values(
    mutation: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _root(tmp_path, monkeypatch)
    sample = tmp_path / "data/fixtures/v2/notion_create_page/opt_1.txt"
    text = sample.read_text()
    if mutation == "date":
        text = text.replace("2026-02-13", "2026-02-13T99:99:99Z")
    elif mutation == "form":
        text = text.replace("json=payload", "data=payload")
    else:
        tree = ast.parse(text)
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "payload" for t in node.targets):
                if mutation == "serialized":
                    node.value = ast.Call(
                        func=ast.Attribute(value=ast.Name(id="json", ctx=ast.Load()), attr="dumps", ctx=ast.Load()),
                        args=[node.value], keywords=[],
                    )
                else:
                    value = node.value
                    node.value = ast.Dict(keys=[], values=[])
                    tree.body.append(ast.Assign(targets=[ast.Name(id="payload", ctx=ast.Store())], value=value))
                break
        text = "import json\n" + ast.unparse(ast.fix_missing_locations(tree))
    sample.write_text(text)
    assert _lint(tmp_path, output=tmp_path / "run") == 1
    payload = json.loads((tmp_path / "run/results.json").read_text())
    score = payload["report"]["results"]["OPT"][0]["score"]
    assert not score["is_perfect"]
    assert score["validity_failures"]


def test_runs_in_same_second_keep_both_artifacts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _root(tmp_path, monkeypatch)
    monkeypatch.setattr(cli, "utc_timestamp_slug", lambda: "20260930_120000")
    assert _lint(tmp_path, "k8s_deployment") == 0
    first = next((tmp_path / "reports/runs").rglob("results.json"))
    digest = hashlib.sha256(first.read_bytes()).hexdigest()
    assert _lint(tmp_path) == 0
    assert hashlib.sha256(first.read_bytes()).hexdigest() == digest
    assert len(list((tmp_path / "reports/runs").rglob("results.json"))) == 2


def test_provenance_hashes_consumed_fixture_bytes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _root(tmp_path, monkeypatch)
    sample = tmp_path / "data/benchmarks/k8s_deployment/sample_outputs/opt_1.txt"
    digest = hashlib.sha256(sample.read_bytes()).hexdigest()
    generate = LLMClient.generate

    def change_after_read(self: LLMClient, prompt: str, condition: str, trial_index: int, system_prompt: str) -> str:
        result = generate(self, prompt, condition, trial_index, system_prompt)
        if condition == "OPT":
            sample.write_text("invalid: later edit\n")
        return result

    monkeypatch.setattr(LLMClient, "generate", change_after_read)
    assert _lint(tmp_path, "k8s_deployment", tmp_path / "run") == 0
    payload = json.loads((tmp_path / "run/results.json").read_text())
    assert payload["report"]["meta"]["provenance"]["sample_output_sha256"]["opt_1.txt"] == digest
    assert hashlib.sha256(sample.read_bytes()).hexdigest() != digest


def test_interrupted_write_keeps_prior_saved_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "results.json"
    path.write_text('{"old":true}')
    write = Path.write_text

    def interrupt(self: Path, text: str, *args: object, **kwargs: object) -> int:
        write(self, text[:3])
        raise OSError("simulated interrupted write")

    monkeypatch.setattr(Path, "write_text", interrupt)
    with pytest.raises(OSError, match="interrupted"):
        safe_write_text(path, '{"new":true}')
    assert path.read_text() == '{"old":true}'


def test_explicit_run_directory_does_not_overwrite_evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _root(tmp_path, monkeypatch)
    output = tmp_path / "run"
    assert _lint(tmp_path, output=output) == 0
    digest = hashlib.sha256((output / "results.json").read_bytes()).hexdigest()
    with pytest.raises(RuntimeError, match="already contains evidence"):
        _lint(tmp_path, "k8s_deployment", output)
    assert hashlib.sha256((output / "results.json").read_bytes()).hexdigest() == digest


def test_good_submitted_notion_payload_survives_a_later_reassignment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _root(tmp_path, monkeypatch)
    sample = tmp_path / "data/fixtures/v2/notion_create_page/opt_1.txt"
    sample.write_text(sample.read_text() + "\npayload = {}\n")
    assert _lint(tmp_path, output=tmp_path / "run") == 0
    payload = json.loads((tmp_path / "run/results.json").read_text())
    assert payload["report"]["results"]["OPT"][0]["score"]["is_perfect"] is True


@pytest.mark.parametrize("extra", ["extra: &loop {value: *loop}\n", "extra: 2026-02-13\n"])
def test_non_json_yaml_is_invalid_and_preserves_run_evidence(
    extra: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _root(tmp_path, monkeypatch)
    sample = tmp_path / "data/benchmarks/k8s_deployment/sample_outputs/opt_1.txt"
    sample.write_text(sample.read_text() + extra)
    assert _lint(tmp_path, "k8s_deployment", tmp_path / "run") == 1
    payload = json.loads((tmp_path / "run/results.json").read_text())
    score = payload["report"]["results"]["OPT"][0]["score"]
    assert score["validity_failures"]
    assert score["is_perfect"] is False
