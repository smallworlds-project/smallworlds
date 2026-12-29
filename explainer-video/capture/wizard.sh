#!/usr/bin/env bash
# Captures the real setup wizard for the operator series (episode 1).
#
# The wizard runs from this checkout, pointed at a throwaway stub checkout whose
# two scripts print the same markers the real ones do and exit, so nothing is
# created anywhere. The checks that would ask Hetzner, GitHub and DNS are
# answered in the browser with the wizard's own success messages (wizard.mjs).
#
#   explainer-video/capture/wizard.sh   → videos/ops1-built/shots/wizard-*.png
#   WIZARD_WALK=globe.mjs WIZARD_OUT=<dir> explainer-video/capture/wizard.sh   → the Short "Build your own cloud"
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
out="${WIZARD_OUT:-$here/../videos/ops1-built/shots}"
walk="${WIZARD_WALK:-wizard.mjs}" # globe.mjs records the growing world instead
playwright="$repo/e2e-tests/node_modules/playwright"
mkdir -p "$out"

scratch="$(mktemp -d)"
pid=""
cleanup() { [[ -n "$pid" ]] && kill "$pid" 2>/dev/null; rm -rf "$scratch"; }
trap cleanup EXIT

stub="$scratch/home/smallworlds"
mkdir -p "$stub/admin-tools" "$scratch/home/.ssh" "$scratch/home/.smallworlds"
# The wizard looks for the operator's SSH key; a throwaway one keeps its check green.
ssh-keygen -q -t ed25519 -N "" -C ops@riverchoir -f "$scratch/home/.ssh/id_ed25519"
cat > "$stub/admin-tools/prepare-community-repo.sh" <<'EOF'
#!/usr/bin/env bash
step() { echo ">>> step:$1 $2"; sleep "${3:-1}"; echo ">>> ok:$1"; }
step repo-init "Initializing the overlay repository"
echo "Writing the overlay for riverchoir.example"
step repo-apps "Writing the application overlays"
step repo-commit "Committing the overlay"
step repo-push "Pushing the overlay to its remote"
EOF
cat > "$stub/smallworlds-init.sh" <<'EOF'
#!/usr/bin/env bash
s() { current="$1"; echo ">>> step:$1 $2"; shift 2; for line in "$@"; do echo "$line"; sleep 0.6; done; echo ">>> ok:$current"; }
s dns-zone "Ensuring the Hetzner DNS zone exists" "Creating the zone riverchoir.example"
s ssh-key "Ensuring the Hetzner admin SSH key is registered" "Uploading smallworlds-admin"
s primary-ip "Ensuring the Hetzner Primary IP exists" "cx43 is available in nbg1, fsn1, hel1" "Created smallworlds-ip in nbg1"
s terraform-apply "Provisioning the Hetzner VM and DNS records" "hcloud_server.smallworlds_pilot_node: Creating..." "hcloud_server.smallworlds_pilot_node: Creation complete after 41s" "Apply complete! Resources: 14 added, 0 changed, 0 destroyed."
s node-ready "Waiting for the server to finish setting itself up" "cloud-init: k3s v1.34 verified against its pinned SHA-256" "cloud-init: Argo CD verified against its pinned SHA-256"
s secrets "Planting the cluster secrets on the node" "Copied and read back"
s kubeconfig "Waiting for k3s and retrieving the kubeconfig" "Saved ~/.smallworlds/kubeconfigs/production.yaml"
echo ">>> step:argocd-converge Waiting for every Argo CD application to go Healthy"
for n in 4 9 14 19 21; do echo "  $n/21 apps healthy (root: Synced/Progressing)"; sleep "${STUB_CONVERGE_PAUSE:-1.5}"; done
echo ">>> ok:argocd-converge"
r() { printf '>>> result\t%s\t%s\t%s\n' "$1" "$2" "$3"; }
r kubeconfig kubeconfig "$HOME/.smallworlds/kubeconfigs/production.yaml"
r credential "Keycloak Operator (operator)" "example-only-7Qm2vR"
r note "Keycloak Operator (operator)" "your login; sets up a TOTP authenticator"
r credential "Argo CD Admin (admin)" "example-only-Lx4pW9"
r url Dashboard "https://dashboard.riverchoir.example"
r url Identity "https://identity.riverchoir.example"
r url Files "https://files.riverchoir.example"
r url Photos "https://photos.riverchoir.example"
r url Calls "https://meet.riverchoir.example"
r url Invitations "https://join.riverchoir.example"
EOF
chmod +x "$stub/admin-tools/prepare-community-repo.sh" "$stub/smallworlds-init.sh"
(
  cd "$stub"
  export GIT_AUTHOR_NAME=stub GIT_AUTHOR_EMAIL=stub@example.org \
         GIT_COMMITTER_NAME=stub GIT_COMMITTER_EMAIL=stub@example.org
  git init -q -b main && git add -A && git commit -qm stub && git tag v2.1.0
)

log="$scratch/wizard.log"
SMALLWORLDS_REPO_ROOT="$stub" \
SMALLWORLDS_COMMUNITY_CONFIG="$scratch/home/.smallworlds/community-setup.conf" \
SMALLWORLDS_INIT_CACHE="$scratch/home/.smallworlds/install-cache.env" \
HOME="$scratch/home" \
  python3 "$repo/admin-tools/setup-wizard/wizard.py" --no-browser --port 0 > "$log" 2>&1 &
pid=$!
url=""
for _ in $(seq 1 60); do
  url="$(grep -o 'http://127\.0\.0\.1:[0-9]*/?t=[A-Za-z0-9_-]*' "$log" | head -1 || true)"
  [[ -n "$url" ]] && break
  sleep 0.25
done
[[ -n "$url" ]] || { cat "$log" >&2; exit 1; }

PLAYWRIGHT_MODULE="$playwright/index.mjs" node "$here/$walk" "$url" "$out" "$scratch"
