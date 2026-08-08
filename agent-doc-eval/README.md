# agent-doc-eval (Doc Linter MVP)

`agent-doc-eval` is a CI-friendly Doc Linter that measures whether docs are agent-ready by running repeated RAW vs OPT evaluations and threshold gates.

## Benchmarks

- `notion_create_page` (default)
- `k8s_deployment`

## CLI

### Lint

```bash
python3 -m agent_doc_eval.cli lint --dry-run --ci --benchmark notion_create_page --trials 5 --gate-on OPT --no-update-latest
python3 -m agent_doc_eval.cli lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on OPT --no-update-latest
```

Key flags:
- `--benchmark notion_create_page|k8s_deployment`
- `--baseline RAW|OPT|BOTH` (which conditions to run)
- `--gate-on RAW|OPT|BOTH` (which conditions decide pass/fail)
  - default: `RAW` (CI-focused)
- `--min-score` default `95`
- `--min-perfect` default `80`
- `--max-errors` default `0`

Examples:
- Gate only on RAW (default):
  - `python3 -m agent_doc_eval.cli lint --ci --dry-run --benchmark notion_create_page --gate-on RAW --no-update-latest`
- Gate on BOTH:
  - `python3 -m agent_doc_eval.cli lint --ci --dry-run --benchmark notion_create_page --gate-on BOTH --no-update-latest`

Exit code:
- `0` = pass
- `1` = fail

The optimized quickstarts above exit `0`. RAW dry-run samples are deliberately
imperfect; gating on RAW is a failure demonstration and normally exits `1`.

Without an API key (`OPENAI_API_KEY` / `OPENROUTER_API_KEY`) the CLI refuses to
run a "live" evaluation and exits with an error instead of silently substituting
sample data. Pass `--dry-run` explicitly to use the offline fixtures. Every
`report.txt` includes a `DRY_RUN=true/false` line so CI output is self-labeling.

### Report

Render report files from an existing results JSON (no model calls):

```bash
python3 -m agent_doc_eval.cli report --input reports/latest.json --ci --gate-on BOTH
```

## Outputs

Each lint run writes:
- `reports/runs/<YYYYMMDD_HHMMSS>/results.json`
- `reports/runs/<YYYYMMDD_HHMMSS>/report.md`
- `reports/runs/<YYYYMMDD_HHMMSS>/report.txt`

Also updates:
- `reports/latest.json`
- `reports/latest.md`

## Optional config file

Optional root file: `agentdoclint.yaml`

```yaml
trials: 20
benchmark: notion_create_page
baseline: BOTH
gate_on: RAW
min_score: 95
min_perfect: 80
max_errors: 0
model: arcee-ai/trinity-large-preview:free
```

## Tests

```bash
pytest -q
```

## CI

Workflow: repository-root `.github/workflows/agent-doc-lint.yml`

It runs:
- dry-run Notion lint
- dry-run K8s lint
- optional live Notion + K8s lint when API key secrets exist
- artifact upload of `reports/runs/`
