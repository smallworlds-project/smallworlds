#!/usr/bin/env bash
# Captures the local Update Desk for the operator series (episode 3): the real
# Desk on this checkout's main history, Ring 0's verdicts from the Desk's own
# cache, a throwaway overlay and the Desk's fake kubectl (update_desk_serve.py).
# Nothing outside this machine is contacted.
#
#   explainer-video/capture/update_desk.sh   → videos/ops3-updates/shots/desk-*.png
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
out="$here/../videos/ops3-updates/shots"
mkdir -p "$out"
log="$(mktemp)"
python3 "$here/update_desk_serve.py" > "$log" 2>&1 &
pid=$!
cleanup() {
  kill "$pid" 2>/dev/null
  tmp="$(python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["tmp"])' "$log" 2>/dev/null || true)"
  [[ "$tmp" == /tmp/update-desk-capture-* ]] && rm -rf "$tmp"
  rm -f "$log"
}
trap cleanup EXIT
for _ in $(seq 1 240); do grep -q '"url"' "$log" && break; sleep 0.5; done
grep -q '"url"' "$log" || { cat "$log" >&2; exit 1; }
tmp="$(python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["tmp"])' "$log")"
url="$(python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["url"])' "$log")"
PLAYWRIGHT_MODULE="$repo/e2e-tests/node_modules/playwright/index.mjs" node "$here/update_desk.mjs" "$url" "$out" "$tmp"
