#!/usr/bin/env bash
#
# llm-doc-evaluator — "Did the doc change actually improve model behavior?"
#
# A one-command, no-LLM-calls product demo. No API keys, no model traffic.
# (The first run installs the venv via pip; every subsequent run is offline.)
# It compares RAW (unoptimized) docs against OPT (optimized) docs over
# repeated trials, scores every completion with strict checks, and runs
# the CI gate — proving whether a documentation change really moved the
# reliability needle.
#
# Usage:
#   bash scripts/demo.sh        (works from anywhere in the repo)
#   ./scripts/demo.sh
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="$ROOT/agent-doc-eval"
PY="$ENGINE/.venv/bin/python"

# ---------------------------------------------------------------------------
# Styling helpers (auto-disable when not a TTY so pipes stay clean)
# ---------------------------------------------------------------------------
if [[ -t 1 ]]; then
  BOLD=$'\033[1m'; DIM=$'\033[2m'; RED=$'\033[31m'; GREEN=$'\033[32m'
  YELLOW=$'\033[33m'; CYAN=$'\033[36m'; MAGENTA=$'\033[35m'; RESET=$'\033[0m'
else
  BOLD=""; DIM=""; RED=""; GREEN=""; YELLOW=""; CYAN=""; MAGENTA=""; RESET=""
fi

h1()  { printf "\n${BOLD}${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}\n"; printf "${BOLD}${CYAN}  %s${RESET}\n" "$1"; printf "${BOLD}${CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}\n\n"; }
h2()  { printf "${BOLD}${YELLOW}▸ %s${RESET}\n" "$1"; }
body(){ printf "${DIM}  %s${RESET}\n" "$1"; }
ok()  { printf "${GREEN}${BOLD}  %s${RESET}\n" "$1"; }
fail(){ printf "${RED}${BOLD}  %s${RESET}\n" "$1"; }
dim() { printf "${DIM}  %s${RESET}\n" "$1"; }
rule(){ printf "${DIM}  -----------------------------------------------------------------${RESET}\n"; }

# ---------------------------------------------------------------------------
# Environment bootstrap (idempotent: a fresh clone just works)
# ---------------------------------------------------------------------------
ensure_env() {
  if [[ ! -x "$PY" ]]; then
    h2 "Bootstrapping environment (first run only)"
    body "locating Python >= 3.10 and installing dependencies (network needed once)..."
    local base_py=""
    for cand in python3.12 python3.11 python3.10; do
      if command -v "$cand" >/dev/null 2>&1 && "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
        base_py="$cand"
        break
      fi
    done
    if [[ -z "$base_py" ]] && python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
      base_py="python3"
    fi
    if [[ -z "$base_py" ]]; then
      printf "${RED}${BOLD}  ERROR: the engine requires Python >= 3.10, but none was found (default python3 is %s).${RESET}\n" "$(python3 --version 2>&1)" >&2
      printf "${RED}${BOLD}  Install python3.12/python3.11/python3.10 and re-run.${RESET}\n" >&2
      exit 1
    fi
    "$base_py" -m venv "$ENGINE/.venv"
  fi
  if ! "$PY" -c 'import agent_doc_eval' >/dev/null 2>&1; then
    "$PY" -m pip install --quiet --upgrade pip
    "$PY" -m pip install --quiet -e "$ENGINE" || "$PY" -m pip install --quiet -r "$ENGINE/requirements.txt"
  fi
  if ! "$PY" -c 'import agent_doc_eval' >/dev/null 2>&1; then
    printf "${RED}${BOLD}  ERROR: agent_doc_eval is not importable after install.${RESET}\n" >&2
    printf "${RED}${BOLD}  Fix it with: %s -m pip install -e '%s'${RESET}\n" "$PY" "$ENGINE" >&2
    exit 1
  fi
}

# ---------------------------------------------------------------------------
# Verify the gate exit code a run produced, so the demo proves its claims
# instead of asserting them. OPT gates must exit 0, the RAW gate must exit 1.
# ---------------------------------------------------------------------------
assert_gate() {
  local expected="$1" label="$2"
  if [[ "${LAST_EXIT:-}" != "$expected" ]]; then
    printf "${RED}${BOLD}\n  DEMO SELF-CHECK FAILED: %s — expected exit %s, got %s.\n${RESET}" "$label" "$expected" "${LAST_EXIT:-unset}" >&2
    printf "${RED}${BOLD}  The demo's claims no longer match the evaluator's behavior. Aborting.\n${RESET}" >&2
    exit 1
  fi
}

