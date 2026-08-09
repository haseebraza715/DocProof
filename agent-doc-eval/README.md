# LLM Doc Evaluator — engine

This directory holds the `llm-doc-evaluator` package (benchmarks, scorer, CLI, CI gate). For the full story — why it exists, architecture, demo, validation, limitations — read the [repository README](../README.md).

## Install

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

## CLI

```bash
llm-doc-evaluator lint   --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on OPT
llm-doc-evaluator report --input reports/latest.json --ci --gate-on OPT
```

Key flags:

| Flag | Meaning | Default |
|---|---|---|
| `--benchmark` | `k8s_deployment` \| `notion_create_page` | `notion_create_page` |
| `--baseline` | conditions to run: `RAW` \| `OPT` \| `BOTH` | `BOTH` |
| `--gate-on` | conditions that decide pass/fail | `RAW` |
| `--min-score` / `--min-perfect` / `--max-errors` | gate thresholds | `95` / `80` / `0` |
| `--dry-run` | evaluate bundled sample outputs (no network) | off |
| `--ci` | machine-readable report lines | off |

Exit code: `0` = pass, `1` = fail. Gating on the deliberately imperfect RAW fixtures prints `FINAL=FAIL` and exits `1`; gating on OPT exits `0`.

Without an API key (`OPENAI_API_KEY` / `OPENROUTER_API_KEY`) the CLI refuses a live run and exits with an error instead of silently substituting sample data. Pass `--dry-run` explicitly for offline mode. Every report includes `DRY_RUN=true/false` and a provenance block so evidence is self-labeling.

## Outputs

Each `lint` run writes `reports/runs/<YYYYMMDD_HHMMSS>/{results.json,report.md,report.txt}` and updates the rolling pointers `reports/latest.json` / `reports/latest.md` (suppress with `--no-update-latest`).

## Optional config

A root `agentdoclint.yaml` merges with CLI flags (CLI wins):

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
.venv/bin/python -m pytest tests -q --no-header
.venv/bin/ruff check .
.venv/bin/mypy src tests
```

## CI

Repository workflow `.github/workflows/agent-doc-lint.yml` runs the Python 3.10/3.11/3.12 matrix: ruff + mypy + unit tests, dry-run lint of both benchmarks, and artifact upload of `reports/runs/`.
