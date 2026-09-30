from typing import Any

from agent_doc_eval.reporting import build_report_md, build_report_txt
from agent_doc_eval.thresholds import evaluate_thresholds


def test_report_txt_stable_format() -> None:
    report: dict[str, Any] = {
        "meta": {"model": "demo-model", "trials_per_condition": 20},
        "summary": {
            "RAW": {
                "avg_percent": 90.0,
                "perfect_percent": 0.0,
                "error_count": 0,
                "n": 20,
                "invalid_count": 0,
                "top_failure_reasons": [
                    {"check": "status_uses_status_shape_exactly", "count": 20},
                    {"check": "owner_people_shape", "count": 3},
                ],
            },
            "OPT": {
                "avg_percent": 100.0,
                "perfect_percent": 100.0,
                "error_count": 0,
                "n": 20,
                "invalid_count": 0,
                "top_failure_reasons": [],
            },
        },
    }
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on="BOTH",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    txt = build_report_txt(report, gate)

    expected = "\n".join(
        [
            "MODEL=demo-model",
            "TRIALS=20",
            "DRY_RUN=false",
            "OUTPUT_SOURCE=model completions",
            "REQUESTED_MODEL=demo-model",
            "GATE_MEANING=absolute thresholds and mandatory checks; no improvement inference",
            "GATE_ON=BOTH",
            "MANDATORY_VALIDITY: raw=OK opt=OK",
            "RAW_AVG=90 RAW_PERFECT=0",
            "OPT_AVG=100 OPT_PERFECT=100",
            "RAW_TOP_FAILS=status_uses_status_shape_exactly:20,owner_people_shape:3",
            "OPT_TOP_FAILS=-",
            "GATE_RESULTS=raw=FAIL;opt=OK",
            "VALIDITY_COUNTS=raw=0;opt=0",
            "CHECKS: min_score=95(min) raw=FAIL opt=OK; min_perfect=80(min) raw=FAIL opt=OK; max_errors=0(max) raw=OK opt=OK",
            "FINAL=FAIL",
            "",
        ]
    )
    assert txt == expected


def test_report_txt_marks_unrun_condition_as_na() -> None:
    report: dict[str, Any] = {
        "meta": {"model": "demo-model", "trials_per_condition": 3, "dry_run": True, "conditions_run": ["OPT"]},
        "summary": {
            "OPT": {
                "avg_percent": 100.0,
                "perfect_percent": 100.0,
                "error_count": 0,
                "n": 20,
                "invalid_count": 0,
                "top_failure_reasons": [],
            }
        },
    }
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on="OPT",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    txt = build_report_txt(report, gate)

    assert "DRY_RUN=true" in txt
    assert "RAW_AVG=n/a RAW_PERFECT=n/a" in txt
    assert "RAW_TOP_FAILS=n/a" in txt
    assert "raw=n/a opt=OK" in txt
    assert "GATE_RESULTS=opt=OK" in txt
    assert "FINAL=PASS" in txt
    assert "RAW_AVG=0" not in txt


def _report_with(summary: dict[str, Any]) -> dict[str, Any]:
    for block in summary.values():
        block.update(n=5, invalid_count=0)
    return {
        "meta": {
            "model": "test-model",
            "trials_per_condition": 5,
            "dry_run": True,
            "benchmark": "notion_create_page",
            "conditions_run": list(summary),
        },
        "summary": summary,
    }


