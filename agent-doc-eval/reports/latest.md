# llm-doc-evaluator Report

- Benchmark: `k8s_deployment`
- Model: `none`
- Requested model configuration, unused in dry run: `gpt-4o-mini`
- Output source: hand-written fixtures; no model was called
- Input protocol: legacy fixture demonstration
- Scoring contract: v2
- Trials: `5`
- Dry run: `True`
- Gate on: `OPT`
- Final: `PASS`

The gate checks absolute thresholds and mandatory task checks for the selected candidate condition. A pass does not demonstrate documentation improvement or full API/cluster validation.

## Summary

| Condition | Avg % | Perfect % | Errors |
|---|---:|---:|---:|
| RAW | 72.00% | 0.00% | 0 |
| OPT | 100.00% | 100.00% | 0 |

## Gate Results

- `OPT`: `PASS` (failed rules: `none`)
  Invalid completions: 0; mandatory validity: True

## Threshold Checks

- `min_score >= 95`: RAW=`FAIL` OPT=`OK`
- `min_perfect >= 80`: RAW=`FAIL` OPT=`OK`
- `max_errors <= 0`: RAW=`OK` OPT=`OK`

## Top Failure Reasons

### RAW
- `liveness_probe_exact`: 5
- `readiness_probe_exact`: 5
- `selector_match_labels`: 5
- `strategy_rolling_update`: 5

### OPT
- None

## Recommended Doc Fixes

### RAW
- `liveness_probe_exact` (5): Place livenessProbe under the container and include exact path/port/timings.
- `readiness_probe_exact` (5): Place readinessProbe under the container and include exact path/port/timings.
- `selector_match_labels` (5): Specify spec.selector.matchLabels.app must exactly match template label app=webapp.
- `strategy_rolling_update` (5): Set strategy.type to RollingUpdate and include rollingUpdate.maxSurge/maxUnavailable.

### OPT
- No doc fixes suggested (no recurring failures).
