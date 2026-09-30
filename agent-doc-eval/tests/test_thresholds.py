import pytest

from agent_doc_eval.thresholds import _conditions, evaluate_thresholds, gate_exit_code, gate_to_dict


def _summary(raw_avg: float, raw_perfect: float, raw_errors: int, opt_avg: float, opt_perfect: float, opt_errors: int) -> dict:
    return {
        "RAW": {"avg_percent": raw_avg, "perfect_percent": raw_perfect, "error_count": raw_errors, "n": 100, "invalid_count": 0},
        "OPT": {"avg_percent": opt_avg, "perfect_percent": opt_perfect, "error_count": opt_errors, "n": 100, "invalid_count": 0},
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


def test_threshold_boundaries_are_inclusive() -> None:
    gate = evaluate_thresholds(
        summary=_summary(95, 80, 0, 100, 100, 0),
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.passed is True, "avg == min_score and perfect == min_perfect must pass (no off-by-one)"
    assert gate_exit_code(gate) == 0


def test_just_below_min_score_fails() -> None:
    gate = evaluate_thresholds(
        summary=_summary(94.99, 80, 0, 100, 100, 0),
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.passed is False
    assert gate.per_condition["RAW"].failed_rules == ["min_score"]


def test_just_below_min_perfect_fails() -> None:
    gate = evaluate_thresholds(
        summary=_summary(100, 79.99, 0, 100, 100, 0),
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.passed is False
    assert gate.per_condition["RAW"].failed_rules == ["min_perfect"]


def test_error_count_at_max_errors_passes() -> None:
    gate = evaluate_thresholds(
        summary=_summary(100, 100, 2, 100, 100, 2),
        gate_on="BOTH",
        min_score=95,
        min_perfect=80,
        max_errors=2,
    )
    assert gate.passed is True, "error_count == max_errors must pass (inclusive bound)"


def test_error_count_one_over_max_errors_fails() -> None:
    gate = evaluate_thresholds(
        summary=_summary(100, 100, 3, 100, 100, 0),
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=2,
    )
    assert gate.passed is False
    assert gate.per_condition["RAW"].failed_rules == ["max_errors"]


def test_invalid_selection_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Invalid selection"):
        _conditions("SOMETIMES")


def test_conditions_expansion() -> None:
    assert _conditions("raw") == ["RAW"]
    assert _conditions("both") == ["RAW", "OPT"]
    assert _conditions("OPT") == ["OPT"]


def test_missing_condition_block_is_unavailable() -> None:
    gate = evaluate_thresholds(
        summary={},
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.per_condition["RAW"].avg_percent == 0.0
    assert gate.per_condition["RAW"].failed_rules == [
        "evaluation_evidence_unavailable", "mandatory_validity_unavailable", "min_score", "min_perfect", "max_errors",
    ]
    assert gate.passed is False
    assert gate_exit_code(gate) == 1


def test_gate_to_dict_shape() -> None:
    gate = evaluate_thresholds(
        summary=_summary(96, 85, 0, 100, 100, 0),
        gate_on="BOTH",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    payload = gate_to_dict(gate)
    assert set(payload) == {
        "gate_on",
        "min_score",
        "min_perfect",
        "max_errors",
        "conditions_checked",
        "passed",
        "per_condition",
    }
    assert payload["conditions_checked"] == ["RAW", "OPT"]
    assert payload["per_condition"]["RAW"]["passed"] is True
    assert payload["per_condition"]["RAW"]["avg_ok"] is True
    assert payload["per_condition"]["RAW"]["failed_rules"] == []


def test_gate_on_normalizes_input_case() -> None:
    gate = evaluate_thresholds(
        summary=_summary(96, 85, 0, 0, 0, 0),
        gate_on="raw",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.gate_on == "RAW"
    assert gate.passed is True


def test_gate_on_both_fails_when_only_opt_fails() -> None:
    gate = evaluate_thresholds(
        summary=_summary(100, 100, 0, 90, 0, 0),
        gate_on="BOTH",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.per_condition["RAW"].passed is True
    assert gate.per_condition["OPT"].passed is False
    assert gate.passed is False


def test_perfect_percent_boundary() -> None:
    gate = evaluate_thresholds(
        summary=_summary(100, 79.99, 0, 100, 100, 0),
        gate_on="RAW",
        min_score=95,
        min_perfect=80,
        max_errors=0,
    )
    assert gate.per_condition["RAW"].perfect_ok is False
