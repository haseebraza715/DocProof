from __future__ import annotations

from collections.abc import Mapping

from .suggestions import build_recommended_fixes
from .thresholds import ThresholdGateResult


def _summary_block(report: dict, condition: str) -> dict:
    return report.get("summary", {}).get(condition, {}) or {}


def _conditions_run(report: dict) -> list[str]:
    run = report.get("meta", {}).get("conditions_run")
    if isinstance(run, list) and run:
        return [str(c) for c in run]
    return ["RAW", "OPT"]


def _threshold_status(report: dict, gate: ThresholdGateResult, condition: str, field: str) -> str:
    if condition not in _conditions_run(report):
        return "n/a"
    return "OK" if getattr(gate.per_condition[condition], field) else "FAIL"


def _fmt_num(value: float) -> str:
    return f"{float(value):.2f}".rstrip("0").rstrip(".")


def _top_fails_line(summary_block: dict, limit: int = 5) -> str:
    failures = summary_block.get("top_failure_reasons", []) or []
    if not failures:
        return "-"
    pairs = [f"{item.get('check', 'unknown')}:{int(item.get('count', 0))}" for item in failures[:limit]]
    return ",".join(pairs)


def _gate_results_line(gate: ThresholdGateResult) -> str:
    parts = []
    for condition in gate.conditions_checked:
        result = gate.per_condition[condition]
        status = "OK" if result.passed else result.status
        parts.append(f"{condition.lower()}={status}")
    return "GATE_RESULTS=" + ";".join(parts)


def build_report_txt(report: dict, gate: ThresholdGateResult, limit: int = 5) -> str:
    model = report.get("meta", {}).get("model", "")
    trials = int(report.get("meta", {}).get("trials_per_condition", 0))
    dry_run = bool(report.get("meta", {}).get("dry_run", False))
    run_conditions = _conditions_run(report)

    def _avg_line(condition: str) -> str:
        if condition not in run_conditions:
            return f"{condition}_AVG=n/a {condition}_PERFECT=n/a"
        block = _summary_block(report, condition)
        return (
            f"{condition}_AVG={_fmt_num(float(block.get('avg_percent', 0.0)))} "
            f"{condition}_PERFECT={_fmt_num(float(block.get('perfect_percent', 0.0)))}"
        )

    def _top_fails(condition: str) -> str:
        if condition not in run_conditions:
            return f"{condition}_TOP_FAILS=n/a"
        return f"{condition}_TOP_FAILS={_top_fails_line(_summary_block(report, condition), limit=limit)}"

    def _ok(v: bool) -> str:
        return "OK" if v else "FAIL"

    def _status(condition: str, field: str) -> str:
        if condition not in run_conditions:
            return "n/a"
        if field == "validity_ok" and gate.per_condition[condition].invalid_count is None:
            return "unavailable"
        return _ok(getattr(gate.per_condition[condition], field))

    checks_line = (
        f"CHECKS: min_score={gate.min_score:g}(min) raw={_status('RAW', 'avg_ok')} opt={_status('OPT', 'avg_ok')}; "
        f"min_perfect={gate.min_perfect:g}(min) raw={_status('RAW', 'perfect_ok')} opt={_status('OPT', 'perfect_ok')}; "
        f"max_errors={gate.max_errors}(max) raw={_status('RAW', 'errors_ok')} opt={_status('OPT', 'errors_ok')}"
    )

    lines = [
        f"MODEL={'none' if dry_run else model}",
        f"TRIALS={trials}",
        f"DRY_RUN={'true' if dry_run else 'false'}",
        f"OUTPUT_SOURCE={'hand-written fixtures; no model called' if dry_run else 'model completions'}",
        f"REQUESTED_MODEL={report.get('meta', {}).get('requested_model', model)}",
        "GATE_MEANING=absolute thresholds and mandatory checks; no improvement inference",
        f"GATE_ON={gate.gate_on}",
        f"MANDATORY_VALIDITY: raw={_status('RAW', 'validity_ok')} opt={_status('OPT', 'validity_ok')}",
        _avg_line("RAW"),
        _avg_line("OPT"),
        _top_fails("RAW"),
        _top_fails("OPT"),
        _gate_results_line(gate),
        "VALIDITY_COUNTS=" + ";".join(
            f"{c.lower()}={gate.per_condition[c].invalid_count if gate.per_condition[c].invalid_count is not None else 'unavailable'}"
            for c in gate.conditions_checked
        ),
        checks_line,
        f"FINAL={'PASS' if gate.passed else 'FAIL'}",
    ]
    return "\n".join(lines) + "\n"


