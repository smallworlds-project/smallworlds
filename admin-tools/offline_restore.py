#!/usr/bin/env python3
"""Restore a data export into the offline install (offline route, tool 3, §3.5).

Used by offline_install.py with --export; not run on its own. Python standard
library only, on the Cluster Node, as root.

Design: plans-and-walkthroughs/design-offline-install.md §3.5. The export comes
from admin-tools/export-community-data.py (its §5 is the format read here).

Data must be in place before an application first starts: Nextcloud installs
itself into an empty database, Gallery asks for a new admin. So the
applications wait at a **gate**: an admission policy, written before K3s
starts, mounts a ConfigMap `restore-complete` that does not exist yet into
every container of every Deployment and StatefulSet Pod of the namespaces
being restored. Such a Pod is scheduled (its volumes are provisioned) but does
not start. A volume no container mounts does not hold a Pod (VM drill,
2026-12-03), hence the mounts. CNPG's and Jobs' Pods are not gated: the
databases must run for the restore, and the init jobs make the buckets it
writes into.

Argo CD's waves order the rest: Keycloak (wave 0) is gated, so the wave-1
applications, and their namespaces, appear only once the restored Keycloak is
healthy. For each namespace, in the order they appear:

  secrets    each tenant's keycloak-secret, as exported (keycloak-admin-creds
             is a Cluster Secret, written with the exported values)
  databases  once its CNPG cluster is healthy: roles.sql, then pg_restore of
             each database in the primary
  buckets    once garage-secret names the bucket: rclone in a Pod, from the
             export (a host path) to the bucket
  volumes    once the claim is bound: a helper Pod empties it and unpacks the
             tar; a config/config.php that holds the exported database
             password gets the new one (Nextcloud: CNPG made a new password)
  release    the ConfigMap restore-complete

Each finished step is recorded under /var/lib/smallworlds-offline/restore, so a
rerun continues where it stopped. When every namespace is released, the gate
policy is deleted.

Into a cluster that already runs (installed without data, `--restore-only`):
the gate is applied, and the running Pods of those namespaces are deleted, so
they come back gated; the restore then replaces what the empty applications
made (pg_restore --clean, emptied volumes, rclone sync). Applications with an
OIDC client but no data (Jitsi) get their exported client secret back, which is
the one the restored Keycloak holds, and are restarted.
Tests: admin-tools/test-offline-restore.py.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

FORMAT = 1
GATE = "restore-complete"
GATE_MOUNT = "/run/smallworlds/restore-complete"
GATE_POLICY = "smallworlds-restore-gate"
GATE_FILE = Path("/var/lib/rancher/k3s/server/manifests/smallworlds-restore-gate.yaml")
# keycloak-admin-creds as smallworlds-init.sh and offline_install.py write it,
# and the Cluster Secret value each key carries.
ADMIN_CREDS = {"admin-password": "KC_PASS", "operator-password": "KC_OPERATOR_PASS",
               "bulk-invite-secret": "INVITE_SECRET"}
HEALTHY = "Cluster in healthy state"


class RestoreError(Exception):
    pass


def say(message: str) -> None:
    print(f">>> {message}", flush=True)


def warn(message: str) -> None:
    print(f"!!! {message}", file=sys.stderr, flush=True)


# --- the export ------------------------------------------------------------------


def read_manifest(export: Path, domain: str, accept_inconsistent: bool) -> dict:
    path = export / "manifest.json"
    if not path.exists():
        raise RestoreError(f"{export} has no manifest.json: not a data export")
    manifest = json.loads(path.read_text())
    if manifest.get("format") != FORMAT:
        raise RestoreError(f"export format {manifest.get('format')} is not {FORMAT}: use the tools of one commit")
    if not manifest.get("finished"):
        raise RestoreError("the export did not finish; run export-community-data.py again")
    if manifest.get("domain") != domain:
        raise RestoreError(f"the export is of {manifest.get('domain') or 'an unknown domain'}, not {domain}: "
                           "passkeys and stored links are bound to the domain (keep it)")
    if not manifest.get("consistent") and not accept_inconsistent:
        raise RestoreError("the export was taken without a quiet period (--no-quiesce), so buckets and "
                           "databases may disagree; pass --accept-inconsistent to restore it anyway")
    return manifest


def verify_export(export: Path, state: Path, run) -> None:
    """sha256sum -c over the export (buckets are not in it, the manifest counts
    them), skipped when the same SHA256SUMS was verified before."""
    sums = export / "SHA256SUMS"
    if not sums.exists():
        raise RestoreError(f"{export} has no SHA256SUMS")
    digest = hashlib.sha256(sums.read_bytes()).hexdigest()
    marker = state / "export-verified"
    if marker.exists() and marker.read_text().strip() == digest:
        say("export checksums verified before; skipped")
        return
    say("verifying the export's checksums")
    result = run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=export, check=False)
    if result.returncode:
        raise RestoreError("the export does not match its SHA256SUMS:\n" + (result.stdout + result.stderr)[-1500:])
    marker.write_text(digest + "\n")


def age_binary(bundle: Path | None, state: Path, run, arch: str) -> str:
    """age from PATH, else the one an earlier install kept, else the bundle's
    for this machine's architecture (amd64 or arm64)."""
    found = shutil.which("age")
    if found:
        return found
    tools = state / "tools"
    if (tools / "age").exists():
        return str(tools / "age")
    archives = sorted((bundle / "extras" / "tools").glob(f"age-*-linux-{arch}.tar.gz")) if bundle else []
    if not archives:
        raise RestoreError(f"age is not installed and the bundle has none for linux/{arch} (extras/tools): "
                           "it decrypts the export's secrets")
    tools.mkdir(mode=0o700, exist_ok=True)
    run(["tar", "-xzf", str(archives[-1]), "-C", str(tools), "--strip-components=1", "age/age"])
    return str(tools / "age")


