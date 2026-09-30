# DocVerdict Diagrams

## High-Level Architecture

```mermaid
flowchart LR
    U[User or CI] --> CLI[CLI Layer\nsrc/agent_doc_eval/cli.py]
    CLI --> ORCH[Orchestrator\nsrc/agent_doc_eval/run_experiment.py]
    ORCH --> BM[Benchmarks\nsrc/agent_doc_eval/benchmarks/*]
    ORCH --> LLM[LLM Client\nsrc/agent_doc_eval/llm_client.py]
    BM --> SC[Scoring Logic\nscorer plus benchmark checks]
    LLM --> SC
    SC --> REP[Reporting\nsrc/agent_doc_eval/reporting.py]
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

## Candidate gate

```mermaid
flowchart TD
    A[Choose candidate with gate-on] --> B[Check absolute score and perfect-rate thresholds]
    B --> C[Check runtime errors and mandatory task validity]
    C --> D[PASS or FAIL with exit code]
```

The gate does not test a documentation delta or its significance. Fixture gaps are prepared-answer differences. [Protocol v2](../agent-doc-eval/protocols/v2/README.md) is prepared for a future comparison, with no live results.
