#!/usr/bin/env bash
# demo_body.sh — drives the recorded demo session (deterministic, offline).
# Run from the repository root. Set PATH to the project venv so commands look clean.
# NOTE: edit this file to change the demo; then run scripts/demo/record.sh to regenerate.
set -uo pipefail

export PATH="$PWD/agent-doc-eval/.venv/bin:$PATH"

if [[ ! -x "$PWD/agent-doc-eval/.venv/bin/llm-doc-evaluator" ]]; then
  printf 'Engine venv not found at agent-doc-eval/.venv — run the Quick start (pip install -e ".[dev]") first.\n' >&2
  exit 1
fi

PROMPT='\033[1;32m❯\033[0m '

header() { printf '\033[1;36m%s\033[0m\n' "$1"; sleep 0.8; }
run() {
  printf "${PROMPT}%s\n" "$*"
  sleep 0.8
  "$@"
  sleep 1.6
}
pause() { sleep "$1"; }

header "llm-doc-evaluator — did this doc change improve LLM behavior?"
pause 1.6

header "1 · The change in: same task, RAW prose docs vs. OPT spec JSON"
run ls -1 agent-doc-eval/data/benchmarks/k8s_deployment
pause 1.2
run head -3 agent-doc-eval/data/benchmarks/k8s_deployment/task.txt
pause 1.2
run head -2 agent-doc-eval/data/benchmarks/k8s_deployment/raw_doc.txt
pause 1.2
run head -2 agent-doc-eval/data/benchmarks/k8s_deployment/opt_doc.json

header "2 · Evaluate: 5 trials per condition, deterministic dry-run scoring"
run llm-doc-evaluator lint --dry-run --ci --benchmark k8s_deployment --trials 5 --gate-on OPT --no-update-latest
pause 1.8

header "3 · Render the report from the saved results JSON (no model calls)"
run llm-doc-evaluator report --input agent-doc-eval/reports/latest.json --out-dir /tmp/llm-doc-eval-demo-report --ci --gate-on OPT
pause 1.6

header "Done — offline, deterministic, zero API keys. Latest evidence is a dry-run fixture."
pause 2.5
