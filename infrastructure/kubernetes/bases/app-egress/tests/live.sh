#!/usr/bin/env bash
# bases/app-egress in a real cluster: K3s at the pinned version in Docker, whose
# network policy controller is the one that enforces it on a node. Stand-ins
# listen where Traefik, Garage, a database and Prometheus would. Every target is
# also tried from a pod without the policy: a target nobody reaches proves
# nothing. Needs docker, kubectl, python3 with PyYAML and the internet; about a
# minute.
#
#   infrastructure/kubernetes/bases/app-egress/tests/live.sh
set -euo pipefail

BASE="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$BASE/../../../.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/infrastructure/bootstrap-pins.env"
WORK="$(mktemp -d)"
NAME="sw-app-egress-$$"
BUSYBOX="docker.io/library/busybox:1.37"
trap 'docker rm -fv "$NAME" "$NAME-lan" >/dev/null 2>&1 || true; rm -rf "$WORK"' EXIT

# A device on the node's local network.
docker run -d --name "$NAME-lan" "$BUSYBOX" sh -c 'mkdir /w; echo hi > /w/index.html; httpd -f -p 443 -h /w' >/dev/null
lan="$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$NAME-lan")"
docker run -d --name "$NAME" --privileged -p 127.0.0.1::6443 "rancher/k3s:${K3S_VERSION/+/-}" server \
  --disable traefik,metrics-server,local-storage --tls-san 127.0.0.1 >/dev/null
node="$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$NAME")"
port="$(docker port "$NAME" 6443/tcp | head -1 | sed 's/.*://')"
export KUBECONFIG="$WORK/kubeconfig"
for _ in $(seq 1 60); do
  docker exec "$NAME" cat /etc/rancher/k3s/k3s.yaml 2>/dev/null | sed "s/:6443/:$port/" > "$KUBECONFIG" || true
  [[ -s $KUBECONFIG ]] && kubectl get --raw /readyz >/dev/null 2>&1 \
    && kubectl get serviceaccount default >/dev/null 2>&1 && break
  sleep 1
done
chmod 600 "$KUBECONFIG"

python3 - "$ROOT/infrastructure/kubernetes" "$BUSYBOX" > "$WORK/all.yaml" <<'PY'
import sys, yaml
root, image = sys.argv[1:]
docs = []
def pod(ns, name, labels, ports=()):
    serve = "mkdir /tmp/w; echo hi > /tmp/w/index.html; " + "".join(f"httpd -p {p} -h /tmp/w; " for p in ports)
    docs.append({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name, "namespace": ns, "labels": labels},
                 "spec": {"terminationGracePeriodSeconds": 0, "containers": [
                     {"name": "main", "image": image, "command": ["sh", "-c", serve + "sleep 3600"]}]}})
def service(ns, name, labels, ports, kind="ClusterIP"):
    docs.append({"apiVersion": "v1", "kind": "Service", "metadata": {"name": name, "namespace": ns}, "spec": {
        "type": kind, "selector": labels, "ports": [{"name": f"p{a}", "port": a, "targetPort": b} for a, b in ports]}})
for ns in ("nextcloud", "jitsi", "traefik-system", "garage-system", "monitoring"):
    docs.append({"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": ns}})
