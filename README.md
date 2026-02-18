# DocProof

DocProof is a benchmark-driven documentation quality evaluator for LLM agent tasks.

It compares **RAW docs vs OPT docs** across repeated trials and shows whether optimization actually improves execution quality.

## Project Layout

- `agent-doc-eval/`: evaluation engine, benchmarks, scoring, and CLI
- `docs/`: product docs, architecture, pipeline, and benchmark evidence

## Quick Start

```bash
cd agent-doc-eval
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m src.cli lint --trials 5 --baseline BOTH --benchmark notion_create_page --dry-run --ci
```

## Live Run Example

```bash
cd agent-doc-eval
python3 -m src.cli lint --trials 30 --baseline BOTH --model gpt-4o --benchmark k8s_deployment --ci
```

See `docs/` for architecture, pipeline, and run interpretation.
