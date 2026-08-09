# Portfolio: LLM Doc Evaluator

**One line:** CI-gated documentation reliability evaluator that proves whether a doc rewrite improved LLM agent task completion, with deterministic scoring, provenance fingerprints, and a hard pass/fail threshold.

## CV bullets

- **Problem:** "update the docs" is unverifiable — no one could tell whether a documentation change actually made an AI agent complete its task more reliably.
- **Engineering decision:** built a benchmark-driven evaluator (`lint`/`report` CLI) pairing every task with RAW-prose vs. OPT-spec docs, scoring completions against deterministic weighted checks, gating on aggregates with a real exit code, and adding provenance fingerprints (git commit, input/implementation SHA-256) so fixture data can never be relabeled as live evidence. A fail-closed key check refuses to report green on fabricated data.
- **Evidence:** 187 tests (CLI, scorer, thresholds, reporting, client, end-to-end evidence); ruff + mypy clean; CI matrix Python 3.10–3.12 running unit tests plus dry-run lint of both benchmarks; deterministic dry-run fixtures show RAW 72% → OPT 100% on k8s manifests (zero API keys, offline); gate reproduces exit 0 on OPT / exit 1 on RAW.

## 15-second explanation

A doc rewrite looks better on the page, but did it make an AI agent actually do the task right, repeatedly? This tool runs each benchmark task under two documentation conditions (RAW prose vs. OPT spec), scores every model completion against strict weighted checks, and applies CI thresholds that exit 0 or 1. Fully offline via deterministic `--dry-run` fixtures, with provenance fingerprints on every report so fixtures are never mistaken for live evidence.

## 45-second explanation

The core problem: documentation quality is judged subjectively, and "did this doc change improve the agent?" is a claim nobody can verify. This project turns it into a checked-in test. Each benchmark bundles a task plus two doc conditions; the engine builds prompts, runs N trials per condition through an OpenAI-compatible client, and scores every completion against 200 points of weighted, independent checks (shape, exact values, headers, probes). Aggregates — avg score, perfect rate, named failure taxonomy — are compared against gate thresholds (`min_score`, `min_perfect`, `max_errors`), and the CLI returns 0/1 so CI can gate on it. Engineering highlights: a scripted dry-run client makes CI deterministic and keyless; string-aware JSON extraction (AST parsing with brace-in-string tracking) tolerates messy model output; provenance fingerprints plus a test that pins tracked reports to a fresh deterministic run keep fixture and live evidence rigorously separated; and a fail-closed key check refuses to fabricate green results. Validation: 187 tests, ruff + mypy clean, CI matrix on 3.10–3.12, both benchmarks exercised in CI. Honest limits: fixtures are harness evidence, not model evidence; only two benchmark domains; the OPT condition passes exact spec values, so the bundled delta measures "answer provided vs not".

## Staff-engineer questions (and answers grounded in the code)

**1. How do you keep scoring deterministic across models and runs?**

Scoring is a pure function of completion text: `scorer.py` extracts structured artifacts (via an AST visitor over `requests.post(...)` calls, falling back to the largest JSON-like object) and applies weighted checks — no randomness, no network. Determinism of the *harness* is enforced by the dry-run client (`llm_client.py`), which cycles bundled sample outputs, and by provenance: every run records `git_base_commit`, `worktree_dirty_at_generation`, input hashes, and `implementation_sha256` (a fingerprint over sources, tests, config, and fixtures — `run_experiment.py:_implementation_sha256`). A test regenerates the tracked `latest.json` from a fresh dry run and asserts summaries, per-trial results, and hashes match, so a stale or hand-edited report fails CI. Models themselves vary run-to-run — which is exactly why the tool gates on aggregates over N trials, not single completions.

**2. What does the gate threshold actually guarantee?**

For every condition selected by `--gate-on`, the run must satisfy `avg_percent >= min_score`, `perfect_percent >= min_perfect`, and `error_count <= max_errors` (`thresholds.py:evaluate_thresholds`); the CLI's exit code is 0 iff every checked condition passes, and gating on a condition that wasn't run is rejected at config time. So a PASS means: over N trials of this benchmark and scorer, against this model endpoint, the gated conditions met the configured reliability bar. It does not say the docs are "good" in general — a saturated benchmark (RAW and OPT both near 100%) passes trivially, which is a benchmark-design weakness the docs explicitly flag.

**3. How are fixture results separated from live evidence?**

Four enforced layers: (1) every `results.json` records `meta.dry_run` and `provenance.run_type`; (2) `report.txt` carries a `DRY_RUN=true/false` line; (3) the fail-closed key check in `cli.py:_fail_closed_key_check` raises unless `--dry-run` is explicit (or `DRY_RUN=true`) when no API key exists — a live-looking run can never silently evaluate fixtures; (4) the tracked `reports/latest.json`/`latest.md` are pinned by `test_latest_json_and_md_describe_same_dry_run`, which regenerates them from a fresh deterministic run and compares summaries, results, and provenance hashes. `docs/RESULTS_2026-02-18.md` goes further: it splits verified fixture numbers from a 2026 live record whose raw outputs were lost, and explicitly says the latter must not be cited.

**4. What happens on malformed model output?**

Three defense layers. Client: non-JSON responses raise, `finish_reason=length` (truncation) retries then raises (`llm_client.py`). Run loop: any exception becomes `completion = "ERROR: ..."` with a normalized `error_reason` (e.g. `output_truncated`, `rate_limited_429`) that feeds `error_count` and thus the `max_errors` gate rule — the run completes instead of aborting. Scoring: unparsable code returns `parse_ok=False`, all checks fail individually (per-check isolation: one bad check never zeroes the score), and JSON extraction tolerates fences, prose, and braces inside strings (the brace matcher tracks string/escape state). A garbage completion scores low, the run finishes, and the report names exactly which rules failed.

**5. How would you add a new benchmark?**

Implement `Benchmark` (`benchmarks/base.py`): `load_inputs` (task + raw/opt docs), `build_prompts` (RAW prose vs. OPT spec), `sample_outputs_dir`, and `score_output` returning weighted `Check`s summing to 200; register the ID in `benchmarks/__init__.py`; add `data/benchmarks/<id>/` inputs plus deterministic dry-run samples. The design surfaces two real problems: saturation (if RAW and OPT both hit 100%, the benchmark can't differentiate — docs advise adding harder checks/tasks) and check design bias (checks that embed the exact expected values turn the RAW-vs-OPT delta into "answer provided vs not", which is why the README states this honestly for the bundled benchmarks).
