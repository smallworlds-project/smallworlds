#!/bin/bash
# Tests for the Private Network's DNS records (docs/adr/0071): the enroll Job's
# script, which puts the Private Gateway's address and the operator hostnames
# on Headscale's pod template, and the `dns-records` init container, which turns
# them into Headscale's extra_records. Both scripts are read from the manifests
# and run with kubectl stubbed.
# Run: bash infrastructure/kubernetes/tenants/headscale/tests/test-dns-records.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
pass=0
fail=0

check() {
  if [ "$2" = "ok" ]; then pass=$((pass + 1)); echo "  ok    $1"
  else fail=$((fail + 1)); echo "  FAIL  $1${3:+ — $3}"; fi
}

python3 - "$HERE/.." "$WORK" <<'EOF'
import sys, yaml
src, work = sys.argv[1], sys.argv[2]
for doc in yaml.safe_load_all(open(f"{src}/private-gateway-enroll-job.yaml")):
    if doc and doc["kind"] == "Job":
        open(f"{work}/enroll.sh", "w").write(doc["spec"]["template"]["spec"]["containers"][0]["command"][2])
deploy = yaml.safe_load(open(f"{src}/deployment.yaml"))
init = deploy["spec"]["template"]["spec"]["initContainers"][0]
script = init["command"][2].replace("/etc/headscale-records/", f"{work}/records/")
open(f"{work}/records.sh", "w").write(script)
EOF

# A stub cluster: the gateway's state Secret, Headscale's Deployment (its
# server URL and pod template annotations), and a log of every patch.
setup() {   # $1 server URL, $2 device_ips JSON or "", $3 annotations JSON
  rm -rf "$WORK/bin" "$WORK/state" "$WORK/records"
  mkdir -p "$WORK/bin" "$WORK/state" "$WORK/records"
  echo "$1" > "$WORK/state/url"
  printf '%s' "$2" > "$WORK/state/ips"
  echo "$3" > "$WORK/state/annotations"
  : > "$WORK/state/patches"
  : > "$WORK/state/actions"
  cat > "$WORK/bin/kubectl" <<EOF
#!/bin/bash
S="$WORK/state"
EOF
  cat >> "$WORK/bin/kubectl" <<'EOF'
args="$*"
case "$args" in
  *"get secret private-gateway-state -o jsonpath={.data.device_ips}"*)
    [ -s "$S/ips" ] && base64 -w0 < "$S/ips"; exit 0 ;;
  *"get secret private-gateway-state"*)
    [ -s "$S/ips" ] || [ -e "$S/secret" ]; exit $? ;;
  *"get deploy headscale -o jsonpath="*HEADSCALE_SERVER_URL*)
    cat "$S/url" | tr -d '\n'; exit 0 ;;
  *"get deploy headscale -o json"*)
    jq -n --argjson a "$(cat "$S/annotations")" '{spec: {template: {metadata: {annotations: $a}}}}'; exit 0 ;;
  *"patch deploy headscale"*)
    echo "${@: -1}" >> "$S/patches"; exit 0 ;;
  *"exec deploy/headscale -- headscale users list"*)
    echo '[{"id": 7, "name": "infra"}]'; exit 0 ;;
  *"exec deploy/headscale -- headscale nodes list -o json"*)
    jq -n --argjson t "$(cat "$S/tags" 2>/dev/null || echo null)" --argjson ips "$(cat "$S/ips")" \
      '[{id: 1, ip_addresses: ["100.64.0.1"], tags: null}, {id: 3, ip_addresses: $ips, tags: $t}]'; exit 0 ;;
  *"exec deploy/headscale -- headscale nodes tag"*)
    echo "${args#*nodes tag }" >> "$S/tagged"; exit 0 ;;
  *"exec deploy/headscale -- headscale users create"*)
    exit 0 ;;
  *"exec deploy/headscale -- headscale preauthkeys create --user 7"*)
    echo "onetimekey"; exit 0 ;;
  *"create secret generic private-gateway-state"*|*"patch secret private-gateway-state"*)
    touch "$S/secret"; echo "key" >> "$S/actions"; exit 0 ;;
  *"rollout restart deploy/private-gateway"*)
    # The gateway comes up with its address.
    echo "restart" >> "$S/actions"
    printf '%s' '["100.64.0.9","fd7a:115c:a1e0::9"]' > "$S/ips"; exit 0 ;;
