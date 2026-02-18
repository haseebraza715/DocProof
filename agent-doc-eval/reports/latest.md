# Agent Doc Lint Report

- Benchmark: `k8s_deployment`
- Model: `gpt-4o`
- Trials: `30`
- Dry run: `False`
- Gate on: `RAW`
- Final: `FAIL`

## Summary

| Condition | Avg % | Perfect % | Errors |
|---|---:|---:|---:|
| RAW | 96.00% | 0.00% | 0 |
| OPT | 100.00% | 100.00% | 0 |

## Gate Results

- `RAW`: `FAIL` (failed rules: `min_perfect`)

## Threshold Checks

- `min_score >= 95`: RAW=`OK` OPT=`OK`
- `min_perfect >= 80`: RAW=`FAIL` OPT=`OK`
- `max_errors <= 0`: RAW=`OK` OPT=`OK`

## Top Failure Reasons

### RAW
- `security_context_non_root`: 30

### OPT
- None

## Recommended Doc Fixes

### RAW
- `security_context_non_root` (30): Set template.spec.securityContext.runAsNonRoot: true.

### OPT
- No doc fixes suggested (no recurring failures).
