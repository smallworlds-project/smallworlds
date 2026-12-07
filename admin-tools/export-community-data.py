#!/usr/bin/env python3
"""Export a community's data for the offline route (docs/adr/0069, tool 2 of 3).

    ./admin-tools/export-community-data.py --kubeconfig <file> --out <dir> --plan   # measure first
    ./admin-tools/export-community-data.py --kubeconfig <file> --out <dir>          # export

Design and decisions: plans-and-walkthroughs/design-offline-data-export.md.
It reads the running cluster (not the Recovery Points) and writes:

  manifest.json                           domain, commits, applications, versions, what is where
  databases/<ns>-<cluster>/<db>.dump      pg_dump -Fc, plus roles.sql (no passwords)
  buckets/<ns>-<bucket>/                  objects of each application bucket (rclone)
  volumes/<ns>-<claim>.tar                each application volume
  secrets.json.age                        the Secrets restored data needs, encrypted with age
  SHA256SUMS                              everything except buckets/ (counted in the manifest)

The data is found by asking the cluster: every CNPG cluster, every `garage-secret`
that names an application bucket (Recovery Points are left out), every bound
claim outside the excluded namespaces. Nothing is listed by application name.

Two passes: buckets are copied while members keep working, then the
applications stop for a quiet period (automatic sync paused, writers scaled to
zero, CronJobs suspended), the buckets are synced once more, the databases
dumped, the volumes and secrets taken, and everything is started again.
`--no-quiesce` skips the quiet period; the manifest then says the export is
not consistent. If the tool is killed during the quiet period, the state it
saved in <out>/quiet-period.json lets `--resume-apps` start everything again.

Running it again into the same directory copies only changed objects.
Needs: kubectl, rclone, age. Python standard library only.
Tests: admin-tools/test-export-community-data.py.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path


def _load_base_repo():
    """admin-tools/lib/base_repo.py: every address the base repository has had."""
    spec = importlib.util.spec_from_file_location("base_repo", Path(__file__).resolve().parent / "lib" / "base_repo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base_repo = _load_base_repo()

REPO_ROOT = Path(__file__).resolve().parent.parent
FORMAT = 1

# Namespaces whose volumes are not community data: platform state the offline
# cluster makes anew, monitoring history, and Garage (its application buckets
# are exported as objects; its backup instance holds Recovery Points).
EXCLUDED_VOLUME_NAMESPACES = {
    "kube-system", "argocd", "cert-manager", "cnpg-system", "monitoring", "velero",
    "garage-system", "garage-backup-system", "traefik", "backup-replicator", "canary-follower",
}
# Buckets that are Recovery Points, not application data (doc/storage-and-backup.md §4, §1a).
BACKUP_BUCKET = re.compile(r"(postgres-backups|velero-backups|pod-gateway|-backup$)")
# Secrets restored data needs (design §3); everything else the offline cluster makes anew.
SECRET_NAMES = {"keycloak-admin-creds", "keycloak-secret"}
CNPG_APP_SECRET = re.compile(r"-app$")
# Workloads that stay up in the quiet period. The storage and the operators, and
# the networks the Operator may be reaching the cluster through: the Private
# Gateway lives in `headscale`, and stopping it would cut this tool's own
# kubectl off before it could start anything again. Headscale's volumes are
# therefore copied while it runs (SQLite with its write-ahead log; it changes
# rarely), and the manifest says so.
KEEP_RUNNING_NAMESPACES = {"garage-system", "garage-backup-system", "cnpg-system", "argocd", "kube-system",
                           "headscale", "member-network"}
KEEP_RUNNING_NAMES = re.compile(r"gateway")


class ExportError(Exception):
    pass


def say(message: str) -> None:
    print(f">>> {message}", flush=True)


def warn(message: str) -> None:
    print(f"!!! {message}", file=sys.stderr, flush=True)


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def human(size: int) -> str:
    for unit, factor in (("GB", 1e9), ("MB", 1e6), ("kB", 1e3)):
        if size >= factor:
            return f"{size / factor:.1f} {unit}"
    return f"{size} B"


# --- the cluster ---------------------------------------------------------------


class Kube:
    def __init__(self, kubeconfig: str | None):
        self.base = ["kubectl"] + (["--kubeconfig", kubeconfig] if kubeconfig else [])

    def run(self, *args: str, input_text: str | None = None, check: bool = True,
            timeout: int = 120) -> subprocess.CompletedProcess:
        result = subprocess.run(self.base + list(args), input=input_text, capture_output=True,
                                text=True, timeout=timeout)
        if check and result.returncode != 0:
            raise ExportError(f"kubectl {' '.join(args[:4])} …: {result.stderr.strip()[-800:]}")
        return result

    def json(self, *args: str) -> dict:
        return json.loads(self.run(*args, "-o", "json").stdout)

    def items(self, kind: str, namespace: str | None = None) -> list[dict]:
        scope = ["-n", namespace] if namespace else ["-A"]
        result = self.run("get", kind, *scope, "-o", "json", check=False)
        if result.returncode != 0:
            if "the server doesn't have a resource type" in result.stderr:
                return []
            raise ExportError(f"kubectl get {kind}: {result.stderr.strip()[-400:]}")
        return json.loads(result.stdout).get("items", [])

    def apply(self, manifest: dict) -> None:
        self.run("apply", "-f", "-", input_text=json.dumps(manifest))

    def exec_to_file(self, namespace: str, pod: str, container: str | None, command: list[str],
                     destination: Path, timeout: int = 6 * 3600) -> None:
        """Stream a command's stdout into a file (binary-safe, no TTY)."""
        partial = destination.with_name(destination.name + ".part")
        args = self.base + ["exec", "-n", namespace, pod] + (["-c", container] if container else []) + ["--"] + command
        with open(partial, "wb") as handle:
            result = subprocess.run(args, stdout=handle, stderr=subprocess.PIPE, timeout=timeout)
        if result.returncode != 0:
            partial.unlink(missing_ok=True)
            raise ExportError(f"{' '.join(command[:3])} in {namespace}/{pod}: "
                              f"{result.stderr.decode(errors='replace').strip()[-800:]}")
        partial.replace(destination)

    def exec_text(self, namespace: str, pod: str, container: str | None, command: list[str]) -> str:
        args = ["exec", "-n", namespace, pod] + (["-c", container] if container else []) + ["--"] + command
        return self.run(*args, timeout=600).stdout


