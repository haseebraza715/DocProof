from __future__ import annotations

from collections.abc import Mapping

from .suggestions import build_recommended_fixes
from .thresholds import ThresholdGateResult


def _summary_block(report: dict, condition: str) -> dict:
    return report.get("summary", {}).get(condition, {}) or {}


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
        parts.append(f"{condition.lower()}={'OK' if result.passed else 'FAIL'}")
    return "GATE_RESULTS=" + ";".join(parts)


def build_report_txt(report: dict, gate: ThresholdGateResult, limit: int = 5) -> str:
    model = report.get("meta", {}).get("model", "")
    trials = int(report.get("meta", {}).get("trials_per_condition", 0))
    raw = _summary_block(report, "RAW")
    opt = _summary_block(report, "OPT")

    raw_avg = _fmt_num(float(raw.get("avg_percent", 0.0)))
    raw_perfect = _fmt_num(float(raw.get("perfect_percent", 0.0)))
    opt_avg = _fmt_num(float(opt.get("avg_percent", 0.0)))
    opt_perfect = _fmt_num(float(opt.get("perfect_percent", 0.0)))

    def _ok(v: bool) -> str:
        return "OK" if v else "FAIL"

    checks_line = (
        f"CHECKS: min_score={gate.min_score:g}(min) raw={_ok(gate.per_condition['RAW'].avg_ok)} opt={_ok(gate.per_condition['OPT'].avg_ok)}; "
        f"min_perfect={gate.min_perfect:g}(min) raw={_ok(gate.per_condition['RAW'].perfect_ok)} opt={_ok(gate.per_condition['OPT'].perfect_ok)}; "
        f"max_errors={gate.max_errors}(max) raw={_ok(gate.per_condition['RAW'].errors_ok)} opt={_ok(gate.per_condition['OPT'].errors_ok)}"
    )

    lines = [
        f"MODEL={model}",
        f"TRIALS={trials}",
        f"GATE_ON={gate.gate_on}",
        f"RAW_AVG={raw_avg} RAW_PERFECT={raw_perfect}",
        f"OPT_AVG={opt_avg} OPT_PERFECT={opt_perfect}",
        f"RAW_TOP_FAILS={_top_fails_line(raw, limit=limit)}",
        f"OPT_TOP_FAILS={_top_fails_line(opt, limit=limit)}",
        _gate_results_line(gate),
        checks_line,
        f"FINAL={'PASS' if gate.passed else 'FAIL'}",
    ]
    return "\n".join(lines) + "\n"


def build_report_md(report: dict, gate: ThresholdGateResult, limit: int = 5) -> str:
    meta = report.get("meta", {})
    raw = _summary_block(report, "RAW")
    opt = _summary_block(report, "OPT")
    custom_suggestions: Mapping[str, str] = meta.get("benchmark_suggestions", {}) or {}

    lines: list[str] = [
        "# llm-doc-evaluator Report",
        "",
        f"- Benchmark: `{meta.get('benchmark', 'notion_create_page')}`",
        f"- Model: `{meta.get('model', '')}`",
        f"- Trials: `{meta.get('trials_per_condition', 0)}`",
        f"- Dry run: `{meta.get('dry_run', False)}`",
        f"- Gate on: `{gate.gate_on}`",
        f"- Final: `{'PASS' if gate.passed else 'FAIL'}`",
        "",
        "## Summary",
        "",
        "| Condition | Avg % | Perfect % | Errors |",
        "|---|---:|---:|---:|",
        f"| RAW | {float(raw.get('avg_percent', 0.0)):.2f}% | {float(raw.get('perfect_percent', 0.0)):.2f}% | {int(raw.get('error_count', 0))} |",
        f"| OPT | {float(opt.get('avg_percent', 0.0)):.2f}% | {float(opt.get('perfect_percent', 0.0)):.2f}% | {int(opt.get('error_count', 0))} |",
        "",
        "## Gate Results",
        "",
    ]

    for condition in gate.conditions_checked:
        result = gate.per_condition[condition]
        status = "PASS" if result.passed else "FAIL"
        failed_rules = ", ".join(result.failed_rules) if result.failed_rules else "none"
        lines.append(f"- `{condition}`: `{status}` (failed rules: `{failed_rules}`)")

    lines.extend(
        [
            "",
            "## Threshold Checks",
            "",
            f"- `min_score >= {gate.min_score:g}`: RAW=`{'OK' if gate.per_condition['RAW'].avg_ok else 'FAIL'}` OPT=`{'OK' if gate.per_condition['OPT'].avg_ok else 'FAIL'}`",
            f"- `min_perfect >= {gate.min_perfect:g}`: RAW=`{'OK' if gate.per_condition['RAW'].perfect_ok else 'FAIL'}` OPT=`{'OK' if gate.per_condition['OPT'].perfect_ok else 'FAIL'}`",
            f"- `max_errors <= {gate.max_errors}`: RAW=`{'OK' if gate.per_condition['RAW'].errors_ok else 'FAIL'}` OPT=`{'OK' if gate.per_condition['OPT'].errors_ok else 'FAIL'}`",
            "",
            "## Top Failure Reasons",
            "",
            "### RAW",
        ]
    )

    raw_fails = raw.get("top_failure_reasons", []) or []
    if raw_fails:
        for item in raw_fails[:limit]:
            lines.append(f"- `{item.get('check', 'unknown')}`: {int(item.get('count', 0))}")
    else:
        lines.append("- None")

    lines.extend(["", "### OPT"])
    opt_fails = opt.get("top_failure_reasons", []) or []
    if opt_fails:
        for item in opt_fails[:limit]:
            lines.append(f"- `{item.get('check', 'unknown')}`: {int(item.get('count', 0))}")
    else:
        lines.append("- None")

    lines.extend(["", "## Recommended Doc Fixes", ""])
    for condition, block in (("RAW", raw), ("OPT", opt)):
        lines.append(f"### {condition}")
        fixes = build_recommended_fixes(
            block.get("top_failure_reasons", []) or [],
            limit=limit,
            custom_map=custom_suggestions,
        )
        if not fixes:
            lines.append("- No doc fixes suggested (no recurring failures).")
            lines.append("")
            continue
        for fix in fixes:
            lines.append(f"- `{fix['check']}` ({fix['count']}): {fix['suggestion']}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