def decrypt_secrets(export: Path, manifest: dict, age: str, identity: Path | None) -> list[dict]:
    """The exported Secrets. With no identity, age asks for the passphrase on
    the terminal. The plaintext stays in this process."""
    secrets = manifest.get("secrets") or {}
    if not secrets.get("file"):
        return []
    cmd = [age, "--decrypt"] + (["--identity", str(identity)] if identity else []) + [str(export / secrets["file"])]
    if not identity:
        say("the passphrase the export's secrets were encrypted with (age asks)")
    result = subprocess.run(cmd, stdout=subprocess.PIPE)
    if result.returncode:
        raise RestoreError("age could not decrypt the export's secrets")
    items = json.loads(result.stdout)["items"]
    names = sorted(f"{s['metadata']['namespace']}/{s['metadata']['name']}" for s in items)
    if names != sorted(secrets.get("names") or []):
        raise RestoreError(f"the decrypted secrets ({names}) are not the ones the manifest lists")
    return items


def secret_value(secret: dict, key: str) -> str:
    value = (secret.get("data") or {}).get(key)
    return base64.b64decode(value).decode() if value else ""


def find_secret(secrets: list[dict], namespace: str, name: str) -> dict | None:
    return next((s for s in secrets if s["metadata"]["namespace"] == namespace and s["metadata"]["name"] == name),
                None)


def cluster_values(secrets: list[dict]) -> dict[str, str]:
    """Cluster Secret values the restored data needs: Keycloak's admin and operator
    passwords live in its database, the invitation secret signs what join stored."""
    creds = find_secret(secrets, "keycloak", "keycloak-admin-creds")
    if not creds:
        return {}
    return {name: secret_value(creds, key) for key, name in ADMIN_CREDS.items() if secret_value(creds, key)}


def namespaces_with_data(manifest: dict) -> list[str]:
    found = {entry["namespace"] for kind in ("databases", "buckets", "volumes") for entry in manifest.get(kind) or []}
    # Keycloak first: every other application signs in through it.
    return sorted(found, key=lambda ns: (ns != "keycloak", ns))


