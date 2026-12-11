#!/usr/bin/env bash
# Ring 0's checks for one commit of main (design §3.5 steps 3–4), run by the Canary
# Follower as a Job cut from the CronJob in checks-job.yaml.
#
#   1. fetch that commit's e2e-tests/ and admin-tools/canary/, so the checks always
#      match the code they verify;
#   2. e2e with full OIDC: test users onboarded with a passkey through the real
#      action-token link, then every app's login round trip (tests 09 and 10 skip
#      themselves: they need kubectl, which this Job deliberately does not have);
#   3. the data checks (admin-tools/canary/seed.py check): the example members'
#      photos, files, repository and mail, read back after the update, with a
#      fresh passkey sign-in.
#
# The last "CHECKS <summary>" line is what the follower puts into the commit status.
set -uo pipefail

: "${DOMAIN:?}" "${REPO:?}"
CHECK_SHA="${CHECK_SHA:-main}"  # set by the follower; main for a run by hand
export HOME=/work/home npm_config_cache=/work/npm-cache
mkdir -p "$HOME" /work/src /work/state
say() { echo "CHECKS $*"; }
# Nothing was checked: no verdict on the commit, the follower reports an error.
infra() { echo "CHECKS-INFRA $*"; exit 1; }

if [[ -n "${CHECK_LOCAL_SRC:-}" ]]; then
  # A checkout mounted in, to try uncommitted checks against Ring 0 with docker.
  cp -r "$CHECK_LOCAL_SRC/e2e-tests" "$CHECK_LOCAL_SRC/admin-tools" /work/src/
  rm -rf /work/src/e2e-tests/node_modules
elif ! { echo ">>> fetching ${REPO}@${CHECK_SHA:0:12}"; curl -fsSL --retry 5 --retry-all-errors "https://codeload.github.com/${REPO}/tar.gz/${CHECK_SHA}" \
    | tar -xz --strip-components=1 -C /work/src --wildcards '*/e2e-tests/*' '*/admin-tools/canary/*'; }; then
  infra "could not fetch ${CHECK_SHA:0:12}"
fi

# python3 for seed.py and the report summary below. Playwright's images stopped
# shipping one with v1.66.0 (Node.js now comes from nodejs.org instead of a
# package that pulled python3 in), so when the image has none, a relocatable
# CPython (python-build-standalone, stdlib only, no system libraries needed) is
# fetched and checked against its pinned SHA-256. Change version and digests
# together: https://github.com/astral-sh/python-build-standalone/releases
PBS_RELEASE=20261210 PBS_PYTHON=3.13.18
declare -A PBS_SHA256=(
  [x86_64]=aa6943f5b800bd64ce831288bfed16c8b3ceed5a7496184b917f85fc89cfa7a9
  [aarch64]=b1bfe01ff6c4647ae064433f1c05bd25b21984d4d24e12719c8b765bbc8a1bdd
)
if ! command -v python3 >/dev/null 2>&1; then
  arch="$(uname -m)"
  [[ -n "${PBS_SHA256[$arch]:-}" ]] || infra "no python3 in the image and no pinned CPython for $arch"
  echo ">>> python3 ${PBS_PYTHON} (not in the image)"
  pbs="cpython-${PBS_PYTHON}%2B${PBS_RELEASE}-${arch}-unknown-linux-gnu-install_only_stripped.tar.gz"
  curl -fsSL --retry 5 --retry-all-errors -o /work/python.tar.gz \
      "https://github.com/astral-sh/python-build-standalone/releases/download/${PBS_RELEASE}/${pbs}" \
    || infra "could not fetch CPython ${PBS_PYTHON}"
  echo "${PBS_SHA256[$arch]}  /work/python.tar.gz" | sha256sum -c --quiet - \
    || infra "CPython ${PBS_PYTHON} does not match its pinned SHA-256"
  tar -xzf /work/python.tar.gz -C /work && rm /work/python.tar.gz || infra "could not unpack CPython"
  export PATH="/work/python/bin:$PATH"
  python3 -c 'import json, ssl, hashlib, urllib.request' || infra "the fetched CPython does not run"
fi

cd /work/src/e2e-tests
echo ">>> npm ci"
npm ci --no-audit --no-fund --loglevel=error || infra "npm ci failed"
# A no-op while the image matches package-lock.json; after Renovate moves one
# without the other it downloads the matching browser instead of failing.
# /ms-playwright belongs to root, so a different browser goes under /work.
if ! npx playwright install chromium >/dev/null 2>&1; then
  export PLAYWRIGHT_BROWSERS_PATH=/work/ms-playwright
  npx playwright install chromium >/dev/null || infra "no Chromium for this Playwright"
fi

echo ">>> e2e: provisioning test users"
e2e="e2e not run"
e2e_ok=0
if npx tsx setup/provision-test-users.ts; then
  echo ">>> e2e: full OIDC"
  FULL_OIDC=1 PLAYWRIGHT_JSON_OUTPUT_NAME=/work/e2e.json npx playwright test --reporter=list,json
  e2e_exit=$?
  e2e="$(python3 - <<'EOF'
import json
try:
    stats = json.load(open("/work/e2e.json"))["stats"]
except Exception as error:
    print(f"e2e report unreadable ({type(error).__name__})")
else:
    parts = [f"{stats.get('expected', 0)} passed"]
    for key, word in (("unexpected", "failed"), ("flaky", "flaky"), ("skipped", "skipped")):
        if stats.get(key):
            parts.append(f"{stats[key]} {word}")
    print("e2e " + ", ".join(parts))
EOF
)"
  [[ $e2e_exit -eq 0 ]] && e2e_ok=1
else
  e2e="e2e: test users not provisioned"
fi

echo ">>> data checks"
cp /secrets/seed-state.json /work/state/seed-state.json
data_out="$(python3 /work/src/admin-tools/canary/seed.py check --domain "$DOMAIN" \
            --state /work/state/seed-state.json 2>&1)"
data_exit=$?
echo "$data_out"
apps_ok=$(grep -c '^  [a-z]*: ok$' <<<"$data_out")
apps_all=$(grep -cE '^  [a-z]*: (ok|[0-9]+ failed)$' <<<"$data_out")
if [[ $data_exit -eq 0 ]]; then
  data="data ${apps_ok}/${apps_all} apps intact"
else
  data="data: $(grep -m1 '^  FAIL' <<<"$data_out" | sed 's/^  FAIL  //' || echo 'check failed')"
fi

say "${e2e}; ${data}"
[[ $e2e_ok -eq 1 && $data_exit -eq 0 ]]