def decoded(secret: dict, key: str) -> str:
    import base64
    value = (secret.get("data") or {}).get(key)
    return base64.b64decode(value).decode() if value else ""


# --- what there is: discovery --------------------------------------------------


@dataclass
class Database:
    namespace: str
    cluster: str
    primary: str
    image: str
    pg_major: int = 0
    names: list[str] = field(default_factory=list)


@dataclass
class Bucket:
    namespace: str
    secret: str
    bucket: str
    endpoint: str
    region: str
    access_key: str = field(repr=False, default="")
    secret_key: str = field(repr=False, default="")


@dataclass
class Volume:
    namespace: str
    claim: str
    requested: str


@dataclass
class Writer:
    kind: str
    namespace: str
    name: str
    replicas: int


@dataclass
class Inventory:
    databases: list[Database]
    buckets: list[Bucket]
    volumes: list[Volume]
    secrets: list[dict]
    applications: list[dict]
    writers: list[Writer]
    cronjobs: list[tuple[str, str]]
    facts: dict

    def data_namespaces(self) -> set[str]:
        return ({d.namespace for d in self.databases} | {b.namespace for b in self.buckets}
                | {v.namespace for v in self.volumes} | {s["metadata"]["namespace"] for s in self.secrets})


def databases_in(clusters: list[dict]) -> list[Database]:
    found = []
    for cluster in clusters:
        status = cluster.get("status") or {}
        primary = status.get("currentPrimary") or status.get("targetPrimary")
        if not primary:
            raise ExportError(f"CNPG cluster {cluster['metadata']['namespace']}/{cluster['metadata']['name']} "
                              "has no primary; is it healthy?")
        found.append(Database(cluster["metadata"]["namespace"], cluster["metadata"]["name"], primary,
                              status.get("image") or cluster["spec"].get("imageName", "")))
    return sorted(found, key=lambda d: (d.namespace, d.cluster))


def is_backup_bucket(bucket: str, endpoint: str) -> bool:
    return bool(BACKUP_BUCKET.search(bucket)) or "garage-backup" in endpoint


def buckets_in(secrets: list[dict]) -> list[Bucket]:
    """Application buckets: each `garage-secret` naming a bucket that is not a
    Recovery Point. The `-cnpg` and `-backup` secrets always name Recovery Points."""
    found = []
    for secret in secrets:
        if secret["metadata"]["name"] != "garage-secret":
            continue
        bucket, endpoint = decoded(secret, "bucket"), decoded(secret, "endpointURL")
        if not bucket or not endpoint or is_backup_bucket(bucket, endpoint):
            continue
        found.append(Bucket(secret["metadata"]["namespace"], "garage-secret", bucket, endpoint,
                            decoded(secret, "region") or "garage",
                            decoded(secret, "accessKeyId"), decoded(secret, "secretAccessKey")))
    return sorted(found, key=lambda b: (b.namespace, b.bucket))


