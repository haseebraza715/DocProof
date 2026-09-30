# llm-doc-evaluator Report

- Benchmark: `k8s_deployment`
- Model: `gpt-4o-mini`
- Trials: `10`
- Dry run: `True`
- Gate on: `OPT`
- Final: `PASS`

## Summary

| Condition | Avg % | Perfect % | Errors |
|---|---:|---:|---:|
| RAW | 72.00% | 0.00% | 0 |
| OPT | 100.00% | 100.00% | 0 |

## Gate Results

- `OPT`: `PASS` (failed rules: `none`)

## Threshold Checks

- `min_score >= 95`: RAW=`FAIL` OPT=`OK`
- `min_perfect >= 80`: RAW=`FAIL` OPT=`OK`
- `max_errors <= 0`: RAW=`OK` OPT=`OK`

## Top Failure Reasons

### RAW
- `liveness_probe_exact`: 10
- `readiness_probe_exact`: 10
- `selector_match_labels`: 10
- `strategy_rolling_update`: 10

### OPT
- None

## Recommended Doc Fixes

### RAW
- `liveness_probe_exact` (10): Place livenessProbe under the container and include exact path/port/timings.
- `readiness_probe_exact` (10): Place readinessProbe under the container and include exact path/port/timings.
- `selector_match_labels` (10): Specify spec.selector.matchLabels.app must exactly match template label app=webapp.
- `strategy_rolling_update` (10): Set strategy.type to RollingUpdate and include rollingUpdate.maxSurge/maxUnavailable.

### OPT
- No doc fixes suggested (no recurring failures).
