# llm-doc-evaluator

llm-doc-evaluator is a benchmark-driven evaluator that proves whether documentation quality improvements actually increase LLM task reliability.

It compares **RAW docs** vs **OPT docs** over repeated trials, scores outputs with strict checks, and produces decision-ready evidence for CI and product teams.

## Why llm-doc-evaluator

Most doc work is judged by readability, not execution outcomes.
llm-doc-evaluator answers the practical question: **did this doc change improve model behavior?**

## What It Measures

- `avg_score` percentage across trials
- `perfect_rate` percentage across trials
- failure taxonomy (`top_failure_reasons`)
- gate results (`min_score`, `min_perfect`, `max_errors`)

## Repository Layout

- `agent-doc-eval/` Evaluation engine, CLI, benchmarks, scoring, reporting
- `docs/` Product concepts, architecture, pipeline diagrams, and evidence

## Quick Start

```bash
cd agent-doc-eval
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m agent_doc_eval.cli lint --trials 5 --baseline BOTH --gate-on OPT --benchmark notion_create_page --dry-run --ci
```

This quickstart exits `0` because it gates on the optimized sample. To
demonstrate the deliberately failing RAW fixture, use `--gate-on RAW`; that
prints `FINAL=FAIL` and intentionally exits `1`.

## Live Evaluation Example

```bash
cd agent-doc-eval
python3 -m agent_doc_eval.cli lint --trials 30 --baseline BOTH --model gpt-4o --benchmark k8s_deployment --ci
```

## Documentation Map

- `docs/PRODUCT_OVERVIEW.md` Product definition and value proposition
- `docs/ARCHITECTURE_AND_PIPELINE.md` Components, data flow, and artifact model
- `docs/DIAGRAMS.md` Mermaid architecture and workflow diagrams
- `docs/RESULTS_2026-02-18.md` Real benchmark evidence from live runs