esac
echo "unexpected kubectl $args" >&2
exit 99
EOF
  chmod +x "$WORK/bin/kubectl"
}

run_enroll() { PATH="$WORK/bin:$PATH" bash "$WORK/enroll.sh" > "$WORK/out" 2>&1; }
annotation() { jq -r --arg k "$1" '.spec.template.metadata.annotations[$k]' "$WORK/state/patches"; }

echo "enroll Job"

setup https://vpn.canary.example.org '["100.64.0.3","fd7a:115c:a1e0::3"]' '{}'
run_enroll; status=$?
[ $status -eq 0 ] && [ "$(annotation smallworlds.network/private-gateway-ip)" = "100.64.0.3" ] \
  && check "an enrolled gateway: its IPv4 address goes on Headscale's template" ok \
  || check "an enrolled gateway: its IPv4 address goes on Headscale's template" fail "$(cat "$WORK/out" "$WORK/state/patches")"
[ "$(annotation smallworlds.network/operator-hosts)" = \
  "ops.canary.example.org deploy.canary.example.org monitoring.canary.example.org identity.canary.example.org join.canary.example.org" ] \
  && check "the operator hostnames follow vpn<ext>.<domain>" ok \
  || check "the operator hostnames follow vpn<ext>.<domain>" fail "$(annotation smallworlds.network/operator-hosts)"
[ ! -s "$WORK/state/actions" ] \
  && check "an enrolled gateway is not given a new key" ok \
  || check "an enrolled gateway is not given a new key" fail "$(cat "$WORK/state/actions")"

setup https://vpn.example.org '["100.64.0.3"]' '{}'
run_enroll
[ "$(annotation smallworlds.network/operator-hosts)" = \
  "ops.example.org deploy.example.org monitoring.example.org identity.example.org join.example.org" ] \
  && check "without an extension: ops.<domain> and the rest" ok \
  || check "without an extension: ops.<domain> and the rest" fail "$(annotation smallworlds.network/operator-hosts)"

setup https://vpn.example.org '["100.64.0.3"]' \
  '{"smallworlds.network/private-gateway-ip": "100.64.0.3", "smallworlds.network/operator-hosts": "ops.example.org deploy.example.org monitoring.example.org identity.example.org join.example.org"}'
run_enroll; status=$?
[ $status -eq 0 ] && [ ! -s "$WORK/state/patches" ] \
  && check "unchanged values: no patch, so no Headscale restart" ok \
  || check "unchanged values: no patch, so no Headscale restart" fail "$(cat "$WORK/out" "$WORK/state/patches")"

setup https://vpn.example.org '["100.64.0.3"]' \
  '{"smallworlds.network/private-gateway-ip": "100.64.0.2", "smallworlds.network/operator-hosts": "ops.example.org deploy.example.org monitoring.example.org identity.example.org join.example.org"}'
run_enroll
[ "$(annotation smallworlds.network/private-gateway-ip)" = "100.64.0.3" ] \
  && check "a changed address is written again" ok \
  || check "a changed address is written again" fail "$(cat "$WORK/out" "$WORK/state/patches")"

setup https://vpn.example.org '' '{}'
run_enroll; status=$?
[ $status -eq 0 ] && [ "$(cat "$WORK/state/actions" | tr '\n' ' ')" = "key restart " ] \
  && [ "$(annotation smallworlds.network/private-gateway-ip)" = "100.64.0.9" ] \
  && check "a new gateway is enrolled, then its address is written" ok \
  || check "a new gateway is enrolled, then its address is written" fail "$(cat "$WORK/out" "$WORK/state/actions" "$WORK/state/patches")"

