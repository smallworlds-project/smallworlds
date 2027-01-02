#!/usr/bin/env bash
# The Private Network's policy (configmap.yaml, policy.hujson) with a real
# Headscale and three real Tailscale clients, in the versions the manifests pin:
# a laptop, the node, and a second device of the cluster. Nothing here touches a
# cluster. Needs docker and python3 with PyYAML; about half a minute.
set -euo pipefail

tenant="$(cd "$(dirname "$0")/.." && pwd)"
work="$(mktemp -d)"
net="sw-live-policy"
cleanup() {
    docker rm -f "$net-headscale" "$net-laptop" "$net-node" "$net-gateway" >/dev/null 2>&1 || true
    docker network rm "$net" >/dev/null 2>&1 || true
    rm -rf "$work"
}
trap cleanup EXIT

python3 - "$tenant" "$work" <<'PY'
import sys, yaml
tenant, work = sys.argv[1:]
data = yaml.safe_load(open(f"{tenant}/configmap.yaml"))["data"]
for name, text in data.items():
    open(f"{work}/{name}", "w").write(text)
open(f"{work}/records.json", "w").write("[]")
def image(path, container):
    for doc in yaml.safe_load_all(open(f"{tenant}/{path}")):
        if doc and doc["kind"] == "Deployment":
            return next(c["image"] for c in doc["spec"]["template"]["spec"]["containers"] if c["name"] == container)
open(f"{work}/images", "w").write(image("deployment.yaml", "headscale") + "\n" + image("private-gateway.yaml", "tailscale") + "\n")
PY
{ read -r headscale_image; read -r tailscale_image; } < "$work/images"
chmod -R a+rX "$work"

hs() { docker exec "$net-headscale" headscale "$@" 2>/dev/null; }
# Checks run side by side, because a refusal shows only as silence.
check() { attempt "$@" >> "$work/results" & checks+=($!); }
finish() { wait "${checks[@]}"; checks=(); sort "$work/results"; cat "$work/results" >> "$work/all"; rm "$work/results"; }
checks=()
attempt() {   # $1 what, $2 expected yes|no, $3 from, $4 to (address)
    local got=no
    # The far side greets whoever connects. Standard input stays open for the
    # answer: `tailscale nc` stops as soon as it ends.
    if docker exec "$net-$3" sh -c "sleep 5 | timeout 5 tailscale --socket=/tmp/s nc $4 7000" 2>/dev/null | grep -q hello; then got=yes; fi
    if [[ "$got" == "$2" ]]; then echo "  ok    $1"; else echo "  FAIL  $1 (reached: $got)"; fi
}

docker network create "$net" >/dev/null
docker run -d --name "$net-headscale" --network "$net" \
    -e HEADSCALE_SERVER_URL="http://$net-headscale:8080" \
    -v "$work/config.yaml:/etc/headscale/config.yaml:ro,Z" -v "$work/policy.hujson:/etc/headscale/policy.hujson:ro,Z" \
    -v "$work/records.json:/etc/headscale-records/extra-records.json:ro,Z" \
    --tmpfs /var/lib/headscale --tmpfs /var/run/headscale "$headscale_image" serve >/dev/null
for _ in $(seq 30); do hs users list >/dev/null 2>&1 && break; sleep 1; done
hs users create infra >/dev/null
user=$(hs users list -o json | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["id"])')

for device in laptop node gateway; do
    key=$(hs preauthkeys create --user "$user" --expiration 1h | tr -d '[:space:]')
    docker run -d --name "$net-$device" --network "$net" --entrypoint sh "$tailscale_image" -c \
        'tailscaled --tun=userspace-networking --state=mem: --socket=/tmp/s >/tmp/log 2>&1 &
         while true; do echo hello | nc -l -p 7000; done' >/dev/null
    docker exec "$net-$device" sh -c "until [ -S /tmp/s ]; do sleep 0.2; done
        tailscale --socket=/tmp/s up --login-server=http://$net-headscale:8080 --auth-key=$key --hostname=$device --accept-dns=false" >/dev/null 2>&1 &
done
wait
address() { docker exec "$net-$1" tailscale --socket=/tmp/s ip -4; }
laptop=$(address laptop); node=$(address node); gateway=$(address gateway)

echo "without tags, as on a cluster that has just been updated"
check "the laptop reaches the node" yes laptop "$node"
check "the node still reaches the laptop" yes node "$laptop"
finish

for name in node gateway; do
    id=$(hs nodes list -o json | python3 -c 'import json,sys; print(next(n["id"] for n in json.load(sys.stdin) if n["given_name"] == sys.argv[1]))' "$name")
    hs nodes tag --identifier "$id" --tags tag:cluster >/dev/null
done
sleep 3

echo "node and gateway tagged tag:cluster"
check "the laptop reaches the node" yes laptop "$node"
check "the laptop reaches the gateway" yes laptop "$gateway"
check "the node does not reach the laptop" no node "$laptop"
check "the gateway does not reach the laptop" no gateway "$laptop"
check "the gateway does not reach the node" no gateway "$node"
finish
if [[ "$(address node)" == "$node" && "$(address gateway)" == "$gateway" ]]; then echo "  ok    both keep their addresses"
else echo "  FAIL  an address changed"; fi | tee -a "$work/all"
echo
if grep FAIL "$work/all"; then exit 1; fi
echo "all passed ($(wc -l < "$work/all"))"
