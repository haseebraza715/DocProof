#!/usr/bin/env bash
# Current offline flow. Existing media recordings are historical.
set -euo pipefail
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/demo.sh"
