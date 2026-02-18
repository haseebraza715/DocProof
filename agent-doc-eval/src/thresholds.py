from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


SELECTION_CHOICES = {"RAW", "OPT", "BOTH"}


@dataclass
class ConditionThresholdResult:
    avg_percent: float
    perfect_percent: float
    error_count: int
    avg_ok: bool
    perfect_ok: bool
    errors_ok: bool
    failed_rules: list[str]

    @property
    def passed(self) -> bool:
        return self.avg_ok and self.perfect_ok and self.errors_ok


@dataclass
class ThresholdGateResult:
    gate_on: str
    min_score: float
    min_perfect: float
    max_errors: int
    conditions_checked: list[str]
    per_condition: Dict[str, ConditionThresholdResult]

    @property
    def passed(self) -> bool:
        return all(self.per_condition[c].passed for c in self.conditions_checked)


BASELINE_CHOICES = SELECTION_CHOICES


def _conditions(selection: str) -> list[str]:
    value = selection.upper().strip()
    if value not in SELECTION_CHOICES:
        raise ValueError(f"Invalid selection '{selection}'. Expected one of: {', '.join(sorted(SELECTION_CHOICES))}")
    if value == "BOTH":
        return ["RAW", "OPT"]
    return [value]


def evaluate_thresholds(
    summary: dict,
    gate_on: str,
    min_score: float,
    min_perfect: float,
    max_errors: int,
) -> ThresholdGateResult:
    per_condition: Dict[str, ConditionThresholdResult] = {}
    conditions_checked = _conditions(gate_on)

    for condition in ("RAW", "OPT"):
        block = summary.get(condition) or {}
        avg_percent = float(block.get("avg_percent", 0.0))
        perfect_percent = float(block.get("perfect_percent", 0.0))
        error_count = int(block.get("error_count", 0))
        avg_ok = avg_percent >= float(min_score)
        perfect_ok = perfect_percent >= float(min_perfect)
        errors_ok = error_count <= int(max_errors)

        failed_rules: list[str] = []
        if not avg_ok:
            failed_rules.append("min_score")
        if not perfect_ok:
            failed_rules.append("min_perfect")
        if not errors_ok:
            failed_rules.append("max_errors")

        per_condition[condition] = ConditionThresholdResult(
            avg_percent=avg_percent,
            perfect_percent=perfect_percent,
            error_count=error_count,
            avg_ok=avg_ok,
            perfect_ok=perfect_ok,
            errors_ok=errors_ok,
            failed_rules=failed_rules,
        )

    return ThresholdGateResult(
        gate_on=gate_on.upper().strip(),
        min_score=float(min_score),
        min_perfect=float(min_perfect),
        max_errors=int(max_errors),
        conditions_checked=conditions_checked,
        per_condition=per_condition,
    )


def gate_exit_code(gate: ThresholdGateResult) -> int:
    return 0 if gate.passed else 1


def gate_to_dict(gate: ThresholdGateResult) -> dict:
    return {
        "gate_on": gate.gate_on,
        "min_score": gate.min_score,
        "min_perfect": gate.min_perfect,
        "max_errors": gate.max_errors,
        "conditions_checked": gate.conditions_checked,
        "passed": gate.passed,
        "per_condition": {
            condition: {
                "avg_percent": result.avg_percent,
                "perfect_percent": result.perfect_percent,
                "error_count": result.error_count,
                "avg_ok": result.avg_ok,
                "perfect_ok": result.perfect_ok,
                "errors_ok": result.errors_ok,
                "failed_rules": result.failed_rules,
                "passed": result.passed,
            }
            for condition, result in gate.per_condition.items()
        },
    }
