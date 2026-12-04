#!/usr/bin/env bash
# Captures the Invitation Desk and the join page for the operator series
# (episode 2): join's real code, against its test fake Keycloak, as the river
# choir. Nothing outside this machine is contacted.
#
#   explainer-video/capture/join.sh   → videos/ops2-safety/shots/{desk,join}-*.png
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
out="$here/../videos/ops2-safety/shots"
mkdir -p "$out"
log="$(mktemp)"
python3 "$here/join_serve.py" > "$log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null; rm -f "$log"' EXIT
for _ in $(seq 1 40); do grep -q deskUrl "$log" && break; sleep 0.25; done
grep -q deskUrl "$log" || { cat "$log" >&2; exit 1; }
PLAYWRIGHT_MODULE="$repo/e2e-tests/node_modules/playwright/index.mjs" \
  node "$here/join.mjs" "$(head -1 "$log")" "$out"
