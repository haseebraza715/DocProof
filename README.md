# DocVerdict

Score task outputs and apply a pass/fail gate. The bundled offline demo scores hand-written answers. No model is called, and its scores do not establish that documentation improves model reliability.

[![CI](https://github.com/haseebraza715/doc-verdict/actions/workflows/agent-doc-lint.yml/badge.svg)](https://github.com/haseebraza715/doc-verdict/actions/workflows/agent-doc-lint.yml)

Read the [current offline result](docs/OFFLINE_RESULT_V2.md), including passing and failing examples, or inspect the [generated report](agent-doc-eval/reports/latest.md).

## What it does

DocVerdict builds prompts for a Notion page-creation task or a Kubernetes Deployment task, scores each completion against 200 points of weighted checks, and saves completions, check failures and provenance. The CLI can use an OpenAI-compatible endpoint. `--dry-run` instead cycles the bundled hand-written output files without network calls.

A separate [comparable protocol v2](agent-doc-eval/protocols/v2/README.md) prepares equivalent task information for a future live comparison. It has not been run against a model. The CLI's original documentation inputs remain legacy demonstrations with unequal information and answer examples in OPT.

## Quick start

Requires **Python 3.10 or newer**. This path uses Python 3.12 and an editable install from a checkout because the wheel does not include benchmark data. Installation needs network access for declared dependencies; the dry-run commands then work offline. Python 3.9, including older macOS defaults, is unsupported.

```bash
cd agent-doc-eval
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

# Passing prepared output, no model called. Exit 0.
llm-doc-evaluator lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on OPT --no-update-latest

# Deliberately flawed prepared output. Expected exit 1.
llm-doc-evaluator lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on RAW --no-update-latest

# Second benchmark, corrected newline fixtures. Exit 0.
llm-doc-evaluator lint --dry-run --ci --benchmark notion_create_page --trials 5 --gate-on OPT --no-update-latest

# Re-render saved JSON without calling a model. Exit 0. Without --out-dir the
# report is written beside the input and refuses to replace an existing
# report.md/report.txt; pass --out-dir elsewhere or --overwrite to replace it.
llm-doc-evaluator report --input reports/latest.json --out-dir /tmp/docverdict-rendered --ci --gate-on OPT
```

Without an API key and without explicit offline mode, the CLI refuses a live run. Requested model configuration is recorded separately; dry-run metadata has `model: null`, and terminal/Markdown reports say no model was called.

## What the gate means

`--baseline` selects conditions to run. `--gate-on` selects the candidate whose outputs must clear the bar. In the demo, OPT is the prepared passing candidate and RAW is the flawed control. The compatibility default is RAW, so choose OPT explicitly when that is your candidate. BOTH requires both conditions to pass.

The default bar requires an average weighted score of at least 95%, at least 80% perfect completions, zero provider/runtime errors and zero completions failing mandatory task checks. These are absolute thresholds. They do not compare deltas, estimate significance, or prove that a rewrite helped. A passing static checker also does not prove API acceptance or cluster operation. See the [scoring contract](docs/SCORING_CONTRACT.md) for mandatory checks and limits.

Scores retain partial credit for useful criteria. Empty output can earn the small absence-of-banned-tokens credit but cannot pass. Invalid completions appear separately from provider errors. Historical reports without validity counts retain their old threshold interpretation; rendering them does not rescore their completions.

## Artifacts and provenance

Each `lint` writes `agent-doc-eval/reports/runs/<timestamp>/{results.json,report.md,report.txt}`. `--out-dir` chooses another directory. Unless `--no-update-latest` is set, it also updates `reports/latest.json` and `latest.md`.

JSON includes full prepared completions, per-check scores, mandatory failures, aggregate counts, candidate gate, requested/executed model metadata, Git base revision, `git_available`, dirty-state flag and input/implementation/fixture hashes. Without a Git checkout (for example a source archive) `git_available` is `false` and `worktree_dirty_at_generation` is `"unknown"`; with one it is a bool. A base commit alone does not reproduce uncommitted changes; the candidate patch and hashes identify those separately. Suggestions are fixed templates keyed by failed checks, not model diagnoses.

Legacy data and [legacy results](agent-doc-eval/reports/legacy/33a3811/README.md) are preserved. The [dated results note](docs/RESULTS_2026-02-18.md) also contains an unverifiable live summary whose raw outputs were lost. Do not cite it as live evidence.

## Implementation

The Python package is `agent-doc-eval/src/agent_doc_eval/`:

- `cli.py` merges configuration, writes artifacts and maps gate results to exit codes.
- `benchmarks/` loads task inputs, builds prompts and selects scorers/fixtures.
- `llm_client.py` calls an endpoint or loads offline samples.
- `scorer.py` statically parses Python request bodies, scores fields and aggregates failures.
- `run_experiment.py` loops through trials and records provenance.
- `thresholds.py` and `reporting.py` apply the gate and render results.

Generated Python is never executed; YAML is never deployed. The supported AST subset and task fields are narrower than full API validation. Adding a benchmark requires implementing its input loader, prompts, fixtures and checks.

Further reading: [architecture](docs/ARCHITECTURE_AND_PIPELINE.md), [diagrams](docs/DIAGRAMS.md), [product overview](docs/PRODUCT_OVERVIEW.md).

## Checks and terminal demo

```bash
cd agent-doc-eval
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/mypy src tests
```

CI defines Python 3.10, 3.11 and 3.12 checks plus both offline examples. The v2 candidate was verified locally on Python 3.12; this does not report a new CI run.

From the repository root, `bash scripts/demo.sh` runs both passing fixtures and the failing RAW gate, checking exit codes. It may install dependencies on first use. Existing recordings under `assets/demo/` predate scoring contract v2 and are historical; they are removed from this primary visitor path. New recording work is deferred.

## Limitations

Only two task domains are covered. Repeated fixtures are repeated hand-written answers, not independent model samples. No live effect, sampling uncertainty or model generalization has been measured. A live experiment needs separate authorization, a selected endpoint/model, archived completions and the comparable protocol, rather than the legacy CLI prompts.

## License

MIT. Existing author and license holder fields are preserved pending owner review.
