#!/usr/bin/env bash
# record.sh — regenerate the demo recording and render mp4 + preview gif.
# Prereqs: asciinema, agg, and the host media venv (imageio-ffmpeg):
#   asciinema: /Users/x/.local/bin/asciinema
#   agg:       /Users/x/.cargo/bin/agg
#   media venv: MEDIA_VENV (default: host media pipeline .venv)
# Pacing: IDLE_LIMIT controls how much recorded pause time survives rendering
# (default 1.2s; the shared mkdemo.sh uses 0.12s, which compresses too hard).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

MEDIA_VENV="${MEDIA_VENV:-/var/folders/bf/gc6myzc90cq_vrj0wd351wqw0000gn/T/opencode/media/.venv}"

COLUMNS=100 LINES=30 /Users/x/.local/bin/asciinema rec -q --overwrite assets/demo/demo.cast \
  --cols 100 --rows 30 -c "bash scripts/demo/demo_body.sh"

MEDIA_VENV="$MEDIA_VENV" bash scripts/demo/render.sh assets/demo/demo.cast assets/demo