def test_report_md_renders_full_structure() -> None:
    report = _report_with(
        {
            "RAW": {
                "avg_percent": 90.0,
                "perfect_percent": 0.0,
                "error_count": 1,
                "top_failure_reasons": [{"check": "owner_people_shape", "count": 4}],
            },
            "OPT": {
                "avg_percent": 100.0,
                "perfect_percent": 100.0,
                "error_count": 0,
                "top_failure_reasons": [],
            },
        }
    )
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on="BOTH",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    md = build_report_md(report, gate)
    assert "# llm-doc-evaluator Report" in md
    assert "- Benchmark: `notion_create_page`" in md
    assert "- Model: `none`" in md
    assert "- Dry run: `True`" in md
    assert "| RAW | 90.00% | 0.00% | 1 |" in md
    assert "| OPT | 100.00% | 100.00% | 0 |" in md
    assert "- `RAW`: `FAIL` (failed rules: `min_score, min_perfect, max_errors`)" in md
    assert "- `OPT`: `PASS` (failed rules: `none`)" in md
    assert "- `min_score >= 95`: RAW=`FAIL` OPT=`OK`" in md
    assert "- `min_perfect >= 80`: RAW=`FAIL` OPT=`OK`" in md
    assert "- `max_errors <= 0`: RAW=`FAIL` OPT=`OK`" in md
    assert "- `owner_people_shape`: 4" in md
    assert "## Recommended Doc Fixes" in md
    assert "- `owner_people_shape` (4): Clarify people property requires a list of user objects" in md


def test_report_md_unrun_conditions_render_as_na() -> None:
    report = _report_with(
        {
            "OPT": {
                "avg_percent": 100.0,
                "perfect_percent": 100.0,
                "error_count": 0,
                "top_failure_reasons": [],
            }
        }
    )
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on="OPT",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    md = build_report_md(report, gate)
    assert "| RAW | n/a | n/a | n/a |" in md
    assert "- Not run" in md
    assert "- `max_errors <= 0`: RAW=`n/a` OPT=`OK`" in md


def test_report_md_uses_benchmark_specific_suggestions() -> None:
    report = _report_with(
        {
            "RAW": {
                "avg_percent": 90.0,
                "perfect_percent": 0.0,
                "error_count": 0,
                "top_failure_reasons": [{"check": "yaml_parses", "count": 5}],
            }
        }
    )
    report["meta"]["benchmark_suggestions"] = {
        "yaml_parses": "Require output to be a single valid YAML manifest and forbid markdown fences."
    }
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    md = build_report_md(report, gate)
    assert "Require output to be a single valid YAML manifest" in md


def test_report_txt_with_both_gate_failing_raw() -> None:
    report = _report_with(
        {
            "RAW": {
                "avg_percent": 90.0,
                "perfect_percent": 0.0,
                "error_count": 0,
                "top_failure_reasons": [{"check": "a_check", "count": 2}],
            },
            "OPT": {
                "avg_percent": 100.0,
                "perfect_percent": 100.0,
                "error_count": 0,
                "top_failure_reasons": [],
            },
        }
    )
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on="BOTH",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    txt = build_report_txt(report, gate)
    assert "GATE_RESULTS=raw=FAIL;opt=OK" in txt
    assert "FINAL=FAIL" in txt
    assert "MODEL=none" in txt
    assert "REQUESTED_MODEL=test-model" in txt
    assert "TRIALS=5" in txt
    assert "DRY_RUN=true" in txt


def test_report_txt_top_fails_limit() -> None:
    report = _report_with(
        {
            "RAW": {
                "avg_percent": 50.0,
                "perfect_percent": 0.0,
                "error_count": 0,
                "top_failure_reasons": [
                    {"check": f"check_{i}", "count": i} for i in range(10)
                ],
            }
        }
    )
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    txt = build_report_txt(report, gate, limit=3)
    assert "RAW_TOP_FAILS=check_0:0,check_1:1,check_2:2" in txt


def test_report_md_recommended_fixes_without_recurring_failures() -> None:
    report = _report_with(
        {
            "OPT": {
                "avg_percent": 100.0,
                "perfect_percent": 100.0,
                "error_count": 0,
                "top_failure_reasons": [],
            }
        }
    )
    gate = evaluate_thresholds(
        summary=report["summary"],
        gate_on="OPT",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    md = build_report_md(report, gate)
    assert "- No doc fixes suggested (no recurring failures)." in md
