#!/usr/bin/env bash
# Captures the public Ring 0 board for the operator series (episode 3): the
# board's own page (ring0-board/) drawing ring0.json from this checkout's
# origin/ring-state branch, with the page clock frozen at the file's time.
# Run `git fetch origin ring-state` first for a newer picture.
#
#   explainer-video/capture/ring0_board.sh   → videos/ops3-updates/shots/ring0-*.png
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
out="$here/../videos/ops3-updates/shots"
mkdir -p "$out"
data="$(mktemp)"
trap 'rm -f "$data"' EXIT
git -C "$repo" show origin/ring-state:ring0.json > "$data"
PLAYWRIGHT_MODULE="$repo/e2e-tests/node_modules/playwright/index.mjs" \
  node "$here/ring0_board.mjs" "$repo/ring0-board/index.html" "$data" "$out"