app = "app.kubernetes.io/name"
pod("traefik-system", "traefik", {app: "traefik"}, (8443, 9444, 9443))
service("traefik-system", "traefik", {app: "traefik"}, [(443, 8443)], "LoadBalancer")
service("traefik-system", "traefik-internal", {app: "traefik"}, [(9443, 9443), (9444, 9444)])
pod("garage-system", "garage", {app: "garage"}, (3900,)); service("garage-system", "garage", {app: "garage"}, [(3900, 3900)])
pod("monitoring", "prometheus", {app: "prometheus"}, (9090, 443))
service("monitoring", "prometheus", {app: "prometheus"}, [(9090, 9090), (443, 443)])
pod("nextcloud", "database", {"cnpg.io/cluster": "database"}, (5432,))
service("nextcloud", "database-rw", {"cnpg.io/cluster": "database"}, [(5432, 5432)])
pod("nextcloud", "app", {app: "nextcloud"}); pod("nextcloud", "free", {app: "setup-job"})
pod("jitsi", "jvb", {app: "jitsi-meet", "app.kubernetes.io/component": "jvb"})
pod("jitsi", "web", {app: "jitsi-meet", "app.kubernetes.io/component": "web"})
# The policies, with the labels the tenants patch in.
for tenant in ("nextcloud", "jitsi"):
    policy = yaml.safe_load(open(f"{root}/bases/app-egress/app-egress.yaml"))
    kustomization = yaml.safe_load(open(f"{root}/tenants/{tenant}/kustomization.yaml"))
    patch = next(p for p in kustomization["patches"] if p["target"].get("name") == "app-egress")
    policy["spec"]["podSelector"]["matchExpressions"][0]["values"] = yaml.safe_load(patch["patch"])[0]["value"]
    policy["metadata"]["namespace"] = tenant
    docs.append(policy)
media = yaml.safe_load(open(f"{root}/tenants/jitsi/jvb-media-egress.yaml"))
media["metadata"]["namespace"] = "jitsi"
docs.append(media)
yaml.dump_all(docs, sys.stdout)
PY
for _ in 1 2 3 4 5; do kubectl apply -f "$WORK/all.yaml" >/dev/null 2>"$WORK/err" && break; sleep 2; done
kubectl wait pod --all -A --for=condition=Ready --timeout=90s >/dev/null || { cat "$WORK/err"; kubectl get pods -A; exit 1; }
kubectl -n kube-system rollout status deploy/coredns --timeout=60s >/dev/null
for _ in $(seq 30); do [[ -n "$(kubectl -n traefik-system get svc traefik -o jsonpath='{.status.loadBalancer.ingress}')" ]] && break; sleep 1; done
sleep 3

n=0
check() { # <yes|no> <namespace/pod> <what> <host> <port>
  n=$((n + 1))
  {
    got=no
    kubectl -n "${2%/*}" exec "${2#*/}" -- timeout 6 nc -w 4 "$4" "$5" </dev/null >/dev/null 2>&1 && got=yes
    if [[ $got == "$1" ]]; then echo "ok    ${2#*/}: $3 $([[ $1 == yes ]] && echo reached || echo refused)"
    else echo "FAIL  ${2#*/}: $3 (reached: $got, expected: $1)"; fi
  } > "$WORK/$(printf %03d $n)" &
}
both() { # <yes|no> <what> <host> <port>: the application, and the pod without the policy
  check "$1" nextcloud/app "$2" "$3" "$4"; check yes nextcloud/free "$2" "$3" "$4"
}
both yes "its database" database-rw 5432
both yes "Traefik by the node's address" "$node" 443
both yes "Traefik's members entrypoint" traefik-internal.traefik-system 9444
both yes "Garage" garage.garage-system 3900
both yes "the internet, by name" example.com 443
both no "Traefik's operators entrypoint" traefik-internal.traefik-system 9443
both no "Prometheus" prometheus.monitoring 9090
both no "Prometheus on an allowed port" prometheus.monitoring 443
both no "the Kubernetes API" 10.43.0.1 443
both no "the node's API port" "$node" 6443
both no "the node's kubelet" "$node" 10250
both no "a device on the local network" "$lan" 443
both no "the internet on another port" github.com 22
udp() { # <yes|no> <pod>: a DNS question over UDP to a server on the internet
  n=$((n + 1))
  {
    got=no; kubectl -n jitsi exec "$2" -- timeout 6 nslookup example.com 1.1.1.1 >/dev/null 2>&1 && got=yes
    [[ $got == "$1" ]] && echo "ok    $2: UDP to the internet $([[ $1 == yes ]] && echo reached || echo refused)" \
      || echo "FAIL  $2: UDP to the internet (reached: $got, expected: $1)"
  } > "$WORK/$(printf %03d $n)" &
}
udp yes jvb
udp no web
check no jitsi/jvb "Prometheus" prometheus.monitoring 9090
wait
cat "$WORK"/0*
if grep -q FAIL "$WORK"/0*; then exit 1; fi
echo "all $n checks passed"
