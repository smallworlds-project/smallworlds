#!/usr/bin/env python3
"""Install a community on this machine, without internet (offline route, tool 3).

    sudo ./smallworlds-offline-install --bundle /media/bundle --domain example.org \\
        --apps nextcloud,immich,jitsi,euro-office --backup-dir /mnt/disk2/smallworlds-backup \\
        [--export /media/export]

Decision: docs/adr/0069. Design: plans-and-walkthroughs/design-offline-install.md.
Runs on the Cluster Node as root, Python standard library only. Every stage can
be run again: what is already there is kept (the Cluster CA, the generated
passwords) or checked and skipped (the bundle's checksums, images).

  preflight   tools, the bundle made for this machine's architecture (amd64 or
              arm64), the bundle's SHA256SUMS, this checkout's pins = the bundle's
  cluster CA  root (10 years, name-constrained to the domain; its key stays here,
              root-only) and issuing CA (2 years) under /var/lib/smallworlds-offline/ca
  repository  the Offline Repository (generate_offline_repository.py), published
              as the bare repository the in-cluster git server serves
  extras      what applications would download while running, from the bundle's
              extras/ to /var/lib/smallworlds-offline/extras: Nextcloud's apps,
              unpacked, and Gallery's models (the Offline Repository points
              Nextcloud's init container and Gallery's model cache there)
  secrets     the Cluster Secrets smallworlds-init.sh writes online, generated
              once and kept in /var/lib/smallworlds-offline/secrets.env
  bootstrap   infrastructure/local/bootstrap-local-node.sh from this checkout, in
              bundle mode: K3s, every image, the git server, Argo CD, the root app
  restore     with --export: the gate holds each restored application until its
              secrets, databases, buckets and volumes are back (offline_restore.py)
  verify      waits until every Application is Synced and Healthy
  lan dns     smallworlds-lan-dns: this machine's dnsmasq answers for the
              community's names on its LAN address, for devices without a hosts
              file (phones); --no-lan-dns removes it
  handover    addresses, the hosts line, where the credentials and the CA root are

The base and the overlay come from the bundle; this tool and the bootstrap script
from the checkout it runs from, so a newer checkout can install an older bundle
as long as both pin the same K3s and Argo CD.
Tests: admin-tools/test-offline-install.py.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import secrets
import shutil
import socket
import string
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY_ROOT = HERE.parent
STATE = Path("/var/lib/smallworlds-offline")
GIT_URL = "git://offline-git.smallworlds-offline.svc.cluster.local/repo.git"
KUBECONFIG = "/etc/rancher/k3s/k3s.yaml"
REQUIRED_TOOLS = ["git", "tar", "curl", "sha256sum", "openssl", "ip", "systemctl"]
# The names every community has, and the one each optional application adds
# (mirrors admin-tools/setup-wizard/plan.py and smallworlds-init.sh's dns_subdomains).
CORE_SUBDOMAINS = ["identity", "dashboard", "join", "deploy", "monitoring", "ops", "vpn"]
SUBDOMAIN_BY_APP = {"nextcloud": "files", "immich": "photos", "forgejo": "git", "excalidraw": "whiteboard",
                    "jitsi": "meet", "collabora": "office", "euro-office": "office", "stalwart": "mail",
                    "bulwark": "webmail", "pod-gateway": "pod"}
ROOT_DAYS, ISSUING_DAYS = 3650, 730
# What the kernel calls the machine, as K3s's releases and image platforms name it.
MACHINE_ARCHITECTURES = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}


class InstallError(Exception):
    pass


def say(message: str) -> None:
    print(f">>> {message}", flush=True)


def run(cmd: list[str], *, check: bool = True, env: dict | None = None, cwd: Path | None = None,
        capture: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, env=env, cwd=cwd, text=True, capture_output=capture)
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()[-1500:] if capture else ""
        raise InstallError(f"{' '.join(cmd[:3])} … failed{': ' + detail if detail else ''}")
    return result


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# --- preflight ---------------------------------------------------------------------


def missing_tools() -> list[str]:
    return [tool for tool in REQUIRED_TOOLS if shutil.which(tool) is None]


def machine_architecture() -> str:
    machine = os.uname().machine
    return MACHINE_ARCHITECTURES.get(machine, machine)


def bundle_architecture(bundle: Path) -> str:
    """What the bundle was made for (make-offline-bundle.py --arch); bundles made
    before it was written down are amd64."""
    file = bundle / "architecture"
    return file.read_text().strip() if file.exists() else "amd64"


def pins_differ(checkout_pins: Path, bundle_pins: Path) -> bool:
    def values(path: Path) -> dict:
        return dict(line.split("=", 1) for line in path.read_text().splitlines()
                    if line and not line.startswith("#") and "=" in line)
    return values(checkout_pins) != values(bundle_pins)


def verify_bundle(bundle: Path, state: Path) -> None:
    """sha256sum -c over the whole bundle, skipped when the same SHA256SUMS was
    verified before (it reads 11 GB)."""
    sums = bundle / "SHA256SUMS"
    if not sums.exists():
        raise InstallError(f"{bundle} has no SHA256SUMS: not an Offline Bundle")
    digest = hashlib.sha256(sums.read_bytes()).hexdigest()
    marker = state / "bundle-verified"
    if marker.exists() and marker.read_text().strip() == digest:
        say("bundle checksums verified before; skipped")
        return
    say("verifying the bundle's checksums (a few minutes)")
    result = run(["sha256sum", "-c", "--quiet", "SHA256SUMS"], cwd=bundle, check=False)
    if result.returncode:
        raise InstallError("the bundle does not match its SHA256SUMS:\n" + (result.stdout + result.stderr)[-1500:])
    marker.write_text(digest + "\n")


def preflight(args) -> None:
    if os.geteuid() != 0:
        raise InstallError("run as root (sudo): this installs K3s and writes to /var/lib")
    missing = missing_tools()
    if missing:
        raise InstallError(f"missing tools: {', '.join(missing)} — install them from the "
                           "operating system's media; the bundle carries no OS packages")
    if sys.version_info < (3, 11):
        raise InstallError("python3 3.11 or newer is required")
    for part in ("bootstrap/bootstrap-pins.env", "git/smallworlds.bundle", "images/images.tsv", "applications.json"):
        if not (args.bundle / part).exists():
            raise InstallError(f"{args.bundle} is not an Offline Bundle: {part} is missing")
    # Before the checksums, which read the whole bundle: a Mac's Linux VM is
    # arm64 on Apple Silicon, and an amd64 bundle cannot run there.
    made_for, machine = bundle_architecture(args.bundle), machine_architecture()
    if made_for != machine:
        raise InstallError(f"the bundle is for linux/{made_for}, this machine is {os.uname().machine}: "
                           f"make one with make-offline-bundle.py --arch {machine} (or make-offline-stick.sh "
                           f"--arch {machine})")
    if pins_differ(REPOSITORY_ROOT / "infrastructure/bootstrap-pins.env", args.bundle / "bootstrap/bootstrap-pins.env"):
        raise InstallError("this checkout pins another K3s or Argo CD than the bundle: run the tool from the "
                           "checkout the bundle was made from (git clone -b offline-base <bundle>/git/smallworlds.bundle)")
    STATE.mkdir(mode=0o755, parents=True, exist_ok=True)
    verify_bundle(args.bundle, STATE)
    args.base_commit = bundle_commit(args.bundle)
    if args.export:
        prepare_restore(args)


# --- the export ----------------------------------------------------------------------

# Namespaces whose application only some communities run; every other one with
# data in an export is part of the platform. The Member Network is off offline.
OFFLINE_OFF = {"member-network"}


def deployed_namespace(namespace: str, apps: list[str], optional: list[str]) -> bool:
    if namespace in OFFLINE_OFF:
        return False
    return namespace in apps or namespace not in optional


def prepare_restore(args) -> None:
    """Read, check and decrypt the export before anything is installed."""
    restore_tools = load("offline_restore", HERE / "offline_restore.py")
    args.manifest = restore_tools.read_manifest(args.export, args.domain, args.accept_inconsistent)
    restore_tools.verify_export(args.export, STATE, run)
    age = restore_tools.age_binary(args.bundle, STATE, run, machine_architecture())
    args.restore_secrets = restore_tools.decrypt_secrets(args.export, args.manifest, age, args.age_identity)
    args.restored_values = restore_tools.cluster_values(args.restore_secrets)
    optional = load("offline_repo", HERE / "generate_offline_repository.py").OPTIONAL_APPS
    args.restore_namespaces, skipped = restore_tools.restorable(
        args.manifest, lambda ns: deployed_namespace(ns, args.apps, optional))
    for namespace in skipped:
        print(f"!!! the export holds data of {namespace}, which this install does not run: it stays in the export",
              file=sys.stderr)
    say(f"export of {args.manifest['domain']} from {args.manifest.get('finished', '?')}: restoring "
        f"{', '.join(args.restore_namespaces) or 'nothing'}")
    if args.manifest.get("base_commit") and args.base_commit and args.manifest["base_commit"] != args.base_commit:
        print(f"!!! the export was taken at base {args.manifest['base_commit'][:12]}, this install is "
              f"{args.base_commit[:12]}: applications older than the data refuse it; make the bundle "
              "with --ref <the export's base commit>", file=sys.stderr)


def bundle_commit(bundle: Path) -> str:
    result = run(["git", "bundle", "list-heads", str(bundle / "git/smallworlds.bundle"), "refs/heads/offline-base"],
                 check=False)
    return result.stdout.split()[0] if result.returncode == 0 and result.stdout.strip() else ""


def write_gate(args) -> None:
    """The gate policy, before K3s starts, unless every namespace is restored."""
    restore_tools = load("offline_restore", HERE / "offline_restore.py")
    pending = pending_namespaces(args.restore_namespaces)
    if not pending:
        return
    restore_tools.GATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    restore_tools.GATE_FILE.write_text(restore_tools.gate_policy(pending))
    say(f"restore gate set for {', '.join(pending)}")


def bundle_image(bundle: Path, prefix: str) -> str:
    lines = (bundle / "images/images.tsv").read_text().splitlines()
    found = sorted({line.split("\t")[0] for line in lines[1:] if line.startswith(prefix)})
    if len(found) != 1:
        raise InstallError(f"the bundle should hold one {prefix}* image, found {found or 'none'}")
    return found[0]


def restore_images(bundle: Path) -> dict[str, str]:
    """The two images a restore runs its Pods with, both in the bundle (and so
    in the node's image store after the bootstrap)."""
    return {"rclone": bundle_image(bundle, "docker.io/rclone/rclone:"),
            "helper": bundle_image(bundle, "docker.io/alpine/k8s:")}


def pending_namespaces(namespaces: list[str]) -> list[str]:
    def done(ns: str) -> list[str]:
        record = STATE / "restore" / f"{ns}.json"
        return json.loads(record.read_text()) if record.exists() else []
    return [ns for ns in namespaces if "release" not in done(ns)]


def restore_data(args) -> None:
    restore_tools = load("offline_restore", HERE / "offline_restore.py")
    say(f"restoring the export (at most {args.restore_timeout // 60} minutes)")
    try:
        waiting = restore_tools.restore(restore_tools.Kube(KUBECONFIG), args.restore_namespaces, args.manifest,
                                        args.restore_secrets, args.export, STATE, args.images, args.restore_timeout)
    except restore_tools.RestoreError as error:
        raise InstallError(f"restore: {error}\nRun this again once the reason is fixed; finished steps are kept.")
    if waiting:
        raise InstallError(f"restore not finished for {', '.join(waiting)}; run this again to continue")


# --- the Cluster CA ------------------------------------------------------------------


def root_extensions(domain: str) -> list[str]:
    """The root may only vouch for the community's own names: a DNS subtree, and
    no IP address at all (a constraint on DNS names alone leaves IP names free)."""
    return ["basicConstraints=critical,CA:TRUE",
            "keyUsage=critical,keyCertSign,cRLSign",
            "subjectKeyIdentifier=hash",
            f"nameConstraints=critical,permitted;DNS:{domain},"
            "excluded;IP:0.0.0.0/0.0.0.0,excluded;IP:0:0:0:0:0:0:0:0/0:0:0:0:0:0:0:0"]


def make_cluster_ca(directory: Path, domain: str) -> None:
    """root.key/root.crt and issuing/{tls.key,tls.crt,ca.crt} (what the bootstrap's
    CLUSTER_CA_DIR wants). Kept when present for the same domain."""
    issuing = directory / "issuing"
    root_crt = directory / "root.crt"
    if root_crt.exists():
        text = run(["openssl", "x509", "-in", str(root_crt), "-noout", "-ext", "nameConstraints"]).stdout
        if f"DNS:{domain}" not in text:
            raise InstallError(f"{directory} holds a Cluster CA for another domain; move it away to make a new one")
        say("Cluster CA exists; kept")
        return
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    issuing.mkdir(mode=0o700, exist_ok=True)
    os.chmod(directory, 0o700)
    key = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes"]
    run(["openssl", "req", "-x509", *key, "-keyout", str(directory / "root.key"), "-out", str(root_crt),
         "-days", str(ROOT_DAYS), "-subj", f"/O=SmallWorlds/CN={domain} Cluster CA",
         *[arg for ext in root_extensions(domain) for arg in ("-addext", ext)]])
    run(["openssl", "req", "-x509", *key, "-keyout", str(issuing / "tls.key"), "-out", str(issuing / "tls.crt"),
         "-CA", str(root_crt), "-CAkey", str(directory / "root.key"), "-days", str(ISSUING_DAYS),
         "-subj", f"/O=SmallWorlds/CN={domain} Issuing CA",
         "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
         "-addext", "keyUsage=critical,keyCertSign,cRLSign",
         "-addext", "subjectKeyIdentifier=hash", "-addext", "authorityKeyIdentifier=keyid"])
    shutil.copyfile(root_crt, issuing / "ca.crt")
    for path in (directory / "root.key", issuing / "tls.key"):
        os.chmod(path, 0o600)
    say(f"Cluster CA made for {domain}: root {ROOT_DAYS // 365} years, issuing CA {ISSUING_DAYS // 365} years")


# --- the Cluster Secrets ---------------------------------------------------------------


def password(length: int = 32) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


SECRET_VALUES = {"KC_PASS": password, "KC_OPERATOR_PASS": password, "INVITE_SECRET": password,
                 "GRAFANA_PASS": password, "GARAGE_RPC_SECRET": lambda: secrets.token_hex(32),
                 "GARAGE_ADMIN_TOKEN": lambda: secrets.token_hex(32),
                 "GARAGE_BACKUP_RPC_SECRET": lambda: secrets.token_hex(32),
                 "GARAGE_BACKUP_ADMIN_TOKEN": lambda: secrets.token_hex(32)}


def cluster_secret_values(path: Path, restored: dict[str, str] | None = None) -> dict[str, str]:
    """Generated once; a second run must hand the cluster the same values. Values
    restored data depends on (Keycloak's passwords live in its database) come
    from the export and win."""
    values = {}
    if path.exists():
        values = dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
    values.update(restored or {})
    for key, make in SECRET_VALUES.items():
        values.setdefault(key, make())
    path.write_text("".join(f"{key}={value}\n" for key, value in values.items()))
    os.chmod(path, 0o600)
    return values


def secrets_manifest(values: dict[str, str], domain: str, admin_email: str) -> str:
    """The Secrets smallworlds-init.sh writes for in-house Garage, with nothing
    that reaches a provider (no Hetzner token, no repository credentials)."""
    def namespace(name: str) -> str:
        return f"---\napiVersion: v1\nkind: Namespace\nmetadata:\n  name: {name}\n"

    def secret(name: str, ns: str, data: dict) -> str:
        body = "".join(f'  {key}: "{value}"\n' for key, value in data.items())
        return f"---\napiVersion: v1\nkind: Secret\nmetadata:\n  name: {name}\n  namespace: {ns}\ntype: Opaque\nstringData:\n{body}"

    return "".join([
        f'---\napiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: smallworlds-global-config\n  namespace: default\n'
        f'data:\n  ADMIN_EMAIL: "{admin_email}"\n  DOMAIN: "{domain}"\n  ENV_EXT: ""\n',
        namespace("keycloak"),
        secret("keycloak-admin-creds", "keycloak", {"admin-password": values["KC_PASS"],
                                                    "operator-password": values["KC_OPERATOR_PASS"],
                                                    "bulk-invite-secret": values["INVITE_SECRET"]}),
        namespace("stalwart"),
        secret("stalwart-dns-secrets", "stalwart", {"HCLOUD_TOKEN": "", "DOMAIN": domain, "ENV_EXT": ""}),
        namespace("monitoring"),
        secret("grafana-admin-creds", "monitoring", {"admin-user": "admin", "admin-password": values["GRAFANA_PASS"]}),
        namespace("garage-system"),
        secret("garage-auth-secret", "garage-system", {"rpcSecret": values["GARAGE_RPC_SECRET"],
                                                       "adminToken": values["GARAGE_ADMIN_TOKEN"]}),
        namespace("garage-backup-system"),
        secret("garage-auth-secret", "garage-backup-system", {"rpcSecret": values["GARAGE_BACKUP_RPC_SECRET"],
                                                              "adminToken": values["GARAGE_BACKUP_ADMIN_TOKEN"]}),
    ])


# --- the repository and the bootstrap -------------------------------------------------------


def repository(args) -> str:
    """Build the Offline Repository when its inputs changed; returns the commit."""
    inputs = json.dumps({"bundle": hashlib.sha256((args.bundle / "SHA256SUMS").read_bytes()).hexdigest(),
                         "generator": hashlib.sha256((HERE / "generate_offline_repository.py").read_bytes()).hexdigest(),
                         "domain": args.domain, "apps": sorted(args.apps), "photos": args.photos})
    marker, bare = STATE / "repository.json", STATE / "git" / "repo.git"
    if marker.exists() and bare.exists():
        recorded = json.loads(marker.read_text())
        if recorded["inputs"] == inputs:
            say(f"Offline Repository unchanged at {recorded['head'][:12]}")
            return recorded["head"]
    generator = load("offline_repo", HERE / "generate_offline_repository.py")
    work = STATE / "work"
    if work.exists():
        shutil.rmtree(work)
    head = generator.build(args.bundle, work, args.domain, args.apps, args.photos, GIT_URL)
    (STATE / "git").mkdir(mode=0o755, exist_ok=True)
    generator.publish(work, bare)
    run(["chmod", "-R", "a+rX", str(STATE / "git")])
    marker.write_text(json.dumps({"inputs": inputs, "head": head}) + "\n")
    say(f"Offline Repository at {head[:12]}")
    return head


def place_extras(bundle: Path, extras: Path) -> None:
    """The bundle's extras/ as Pods read them: each Nextcloud app unpacked into
    nextcloud-apps/<app>/, the models as ml-cache/. Replaced as a whole when the
    bundle changed, skipped when it did not. Both directories always exist,
    because the Pods mount them as hostPath type Directory."""
    digest = hashlib.sha256((bundle / "SHA256SUMS").read_bytes()).hexdigest()
    marker = extras / ".from-bundle"
    if marker.exists() and marker.read_text().strip() == digest:
        say("extras in place from this bundle; skipped")
        return
    staging = extras.with_name(extras.name + ".new")
    if staging.exists():
        shutil.rmtree(staging)
    (staging / "nextcloud-apps").mkdir(parents=True)
    source = bundle / "extras"
    apps = source / "nextcloud-apps" / "apps.tsv"
    names = []
    if apps.exists():
        lines = apps.read_text().splitlines()
        header = lines[0].split("\t")
        for line in lines[1:]:
            row = dict(zip(header, line.split("\t")))
            run(["tar", "-xzf", str(source / "nextcloud-apps" / row["file"]), "--no-same-owner",
                 "-C", str(staging / "nextcloud-apps")])
            if not (staging / "nextcloud-apps" / row["app"] / "appinfo" / "info.xml").exists():
                raise InstallError(f"{row['file']} does not unpack into {row['app']}/")
            names.append(f"{row['app']} {row['version']}")
    if (source / "ml-cache").is_dir():
        run(["cp", "-a", str(source / "ml-cache"), str(staging / "ml-cache")])
    else:
        (staging / "ml-cache").mkdir()
        print("!!! the bundle has no Gallery models (made with --skip-models): photo search and faces will not work",
              file=sys.stderr)
    # Readable by every Pod; writable by root only (Gallery's ML service runs as
    # root and writes optimized models next to the ones it loads).
    run(["chmod", "-R", "a+rX,go-w", str(staging)])
    if shutil.which("selinuxenabled") and run(["selinuxenabled"], check=False).returncode == 0:
        run(["chcon", "-R", "-t", "container_file_t", str(staging)])
    (staging / ".from-bundle").write_text(digest + "\n")
    old = extras.with_name(extras.name + ".old")
    if extras.exists():
        extras.rename(old)
    staging.rename(extras)
    shutil.rmtree(old, ignore_errors=True)
    say(f"extras in place: Nextcloud apps {', '.join(names) or 'none'}; Gallery's models")


def bootstrap_config(args, head: str, secrets_file: Path, run_id: str) -> str:
    values = {"DOMAIN": args.domain, "ENV_EXT": "", "ROOT_APP_GIT_URL": GIT_URL, "ROOT_APP_GIT_REVISION": head,
              "DATA_DIR": args.data_dir, "BACKUP_DIR": args.backup_dir, "OBJECT_STORAGE": "garage",
              "NODE_NAME": "smallworlds-local-node", "PROFILE_ID": f"offline-{args.domain}",
              "BOOTSTRAP_RUN_ID": run_id, "SECRETS_MANIFEST": str(secrets_file),
              "SMALLWORLDS_BUNDLE": str(args.bundle), "OFFLINE_REPOSITORY": str(STATE / "git"),
              "CLUSTER_CA_DIR": str(STATE / "ca" / "issuing"), "NODE_IP": args.node_ip or "",
              "ALLOW_SHARED_BACKUP_DISK": "1" if getattr(args, "backup_on_same_disk", False) else ""}
    return "".join(f"{key}='{value}'\n" for key, value in values.items())


def bootstrap(args, head: str) -> None:
    values = cluster_secret_values(STATE / "secrets.env", args.restored_values)
    run_id = f"offline-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}-{secrets.token_hex(4)}"
    run_dir = Path(tempfile.mkdtemp(prefix="sw-offline-bootstrap-"))
    try:
        secrets_file = run_dir / "secrets.yaml"
        secrets_file.write_text(secrets_manifest(values, args.domain, args.admin_email))
        os.chmod(secrets_file, 0o600)
        config = run_dir / "config.env"
        config.write_text(bootstrap_config(args, head, secrets_file, run_id))
        os.chmod(config, 0o600)
        say("bootstrapping K3s, the images, the git server and Argo CD from the bundle")
        script = REPOSITORY_ROOT / "infrastructure/local/bootstrap-local-node.sh"
        result = subprocess.run(["bash", str(script), str(config)])
        if result.returncode:
            raise InstallError(f"the bootstrap stopped (exit {result.returncode}); run this again once the "
                               "reason above is fixed — finished steps are skipped")
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


# --- restoring into a running install (--restore-only) ---------------------------------------

INSTALL_RECORD = STATE / "install.json"
SECRETS_ADDON = Path("/var/lib/rancher/k3s/server/manifests/smallworlds-secrets.yaml")


def keep_for_restore(args) -> None:
    """What a later --restore-only needs without the bundle: this install's
    settings, the two images a restore runs, and age."""
    record = {"domain": args.domain, "apps": args.apps, "photos": args.photos, "admin_email": args.admin_email,
              "base_commit": args.base_commit, "images": {}}
    try:
        record["images"] = restore_images(args.bundle)
    except InstallError as error:
        print(f"!!! {error}: a later --restore-only will need the bundle's images", file=sys.stderr)
    INSTALL_RECORD.write_text(json.dumps(record, indent=2) + "\n")
    try:
        load("offline_restore", HERE / "offline_restore.py").age_binary(args.bundle, STATE, run,
                                                                        machine_architecture())
    except Exception as error:  # an old bundle without age: only a restore needs it
        print(f"!!! {error}", file=sys.stderr)


def read_install_record() -> dict:
    if not INSTALL_RECORD.exists() or not Path(KUBECONFIG).exists():
        raise InstallError(f"no offline install on this machine ({INSTALL_RECORD} or {KUBECONFIG} is missing): "
                           "install first, or install and restore in one go with --bundle … --export …")
    record = json.loads(INSTALL_RECORD.read_text())
    if set(record.get("images") or {}) != {"rclone", "helper"}:
        raise InstallError(f"{INSTALL_RECORD} names no restore images: run the install again from its bundle")
    return record


def restore_only(args) -> int:
    """Restore an export into the community this machine already runs: hold the
    restored applications at the gate, replace their data, release them."""
    if os.geteuid() != 0:
        raise InstallError("run as root (sudo): the restore writes to /var/lib and K3s' manifests")
    record = read_install_record()
    args.domain, args.apps, args.admin_email = record["domain"], record["apps"], record["admin_email"]
    args.base_commit, args.images, args.bundle = record.get("base_commit", ""), record["images"], None
    prepare_restore(args)
    if not args.restore_namespaces:
        say("the export holds nothing this install runs; nothing to do")
        return 0
    restore_tools = load("offline_restore", HERE / "offline_restore.py")
    kube = restore_tools.Kube(KUBECONFIG)
    # Keycloak's administrator passwords are in its database: the restored
    # realm keeps the exported ones, so the Secret (and the manifest K3s
    # applies again at every start) takes them over.
    values = cluster_secret_values(STATE / "secrets.env", args.restored_values)
    SECRETS_ADDON.write_text(secrets_manifest(values, args.domain, args.admin_email))
    os.chmod(SECRETS_ADDON, 0o600)
    kube("apply", "-f", str(SECRETS_ADDON))
    digest = hashlib.sha256((args.export / "SHA256SUMS").read_bytes()).hexdigest()
    try:
        restore_tools.clear_previous_restore(kube, STATE, args.restore_namespaces, digest)
        pending = pending_namespaces(args.restore_namespaces)
        if pending:
            restore_tools.apply_gate(kube, pending)
            say(f"restore gate set for {', '.join(pending)}; their running Pods are stopped")
            restore_tools.hold_running_applications(kube, pending)
    except restore_tools.RestoreError as error:
        raise InstallError(f"restore: {error}")
    restore_data(args)
    # Applications without data in the export still sign in with Keycloak,
    # which now holds the exported client secrets.
    exists = lambda ns: kube.json("get", "namespace", ns) is not None  # noqa: E731
    others = restore_tools.client_secret_namespaces(args.restore_secrets, args.restore_namespaces, exists)
    restore_tools.restore_client_secrets(kube, args.restore_secrets, others, restart=True)
    for namespace in unregistered_clients(kube, args.restore_secrets):
        print(f"!!! {namespace}: the export's Keycloak has no sign-in client for it (the exported community did "
              f"not run it). Register it again: kubectl delete secret keycloak-secret -n {namespace}, then sync "
              f"its Application in Argo CD", file=sys.stderr)
    waiting = verify(args.verify_timeout)
    say("the export is restored")
    if waiting:
        print(f"!!! not yet ready: {', '.join(waiting)}", file=sys.stderr)
        return 1
    return 0


def unregistered_clients(kube, exported: list[dict]) -> list[str]:
    have = {s["metadata"]["namespace"] for s in exported if s["metadata"]["name"] == "keycloak-secret"}
    listing = kube.json("get", "secrets", "-A", "--field-selector", "metadata.name=keycloak-secret") or {}
    return sorted({item["metadata"]["namespace"] for item in listing.get("items", [])} - have)


# --- verify and hand over -------------------------------------------------------------------


def unready_applications(listing: dict) -> list[str]:
    waiting = []
    for item in listing.get("items", []):
        status = item.get("status", {})
        health = status.get("health", {}).get("status", "Unknown")
        sync = status.get("sync", {}).get("status", "Unknown")
        if (health, sync) != ("Healthy", "Synced"):
            waiting.append(f"{item['metadata']['name']} ({health}, {sync})")
    return waiting


def verify(timeout: int) -> list[str]:
    say(f"waiting for every Application to be Synced and Healthy (at most {timeout // 60} minutes)")
    env = {**os.environ, "KUBECONFIG": KUBECONFIG}
    deadline, waiting, reported = time.monotonic() + timeout, ["(none listed yet)"], 0.0
    while time.monotonic() < deadline:
        result = run(["kubectl", "get", "applications.argoproj.io", "-n", "argocd", "-o", "json"], check=False, env=env)
        if result.returncode == 0:
            listing = json.loads(result.stdout)
            waiting = unready_applications(listing)
            if listing.get("items") and not waiting:
                say(f"all {len(listing['items'])} Applications are Synced and Healthy")
                return []
        if time.monotonic() - reported > 120:
            say(f"still waiting for {len(waiting)}: {', '.join(waiting[:8])}{' …' if len(waiting) > 8 else ''}")
            reported = time.monotonic()
        time.sleep(15)
    return waiting


def hostnames(domain: str, apps: list[str]) -> list[str]:
    subs = CORE_SUBDOMAINS + sorted({SUBDOMAIN_BY_APP[app] for app in apps if app in SUBDOMAIN_BY_APP})
    return [f"{sub}.{domain}" for sub in subs]


def handover(args, node_ip: str, lan_dns_answers: bool = False) -> None:
    values = cluster_secret_values(STATE / "secrets.env")
    credentials = STATE / "credentials.txt"
    credentials.write_text(
        f"Keycloak administrator (master realm):  admin / {values['KC_PASS']}\n"
        f"Operator (master realm):                 operator / {values['KC_OPERATOR_PASS']}\n"
        f"Grafana:                                 admin / {values['GRAFANA_PASS']}\n")
    os.chmod(credentials, 0o600)
    print()
    say("the community is installed")
    print(f"  Addresses:    https://identity.{args.domain}, https://dashboard.{args.domain}, ...")
    print(f"  Credentials:  {credentials} (root only)")
    print(f"  Cluster CA:   {STATE / 'smallworlds-ca.crt'} — install it on every device that uses the community")
    print(f"  Kubeconfig:   {KUBECONFIG}")
    line = f"{node_ip} {' '.join(hostnames(args.domain, args.apps))}"
    (STATE / "hosts").write_text(line + "\n")  # the stick's launcher adds it to this machine's /etc/hosts
    if lan_dns_answers:
        print(f"  Names:        give devices {node_ip} as their DNS server (the router's DHCP, or each device's")
        print("                Wi-Fi settings: DNS manual); a computer can take the hosts line instead:")
    else:
        print("  Until your LAN's DNS answers for the community, add this line to each device's hosts file:")
    print(f"    {line}")


# --- names for the LAN ---------------------------------------------------------------
#
# Phones cannot be given a hosts line: Android and iOS have no file to edit. So
# this machine answers for the community's names itself, with the dnsmasq most
# Linux desktops already carry (NetworkManager and libvirt depend on it). It
# listens on the node's address only, so the machine's own resolver
# (systemd-resolved on 127.0.0.53), libvirt's and a hotspot's dnsmasq keep
# theirs. It names exactly the hosts line's names, not the whole domain: a
# device that uses it while there is internet still reaches the domain's other
# names, and every other question goes on to this machine's own resolver.

LAN_DNS_CONF = Path("/etc/smallworlds/lan-dns.conf")
LAN_DNS_UNIT = Path("/etc/systemd/system/smallworlds-lan-dns.service")


def lan_dns_config(node_ip: str, names: list[str], port: int = 53,
                   pid_file: str = "/run/smallworlds-lan-dns.pid") -> str:
    lines = ["# Written by smallworlds-offline-install: the community's names for the devices",
             "# on this LAN (doc/local-deployment.md, \"Without internet\"). A re-run rewrites it.",
             f"port={port}",
             f"listen-address={node_ip}",
             "bind-dynamic",
             "no-hosts",
             "domain-needed",
             "bogus-priv",
             f"pid-file={pid_file}"]
    lines += [f"address=/{name}/{node_ip}" for name in names]
    return "\n".join(lines) + "\n"


def lan_dns_unit(dnsmasq: str) -> str:
    return f"""[Unit]
Description=SmallWorlds: the community's names for the devices on this LAN (dnsmasq)
Wants=network-online.target
After=network-online.target

[Service]
ExecStart={dnsmasq} --keep-in-foreground --conf-file={LAN_DNS_CONF}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
"""


def ask_dns(server: str, name: str, port: int = 53, timeout: float = 3.0) -> list[str]:
    """The A records `server` answers for `name`: one UDP query, standard library only."""
    query_id = secrets.randbits(16)
    question = b"".join(bytes([len(label)]) + label.encode() for label in name.split(".")) + b"\0"
    question += struct.pack(">HH", 1, 1)  # A, IN
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            sock.sendto(struct.pack(">HHHHHH", query_id, 0x0100, 1, 0, 0, 0) + question, (server, port))
            data = sock.recv(512)
    except OSError:
        return []
    answer_id, flags, _, count = struct.unpack(">HHHH", data[:8])
    if answer_id != query_id or flags & 0x000F:
        return []
    offset, addresses = 12 + len(question), []
    for _ in range(count):
        while data[offset] and data[offset] & 0xC0 != 0xC0:  # the record's name: labels ...
            offset += 1 + data[offset]
        offset += 2 if data[offset] else 1                   # ... ending in a pointer or a zero
        kind, _, _, length = struct.unpack(">HHIH", data[offset:offset + 10])
        offset += 10
        if kind == 1 and length == 4:
            addresses.append(socket.inet_ntoa(data[offset:offset + 4]))
        offset += length
    return addresses


def lan_firewall_note() -> str:
    """The node asks itself over loopback, past the firewall; phones do not."""
    if run(["systemctl", "is-active", "--quiet", "firewalld"], check=False).returncode == 0:
        return ("firewalld is active: let 53/udp and 53/tcp in "
                "(firewall-cmd --permanent --add-service=dns && firewall-cmd --reload)")
    if shutil.which("ufw") and "Status: active" in run(["ufw", "status"], check=False).stdout:
        return "ufw is active: let 53/udp and 53/tcp in (ufw allow 53)"
    return ""


def lan_dns(args, node_ip: str) -> bool:
    """Start or update smallworlds-lan-dns, or remove it with --no-lan-dns. True when it answers."""
    if args.no_lan_dns:
        if LAN_DNS_UNIT.exists():
            run(["systemctl", "disable", "--now", LAN_DNS_UNIT.name], check=False)
            LAN_DNS_UNIT.unlink()
            LAN_DNS_CONF.unlink(missing_ok=True)
            run(["systemctl", "daemon-reload"], check=False)
            say("names for the LAN: smallworlds-lan-dns removed (--no-lan-dns)")
        return False
    try:
        socket.inet_aton(node_ip)
    except OSError:
        say(f"names for the LAN: skipped, this machine's address is unknown ({node_ip})")
        return False
    dnsmasq = shutil.which("dnsmasq")
    if not dnsmasq:
        say("names for the LAN: no dnsmasq on this machine, so phones cannot find the community")
        say("  (they have no hosts file). Install it while the machine is online "
            "(Debian/Ubuntu: apt install dnsmasq-base, Fedora: dnf install dnsmasq) and run this again,")
        say("  or enter the hosts line's names in the router's DNS")
        return False
    names = hostnames(args.domain, args.apps)
    changed = False
    for path, content in ((LAN_DNS_CONF, lan_dns_config(node_ip, names)), (LAN_DNS_UNIT, lan_dns_unit(dnsmasq))):
        if not path.exists() or path.read_text() != content:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
            changed = True
    if changed:
        run(["systemctl", "daemon-reload"])
    run(["systemctl", "enable", LAN_DNS_UNIT.name], check=False)
    run(["systemctl", "restart" if changed else "start", LAN_DNS_UNIT.name], check=False)
    for _ in range(10):
        if ask_dns(node_ip, names[0]) == [node_ip]:
            say(f"names for the LAN: {node_ip} answers for the community's names (smallworlds-lan-dns)")
            note = lan_firewall_note()
            if note:
                say(f"  {note}")
            return True
        time.sleep(1)
    journal = run(["journalctl", "-u", LAN_DNS_UNIT.name, "-n", "5", "--no-pager", "-o", "cat"], check=False)
    say(f"names for the LAN: smallworlds-lan-dns does not answer on {node_ip}:53")
    for line in journal.stdout.strip().splitlines():
        say(f"  {line}")
    say("  Port 53 taken? ss -lunp 'sport = :53' shows by whom (a hotspot's own dnsmasq listens on its address)")
    return False


def node_address(explicit: str | None) -> str:
    if explicit:
        return explicit
    result = run(["kubectl", "get", "node", "-o", "jsonpath={.items[0].status.addresses[0].address}"], check=False,
                 env={**os.environ, "KUBECONFIG": KUBECONFIG})
    return result.stdout.strip() or "<node address>"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--bundle", type=Path, help="the Offline Bundle directory")
    parser.add_argument("--domain", help="the community's domain, as before (passkeys are bound to it)")
    parser.add_argument("--apps", help="optional applications, comma-separated")
    parser.add_argument("--photos", default="gallery", choices=["gallery", "immich"])
    parser.add_argument("--admin-email", help="default admin@<domain>")
    parser.add_argument("--data-dir", default="/var/lib/smallworlds-data")
    parser.add_argument("--backup-dir", default="/var/lib/smallworlds-backup",
                        help="on a different disk than --data-dir")
    parser.add_argument("--node-ip", help="this machine's LAN address (default: detected)")
    parser.add_argument("--no-lan-dns", action="store_true",
                        help="no dnsmasq answering for the community's names on the LAN (the router's DNS does)")
    parser.add_argument("--verify-timeout", type=int, default=3600, help="seconds")
    parser.add_argument("--export", type=Path, help="a data export to restore (export-community-data.py)")
    parser.add_argument("--age-identity", type=Path,
                        help="the export's age identity, if it was encrypted to a recipient (default: passphrase)")
    parser.add_argument("--accept-inconsistent", action="store_true",
                        help="restore an export taken without a quiet period")
    parser.add_argument("--restore-timeout", type=int, default=6 * 3600, help="seconds")
    parser.add_argument("--restore-only", action="store_true",
                        help="restore --export into the community this machine already runs (no bundle needed)")
    parser.add_argument("--backup-on-same-disk", action="store_true",
                        help="allow --backup-dir on the disk of --data-dir (a laptop): a failing disk then "
                             "loses the data and its backups together")
    args = parser.parse_args(argv)
    args.export = args.export.resolve() if args.export else None
    args.restored_values, args.restore_namespaces = {}, []
    if args.restore_only:
        if not args.export:
            parser.error("--restore-only needs --export")
        return restore_only(args)
    for required in ("bundle", "domain", "apps"):
        if not getattr(args, required):
            parser.error(f"--{required} is required (or --restore-only)")
    args.bundle = args.bundle.resolve()
    args.base_commit, args.images = "", {}
    args.apps = [app for app in args.apps.split(",") if app]
    args.admin_email = args.admin_email or f"admin@{args.domain}"

    preflight(args)
    make_cluster_ca(STATE / "ca", args.domain)
    # What members install on their devices: the certificate only, readable by all.
    shutil.copyfile(STATE / "ca" / "root.crt", STATE / "smallworlds-ca.crt")
    os.chmod(STATE / "smallworlds-ca.crt", 0o644)
    if args.restore_namespaces:
        args.images = restore_images(args.bundle)
    head = repository(args)
    place_extras(args.bundle, STATE / "extras")
    keep_for_restore(args)
    if args.restore_namespaces:
        write_gate(args)
    bootstrap(args, head)
    if args.restore_namespaces:
        restore_data(args)
    waiting = verify(args.verify_timeout)
    node_ip = node_address(args.node_ip)
    handover(args, node_ip, lan_dns(args, node_ip))
    if waiting:
        print(f"!!! not yet ready: {', '.join(waiting)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except InstallError as error:
        print(f"!!! {error}", file=sys.stderr)
        sys.exit(1)