def restorable(manifest: dict, deployed) -> tuple[list[str], list[str]]:
    """(namespaces to restore, namespaces whose data stays in the export) —
    `deployed(namespace)` says whether this install runs the application."""
    namespaces = namespaces_with_data(manifest)
    return [ns for ns in namespaces if deployed(ns)], [ns for ns in namespaces if not deployed(ns)]


# --- the gate --------------------------------------------------------------------


def gate_policy(namespaces: list[str]) -> str:
    """Two admission policies (containers, initContainers): Pods of Deployments and
    StatefulSets in `namespaces` mount ConfigMap restore-complete, which holds
    them until it exists."""
    listed = json.dumps(namespaces)
    docs = []
    for kind in ("containers", "initContainers"):
        name = f"{GATE_POLICY}-{kind.lower()}"
        docs.append(f"""apiVersion: admissionregistration.k8s.io/v1
kind: MutatingAdmissionPolicy
metadata:
  name: {name}
spec:
  matchConstraints:
    namespaceSelector:
      matchExpressions:
        - key: kubernetes.io/metadata.name
          operator: In
          values: {listed}
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE"]
        resources: ["pods"]
  matchConditions:
    - name: has-{kind.lower()}
      expression: has(object.spec.{kind})
    - name: owned-by-a-workload
      expression: >
        object.metadata.?ownerReferences.orValue([]).exists(o, o.kind == "ReplicaSet" || o.kind == "StatefulSet")
  failurePolicy: Fail
  reinvocationPolicy: IfNeeded
  mutations:
    - patchType: ApplyConfiguration
      applyConfiguration:
        expression: >
          Object{{spec: Object.spec{{
            volumes: [Object.spec.volumes{{name: "{GATE}",
              configMap: Object.spec.volumes.configMap{{name: "{GATE}"}}}}],
            {kind}: object.spec.{kind}.map(c, Object.spec.{kind}{{name: c.name,
              volumeMounts: [Object.spec.{kind}.volumeMounts{{name: "{GATE}",
                mountPath: "{GATE_MOUNT}", readOnly: true}}]}})}}}}
---
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingAdmissionPolicyBinding
metadata:
  name: {name}
spec:
  policyName: {name}
""")
    return "---\n".join(docs)


# --- the cluster -----------------------------------------------------------------


class Kube:
    """kubectl against the node's cluster; output as bytes."""

    def __init__(self, kubeconfig: str):
        self.env = {**os.environ, "KUBECONFIG": kubeconfig}

    def __call__(self, *args: str, input_bytes: bytes | None = None, stdin_file: Path | None = None,
                 check: bool = True) -> subprocess.CompletedProcess:
        if stdin_file is not None:
            with open(stdin_file, "rb") as handle:
                result = subprocess.run(["kubectl", *args], stdin=handle, capture_output=True, env=self.env)
        else:
            result = subprocess.run(["kubectl", *args], input=input_bytes, capture_output=True, env=self.env)
        if check and result.returncode:
            raise RestoreError(f"kubectl {' '.join(args[:5])}: {result.stderr.decode(errors='replace')[-800:]}")
        return result

    def json(self, *args: str):
        result = self(*args, "-o", "json", check=False)
        return json.loads(result.stdout) if result.returncode == 0 else None

    def apply(self, manifest: dict) -> None:
        self("apply", "-f", "-", input_bytes=json.dumps(manifest).encode())


def pod_manifest(namespace: str, name: str, image: str, command: str, volumes: list[dict],
                 mounts: list[dict], env: list[dict] | None = None) -> dict:
    return {"apiVersion": "v1", "kind": "Pod",
            "metadata": {"name": name, "namespace": namespace, "labels": {"app.kubernetes.io/name": "sw-restore"}},
            "spec": {"restartPolicy": "Never",
                     "containers": [{"name": "restore", "image": image, "imagePullPolicy": "IfNotPresent",
                                     "command": ["/bin/sh", "-c", command], "env": env or [],
                                     "volumeMounts": mounts}],
                     "volumes": volumes}}


