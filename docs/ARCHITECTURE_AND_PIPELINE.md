# Architecture and Pipeline

## System Components

- `agent-doc-eval/src/agent_doc_eval/cli.py`
  - Handles `lint` and `report` commands
  - Merges CLI arguments and optional `agentdoclint.yaml`
  - Applies threshold gates and returns CI-friendly exit codes

- `agent-doc-eval/src/agent_doc_eval/run_experiment.py`
  - Orchestrates the full trial loop per benchmark and condition
  - Captures completion text, normalized errors, and per-trial scores
  - Returns the report object; the CLI writes artifacts and `latest` pointers

- `agent-doc-eval/src/agent_doc_eval/llm_client.py`
  - Calls OpenAI-compatible `/chat/completions`
  - Includes retry behavior for `429/5xx` and truncated outputs

- `agent-doc-eval/src/agent_doc_eval/benchmarks/*`
  - Defines benchmark-specific loading, prompt construction, and scoring
  - Current benchmarks:
    - `notion_create_page`
    - `k8s_deployment`

- `agent-doc-eval/src/agent_doc_eval/scorer.py` and benchmark scorers
  - Enforces objective checks and weighted score accounting
  - Emits failed checks for actionable diagnostics

- `agent-doc-eval/src/agent_doc_eval/reporting.py`
  - Renders markdown and text outputs for humans and CI logs

## Data Contracts

Each run writes a structured `results.json` with:

- `report.meta`: executed model or null, requested model, benchmark, trials, conditions, dry-run flag
- `report.summary`: aggregated metrics, invalid completions and runtime errors per condition
- `report.results`: trial-level completions and scores
- `gate`: threshold decision and per-condition rule outcomes

## End-to-End Pipeline

```mermaid
flowchart TD
    A[CLI: lint/report] --> B[Load Config and Benchmark]
    B --> C[Build RAW and OPT Prompts]
    C --> D[Trial Loop]
    D --> E[LLM Client Call]
    E --> F[Benchmark Scorer]
    F --> G[Aggregate Summary]
    G --> H[Evaluate Gates]
    H --> I[Write results.json, report.md, report.txt]
    I --> J[Return Exit Code]
```

## Trial Loop Semantics

- RAW and OPT conditions are evaluated independently
- each condition runs `N` trials
- every completion is scored against deterministic checks
- failures are counted and surfaced as named reasons

This loop aggregates scores. Repeated offline fixtures do not measure model variability or documentation effects.

## Artifact Model

Per run:

- `agent-doc-eval/reports/runs/<timestamp>/results.json`
- `agent-doc-eval/reports/runs/<timestamp>/report.md`
- `agent-doc-eval/reports/runs/<timestamp>/report.txt`

Rolling pointers:

- `agent-doc-eval/reports/latest.json`
- `agent-doc-eval/reports/latest.md`

## How to Read Outcomes

- RAW ~= OPT at 100%: benchmark likely saturated (too easy)
- OPT > RAW in fixtures: the prepared answers differ; no documentation effect can be inferred
- recurring failures: inspect the output and check contract; suggestions are fixed templates
