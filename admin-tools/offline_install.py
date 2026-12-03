#!/usr/bin/env python3
"""Install a community on this machine, without internet (offline route, tool 3).

    sudo ./smallworlds-offline-install --bundle /media/bundle --domain example.org \\
        --apps nextcloud,immich,jitsi,euro-office --backup-dir /mnt/disk2/smallworlds-backup

Decision: docs/adr/0069. Design: plans-and-walkthroughs/design-offline-install.md.
Runs on the Cluster Node as root, Python standard library only. Every stage can
be run again: what is already there is kept (the Cluster CA, the generated
passwords) or checked and skipped (the bundle's checksums, images).

  preflight   tools, the bundle's SHA256SUMS, this checkout's pins = the bundle's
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
  verify      waits until every Application is Synced and Healthy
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
import string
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
    if pins_differ(REPOSITORY_ROOT / "infrastructure/bootstrap-pins.env", args.bundle / "bootstrap/bootstrap-pins.env"):
        raise InstallError("this checkout pins another K3s or Argo CD than the bundle: run the tool from the "
                           "checkout the bundle was made from (git clone -b offline-base <bundle>/git/smallworlds.bundle)")
    STATE.mkdir(mode=0o755, parents=True, exist_ok=True)
    verify_bundle(args.bundle, STATE)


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


def cluster_secret_values(path: Path) -> dict[str, str]:
    """Generated once; a second run must hand the cluster the same values."""
    values = {}
    if path.exists():
        values = dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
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
              "CLUSTER_CA_DIR": str(STATE / "ca" / "issuing"), "NODE_IP": args.node_ip or ""}
    return "".join(f"{key}='{value}'\n" for key, value in values.items())


def bootstrap(args, head: str) -> None:
    values = cluster_secret_values(STATE / "secrets.env")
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


def handover(args, node_ip: str) -> None:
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
    print("  Until your LAN's DNS answers for the community, add this line to each device's hosts file:")
    print(f"    {node_ip} {' '.join(hostnames(args.domain, args.apps))}")


def node_address(explicit: str | None) -> str:
    if explicit:
        return explicit
    result = run(["kubectl", "get", "node", "-o", "jsonpath={.items[0].status.addresses[0].address}"], check=False,
                 env={**os.environ, "KUBECONFIG": KUBECONFIG})
    return result.stdout.strip() or "<node address>"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--bundle", required=True, type=Path, help="the Offline Bundle directory")
    parser.add_argument("--domain", required=True, help="the community's domain, as before (passkeys are bound to it)")
    parser.add_argument("--apps", required=True, help="optional applications, comma-separated")
    parser.add_argument("--photos", default="gallery", choices=["gallery", "immich"])
    parser.add_argument("--admin-email", help="default admin@<domain>")
    parser.add_argument("--data-dir", default="/var/lib/smallworlds-data")
    parser.add_argument("--backup-dir", default="/var/lib/smallworlds-backup",
                        help="on a different disk than --data-dir")
    parser.add_argument("--node-ip", help="this machine's LAN address (default: detected)")
    parser.add_argument("--verify-timeout", type=int, default=3600, help="seconds")
    args = parser.parse_args(argv)
    args.bundle = args.bundle.resolve()
    args.apps = [app for app in args.apps.split(",") if app]
    args.admin_email = args.admin_email or f"admin@{args.domain}"

    preflight(args)
    make_cluster_ca(STATE / "ca", args.domain)
    # What members install on their devices: the certificate only, readable by all.
    shutil.copyfile(STATE / "ca" / "root.crt", STATE / "smallworlds-ca.crt")
    os.chmod(STATE / "smallworlds-ca.crt", 0o644)
    head = repository(args)
    place_extras(args.bundle, STATE / "extras")
    bootstrap(args, head)
    waiting = verify(args.verify_timeout)
    handover(args, node_address(args.node_ip))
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
