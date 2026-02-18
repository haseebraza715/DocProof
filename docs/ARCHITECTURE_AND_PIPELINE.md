# Architecture and Pipeline

## Main Components

- `agent-doc-eval/src/cli.py`
  - Entry point for `lint` and `report` commands
  - Merges CLI args + optional YAML config
  - Applies pass/fail thresholds

- `agent-doc-eval/src/run_experiment.py`
  - Runs benchmark trials for selected conditions (`RAW`, `OPT`, or both)
  - Collects completions and scoring outputs
  - Persists structured reports

- `agent-doc-eval/src/llm_client.py`
  - Calls OpenAI-compatible `/chat/completions`
  - Retry handling for transient failures and truncation

- `agent-doc-eval/src/benchmarks/*`
  - Benchmark-specific loading, prompt construction, and scoring
  - Current benchmark IDs:
    - `notion_create_page`
    - `k8s_deployment`

- `agent-doc-eval/src/scorer.py` and benchmark scorers
  - Encodes objective checks and weighted scoring
  - Produces failed-check taxonomy for diagnosis

- `agent-doc-eval/src/reporting.py`
  - Formats markdown and text reports

## End-to-End Flow

1. Choose benchmark and conditions (`RAW` and/or `OPT`)
2. Build prompt per condition from benchmark assets
3. Run N trials through the selected model
4. Score each completion against strict checks
5. Aggregate summary metrics
6. Evaluate thresholds (min score, min perfect, max errors)
7. Write artifacts for analysis and CI

## Artifact Outputs

Per run:

- `agent-doc-eval/reports/runs/<timestamp>/results.json`
- `agent-doc-eval/reports/runs/<timestamp>/report.md`
- `agent-doc-eval/reports/runs/<timestamp>/report.txt`

Latest aliases:

- `agent-doc-eval/reports/latest.json`
- `agent-doc-eval/reports/latest.md`

## Practical Interpretation

- If both RAW and OPT saturate at 100, benchmark may be too easy.
- If OPT has a stable lift with lower failure counts, optimization is useful.
- Use failure reasons to prioritize doc/spec fixes.