setup https://headscale.example.org '["100.64.0.3"]' '{}'
run_enroll; status=$?
[ $status -ne 0 ] && [ ! -s "$WORK/state/patches" ] && grep -q "not https://vpn" "$WORK/out" \
  && check "a server URL not on vpn<ext>.<domain> fails, and writes nothing" ok \
  || check "a server URL not on vpn<ext>.<domain> fails, and writes nothing" fail "$(cat "$WORK/out")"

setup https://vpn.example.org '["100.64.0.3"]' '{}'
run_enroll
[ "$(cat "$WORK/state/tagged" 2>/dev/null)" = "--identifier 3 --tags tag:cluster" ] \
  && check "the gateway, and only it, gets tag:cluster" ok \
  || check "the gateway, and only it, gets tag:cluster" fail "$(cat "$WORK/out" "$WORK/state/tagged")"
setup https://vpn.example.org '["100.64.0.3"]' '{}'
echo '["tag:cluster"]' > "$WORK/state/tags"
run_enroll; status=$?
[ $status -eq 0 ] && [ ! -e "$WORK/state/tagged" ] \
  && check "a tagged gateway is left alone" ok \
  || check "a tagged gateway is left alone" fail "$(cat "$WORK/out")"

echo "the operator interfaces"
# Every Ingress on the `operators` entrypoint needs its hostname in the Job's
# list, or a device on the Private Network resolves it publicly and gets 403.
K8S="$HERE/../../.."
routed=$(grep -rl --include='*.yaml' 'router.entrypoints: operators' "$K8S/apps" "$K8S/tenants" \
  | xargs grep -ho '[a-z][a-z0-9-]*\.smallworlds\.network' | sed 's/\..*//' | sort -u | tr '\n' ' ')
listed=$(sed -n 's/^ *OPERATOR_NAMES="\(.*\)"/\1/p' "$WORK/enroll.sh" | tr ' ' '\n' | sort -u | tr '\n' ' ')
[ -n "$routed" ] && [ "$routed" = "$listed" ] \
  && check "the Job names exactly the hosts of the operators entrypoint ($routed)" ok \
  || check "the Job names exactly the hosts of the operators entrypoint" fail "Ingresses: $routed; Job: $listed"

echo "dns-records init container"
run_records() { GATEWAY_IP="$1" OPERATOR_HOSTS="$2" sh "$WORK/records.sh" > "$WORK/out" 2>&1; }
mkdir -p "$WORK/records"
run_records 100.64.0.3 "ops.example.org identity.example.org"
[ "$(jq -c . "$WORK/records/extra-records.json")" = \
  '[{"name":"ops.example.org","type":"A","value":"100.64.0.3"},{"name":"identity.example.org","type":"A","value":"100.64.0.3"}]' ] \
  && check "one A record per operator hostname" ok \
  || check "one A record per operator hostname" fail "$(cat "$WORK/out" "$WORK/records/extra-records.json")"
run_records "" ""
[ "$(jq -c . "$WORK/records/extra-records.json")" = '[]' ] \
  && check "before the gateway has enrolled: an empty list, which Headscale still needs" ok \
  || check "before the gateway has enrolled: an empty list, which Headscale still needs" fail "$(cat "$WORK/out")"
run_records 100.64.0.3 ""
[ "$(jq -c . "$WORK/records/extra-records.json")" = '[]' ] \
  && check "an address without hostnames: an empty list" ok \
  || check "an address without hostnames: an empty list" fail "$(cat "$WORK/out")"

echo
if [ $fail -gt 0 ]; then echo "$fail failed, $pass passed"; exit 1; fi
echo "all passed ($pass)"
