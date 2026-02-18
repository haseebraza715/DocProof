# Agent Doc Lint Report

- Model: `arcee-ai/trinity-large-preview:free`
- Trials: `20`
- Dry run: `False`
- Baseline gate: `BOTH`
- Final: `FAIL`

## Summary

| Condition | Avg % | Perfect % | Errors |
|---|---:|---:|---:|
| RAW | 90.00% | 0.00% | 0 |
| OPT | 100.00% | 100.00% | 0 |

## Threshold Checks

- `min_score >= 95`: RAW=`FAIL` OPT=`OK`
- `min_perfect >= 80`: RAW=`FAIL` OPT=`OK`
- `max_errors <= 0`: RAW=`OK` OPT=`OK`

## Top Failure Reasons

### RAW
- `status_uses_status_shape_exactly`: 20

### OPT
- None

## Recommended Doc Fixes

### RAW
- `status_uses_status_shape_exactly` (20): Docs/spec must state Notion Status property uses {'status': {'name': ...}} and include a concrete example.

### OPT
- No doc fixes suggested (no recurring failures).
