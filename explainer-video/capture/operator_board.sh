#!/usr/bin/env bash
# Captures the Operator Board for the operator series (episode 3): its own
# page and the documents its own state.build() makes from example readings of
# the river choir's cluster (operator_board_docs.py), with Ring 0's part from
# this checkout's origin/ring-state. Nothing outside this machine is contacted.
#
#   explainer-video/capture/operator_board.sh   → videos/ops3-updates/shots/ops-*.png
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
out="$here/../videos/ops3-updates/shots"
mkdir -p "$out"
ring0="$(mktemp)" docs="$(mktemp)"
trap 'rm -f "$ring0" "$docs"' EXIT
git -C "$repo" show origin/ring-state:ring0.json > "$ring0"
python3 "$here/operator_board_docs.py" "$ring0" > "$docs"
PLAYWRIGHT_MODULE="$repo/e2e-tests/node_modules/playwright/index.mjs" \
  node "$here/operator_board.mjs" "$repo/infrastructure/kubernetes/tenants/operator-board/static" "$docs" "$out"
