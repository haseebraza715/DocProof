from agent_doc_eval.reporting import build_report_txt
from agent_doc_eval.thresholds import evaluate_thresholds


def test_report_txt_stable_format() -> None:
    report = {
        "meta": {"model": "demo-model", "trials_per_condition": 20},
        "summary": {
            "RAW": {
                "avg_percent": 90.0,
                "perfect_percent": 0.0,
                "error_count": 0,
                "top_failure_reasons": [
                    {"check": "status_uses_status_shape_exactly", "count": 20},
                    {"check": "owner_people_shape", "count": 3},
                ],
            },
            "OPT": {
                "avg_percent": 100.0,
                "perfect_percent": 100.0,
                "error_count": 0,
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
            "GATE_ON=BOTH",
            "RAW_AVG=90 RAW_PERFECT=0",
            "OPT_AVG=100 OPT_PERFECT=100",
            "RAW_TOP_FAILS=status_uses_status_shape_exactly:20,owner_people_shape:3",
            "OPT_TOP_FAILS=-",
            "GATE_RESULTS=raw=FAIL;opt=OK",
            "CHECKS: min_score=95(min) raw=FAIL opt=OK; min_perfect=80(min) raw=FAIL opt=OK; max_errors=0(max) raw=OK opt=OK",
            "FINAL=FAIL",
            "",
        ]
    )
    assert txt == expected
