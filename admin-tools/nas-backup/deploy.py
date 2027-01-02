"""Install the NAS pull over trusted SSH. Secrets travel on stdin only.

Usage: deploy.py --site FILE COMPONENT...  (site, code, timers, key, storage, heartbeat)
"""

from pathlib import Path
import subprocess
import shlex
import json

import argparse
import base64
import getpass
import re
from siteconfig import load, nas_copy, prefix, private

HERE = Path(__file__).resolve().parent
SSH = []


def operator_storage(site, own_key=False):
    """(access key, secret, region) for the NAS: the cluster's own, or a key typed in."""
    raw = subprocess.check_output(
        [
            "kubectl",
            "--kubeconfig",
            str(site["deploy"]["kubeconfig"]),
            "--request-timeout=25s",
            "get",
            "--raw",
            "/api/v1/namespaces/default/secrets/smallworlds-object-storage",
        ]
    )
    config = json.loads(raw)["data"]

    def value(key):
        return base64.b64decode(config.get(key, "")).decode()

    if (
        prefix(dict(bucket_prefix=value("bucketPrefix"))) != prefix(site)
        or value("endpoint").rstrip("/") != site["endpoint"]
        or value("backupEndpoint").rstrip("/") not in ("", site["endpoint"])
    ):
        raise SystemExit("The cluster's object storage differs from the site settings")
    if own_key:
        # Typed, not passed as an argument: it is a credential.
        access = input("The NAS's access key: ").strip()
        secret = getpass.getpass("The NAS's secret key: ").strip()
        if not access or access in (value("accessKeyId"), value("backupAccessKeyId")):
            raise SystemExit("Expected a key of the NAS's own, not one of the cluster's")
        values = (access, secret, value("region"))
    elif value("backupAccessKeyId") not in ("", value("accessKeyId")):
        raise SystemExit(
            "The cluster uses separate keys for applications and backups, and the NAS\n"
            "reads both sides. Give it a read-only key of its own: storage --own-key"
        )
    else:
        values = tuple(value(k) for k in ("accessKeyId", "secretAccessKey", "region"))
    if not all(values):
        raise SystemExit("Incomplete source configuration")
    return values


def send(path, content, credential=False):
    # Atomic replacement. Refuse changing an existing credential.
    script = """set -eu
umask 077
path="$HOME"/%s
tmp=$(mktemp "$path.XXXXXXXX")
trap 'unlink "$tmp"' EXIT
cat > "$tmp"
%s
mv -T "$tmp" "$path"
trap - EXIT
""" % (
        shlex.quote(path),
        'if test -e "$path"; then cmp -s "$tmp" "$path" || exit 3; fi'
        if credential
        else "",
    )
    result = subprocess.run(SSH + [script], input=content)
    if result.returncode == 3 and credential:
        raise SystemExit(
            f"~/{path} on {SSH[-1]} holds a different value and is not replaced.\n"
            "Check it, remove it deliberately if it is wrong, then run this step again."
        )
    if result.returncode:
        raise SystemExit(
            f"Installing ~/{path} on {SSH[-1]} failed (exit {result.returncode})"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--site",
        required=True,
        type=Path,
        help="site settings, kept in the private overlay",
    )
    parser.add_argument(
        "components",
        nargs="+",
        choices=["site", "code", "timers", "key", "storage", "heartbeat"],
    )
    parser.add_argument(
        "--own-key",
        action="store_true",
        help="storage: ask for a key of the NAS's own instead of the cluster's",
    )
    args = parser.parse_args()
    site = load(args.site, deploy=True)
    SSH[:] = [
        "ssh",
        "-x",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "BatchMode=yes",
        site["deploy"]["nas_host"],
    ]
    for kind in args.components:
        if kind == "site":
            subprocess.run(SSH + ["mkdir -p -m 700 ~/.config/ring1-backup"], check=True)
            send(".config/ring1-backup/site.json", nas_copy(site))
        elif kind == "code":
            for name in (
                "backup.py",
                "source.py",
                "test_backup.py",
                "probe.py",
                "recover.py",
                "profiles.py",
                "siteconfig.py",
                "site.example.json",
                "test_siteconfig.py",
                "heartbeat.py",
                "test_heartbeat.py",
            ):
                send(".local/share/ring1-backup/" + name, (HERE / name).read_bytes())
        elif kind == "timers":
            subprocess.run(SSH + ["mkdir -p ~/.config/systemd/user"], check=True)
            for unit in sorted(
                [*HERE.glob("ring1-backup@*.*"), *HERE.glob("ring1-apps@*.*")]
            ):
                send(".config/systemd/user/" + unit.name, unit.read_bytes())
        elif kind == "key":
            key = private(site["deploy"]["seed_key"])
            if not re.fullmatch(b"[0-9a-f]{64}", key):
                raise SystemExit("Unexpected key format")
            send(
                ".config/ring1-backup/recovery.key",
                key + b"\n",
                True,
            )
        elif kind == "storage":
            access, secret, region = operator_storage(site, args.own_key)
            send(
                ".config/ring1-backup/source.json",
                json.dumps(dict(access=access, secret=secret, region=region)).encode(),
                True,
            )
        elif kind == "heartbeat":
            # Typed, not passed as an argument: the ping key is a credential.
            url = getpass.getpass(
                "healthchecks.io ping URL (https://hc-ping.com/<ping-key>): "
            )
            if not re.fullmatch(r"https://\S+", url.strip()):
                raise SystemExit("Expected one https:// address")
            send(".config/ring1-backup/heartbeat", url.strip().encode() + b"\n", True)
        else:
            raise SystemExit("Unknown installation component")
