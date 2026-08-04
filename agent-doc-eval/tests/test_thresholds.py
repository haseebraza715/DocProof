from agent_doc_eval.thresholds import evaluate_thresholds, gate_exit_code


def _summary(raw_avg: float, raw_perfect: float, raw_errors: int, opt_avg: float, opt_perfect: float, opt_errors: int) -> dict:
    return {
        "RAW": {"avg_percent": raw_avg, "perfect_percent": raw_perfect, "error_count": raw_errors},
        "OPT": {"avg_percent": opt_avg, "perfect_percent": opt_perfect, "error_count": opt_errors},
    }


def test_gate_on_both_fails_when_raw_below_threshold() -> None:
    gate = evaluate_thresholds(
        summary=_summary(90, 0, 0, 100, 100, 0),
        gate_on="BOTH",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.passed is False
    assert gate.per_condition["RAW"].passed is False
    assert gate.per_condition["OPT"].passed is True
    assert gate.per_condition["RAW"].failed_rules == ["min_score", "min_perfect"]
    assert gate_exit_code(gate) == 1


def test_gate_on_raw_ignores_opt_failures() -> None:
    gate = evaluate_thresholds(
        summary=_summary(96, 85, 0, 0, 0, 9),
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.passed is True
    assert gate_exit_code(gate) == 0


def test_gate_on_opt_ignores_raw_failures() -> None:
    gate = evaluate_thresholds(
        summary=_summary(20, 0, 2, 100, 100, 0),
        gate_on="OPT",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.passed is True
    assert gate_exit_code(gate) == 0