def export_volume(export: Path) -> dict:
    return {"name": "export", "hostPath": {"path": str(export), "type": "Directory"}}


def run_pod(kube: Kube, pod: dict, timeout: int = 6 * 3600) -> str:
    """Run a Pod to completion; returns its log, raises on failure."""
    namespace, name = pod["metadata"]["namespace"], pod["metadata"]["name"]
    kube("delete", "pod", name, "-n", namespace, "--ignore-not-found", "--wait=true")
    kube.apply(pod)
    deadline = time.time() + timeout
    phase = ""
    while time.time() < deadline:
        state = kube.json("get", "pod", name, "-n", namespace) or {}
        phase = (state.get("status") or {}).get("phase", "")
        if phase in ("Succeeded", "Failed"):
            break
        time.sleep(5)
    log = kube("logs", name, "-n", namespace, check=False).stdout.decode(errors="replace")
    if phase != "Succeeded":
        raise RestoreError(f"{namespace}/{name} {phase or 'did not finish'}:\n{log[-1500:]}")
    kube("delete", "pod", name, "-n", namespace, "--wait=false")
    return log


def short(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:10]


# --- one namespace ---------------------------------------------------------------


class NamespaceRestore:
    """The steps for one namespace; `advance` does what is possible now and says
    whether the namespace is released."""

    def __init__(self, namespace: str, manifest: dict, secrets: list[dict], export: Path, state: Path,
                 images: dict[str, str]):
        self.ns, self.export, self.images = namespace, export, images
        self.databases = [d for d in manifest.get("databases") or [] if d["namespace"] == namespace]
        self.buckets = [b for b in manifest.get("buckets") or [] if b["namespace"] == namespace]
        self.volumes = [v for v in manifest.get("volumes") or [] if v["namespace"] == namespace]
        self.secrets = [s for s in secrets if s["metadata"]["namespace"] == namespace]
        self.state_file = state / "restore" / f"{namespace}.json"
        self.done: list[str] = json.loads(self.state_file.read_text()) if self.state_file.exists() else []
        self.cronjobs_file = state / "restore" / f"{namespace}.cronjobs.json"

    def record(self, step: str) -> None:
        self.done.append(step)
        self.state_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(self.done) + "\n")

    def steps(self) -> list[str]:
        return (["secrets"] + [f"database:{d['cluster']}" for d in self.databases]
                + [f"bucket:{b['bucket']}" for b in self.buckets]
                + [f"volume:{v['claim']}" for v in self.volumes] + ["release"])

    def released(self) -> bool:
        return "release" in self.done

    def advance(self, kube: Kube) -> bool:
        if self.released():
            return True
        if kube.json("get", "namespace", self.ns) is None:
            return False
        self.hold_cronjobs(kube)
        for step in self.steps():
            if step in self.done:
                continue
            kind, _, name = step.partition(":")
            if not getattr(self, f"step_{kind}")(kube, name):
                return False  # waiting for the cluster; the next round tries again
            self.record(step)
        return True

    def held_cronjobs(self) -> list[str]:
        return json.loads(self.cronjobs_file.read_text()) if self.cronjobs_file.exists() else []

    def hold_cronjobs(self, kube: Kube) -> None:
        """The gate holds Deployments and StatefulSets, not Jobs (Garage's and
        CNPG's init Jobs must run). A CronJob could still write into a database
        being replaced (Nextcloud's runs every five minutes), so each round
        suspends those that appeared, and stops their running Jobs. Argo CD
        leaves `suspend` alone: the manifests do not set it."""
        held = self.held_cronjobs()
        for cronjob in (kube.json("get", "cronjobs", "-n", self.ns) or {}).get("items", []):
            name = cronjob["metadata"]["name"]
            if cronjob["spec"].get("suspend") or name in held:
                continue  # suspended already, by us or by the Operator
            kube("patch", "cronjob", name, "-n", self.ns, "--type", "merge", "-p", '{"spec":{"suspend":true}}')
            held.append(name)
            self.cronjobs_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.cronjobs_file.write_text(json.dumps(held) + "\n")
            for job in (kube.json("get", "jobs", "-n", self.ns) or {}).get("items", []):
                owners = job["metadata"].get("ownerReferences") or []
                if any(o.get("kind") == "CronJob" and o.get("name") == name for o in owners) \
                        and (job.get("status") or {}).get("active"):
                    kube("delete", "job", job["metadata"]["name"], "-n", self.ns, "--wait=false", check=False)
            say(f"{self.ns}: CronJob {name} suspended until the restore is done")

    def resume_cronjobs(self, kube: Kube) -> None:
        for name in self.held_cronjobs():
            kube("patch", "cronjob", name, "-n", self.ns, "--type", "merge", "-p", '{"spec":{"suspend":false}}',
                 check=False)
        self.cronjobs_file.unlink(missing_ok=True)

    # the steps: True when done, False when the cluster is not ready for it yet

    def step_secrets(self, kube: Kube, _: str) -> bool:
        for secret in self.secrets:
            if secret["metadata"]["name"] == "keycloak-secret":
                kube.apply(secret)
                say(f"{self.ns}: restored keycloak-secret")
        return True

    def step_database(self, kube: Kube, cluster: str) -> bool:
        entry = next(d for d in self.databases if d["cluster"] == cluster)
        status = (kube.json("get", "clusters.postgresql.cnpg.io", cluster, "-n", self.ns) or {}).get("status") or {}
        primary = status.get("currentPrimary")
        if status.get("phase") != HEALTHY or not primary:
            return False
        directory = self.export / entry["dir"]
        exec_ = ["exec", "-i", "-n", self.ns, primary, "-c", "postgres", "--"]
        say(f"{self.ns}: restoring {cluster} ({', '.join(entry['databases'])})")
        if (directory / "roles.sql").exists():
            # Roles the cluster already has (postgres, the owner) fail to be
            # created again; that is expected, so errors are not fatal here.
            kube(*exec_, "psql", "-q", "-v", "ON_ERROR_STOP=0", "-f", "-",
                 stdin_file=directory / "roles.sql", check=False)
        existing = kube(*exec_, "psql", "-Atc", "select datname from pg_database").stdout.decode().split()
        for name in entry["databases"]:
            if name not in existing:
                raise RestoreError(f"{self.ns}/{cluster} has no database {name}; the export and this "
                                   "base disagree about the application")
            # As the superuser, keeping the dump's owners: the roles are the
            # same (same manifests), and extensions (Gallery's vectors) need a
            # superuser to be created.
            result = kube(*exec_, "pg_restore", "--clean", "--if-exists", "-d", name,
                          stdin_file=directory / f"{name}.dump", check=False)
            if result.returncode:
                raise RestoreError(f"pg_restore {self.ns}/{cluster}/{name}:\n"
                                   + result.stderr.decode(errors="replace")[-2000:])
        return True

    def step_bucket(self, kube: Kube, bucket: str) -> bool:
        entry = next(b for b in self.buckets if b["bucket"] == bucket)
        secret = kube.json("get", "secret", "garage-secret", "-n", self.ns)
        if not secret or not secret_value(secret, "bucket"):
            return False
        say(f"{self.ns}: copying bucket {bucket} ({entry.get('objects', '?')} objects) into "
            f"{secret_value(secret, 'bucket')}")

        def from_secret(name: str, key: str) -> dict:
            return {"name": name, "valueFrom": {"secretKeyRef": {"name": "garage-secret", "key": key}}}
        env = [{"name": "RCLONE_CONFIG_DST_TYPE", "value": "s3"},
               {"name": "RCLONE_CONFIG_DST_PROVIDER", "value": "Other"},
               {"name": "RCLONE_CONFIG_DST_FORCE_PATH_STYLE", "value": "true"},
               {"name": "RCLONE_CONFIG_DST_NO_CHECK_BUCKET", "value": "true"},
               from_secret("RCLONE_CONFIG_DST_ACCESS_KEY_ID", "accessKeyId"),
               from_secret("RCLONE_CONFIG_DST_SECRET_ACCESS_KEY", "secretAccessKey"),
               from_secret("RCLONE_CONFIG_DST_ENDPOINT", "endpointURL"),
               from_secret("RCLONE_CONFIG_DST_REGION", "region"),
               from_secret("BUCKET", "bucket")]
        source = "/export/" + entry["dir"]
        pod = pod_manifest(self.ns, f"sw-restore-{short(bucket)}", self.images["rclone"],
                           f'rclone sync --checksum --transfers 8 "{source}" "dst:$BUCKET" && '
                           'rclone size "dst:$BUCKET"',
                           [export_volume(self.export)], [{"name": "export", "mountPath": "/export",
                                                           "readOnly": True}], env)
        log = run_pod(kube, pod)
        say(f"{self.ns}: bucket restored: {' '.join(log.split())[-120:]}")
        return True

    def step_volume(self, kube: Kube, claim: str) -> bool:
        entry = next(v for v in self.volumes if v["claim"] == claim)
        pvc = kube.json("get", "pvc", claim, "-n", self.ns)
        if not pvc or (pvc.get("status") or {}).get("phase") != "Bound":
            return False
        say(f"{self.ns}: unpacking volume {claim} ({entry.get('bytes', 0) // 2**20} MiB)")
        env, fixup = [], ""
        for database in self.databases:
            old = find_secret(self.secrets, self.ns, f"{database['cluster']}-app")
            if old and secret_value(old, "password"):
                # Nextcloud keeps the database password in config.php; the new
                # cluster's is in the new <cluster>-app Secret.
                env += [{"name": "OLD_PASSWORD", "value": secret_value(old, "password")},
                        {"name": "NEW_PASSWORD", "valueFrom": {"secretKeyRef": {
                            "name": f"{database['cluster']}-app", "key": "password"}}}]
                # Both escaped for sed, whatever characters they hold.
                fixup = ('if [ -f /data/config/config.php ] && grep -qF "$OLD_PASSWORD" /data/config/config.php; then '
                         """old=$(printf '%s' "$OLD_PASSWORD" | sed 's/[][\\/.*^$&]/\\\\&/g'); """
                         """new=$(printf '%s' "$NEW_PASSWORD" | sed 's/[\\/&]/\\\\&/g'); """
                         'sed -i "s/$old/$new/g" /data/config/config.php && '
                         'echo "config.php: database password updated"; fi')
                break
        command = "; ".join(part for part in [
            "set -e", "find /data -mindepth 1 -maxdepth 1 -exec rm -rf {} +",
            f'tar --numeric-owner -xpf "/export/{entry["file"]}" -C /data', fixup, "echo unpacked"] if part)
        pod = pod_manifest(self.ns, f"sw-restore-{short(claim)}", self.images["helper"], command,
                           [export_volume(self.export), {"name": "data", "persistentVolumeClaim": {"claimName": claim}}],
                           [{"name": "export", "mountPath": "/export", "readOnly": True},
                            {"name": "data", "mountPath": "/data"}], env)
        log = run_pod(kube, pod)
        for line in log.splitlines():
            if "config.php" in line:
                say(f"{self.ns}: {line}")
        return True

    def step_release(self, kube: Kube, _: str) -> bool:
        if kube.json("get", "configmap", GATE, "-n", self.ns) is None:
            kube("create", "configmap", GATE, "-n", self.ns,
                 "--from-literal=restored-from=" + self.export.name)
        self.resume_cronjobs(kube)
        say(f"{self.ns}: restored; its applications start now")
        return True