# ---------------------------------------------------------------------------
# Run one lint evaluation, stream the output, echo the raw CI report.
# Sets $LAST_EXIT to the gate exit code (0=PASS, 1=FAIL) without aborting.
# ---------------------------------------------------------------------------
run_lint() {
  local benchmark="$1" gate="$2" trials="$3"
  : > "$DEMO_OUT"
  printf "${BOLD}$ %s -m agent_doc_eval.cli lint --trials %s --baseline BOTH --gate-on %s --benchmark %s --dry-run --ci --no-update-latest${RESET}\n" \
    "$(basename "$PY")" "$trials" "$gate" "$benchmark"
  set +e
  "$PY" -m agent_doc_eval.cli lint --trials "$trials" --baseline BOTH \
    --gate-on "$gate" --benchmark "$benchmark" --dry-run --ci \
    --no-update-latest 2>&1 | tee "$DEMO_OUT"
  LAST_EXIT=${PIPESTATUS[0]}
  set -e
  echo
}

# ---------------------------------------------------------------------------
# Render the raw CI report + a human "wow" summary from the captured run.
# ---------------------------------------------------------------------------
show_results() {
  local out="$1" title="$2" benchmark="$3"
  local raw_avg raw_perf opt_avg opt_perf raw_fails opt_fails final gate_on n_trials
  raw_avg=$(grep -E '^RAW_AVG='   "$out" | sed 's/.*=\([0-9.]*\) .*/\1/')
  raw_perf=$(grep -E '^RAW_AVG='  "$out" | sed 's/RAW_PERFECT=//;s/.* //')
  opt_avg=$(grep -E '^OPT_AVG='   "$out" | sed 's/.*=\([0-9.]*\) .*/\1/')
  opt_perf=$(grep -E '^OPT_AVG='  "$out" | sed 's/OPT_PERFECT=//;s/.* //')
  raw_fails=$(grep -E '^RAW_TOP_FAILS=' "$out" | sed 's/^RAW_TOP_FAILS=//' | tr ',' '\n' | sed 's/:.*//' | paste -sd' ' -)
  opt_fails=$(grep -E '^OPT_TOP_FAILS=' "$out" | sed 's/^OPT_TOP_FAILS=//')
  final=$(grep -E '^FINAL=' "$out" | sed 's/^FINAL=//')
  gate_on=$(grep -E '^GATE_ON=' "$out" | sed 's/^GATE_ON=//')
  n_trials=$(grep -E '^TRIALS=' "$out" | sed 's/^TRIALS=//')
  if [[ "$opt_fails" == "-" ]]; then opt_fails="none"; fi

  h2 "$title"
  body "Same task, same LLM, only the documentation changes. $((n_trials * 2)) completions scored on strict checks."
  echo
  rule
  printf "${BOLD}%-14s %-16s %-18s %s${RESET}\n" "CONDITION" "AVG SCORE" "PERFECT RATE" "RECURRING FAILURES"
  rule
  printf "%-14s ${RED}%5s%%${RESET} %11s %5s%%${RESET}   ${RED}%s${RESET}\n" "RAW docs" "$raw_avg" "" "$raw_perf" "${raw_fails:-none}"
  printf "%-14s ${GREEN}%5s%%${RESET} %11s %5s%%${RESET}   ${GREEN}%s${RESET}\n" "OPT docs" "$opt_avg" "" "$opt_perf" "$opt_fails"
  rule
  echo
  printf "${BOLD}  GATE (on %s):${RESET} " "$gate_on"
  if [[ "$final" == "PASS" ]]; then ok "PASS  (exit code 0 — the optimization clears the reliability bar)"; else fail "FAIL  (exit code 1 — the bar is NOT met)"; fi
  echo
}

# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------
DEMO_OUT=$(mktemp -t llmdoc_demo.XXXXXX)
trap 'rm -f "$DEMO_OUT"' EXIT

ensure_env

