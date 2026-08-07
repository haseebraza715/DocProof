# llm-doc-evaluator

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)

**Prove a doc change improved model behavior, or block it in CI.**

<video controls autoplay muted loop playsinline width="100%" src="https://github.com/haseebraza715/llm-doc-evaluator/raw/main/docs/demo.mp4"></video>

Prefer a GIF? [docs/demo.gif](docs/demo.gif)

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

- **RAW docs** (unoptimized) score 72% average and 0% perfect: the same 4 named check failures recur on every trial.
- **OPT docs** (rewritten) score 100% average, 100% perfect, zero failures. Same task, same model: only the documentation changed.
- **The gate**: gating on OPT exits `PASS` (0); the same run gated on RAW deliberately exits `FAIL` (1). The CI guardrail, demonstrated.

The demo is a fully offline `--dry-run`: deterministic sample outputs, zero API keys, no model traffic. Live runs need an OpenAI-compatible key (`OPENAI_API_KEY` or `OPENROUTER_API_KEY`); without one, the CLI refuses to run rather than silently report fabricated results.

## What it does

- **RAW vs OPT head-to-head**: same task and model under unoptimized vs optimized docs.
- **Strict, deterministic scoring**: 200 weighted checks per completion: shape, headers, payload, probes, and more.
- **Failure taxonomy**: recurring named failures, so you know exactly which doc section to fix.
- **A real gate**: `min_score`, `min_perfect`, `max_errors` thresholds with exit code `0`/`1`.
- **CI mode**: `lint --ci` prints a machine-readable report and fails the build on regression.
- **Bundled benchmarks**: `k8s_deployment` and `notion_create_page` ship with the engine.

## How it works

Repeated trials run each benchmark against both document conditions; every completion is scored against strict checks. Results are summarized into `avg_score`, `perfect_rate`, and a failure taxonomy, then compared against gate thresholds. The gate maps to an exit code: pass on the optimized docs, fail on the unoptimized ones.

## Quick facts

| | |
|---|---|
| Language | Python 3.10+ |
| Dependencies | openai, PyYAML, python-dotenv, pytest (dev) |
| Offline? | Yes: `--dry-run` uses bundled fixtures, no network |
| License | MIT |

## Links

- `agent-doc-eval/README.md`: engine usage, CLI reference, gate semantics
- `docs/PRODUCT_OVERVIEW.md`: product definition and value proposition
- `docs/ARCHITECTURE_AND_PIPELINE.md`: components, data flow, and artifact model
- `scripts/demo.sh`: the one-command offline demo
