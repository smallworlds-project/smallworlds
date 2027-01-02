#!/usr/bin/env bash
# application-policy.yaml and steward-rbac.yaml against a real API server: K3s at
# the pinned version in Docker, with the pinned Argo CD's CRDs (no controller).
# What the follower and the Steward do every day must pass; every way of turning
# `patch applications` or a Job into more must be refused.
#
#   infrastructure/kubernetes/tenants/canary-follower/tests/live-application-policy.sh
set -euo pipefail

TENANT="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$TENANT/../../../.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/infrastructure/bootstrap-pins.env"
WORK="$(mktemp -d)"
NAME="sw-application-policy-$$"
trap 'docker rm -fv "$NAME" >/dev/null 2>&1 || true; rm -rf "$WORK"' EXIT

curl -fsSL -m 60 -o "$WORK/argocd.yaml" "$ARGOCD_MANIFEST_URL"
echo "$ARGOCD_MANIFEST_SHA256  $WORK/argocd.yaml" | sha256sum -c - >/dev/null
docker run -d --name "$NAME" --privileged -p 127.0.0.1::6443 "rancher/k3s:${K3S_VERSION/+/-}" server \
  --disable traefik,metrics-server,servicelb,local-storage,coredns --tls-san 127.0.0.1 >/dev/null
port="$(docker port "$NAME" 6443/tcp | head -1 | sed 's/.*://')"
export KUBECONFIG="$WORK/kubeconfig"
for _ in $(seq 1 60); do
  docker exec "$NAME" cat /etc/rancher/k3s/k3s.yaml 2>/dev/null | sed "s/:6443/:$port/" > "$KUBECONFIG" || true
  [[ -s $KUBECONFIG ]] && kubectl get --raw /readyz >/dev/null 2>&1 \
    && kubectl get namespace default >/dev/null 2>&1 && break
  sleep 1
done
chmod 600 "$KUBECONFIG"
kubectl create namespace argocd >/dev/null
kubectl create namespace canary-follower >/dev/null
python3 - "$WORK/argocd.yaml" > "$WORK/crds.yaml" <<'PY'
import re, sys
docs = re.split(r"^---$", open(sys.argv[1]).read(), flags=re.M)
print("\n---\n".join(d for d in docs if re.search(r"^kind: CustomResourceDefinition$", d, re.M)))
PY
kubectl apply --server-side -f "$WORK/crds.yaml" >/dev/null
kubectl wait --for=condition=Established crd/applications.argoproj.io --timeout=30s >/dev/null
kubectl apply -f "$TENANT/steward-rbac.yaml" -f "$TENANT/application-policy.yaml" >/dev/null
kubectl create role canary-follower -n argocd --verb=get,list,patch \
  --resource=applications.argoproj.io >/dev/null
kubectl create rolebinding canary-follower -n argocd --role=canary-follower \
  --serviceaccount=canary-follower:canary-follower >/dev/null
kubectl apply -f - >/dev/null <<'YAML'
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: app
  namespace: argocd
  annotations: {argocd.argoproj.io/sync-wave: "1"}
  finalizers: [resources-finalizer.argocd.argoproj.io]
spec:
  project: default
  source: {repoURL: "https://example.invalid/base.git", targetRevision: HEAD, path: x}
  destination: {server: "https://kubernetes.default.svc", namespace: default}
  syncPolicy: {syncOptions: [CreateNamespace=true, ServerSideApply=true]}
YAML

failed=0
STEWARD=system:serviceaccount:canary-follower:ring0-steward
FOLLOWER=system:serviceaccount:canary-follower:canary-follower
attempt() { # <as> <patch>
  kubectl -n argocd patch application app --as="$1" --dry-run=server --type merge -p "$2" 2>&1
}
allowed() { # <what> <as> <patch>
  local out
  if out="$(attempt "$2" "$3")"; then echo "ok    allowed  $1"
  else echo "FAIL  refused  $1: $out"; failed=1; fi
}
refused() { # <what> <as> <patch>; only the policy's own refusal counts
  local out
  if out="$(attempt "$2" "$3")"; then echo "FAIL  allowed  $1"; failed=1
  elif [[ $out == *"ring0-applications-refresh-and-sync-only"*"denied request"* ]]; then echo "ok    refused  $1"
  else echo "FAIL  refused by something else  $1: $out"; failed=1; fi
}
# A new policy takes a moment to be enforced.
for _ in $(seq 1 30); do
  attempt "$STEWARD" '{"spec":{"project":"probe"}}' >/dev/null || break; sleep 1