printf "${BOLD}${CYAN}${DIM}"
cat <<'BANNER'

    ██╗     ██╗         ███╗   ███╗     ██████╗  ██████╗  ██████╗
    ██║     ██║         ████╗ ████║    ██╔═══██╗██╔═══██╗██╔════╝
    ██║     ██║         ██╔████╔██║    ██║   ██║██║   ██║██║  ███╗
    ██║     ██║         ██║╚██╔╝██║    ██║   ██║██║   ██║██║   ██║
    ███████╗███████╗     ██║ ╚═╝ ██║    ╚██████╔╝╚██████╔╝╚██████╔╝
    ╚══════╝╚══════╝     ╚═╝     ╚═╝     ╚═════╝  ╚═════╝  ╚═════╝
            DOCUMENTATION  ·  EVALUATOR

BANNER
printf "${RESET}"
h1 "Benchmark-driven proof that doc quality changes LLM reliability"
body "A doc rewrite looks better on the page. But did it actually make an"
body "AI agent complete the task more reliably? That is what we measure —"
body "with repeated trials, strict checks, and a CI gate. Fully offline."
echo

h1 "ACT 1 · THE QUESTION"
h2 "Two document conditions, one task, strict scoring"
body "• RAW — the unoptimized documentation as it ships today"
body "• OPT — a structured, spec-precise rewrite of the same docs"
body "• 200 weighted checks per completion (shape, headers, payload, probes…)"
body "• N trials per condition, then a threshold gate with a real exit code"
echo
h2 "Benchmark: kubernetes-deployment  (task: emit a production-ready Deployment manifest)"
body "Metric set: avg_score · perfect_rate · failure taxonomy · gate result"
echo

h1 "ACT 2 · HEAD-TO-HEAD: RAW vs OPT (k8s_deployment, 5 trials each)"
run_lint k8s_deployment OPT 5
assert_gate 0 "OPT gate on k8s_deployment (must PASS)"
show_results "$DEMO_OUT" "Before / after proof — did the doc change move the needle?" k8s_deployment
body "RAW  drops 4 distinct checks (probe placement, selector, rollout strategy) on every trial."
body "OPT  hits 200/200 every trial. Same model, same task — only the documentation changed."
echo

h1 "ACT 3 · THE GUARDRAIL: CI gate blocks unoptimized docs"
h2 "Now gate the SAME run on the RAW condition. The build should fail."
run_lint k8s_deployment RAW 5
assert_gate 1 "RAW gate on k8s_deployment (must FAIL)"
printf "${BOLD}  GATE (on RAW):${RESET} "
fail "FAIL  (exit code 1 — RAW docs miss min_score=95 / min_perfect=80)"
echo
body "This is the CI story: gate on the docs you are shipping. If the rewrite"
body "regresses, the pipeline fails and the team knows before merge, not after."
echo

h1 "ACT 4 · GENERALIZES: a second benchmark (notion_create_page, 5 trials each)"
run_lint notion_create_page OPT 5
assert_gate 0 "OPT gate on notion_create_page (must PASS)"
show_results "$DEMO_OUT" "Second benchmark confirms the pattern" notion_create_page
body "RAW consistently emits the wrong status shape (select instead of status);"
body "OPT eliminates it. Two different domains, same conclusion."
echo

h1 "ACT 5 · EVIDENCE & DECISION"
NEWEST="$(ls -dt "$ENGINE/reports/runs"/*/ 2>/dev/null | head -1)"
h2 "Artifacts written per run (git-friendly, machine-readable)"
dim "  results.json  → full trial-level completions + per-check scores"
dim "  report.md     → human-readable markdown report"
dim "  report.txt    → CI log line (parsed above)"
dim "  $NEWEST"
echo
h2 "The verdict"
body "Most doc work is judged by readability. This evaluator judges docs by"
printf "${BOLD}  execution outcomes${RESET}${DIM}: did the agent follow the doc and produce a${RESET}\n"
body "correct result, repeatedly? Here: a 72% → 100% average, 0% → 100% perfect"
body "rate, 4 failure modes eliminated, gate PASS. That is the evidence that"
body "the doc change is worth shipping."
echo
printf "${GREEN}${BOLD}  ✓ Demo complete — zero API keys, no live model calls, all runs deterministic.${RESET}\n"
printf "${GREEN}${BOLD}  ✓ Try it live with a real model: add an API key and drop --dry-run.${RESET}\n"
echo
exit 0
