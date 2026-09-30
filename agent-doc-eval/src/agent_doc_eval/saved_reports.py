from __future__ import annotations

from .scorer import summarize_condition


def validate_saved_report(report: dict) -> None:
    summary = report.get("summary")
    if not isinstance(summary, dict):
        raise RuntimeError("Report summary must be an object")
    if not isinstance(report.get("meta", {}), dict):
        raise RuntimeError("Report metadata must be an object")
    conditions = report.get("meta", {}).get("conditions_run")
    if conditions is not None and (
        not isinstance(conditions, list) or any(c not in ("RAW", "OPT") for c in conditions)
        or len(set(conditions)) != len(conditions) or set(conditions) != set(summary)
    ):
        raise RuntimeError("Report conditions_run must match its summary conditions")
    results = report.get("results")
    if results is None:
        return
    if not isinstance(results, dict):
        raise RuntimeError("Report results must be an object")
    for condition, block in summary.items():
        trials = results.get(condition)
        if not isinstance(block, dict) or not isinstance(trials, list):
            raise RuntimeError(f"Report lacks trial evidence for {condition}")
        validity_recorded = "invalid_count" in block
        for trial in trials:
            if not isinstance(trial, dict) or not isinstance(trial.get("score"), dict):
                raise RuntimeError(f"Invalid trial evidence for {condition}")
            score = trial["score"]
            total, passed = score.get("total"), score.get("passed")
            if type(total) is not int or total <= 0 or type(passed) is not int or not 0 <= passed <= total:
                raise RuntimeError(f"Invalid trial points for {condition}")
            failures = score.get("failed_checks")
            if not isinstance(failures, list) or any(not isinstance(item, str) for item in failures):
                raise RuntimeError(f"Invalid trial failures for {condition}")
            validity = score.get("validity_failures")
            if validity_recorded and (
                not isinstance(validity, list) or any(not isinstance(item, str) for item in validity)
            ):
                raise RuntimeError(f"Missing mandatory-validity evidence in {condition} trial")
            if type(score.get("is_perfect")) is not bool or score["is_perfect"] != (
                passed == total and not validity
            ):
                raise RuntimeError(f"Inconsistent perfect status for {condition}")
            if trial.get("error") is not None and not isinstance(trial["error"], str):
                raise RuntimeError(f"Invalid trial error for {condition}")
        actual = summarize_condition(trials)
        for field, value in actual.items():
            if field == "invalid_count" and not validity_recorded:
                continue
            if field in block and block[field] != value:
                raise RuntimeError(f"Report summary {condition}.{field} disagrees with its trial evidence")
