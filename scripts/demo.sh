#!/usr/bin/env bash
# Offline prepared-answer scoring and gate demonstration. No model is called.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="$ROOT/agent-doc-eval"
PY="$ENGINE/.venv/bin/python"
ensure_env() {
  if [[ ! -x "$PY" ]]; then
    echo "Bootstrapping environment (first run only): locating Python >= 3.10 and installing dependencies (network needed once)..."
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
      printf 'ERROR: the engine requires Python >= 3.10, but none was found (default python3 is %s).\n' "$(python3 --version 2>&1)" >&2
      echo "Install python3.12/python3.11/python3.10 and re-run." >&2
      exit 1
    fi
    "$base_py" -m venv "$ENGINE/.venv"
  fi
  if ! "$PY" -c 'import agent_doc_eval' >/dev/null 2>&1; then
    "$PY" -m pip install --quiet --upgrade pip
    "$PY" -m pip install --quiet -e "$ENGINE" || "$PY" -m pip install --quiet -r "$ENGINE/requirements.txt"
  fi
  if ! "$PY" -c 'import agent_doc_eval' >/dev/null 2>&1; then
    echo "ERROR: agent_doc_eval is not importable after install." >&2
    printf "Fix it with: %s -m pip install -e '%s'\n" "$PY" "$ENGINE" >&2
    exit 1
  fi
}

DEMO_DIR=$(mktemp -d -t docverdict-demo.XXXXXX)
export PIP_CACHE_DIR="$DEMO_DIR/pip-cache"
ensure_env
printf 'Scoring hand-written fixtures. No model was called.\n'
run_gate() {
  local benchmark="$1" candidate="$2" expected="$3" actual=0
  "$PY" -m agent_doc_eval.cli lint --dry-run --ci --benchmark "$benchmark" \
    --trials 5 --gate-on "$candidate" --no-update-latest \
    --out-dir "$DEMO_DIR/$benchmark-$candidate" || actual=$?
  printf 'benchmark=%s candidate=%s EXIT=%s expected=%s\n' "$benchmark" "$candidate" "$actual" "$expected"
  if [[ "$actual" != "$expected" ]]; then
    printf 'Demo gate exit did not match the documented fixture.\n' >&2
    exit 1
  fi
}
run_gate k8s_deployment OPT 0
run_gate k8s_deployment RAW 1
run_gate notion_create_page OPT 0
"$PY" -m agent_doc_eval.cli report --input "$DEMO_DIR/k8s_deployment-OPT/results.json" \
  --out-dir "$DEMO_DIR/rendered" --ci --gate-on OPT
printf 'Artifacts: %s\n' "$DEMO_DIR"
printf 'Passing fixtures meet static task checks; the gap does not show documentation improvement.\n'