def restore(kube: Kube, namespaces: list[str], manifest: dict, secrets: list[dict], export: Path, state: Path,
            images: dict[str, str], timeout: int) -> list[str]:
    """Advance every namespace until all are released; returns those still waiting."""
    work = [NamespaceRestore(ns, manifest, secrets, export, state, images) for ns in namespaces]
    deadline, last = time.time() + timeout, ""
    while time.time() < deadline:
        waiting = [n.ns for n in work if not n.advance(kube)]
        if not waiting:
            break
        report = f"restore waiting for: {', '.join(waiting)}"
        if report != last:
            say(report)
            last = report
        time.sleep(10)
    waiting = [n.ns for n in work if not n.released()]
    if not waiting:
        remove_gate(kube)
    return waiting


def apply_gate(kube: Kube, namespaces: list[str]) -> None:
    GATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    GATE_FILE.write_text(gate_policy(namespaces))
    kube("apply", "-f", str(GATE_FILE))


def workload_pods(kube: Kube, namespace: str) -> list[dict]:
    pods = (kube.json("get", "pods", "-n", namespace) or {}).get("items", [])
    return [pod for pod in pods
            if any(o.get("kind") in ("ReplicaSet", "StatefulSet") for o in pod["metadata"].get("ownerReferences") or [])]


