# llm-doc-evaluator

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

**Prove a doc change actually improved model behavior — or block it in CI.**

![llm-doc-evaluator demo](docs/demo.gif)

## ▶ Try it in 60 seconds

```bash
git clone https://github.com/haseebraza715/llm-doc-evaluator.git
cd llm-doc-evaluator
cd agent-doc-eval
python3 -m venv .venv
source .venv/bin/activate
cd .. && ./scripts/demo.sh
```

**What you'll see:**

- **RAW docs** (unoptimized) score 72% average and 0% perfect — the same 4 named check failures recur on every trial.
- **OPT docs** (rewritten) score 100% average, 100% perfect, zero failures. Same task, same model — only the documentation changed.
- **The gate** — gating on OPT exits `PASS` (0); the same run gated on RAW deliberately exits `FAIL` (1) — the CI guardrail, demonstrated.

The demo is a fully offline `--dry-run`: deterministic sample outputs, zero API keys, no model traffic. Live runs need an OpenAI-compatible key (`OPENAI_API_KEY` or `OPENROUTER_API_KEY`); without one, the CLI refuses to run rather than silently report fabricated results.

## Why

Most doc work is judged by readability — does the prose read well? Readability says nothing about whether a doc made an AI agent complete a task correctly. This evaluator judges docs by **execution outcomes**: same task, same model, repeated trials, strict checks — and the verdict is a number with an exit code.

## What it does

- **RAW vs OPT head-to-head** — the same task and model under unoptimized vs optimized documentation.
- **Strict, deterministic scoring** — 200 weighted checks per completion: shape, headers, payload, probes, and more.
- **Failure taxonomy** — recurring named failures, so you know exactly which doc section to fix.
- **A real gate** — `min_score`, `min_perfect`, `max_errors` thresholds with exit code `0`/`1`.
- **CI mode** — `lint --ci` prints a machine-readable report and fails the build on regression.
- **Deterministic dry-run** — bundled sample outputs and fixtures; no API key required.
- **Bundled benchmarks** — `k8s_deployment` and `notion_create_page` ship with the engine.

## How it works

Repeated trials run each benchmark against both document conditions; every completion is scored against strict checks. Results are summarized into `avg_score`, `perfect_rate`, and a failure taxonomy, then compared against gate thresholds. The gate maps to an exit code — pass on the optimized docs, fail on the unoptimized ones.

## CLI in one minute

```bash
cd agent-doc-eval
source .venv/bin/activate

# Optimized docs clear the gate (exit 0)
python3 -m agent_doc_eval.cli lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on OPT

# Unoptimized docs fail it (exit 1)
python3 -m agent_doc_eval.cli lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on RAW

# Live run (needs an API key; drop --dry-run)
python3 -m agent_doc_eval.cli lint --ci --benchmark notion_create_page --trials 20

# Re-render a report from a saved run
python3 -m agent_doc_eval.cli report --input reports/latest.json --ci --gate-on OPT
```

Every run writes `reports/runs/<timestamp>/` with `results.json`, `report.md`, and `report.txt` (a CI-friendly log line that includes `DRY_RUN=true/false` so results are self-labeling).

## Gate semantics

- `--baseline` controls which conditions run: `RAW`, `OPT`, or `BOTH`.
- `--gate-on` controls which conditions decide pass/fail (`RAW` default).
- Default thresholds: `min_score=95`, `min_perfect=80`, `max_errors=0` — all inclusive; any missed bound fails the gate.

## Development

```bash
cd agent-doc-eval
source .venv/bin/activate
pytest -q        # 43 tests
ruff check .     # lint
```

## Quick facts

| | |
|---|---|
| Language | Python 3.10+ |
| Dependencies | openai, PyYAML, python-dotenv, pytest (dev) |
| Offline? | Yes — `--dry-run` uses bundled fixtures, no network |
| License | MIT |

## Documentation Map

- `agent-doc-eval/README.md` — engine usage, CLI reference, gate semantics
- `docs/PRODUCT_OVERVIEW.md` — product definition and value proposition
- `docs/ARCHITECTURE_AND_PIPELINE.md` — components, data flow, and artifact model
- `docs/DIAGRAMS.md` — Mermaid architecture and workflow diagrams
- `docs/RESULTS_2026-02-18.md` — real benchmark evidence from live runs
- `scripts/demo.sh` — the one-command offline demo