def build_report_md(report: dict, gate: ThresholdGateResult, limit: int = 5) -> str:
    meta = report.get("meta", {})
    raw = _summary_block(report, "RAW")
    opt = _summary_block(report, "OPT")
    run_conditions = _conditions_run(report)
    custom_suggestions: Mapping[str, str] = meta.get("benchmark_suggestions", {}) or {}

    def _pct(condition: str) -> tuple[str, str, str]:
        if condition not in run_conditions:
            return "n/a", "n/a", "n/a"
        block = _summary_block(report, condition)
        return (
            f"{float(block.get('avg_percent', 0.0)):.2f}%",
            f"{float(block.get('perfect_percent', 0.0)):.2f}%",
            str(int(block.get("error_count", 0))),
        )

    raw_avg, raw_perfect, raw_errors = _pct("RAW")
    opt_avg, opt_perfect, opt_errors = _pct("OPT")

    lines: list[str] = [
        "# llm-doc-evaluator Report",
        "",
        f"- Benchmark: `{meta.get('benchmark', 'notion_create_page')}`",
        f"- Model: `{'none' if meta.get('dry_run') else meta.get('model', '')}`",
        f"- Requested model configuration, unused in dry run: `{meta.get('requested_model', meta.get('model', ''))}`",
        f"- Output source: {'hand-written fixtures; no model was called' if meta.get('dry_run') else 'model completions'}",
        f"- Input protocol: {meta.get('input_protocol', 'historical/unversioned')}",
        f"- Scoring contract: {meta.get('scoring_contract', 'historical/unversioned')}",
        f"- Trials: `{meta.get('trials_per_condition', 0)}`",
        f"- Dry run: `{meta.get('dry_run', False)}`",
        f"- Gate on: `{gate.gate_on}`",
        f"- Final: `{'PASS' if gate.passed else 'FAIL'}`",
        "",
        "The gate checks absolute thresholds and mandatory task checks for the selected candidate condition. "
        "A pass does not demonstrate documentation improvement or full API/cluster validation.",
        "",
        "## Summary",
        "",
        "| Condition | Avg % | Perfect % | Errors |",
        "|---|---:|---:|---:|",
        f"| RAW | {raw_avg} | {raw_perfect} | {raw_errors} |",
        f"| OPT | {opt_avg} | {opt_perfect} | {opt_errors} |",
        "",
        "## Gate Results",
        "",
    ]

    for condition in gate.conditions_checked:
        result = gate.per_condition[condition]
        status = result.status
        failed_rules = ", ".join(result.failed_rules) if result.failed_rules else "none"
        lines.append(f"- `{condition}`: `{status}` (failed rules: `{failed_rules}`)")
        if "invalid_count" in _summary_block(report, condition):
            lines.append(f"  Invalid completions: {result.invalid_count}; mandatory validity: {result.validity_ok}")
        else:
            lines.append("  Mandatory validity is unavailable. Historical metrics are rendered, but the gate cannot pass.")

    lines.extend(
        [
            "",
            "## Threshold Checks",
            "",
            f"- `min_score >= {gate.min_score:g}`: RAW=`{_threshold_status(report, gate, 'RAW', 'avg_ok')}` OPT=`{_threshold_status(report, gate, 'OPT', 'avg_ok')}`",
            f"- `min_perfect >= {gate.min_perfect:g}`: RAW=`{_threshold_status(report, gate, 'RAW', 'perfect_ok')}` OPT=`{_threshold_status(report, gate, 'OPT', 'perfect_ok')}`",
            f"- `max_errors <= {gate.max_errors}`: RAW=`{_threshold_status(report, gate, 'RAW', 'errors_ok')}` OPT=`{_threshold_status(report, gate, 'OPT', 'errors_ok')}`",
            "",
            "## Top Failure Reasons",
            "",
            "### RAW",
        ]
    )

    raw_fails = raw.get("top_failure_reasons", []) or []
    if "RAW" not in run_conditions:
        lines.append("- Not run")
    elif raw_fails:
        lines.extend(
            f"- `{item.get('check', 'unknown')}`: {int(item.get('count', 0))}" for item in raw_fails[:limit]
        )
    else:
        lines.append("- None")

    lines.extend(["", "### OPT"])
    opt_fails = opt.get("top_failure_reasons", []) or []
    if "OPT" not in run_conditions:
        lines.append("- Not run")
    elif opt_fails:
        lines.extend(
            f"- `{item.get('check', 'unknown')}`: {int(item.get('count', 0))}" for item in opt_fails[:limit]
        )
    else:
        lines.append("- None")

    lines.extend(["", "## Recommended Doc Fixes", ""])
    for condition in run_conditions:
        lines.append(f"### {condition}")
        block = _summary_block(report, condition)
        fixes = build_recommended_fixes(
            block.get("top_failure_reasons", []) or [],
            limit=limit,
            custom_map=custom_suggestions,
        )
        if not fixes:
            lines.append("- No doc fixes suggested (no recurring failures).")
            lines.append("")
            continue
        lines.extend(f"- `{fix['check']}` ({fix['count']}): {fix['suggestion']}" for fix in fixes)
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
