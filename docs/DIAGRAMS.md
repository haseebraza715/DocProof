# llm-doc-evaluator Diagrams

## High-Level Architecture

```mermaid
flowchart LR
    U[User or CI] --> CLI[CLI Layer\nsrc/cli.py]
    CLI --> ORCH[Orchestrator\nsrc/run_experiment.py]
    ORCH --> BM[Benchmarks\nsrc/benchmarks/*]
    ORCH --> LLM[LLM Client\nsrc/llm_client.py]
    BM --> SC[Scoring Logic\nscorer plus benchmark checks]
    LLM --> SC
    SC --> REP[Reporting\nsrc/reporting.py]
    REP --> OUT[Run Artifacts\nreports/runs/<timestamp>]
    OUT --> DEC[Gate Decision\npass or fail]
```

## Execution Sequence (Lint)

```mermaid
sequenceDiagram
    participant User as User/CI
    participant CLI as cli.py
    participant Run as run_experiment.py
    participant BM as Benchmark Module
    participant LLM as llm_client.py
    participant Score as Scorer
    participant Report as reporting.py

    User->>CLI: lint --benchmark X --baseline BOTH --trials N
    CLI->>Run: run(trials, model, benchmark, conditions)
    Run->>BM: load_inputs() and build_prompts()
    loop condition in RAW/OPT and trial in 1..N
        Run->>LLM: generate(prompt)
        LLM-->>Run: completion text
        Run->>Score: score_output(condition, completion)
        Score-->>Run: weighted checks and failures
    end
    Run-->>CLI: report object (meta, summary, results)
    CLI->>Report: build report.md/report.txt
    CLI-->>User: CI output + exit code
```

## RAW vs OPT Decision Logic

```mermaid
flowchart TD
    A[Run RAW and OPT Trials] --> B[Compute avg_score and perfect_rate]
    B --> C{Saturation?\nRAW and OPT both near 100}
    C -->|Yes| D[Benchmark weak for differentiation]
    C -->|No| E{OPT materially higher?}
    E -->|Yes| F[Optimization adds measurable value]
    E -->|No| G[Optimization not yet justified]
    F --> H[Promote docs and harden benchmark set]
    D --> I[Add harder checks and tasks]
    G --> J[Refine OPT spec and rerun]
```