done

refresh='{"metadata":{"annotations":{"argocd.argoproj.io/refresh":"hard"}}}'
follower_sync='{"operation":{"initiatedBy":{"username":"canary-follower"},"sync":{"prune":true,"syncOptions":["CreateNamespace=true","ServerSideApply=true"]}}}'
for who in "$STEWARD" "$FOLLOWER"; do
  allowed "${who##*:}: hard refresh" "$who" "$refresh"
  allowed "${who##*:}: the follower's sync" "$who" "$follower_sync"
done
allowed "sync as argocd app sync writes it" "$STEWARD" '{"operation":{"sync":{"syncStrategy":{"hook":{}}},"retry":{"limit":2}}}'
allowed "sync of one resource" "$STEWARD" '{"operation":{"sync":{"resources":[{"kind":"Job","name":"x"}]}}}'
allowed "empty sync" "$STEWARD" '{"operation":{"sync":{}}}'

refused "inline manifests" "$STEWARD" '{"operation":{"sync":{"manifests":["{}"]}}}'
refused "inline manifests, as the follower" "$FOLLOWER" '{"operation":{"sync":{"manifests":["{}"]}}}'
refused "another source for one sync" "$STEWARD" '{"operation":{"sync":{"source":{"repoURL":"https://evil.invalid/x.git","path":"x"}}}}'
refused "other sources for one sync" "$STEWARD" '{"operation":{"sync":{"sources":[{"repoURL":"https://evil.invalid/x.git","path":"x"}]}}}'
refused "another revision" "$STEWARD" '{"operation":{"sync":{"revision":"steward/branch"}}}'
refused "other revisions" "$STEWARD" '{"operation":{"sync":{"revisions":["steward/branch"]}}}'
refused "Replace=true" "$STEWARD" '{"operation":{"sync":{"syncOptions":["Replace=true"]}}}'
refused "force, apply" "$STEWARD" '{"operation":{"sync":{"syncStrategy":{"apply":{"force":true}}}}}'
refused "force, hook" "$STEWARD" '{"operation":{"sync":{"syncStrategy":{"hook":{"force":true}}}}}'
refused "spec.source" "$STEWARD" '{"spec":{"source":{"repoURL":"https://evil.invalid/x.git"}}}'
refused "spec beside a refresh" "$STEWARD" '{"metadata":{"annotations":{"argocd.argoproj.io/refresh":"hard"}},"spec":{"project":"other"}}'
refused "a running operation in status" "$STEWARD" '{"status":{"operationState":{"phase":"Running","startedAt":"2027-01-01T00:00:00Z","operation":{"sync":{"manifests":["{}"]}}}}}'
refused "another annotation" "$STEWARD" '{"metadata":{"annotations":{"argocd.argoproj.io/sync-wave":"5"}}}'
refused "a new annotation" "$STEWARD" '{"metadata":{"annotations":{"argocd.argoproj.io/manifest-generate-paths":"/"}}}'
refused "removing an annotation" "$STEWARD" '{"metadata":{"annotations":{"argocd.argoproj.io/sync-wave":null}}}'
refused "labels" "$STEWARD" '{"metadata":{"labels":{"a":"b"}}}'
refused "finalizers" "$STEWARD" '{"metadata":{"finalizers":null}}'

for what in "create jobs.batch" "create pods" "create cronjobs.batch" "patch deployments.apps" "get secrets" \
            "create pods/exec" "create serviceaccounts/token" "create applications.argoproj.io"; do
  # shellcheck disable=SC2086
  answer="$(kubectl auth can-i $what -A --as="$STEWARD" 2>/dev/null || true)"
  if [[ $answer == no ]]; then echo "ok    refused  the Steward: $what"
  else echo "FAIL  the Steward may $what ($answer)"; failed=1; fi
done
warnings="$(kubectl get validatingadmissionpolicy ring0-applications-refresh-and-sync-only \
  -o jsonpath='{.status.typeChecking.expressionWarnings}')"
[[ -z $warnings ]] || { echo "FAIL  type warnings: $warnings"; failed=1; }
exit $failed
