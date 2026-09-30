from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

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
    invalid_count: int | None = None
    validity_ok: bool = False
    evidence_ok: bool = False

    @property
    def passed(self) -> bool:
        return self.avg_ok and self.perfect_ok and self.errors_ok and self.validity_ok and self.evidence_ok

    @property
    def status(self) -> str:
        if self.invalid_count is None or not self.evidence_ok:
            return "UNAVAILABLE"
        return "PASS" if self.passed else "FAIL"


@dataclass
class ThresholdGateResult:
    gate_on: str
    min_score: float
    min_perfect: float
    max_errors: int
    conditions_checked: list[str]
    per_condition: dict[str, ConditionThresholdResult]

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


def _count(block: dict, name: str) -> int | None:
    value = block.get(name)
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise RuntimeError(f"Invalid report {name}: expected a nonnegative integer, got {value!r}")
    return value


def _percentage(block: dict, name: str) -> float | None:
    value = block.get(name)
    if value is None:
        return None
    if type(value) not in (int, float) or not 0 <= value <= 100 or not isfinite(value):
        raise RuntimeError(f"Invalid report {name}: expected a finite percentage in [0, 100], got {value!r}")
    return float(value)


def evaluate_thresholds(
    summary: dict,
    gate_on: str,
    min_score: float,
    min_perfect: float,
    max_errors: int,
) -> ThresholdGateResult:
    per_condition: dict[str, ConditionThresholdResult] = {}
    conditions_checked = _conditions(gate_on)

    for condition in ("RAW", "OPT"):
        block = summary.get(condition) or {}
        if not isinstance(block, dict):
            raise RuntimeError(f"Report summary for {condition} must be an object")
        avg = _percentage(block, "avg_percent")
        perfect = _percentage(block, "perfect_percent")
        errors = _count(block, "error_count")
        n = _count(block, "n")
        invalid_count = _count(block, "invalid_count")
        for count in (errors, invalid_count):
            if count is not None and n is not None and count > n:
                raise RuntimeError(f"Report count exceeds trial count for {condition}")
        avg_percent = avg if avg is not None else 0.0
        perfect_percent = perfect if perfect is not None else 0.0
        error_count = errors if errors is not None else 0
        avg_ok = avg is not None and avg >= float(min_score)
        perfect_ok = perfect is not None and perfect >= float(min_perfect)
        errors_ok = errors is not None and errors <= int(max_errors)
        evidence_ok = n is not None and n > 0 and avg is not None and perfect is not None and errors is not None
        validity_ok = invalid_count == 0
        failed_rules: list[str] = []
        if not evidence_ok:
            failed_rules.append("evaluation_evidence_unavailable")
        if invalid_count is None:
            failed_rules.append("mandatory_validity_unavailable")
        elif not validity_ok:
            failed_rules.append("mandatory_validity")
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
            invalid_count=invalid_count,
            validity_ok=validity_ok,
            evidence_ok=evidence_ok,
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
                "invalid_count": result.invalid_count,
                "validity_ok": result.validity_ok,
                "validity_available": result.invalid_count is not None,
                "evidence_ok": result.evidence_ok,
                "status": result.status,
                "avg_ok": result.avg_ok,
                "perfect_ok": result.perfect_ok,
                "errors_ok": result.errors_ok,
                "failed_rules": result.failed_rules,
                "passed": result.passed,
            }
            for condition, result in gate.per_condition.items()
        },
    }