def gated(pod: dict) -> bool:
    return any(v.get("name") == GATE for v in pod["spec"].get("volumes") or [])


def hold_running_applications(kube: Kube, namespaces: list[str], timeout: int = 900) -> None:
    """Delete the namespaces' workload Pods so they come back gated, and wait
    until none runs without the gate: nothing may write while data is replaced."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        ungated = [(ns, pod["metadata"]["name"]) for ns in namespaces for pod in workload_pods(kube, ns)
                   if not gated(pod)]
        if not ungated:
            return
        for namespace, name in ungated:
            kube("delete", "pod", name, "-n", namespace, "--wait=false", check=False)
        say(f"holding {len(ungated)} running Pods at the gate")
        time.sleep(10)
    raise RestoreError("Pods kept starting without the gate; is the admission policy applied?")


def clear_previous_restore(kube: Kube, state: Path, namespaces: list[str], export_digest: str) -> None:
    """A restore of another export starts over: its records and released gates go."""
    directory = state / "restore"
    marker = directory / "export.sha256"
    if marker.exists() and marker.read_text().strip() == export_digest:
        return  # the same export: continue where it stopped
    if directory.exists():
        for record in directory.glob("*.cronjobs.json"):  # an interrupted restore's, back first
            namespace = record.name.removesuffix(".cronjobs.json")
            for name in json.loads(record.read_text()):
                kube("patch", "cronjob", name, "-n", namespace, "--type", "merge",
                     "-p", '{"spec":{"suspend":false}}', check=False)
        shutil.rmtree(directory)
    for namespace in namespaces:
        kube("delete", "configmap", GATE, "-n", namespace, "--ignore-not-found", check=False)
    directory.mkdir(mode=0o700, parents=True)
    marker.write_text(export_digest + "\n")


def client_secret_namespaces(secrets: list[dict], namespaces: list[str], exists) -> list[str]:
    """Namespaces that get only their OIDC client secret back: no data to restore,
    but the restored Keycloak holds the exported client secret."""
    candidates = {s["metadata"]["namespace"] for s in secrets if s["metadata"]["name"] == "keycloak-secret"}
    return sorted(ns for ns in candidates if ns not in namespaces and exists(ns))


def restore_client_secrets(kube: Kube, secrets: list[dict], namespaces: list[str], restart: bool) -> None:
    for namespace in namespaces:
        secret = find_secret(secrets, namespace, "keycloak-secret")
        kube.apply(secret)
        if restart:
            for kind in ("deployment", "statefulset"):
                kube("rollout", "restart", kind, "-n", namespace, check=False)
        say(f"{namespace}: OIDC client secret restored{' and restarted' if restart else ''}")


def remove_gate(kube: Kube) -> None:
    for kind in ("containers", "initcontainers"):
        name = f"{GATE_POLICY}-{kind}"
        kube("delete", "mutatingadmissionpolicybinding", name, "--ignore-not-found", check=False)
        kube("delete", "mutatingadmissionpolicy", name, "--ignore-not-found", check=False)
    GATE_FILE.unlink(missing_ok=True)
    say("every namespace is restored; the gate is removed")
