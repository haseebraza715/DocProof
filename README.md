# LLM Doc Evaluator

> Deterministic, CI-gated evaluation of agent docs: a doc change either clears a hard pass/fail threshold or it doesn't.

[![CI](https://github.com/haseebraza715/llm-doc-evaluator/actions/workflows/agent-doc-lint.yml/badge.svg)](https://github.com/haseebraza715/llm-doc-evaluator/actions/workflows/agent-doc-lint.yml)

<p align="center"><img src="assets/demo/demo.gif" alt="Demo" width="720"></p>

Watch the full demo: [demo.mp4](assets/demo/demo.mp4)

## Why this exists

"Update the docs" is unverifiable: no one can tell whether a doc rewrite actually made an AI agent better at its job. This project turns that question into a checked-in test: each benchmark pairs a task with two doc conditions (RAW as-shipped prose, OPT rewritten spec), runs both against the same model, and gates the scored results on CI with a real exit code.

## What it does

- **Benchmarks:** `k8s_deployment` and `notion_create_page` ship with task inputs, prompt construction, and per-benchmark check lists; `agentdoclint.yaml` sets trials, model, and thresholds.
- **Deterministic scoring:** every completion is scored by strict weighted checks (200 points: shape, exact values, headers, probes), producing avg score, perfect rate, and a named failure taxonomy.
- **CI gate:** `lint` compares results against `min_score` / `min_perfect` / `max_errors` and exits `0`/`1`; `--ci` prints a machine-readable report line. `--dry-run` evaluates bundled sample outputs, so CI runs with zero API keys and zero model traffic.
- **Provenance fingerprints:** every run records the git commit, worktree state, input hashes, and an implementation SHA-256.
- **Reports:** per-run `results.json` / `report.md` / `report.txt`, rolling `latest.json` / `latest.md` pointers, and a `report` command that re-renders from JSON without model calls.

## Architecture

```
config (CLI args + agentdoclint.yaml) ──► benchmark ──► LLM client ──► scorer
                                             │         (live or        │ 200 pts /
                                             │          dry-run)       │ completion
                                             ▼                          ▼
                                    prompts: RAW/OPT           summary (avg, perfect,
                                                                  failure taxonomy)
                                                                      │
                                     results.json / report.md /        ▼
                                     report.txt (+ provenance) ◄── threshold gate
                                                                      │
                                                                      ▼
                                                                    exit code 0/1
```

Module map (`agent-doc-eval/src/agent_doc_eval/`):

- `cli.py`: `lint` / `report` commands, config merge, gate-to-exit-code
- `benchmarks/`: benchmark inputs, prompt construction, per-benchmark checks
- `llm_client.py`: OpenAI-compatible chat client (retries, truncation handling) + dry-run sample loader
- `scorer.py`: weighted checks and structured-artifact extraction from completions
- `run_experiment.py`: trial loop, aggregation, provenance fingerprints
- `thresholds.py` / `reporting.py`: gate rules and report rendering

Deep dives: [ARCHITECTURE_AND_PIPELINE.md](docs/ARCHITECTURE_AND_PIPELINE.md), [DIAGRAMS.md](docs/DIAGRAMS.md), [PRODUCT_OVERVIEW.md](docs/PRODUCT_OVERVIEW.md).

## Quick start

```
cd agent-doc-eval
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"

llm-doc-evaluator lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on OPT --no-update-latest
llm-doc-evaluator lint --dry-run --ci --benchmark notion_create_page --gate-on OPT --no-update-latest   # second benchmark
llm-doc-evaluator report --input reports/latest.json --ci --gate-on OPT              # re-render, no model calls
```

Live runs use an OpenAI-compatible endpoint (`OPENAI_API_KEY` or `OPENROUTER_API_KEY`). Without a key the CLI refuses to run live rather than silently evaluating fixtures; pass `--dry-run` explicitly to opt into the offline mode.

## Demo

```bash
bash scripts/demo/demo_body.sh   # run the demo flow live
bash scripts/demo/record.sh      # regenerate the recording + mp4/gif
```

The demo walks: benchmark inputs (RAW prose vs. OPT spec) → `lint --dry-run` per-trial scores → gate verdict `FINAL=PASS` → `report` rendered from the saved results JSON. All output is real CLI output; the dry-run fixtures are deterministic, so a recording reproduces byte-for-byte.

## Technical decisions

- **Dry-run mode with a scripted client:** `--dry-run` swaps the network client for a loader that cycles bundled sample outputs. Both modes share the same trial loop, scorer, and gate, so the dry run validates the harness itself rather than asserting anything about a model.
- **String-aware JSON extraction:** the scorer walks `requests.post(...)` calls with an AST visitor and falls back to the largest JSON-like object. Its brace matcher tracks string and escape state, so braces inside strings can't corrupt extraction.
- **Per-check isolation:** checks are weighted and independent: one failed check never zeroes the score. Weighted checks summing to 200 points keep a single comparable score while the named-failure taxonomy survives.
- **Provenance fingerprints:** each run records the git base commit, worktree-dirty flag, hashes of inputs and sample outputs, and a SHA-256 over executable sources, tests, and fixtures. Tracked reports are pinned by tests to match a fresh deterministic run.
- **Fail-closed key check:** no API key plus no `--dry-run` is a hard error: the CLI would rather fail a build than report green on fabricated data the user believes is real.

## Validation

187 tests across CLI, scoring, thresholds, reporting, client, and end-to-end evidence; ruff and mypy clean; CI runs the Python 3.10/3.11/3.12 matrix with unit tests plus dry-run lint of both benchmarks. Run locally: `cd agent-doc-eval && .venv/bin/python -m pytest tests -q --no-header`.

## Limitations

- **Fixtures are not live evidence** — the checked-in `reports/latest.*` and `docs/RESULTS_2026-02-18.md` numbers come from deterministic dry-run fixtures, and the RESULTS doc itself disclaims the older live record (raw outputs were lost). These verify the harness, scorer, and gate — not any model's behavior. A live run requires an OpenAI-compatible endpoint and archiving of raw outputs.
- **Benchmark coverage is two domains:** Kubernetes manifest generation and Notion API payloads. Generalizing a verdict across doc types requires more benchmarks.
- **The OPT condition embeds exact target values:** the bundled benchmarks pass the precise spec in the OPT prompt, so RAW-vs-OPT measures "answer provided vs not", not prose quality per se.
- **Scoring is benchmark-specific:** checks encode each task's expected shapes; adding a benchmark means writing its checks.
- **Small gold set:** dry-run fixtures are hand-crafted sample outputs cycled across trials; per-trial repetition is expected, not evidence of model determinism.

## License

MIT
