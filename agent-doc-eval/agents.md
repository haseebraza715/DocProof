# Agent-Doc Linter Notes

## Commands

- Dry-run Notion:
  - `python3 -m src.cli lint --dry-run --ci --benchmark notion_create_page --trials 5`
- Dry-run K8s:
  - `python3 -m src.cli lint --dry-run --ci --benchmark k8s_deployment --trials 5`
- Live run:
  - `python3 -m src.cli lint --ci --benchmark notion_create_page --trials 20`
- Render report from existing JSON:
  - `python3 -m src.cli report --input reports/latest.json --ci`
- Unit tests:
  - `pytest -q`

## Gate semantics

- `--baseline` controls which conditions run (`RAW`, `OPT`, `BOTH`).
- `--gate-on` controls pass/fail decision conditions (`RAW`, `OPT`, `BOTH`).
- Default gate mode is `RAW`.

## Benchmarks

- `notion_create_page`: existing Notion API payload-shape benchmark.
- `k8s_deployment`: Kubernetes Deployment YAML benchmark.

## Artifacts

Each run writes:
- `reports/runs/<timestamp>/results.json`
- `reports/runs/<timestamp>/report.md`
- `reports/runs/<timestamp>/report.txt`

Latest pointers:
- `reports/latest.json`
- `reports/latest.md`