def volumes_in(claims: list[dict]) -> list[Volume]:
    found = []
    for claim in claims:
        meta = claim["metadata"]
        if (meta["namespace"] in EXCLUDED_VOLUME_NAMESPACES or "cnpg.io/cluster" in (meta.get("labels") or {})
                or (claim.get("status") or {}).get("phase") != "Bound"):
            continue
        found.append(Volume(meta["namespace"], meta["name"],
                            ((claim["spec"].get("resources") or {}).get("requests") or {}).get("storage", "?")))
    return sorted(found, key=lambda v: (v.namespace, v.claim))


def secrets_in(secrets: list[dict], databases: list[Database]) -> list[dict]:
    clusters = {(d.namespace, f"{d.cluster}-app") for d in databases}
    keep = []
    for secret in secrets:
        meta = secret["metadata"]
        if meta["name"] in SECRET_NAMES or (meta["namespace"], meta["name"]) in clusters:
            keep.append({"apiVersion": "v1", "kind": "Secret", "type": secret.get("type", "Opaque"),
                         "metadata": {"name": meta["name"], "namespace": meta["namespace"],
                                      "labels": meta.get("labels") or {}},
                         "data": secret.get("data") or {}})
    return sorted(keep, key=lambda s: (s["metadata"]["namespace"], s["metadata"]["name"]))


def writers_in(deployments: list[dict], statefulsets: list[dict], namespaces: set[str]) -> list[Writer]:
    found = []
    for kind, items in (("deployment", deployments), ("statefulset", statefulsets)):
        for item in items:
            meta = item["metadata"]
            replicas = (item.get("spec") or {}).get("replicas", 1)
            if (meta["namespace"] in namespaces and meta["namespace"] not in KEEP_RUNNING_NAMESPACES
                    and not KEEP_RUNNING_NAMES.search(meta["name"]) and replicas):
                found.append(Writer(kind, meta["namespace"], meta["name"], replicas))
    return sorted(found, key=lambda w: (w.namespace, w.kind, w.name))


def facts_in(applications: list[dict], ingresses: list[dict], pods: list[dict]) -> dict:
    """Domain, the overlay commit the root Application names, the base commit the
    base Applications are pinned to, and the images running now."""
    def source(app):
        spec = app.get("spec") or {}
        return (spec.get("sources") or [spec.get("source") or {}])[0]

    root = next((a for a in applications if a["metadata"]["name"] == "smallworlds-root"), None)
    base_revisions = {source(a).get("targetRevision") for a in applications
                      if base_repo.is_base(source(a).get("repoURL"))}
    base_commits = sorted(r for r in base_revisions if r and re.fullmatch(r"[0-9a-f]{40}", r))
    hosts = [rule.get("host", "") for ing in ingresses for rule in (ing.get("spec") or {}).get("rules") or []]
    # Keycloak answers at identity.<domain> (tenants/keycloak/values.yaml).
    identity = next((h for h in hosts if h.startswith("identity.")), "")
    images = sorted({c["image"] for pod in pods for kind in ("containers", "initContainers")
                     for c in (pod.get("spec") or {}).get(kind) or []})
    return {
        "domain": identity.split(".", 1)[1] if identity else "",
        "overlay": {"repo": source(root).get("repoURL", "") if root else "",
                    "commit": source(root).get("targetRevision", "") if root else ""},
        "base_commit": base_commits[0] if len(base_commits) == 1 else "",
        "base_revisions": sorted(r for r in base_revisions if r),
        "applications": sorted(a["metadata"]["name"] for a in applications),
        "images": images,
    }


def discover(kube: Kube) -> Inventory:
    databases = databases_in(kube.items("clusters.postgresql.cnpg.io"))
    secrets = kube.items("secrets")
    buckets = buckets_in(secrets)
    volumes = volumes_in(kube.items("persistentvolumeclaims"))
    exported_secrets = secrets_in(secrets, databases)
    applications = kube.items("applications.argoproj.io", "argocd")
    inventory = Inventory(databases, buckets, volumes, exported_secrets, applications, [], [],
                          facts_in(applications, kube.items("ingresses"), kube.items("pods")))
    namespaces = inventory.data_namespaces()
    inventory.writers = writers_in(kube.items("deployments"), kube.items("statefulsets"), namespaces)
    inventory.cronjobs = sorted((c["metadata"]["namespace"], c["metadata"]["name"])
                                for c in kube.items("cronjobs")
                                if c["metadata"]["namespace"] in namespaces
                                and not (c.get("spec") or {}).get("suspend"))
    return inventory


# --- databases -------------------------------------------------------------------

LIST_DATABASES = "select datname from pg_database where not datistemplate and datname <> 'postgres' order by 1"


def describe_database(kube: Kube, db: Database) -> None:
    psql = ["psql", "-At", "-c"]
    db.pg_major = int(kube.exec_text(db.namespace, db.primary, "postgres",
                                     psql + ["show server_version_num"]).strip()) // 10000
    db.names = kube.exec_text(db.namespace, db.primary, "postgres", psql + [LIST_DATABASES]).split()


def database_bytes(kube: Kube, db: Database) -> int:
    query = "select coalesce(sum(pg_database_size(datname)),0) from pg_database where not datistemplate"
    return int(kube.exec_text(db.namespace, db.primary, "postgres", ["psql", "-At", "-c", query]).strip())


def dump_database(kube: Kube, db: Database, out: Path) -> list[str]:
    directory = out / "databases" / f"{db.namespace}-{db.cluster}"
    directory.mkdir(parents=True, exist_ok=True)
    files = []
    kube.exec_to_file(db.namespace, db.primary, "postgres",
                      ["pg_dumpall", "--globals-only", "--no-role-passwords"], directory / "roles.sql")
    files.append("roles.sql")
    for name in db.names:
        kube.exec_to_file(db.namespace, db.primary, "postgres", ["pg_dump", "-Fc", "-d", name],
                          directory / f"{name}.dump")
        files.append(f"{name}.dump")
    return files


# --- buckets -----------------------------------------------------------------------


def cluster_service(endpoint: str) -> tuple[str, str, int] | None:
    """(service, namespace, port) when an endpoint is a Service inside the cluster."""
    match = re.match(r"^https?://([a-z0-9-]+)\.([a-z0-9-]+)\.svc(?:\.cluster\.local)?(?::(\d+))?/?$", endpoint)
    if not match:
        return None
    port = int(match.group(3) or (443 if endpoint.startswith("https") else 80))
    return match.group(1), match.group(2), port


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Endpoint:
    """An S3 endpoint the Operator's machine can reach: as it is, or, for the
    in-house Garage, through a port-forward to its Service."""

    def __init__(self, kube: Kube, endpoint: str):
        self.kube, self.endpoint, self.process = kube, endpoint, None

    def __enter__(self) -> str:
        service = cluster_service(self.endpoint)
        if not service:
            return self.endpoint
        name, namespace, port = service
        local = free_port()
        self.process = subprocess.Popen(self.kube.base + ["port-forward", "-n", namespace, f"svc/{name}",
                                                          f"{local}:{port}"],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(60):
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", local)) == 0:
                    return f"http://127.0.0.1:{local}"
            if self.process.poll() is not None:
                raise ExportError(f"port-forward to {namespace}/{name} failed: "
                                  f"{self.process.stderr.read().decode(errors='replace')[-400:]}")
            time.sleep(0.5)
        raise ExportError(f"port-forward to {namespace}/{name} did not open")

    def __exit__(self, *exc) -> None:
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=10)


def rclone_env(bucket: Bucket, endpoint: str) -> dict:
    """An rclone remote `src` from environment variables: no credentials on disk."""
    return {**os.environ,
            "RCLONE_CONFIG_SRC_TYPE": "s3", "RCLONE_CONFIG_SRC_PROVIDER": "Other",
            "RCLONE_CONFIG_SRC_ACCESS_KEY_ID": bucket.access_key,
            "RCLONE_CONFIG_SRC_SECRET_ACCESS_KEY": bucket.secret_key,
            "RCLONE_CONFIG_SRC_ENDPOINT": endpoint, "RCLONE_CONFIG_SRC_REGION": bucket.region,
            "RCLONE_CONFIG_SRC_FORCE_PATH_STYLE": "true", "RCLONE_CONFIG_SRC_NO_CHECK_BUCKET": "true"}


def bucket_dir(out: Path, bucket: Bucket) -> Path:
    return out / "buckets" / f"{bucket.namespace}-{sanitize(bucket.bucket)}"


def bucket_size(kube: Kube, bucket: Bucket) -> dict:
    with Endpoint(kube, bucket.endpoint) as endpoint:
        result = subprocess.run(["rclone", "size", "--json", "--fast-list", f"src:{bucket.bucket}"],
                                env=rclone_env(bucket, endpoint), capture_output=True, text=True, timeout=3600)
    if result.returncode != 0:
        raise ExportError(f"rclone size {bucket.namespace}/{bucket.bucket}: {result.stderr.strip()[-400:]}")
    size = json.loads(result.stdout)
    return {"objects": size.get("count", 0), "bytes": size.get("bytes", 0)}


def sync_bucket(kube: Kube, bucket: Bucket, out: Path) -> None:
    target = bucket_dir(out, bucket)
    target.mkdir(parents=True, exist_ok=True)
    with Endpoint(kube, bucket.endpoint) as endpoint:
        result = subprocess.run(["rclone", "sync", f"src:{bucket.bucket}", str(target), "--fast-list",
                                 "--transfers", "16", "--checkers", "32", "--stats", "60s", "--stats-one-line",
                                 "--stats-log-level", "NOTICE"],
                                env=rclone_env(bucket, endpoint), stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        raise ExportError(f"rclone sync {bucket.namespace}/{bucket.bucket}: {result.stderr.strip()[-800:]}")


def local_size(directory: Path) -> dict:
    files = [path for path in directory.rglob("*") if path.is_file()] if directory.exists() else []
    return {"objects": len(files), "bytes": sum(path.stat().st_size for path in files)}


# --- volumes ---------------------------------------------------------------------


def helper_image() -> str:
    """The pinned alpine/k8s image the base uses for its jobs (already on the node)."""
    text = (REPO_ROOT / "infrastructure/kubernetes/bases/garage-init-job/garage-init-job.yaml").read_text()
    match = re.search(r"image:\s*(\S*alpine/k8s\S*)", text)
    if not match:
        raise ExportError("no alpine/k8s image named in bases/garage-init-job")
    return match.group(1)


def helper_pod(volume: Volume, image: str) -> dict:
    name = "sw-export-" + hashlib.sha256(volume.claim.encode()).hexdigest()[:10]
    return {"apiVersion": "v1", "kind": "Pod",
            "metadata": {"name": name, "namespace": volume.namespace,
                         "labels": {"app.kubernetes.io/managed-by": "smallworlds-export"}},
            "spec": {"restartPolicy": "Never", "terminationGracePeriodSeconds": 1,
                     "securityContext": {"runAsUser": 0, "runAsGroup": 0},
                     # sleep as PID 1 ignores SIGTERM; this exits on it at once
                     "containers": [{"name": "export", "image": image,
                                     "command": ["sh", "-c", "trap 'exit 0' TERM; sleep 21600 & wait"],
                                     "volumeMounts": [{"name": "data", "mountPath": "/data", "readOnly": True}]}],
                     "volumes": [{"name": "data", "persistentVolumeClaim": {"claimName": volume.claim,
                                                                             "readOnly": True}}]}}


class Helper:
    """A pod mounting one claim read-only, for as long as the `with` block runs."""

    def __init__(self, kube: Kube, volume: Volume, image: str):
        self.kube, self.manifest = kube, helper_pod(volume, image)
        self.namespace, self.name = volume.namespace, self.manifest["metadata"]["name"]

    def __enter__(self) -> "Helper":
        self.kube.run("delete", "pod", "-n", self.namespace, self.name, "--ignore-not-found", "--wait")
        self.kube.apply(self.manifest)
        self.kube.run("wait", "-n", self.namespace, f"pod/{self.name}", "--for=condition=Ready",
                      "--timeout=300s", timeout=330)
        return self

    def __exit__(self, *exc) -> None:
        self.kube.run("delete", "pod", "-n", self.namespace, self.name, "--ignore-not-found", "--wait=false",
                      check=False)


def remove_helpers(kube: Kube) -> None:
    """Helper pods a killed run left behind (they mount claims read-only)."""
    kube.run("delete", "pods", "-A", "-l", "app.kubernetes.io/managed-by=smallworlds-export",
             "--ignore-not-found", "--wait=false", check=False)


def volume_bytes(kube: Kube, volume: Volume, image: str) -> int:
    with Helper(kube, volume, image) as helper:
        return int(kube.exec_text(helper.namespace, helper.name, None, ["du", "-sk", "/data"]).split()[0]) * 1024


def export_volume(kube: Kube, volume: Volume, image: str, out: Path) -> Path:
    destination = out / "volumes" / f"{volume.namespace}-{volume.claim}.tar"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with Helper(kube, volume, image) as helper:
        # --numeric-owner: the offline node has none of the containers' users
        kube.exec_to_file(helper.namespace, helper.name, None,
                          ["tar", "--numeric-owner", "-C", "/data", "-cf", "-", "."], destination)
    return destination


# --- the quiet period ------------------------------------------------------------


def automated_of(app: dict):
    return ((app.get("spec") or {}).get("syncPolicy") or {}).get("automated")


def applications_to_pause(applications: list[dict], namespaces: set[str]) -> list[dict]:
    """The root Application (else it re-applies the others) and every Application
    deploying into a namespace whose writers stop, if they sync automatically."""
    chosen = []
    for app in applications:
        destination = ((app.get("spec") or {}).get("destination") or {}).get("namespace", "")
        if automated_of(app) is not None and (app["metadata"]["name"] == "smallworlds-root"
                                              or destination in namespaces):
            chosen.append(app)
    return sorted(chosen, key=lambda a: a["metadata"]["name"] != "smallworlds-root")  # root first


class QuietPeriod:
    """Stops writers and remembers how to start them again, on disk, so that a
    killed run can be undone with --resume-apps."""

    def __init__(self, kube: Kube, out: Path):
        self.kube, self.state_file = kube, out / "quiet-period.json"

    def start(self, inventory: Inventory) -> None:
        if self.state_file.exists():
            raise ExportError(f"{self.state_file} exists: a quiet period was not ended. "
                              "Run with --resume-apps first.")
        namespaces = inventory.data_namespaces()
        state = {"started": now(),
                 "applications": [{"name": a["metadata"]["name"], "automated": automated_of(a)}
                                  for a in applications_to_pause(inventory.applications, namespaces)],
                 "writers": [asdict(w) for w in inventory.writers],
                 "cronjobs": [list(c) for c in inventory.cronjobs]}
        self.state_file.write_text(json.dumps(state, indent=1))
        for app in state["applications"]:
            say(f"pausing automatic sync of {app['name']}")
            self.kube.run("patch", "application", app["name"], "-n", "argocd", "--type=json",
                          "-p", '[{"op":"remove","path":"/spec/syncPolicy/automated"}]')
        for namespace, name in state["cronjobs"]:
            self.kube.run("patch", "cronjob", name, "-n", namespace, "-p", '{"spec":{"suspend":true}}')
        for writer in inventory.writers:
            say(f"stopping {writer.kind} {writer.namespace}/{writer.name}")
            self.kube.run("scale", writer.kind, writer.name, "-n", writer.namespace, "--replicas=0")
        for writer in inventory.writers:
            self.wait_stopped(writer)

    def wait_stopped(self, writer: Writer, timeout: int = 600) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            status = self.kube.json("get", writer.kind, writer.name, "-n", writer.namespace).get("status") or {}
            if not status.get("replicas"):
                return
            time.sleep(3)
        raise ExportError(f"{writer.kind} {writer.namespace}/{writer.name} did not stop")

    def end(self) -> None:
        """Start everything the state file says was stopped; safe to repeat."""
        if not self.state_file.exists():
            return
        state = json.loads(self.state_file.read_text())
        failures = []
        for writer in state["writers"]:
            say(f"starting {writer['kind']} {writer['namespace']}/{writer['name']} ({writer['replicas']})")
            result = self.kube.run("scale", writer["kind"], writer["name"], "-n", writer["namespace"],
                                   f"--replicas={writer['replicas']}", check=False)
            if result.returncode:
                failures.append(result.stderr.strip())
        for namespace, name in state["cronjobs"]:
            result = self.kube.run("patch", "cronjob", name, "-n", namespace, "-p", '{"spec":{"suspend":false}}',
                                   check=False)
            if result.returncode:
                failures.append(result.stderr.strip())
        for app in reversed(state["applications"]):  # root last: it re-applies the others from git
            patch = {"spec": {"syncPolicy": {"automated": app["automated"]}}}
            result = self.kube.run("patch", "application", app["name"], "-n", "argocd", "--type=merge",
                                   "-p", json.dumps(patch), check=False)
            if result.returncode:
                failures.append(result.stderr.strip())
        if failures:
            raise ExportError("could not start everything again; fix and run --resume-apps:\n" + "\n".join(failures))
        self.state_file.unlink()


# --- secrets, checks, manifest ---------------------------------------------------


def encrypt_secrets(secrets: list[dict], destination: Path, recipients: list[str]) -> None:
    """age, to the given recipients, or with a passphrase asked on the terminal.
    The plaintext only ever exists in this process."""
    if recipients:
        cmd = ["age", "--encrypt"] + [arg for r in recipients
                                       for arg in (("-R", r) if Path(r).exists() else ("-r", r))]
    elif sys.stdin.isatty():
        say("choose a passphrase for the secrets (age asks twice)")
        cmd = ["age", "--encrypt", "--passphrase"]
    else:
        raise ExportError("no terminal for a passphrase: pass --age-recipient")
    partial = destination.with_name(destination.name + ".part")
    payload = json.dumps({"apiVersion": "v1", "kind": "List", "items": secrets}).encode()
    result = subprocess.run(cmd + ["--output", str(partial)], input=payload, stderr=subprocess.PIPE)
    if result.returncode != 0:
        partial.unlink(missing_ok=True)
        raise ExportError(f"age: {result.stderr.decode(errors='replace').strip()}")
    partial.replace(destination)


def on_encrypted_device(path: Path) -> bool | None:
    """True when a dm-crypt device lies under `path` (lsblk), None if unknown."""
    source = subprocess.run(["findmnt", "-no", "SOURCE", "--target", str(path)], capture_output=True, text=True)
    if source.returncode or not source.stdout.strip():
        return None
    types = subprocess.run(["lsblk", "-s", "-no", "TYPE", source.stdout.strip().split("[")[0]],
                           capture_output=True, text=True)
    return None if types.returncode else "crypt" in types.stdout.split()


def write_checksums(out: Path) -> None:
    lines = []
    for path in sorted(out.rglob("*")):
        relative = path.relative_to(out)
        if (path.is_file() and relative.parts[0] != "buckets" and relative.name not in ("SHA256SUMS",
                                                                                          "quiet-period.json")
                and not relative.name.endswith(".part")):
            lines.append(f"{sha256_of(path)}  {relative}")
    (out / "SHA256SUMS").write_text("\n".join(lines) + "\n")


# --- the run ---------------------------------------------------------------------


def print_inventory(inventory: Inventory) -> None:
    facts = inventory.facts
    say(f"domain {facts['domain'] or '?'}, overlay {facts['overlay']['commit'][:12] or '?'}, "
        f"base {facts['base_commit'][:12] or '? (' + ', '.join(facts['base_revisions']) + ')'}")
    for db in inventory.databases:
        say(f"database  {db.namespace}/{db.cluster}")
    for bucket in inventory.buckets:
        say(f"bucket    {bucket.namespace}/{bucket.bucket} at {bucket.endpoint}")
    for volume in inventory.volumes:
        say(f"volume    {volume.namespace}/{volume.claim} ({volume.requested} requested)")
    for secret in inventory.secrets:
        say(f"secret    {secret['metadata']['namespace']}/{secret['metadata']['name']}")
    say(f"quiet period stops {len(inventory.writers)} workloads and {len(inventory.cronjobs)} CronJobs in "
        f"{', '.join(sorted({w.namespace for w in inventory.writers}))}")


def plan(kube: Kube, inventory: Inventory, out: Path) -> int:
    image = helper_image()
    total, quiet = 0, 0
    for db in inventory.databases:
        size = database_bytes(kube, db)
        total, quiet = total + size, quiet + size
        say(f"database  {db.namespace}/{db.cluster}: {human(size)} (dump is smaller)")
    for bucket in inventory.buckets:
        size = bucket_size(kube, bucket)
        total += size["bytes"]
        say(f"bucket    {bucket.namespace}/{bucket.bucket}: {size['objects']} objects, {human(size['bytes'])}")
    for volume in inventory.volumes:
        size = volume_bytes(kube, volume, image)
        total, quiet = total + size, quiet + size
        say(f"volume    {volume.namespace}/{volume.claim}: {human(size)}")
    out.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(out).free
    say(f"in all about {human(total)}; {human(free)} free at {out}")
    say(f"the quiet period copies about {human(quiet)} plus what changed in the buckets meanwhile")
    if total > free:
        warn("not enough free space")
        return 1
    return 0


def export(kube: Kube, inventory: Inventory, out: Path, quiesce: bool, recipients: list[str]) -> int:
    out.mkdir(parents=True, exist_ok=True)
    if (out / "quiet-period.json").exists():
        raise ExportError(f"{out}/quiet-period.json exists: an earlier quiet period was not ended. "
                          "Run with --resume-apps first.")
    encrypted = on_encrypted_device(out)
    if encrypted is False:
        warn(f"{out} is not on an encrypted device: the export holds every member's files and photos")
    image = helper_image()
    manifest = {"format": FORMAT, "tool": "admin-tools/export-community-data.py", "started": now(),
                **inventory.facts, "consistent": quiesce}

    say("pass 1: buckets, while members keep working")
    for bucket in inventory.buckets:
        say(f"syncing {bucket.namespace}/{bucket.bucket}")
        sync_bucket(kube, bucket, out)

    quiet = QuietPeriod(kube, out)
    try:
        if quiesce:
            say("quiet period: stopping writers")
            manifest["quiet_period"] = {"start": now()}
            quiet.start(inventory)  # inside try: a half-done start is undone too
        say("pass 2: buckets again, databases, volumes, secrets")
        for bucket in inventory.buckets:
            sync_bucket(kube, bucket, out)
        manifest["buckets"] = [{"namespace": b.namespace, "bucket": b.bucket, "endpoint": b.endpoint,
                                "dir": str(bucket_dir(out, b).relative_to(out)), **local_size(bucket_dir(out, b))}
                               for b in inventory.buckets]
        manifest["databases"] = []
        for db in inventory.databases:
            describe_database(kube, db)
            say(f"dumping {db.namespace}/{db.cluster} (PostgreSQL {db.pg_major}): {', '.join(db.names)}")
            files = dump_database(kube, db, out)
            manifest["databases"].append({"namespace": db.namespace, "cluster": db.cluster, "image": db.image,
                                          "pg_major": db.pg_major, "databases": db.names,
                                          "dir": f"databases/{db.namespace}-{db.cluster}", "files": files})
        manifest["volumes"] = []
        for volume in inventory.volumes:
            say(f"taking volume {volume.namespace}/{volume.claim}")
            path = export_volume(kube, volume, image, out)
            manifest["volumes"].append({"namespace": volume.namespace, "claim": volume.claim,
                                        "file": str(path.relative_to(out)), "bytes": path.stat().st_size,
                                        "taken_live": not quiesce or volume.namespace in KEEP_RUNNING_NAMESPACES})
        say(f"encrypting {len(inventory.secrets)} secrets")
        encrypt_secrets(inventory.secrets, out / "secrets.json.age", recipients)
        manifest["secrets"] = {"file": "secrets.json.age",
                               "names": [f"{s['metadata']['namespace']}/{s['metadata']['name']}"
                                         for s in inventory.secrets]}
    finally:
        if quiesce:
            say("ending the quiet period")
            quiet.end()
            manifest.setdefault("quiet_period", {})["end"] = now()
    manifest["finished"] = now()
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    write_checksums(out)
    say(f"export in {out}")
    if not manifest["base_commit"]:
        warn("the base commit is not known (base Applications are not pinned to one commit); "
             "make the bundle from the commit this community runs")
    else:
        say(f"make the bundle from the same commit: make-offline-bundle.py --ref {manifest['base_commit']}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", required=True, help="export directory (created, or updated if it exists)")
    parser.add_argument("--kubeconfig", help="the community's kubeconfig (default: kubectl's own)")
    parser.add_argument("--plan", action="store_true", help="show what would be exported and how big it is")
    parser.add_argument("--no-quiesce", action="store_true", help="no quiet period; the export is not consistent")
    parser.add_argument("--age-recipient", action="append", default=[],
                        help="encrypt the secrets to this age recipient or recipients file (else a passphrase)")
    parser.add_argument("--resume-apps", action="store_true",
                        help="start again what an interrupted quiet period stopped, and exit")
    args = parser.parse_args(argv)
    missing = [tool for tool in ("kubectl", "rclone", "age") if not shutil.which(tool)]
    if missing:
        raise ExportError("missing tools: " + ", ".join(missing))
    kube, out = Kube(args.kubeconfig), Path(args.out).expanduser().resolve()
    if args.resume_apps:
        QuietPeriod(kube, out).end()
        remove_helpers(kube)
        say("everything the quiet period stopped is started again")
        return 0
    remove_helpers(kube)
    inventory = discover(kube)
    print_inventory(inventory)
    if args.plan:
        return plan(kube, inventory, out)
    return export(kube, inventory, out, not args.no_quiesce, args.age_recipient)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ExportError as error:
        warn(str(error))
        sys.exit(1)
