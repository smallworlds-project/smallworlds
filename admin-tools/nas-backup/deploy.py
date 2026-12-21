"""Install the NAS pull over trusted SSH. Secrets travel on stdin only.

Usage: deploy.py --site FILE COMPONENT...
Components: site, code, timers, key, storage, heartbeat, and migrate, which
moves an installation made under the earlier ring1-* names to the nas-* ones.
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

# The first installations named the directories ring1-backup and the units
# ring1-backup@ (Gallery) and ring1-apps@. The vaults do not move: they live
# under the site's root, and their catalogs need nothing renamed.
MIGRATE = r"""set -eu
cd "$HOME"
if ! test -d .config/ring1-backup; then
    echo "Nothing to migrate: ~/.config/ring1-backup does not exist."
    exit 0
fi
for d in .config .local/state .local/share; do
    if test -e "$d/nas-backup"; then
        echo "~/$d/nas-backup exists already; nothing was changed." >&2
        exit 5
    fi
done
enabled=$(systemctl --user list-unit-files --state=enabled --no-legend 'ring1-*.timer' | awk '{print $1}')
if test -n "$enabled"; then systemctl --user disable --now $enabled; fi
if test -n "$(systemctl --user list-units --state=active,activating --no-legend 'ring1-*.service')"; then
    echo "A run is in progress. Its timers are now disabled: run migrate again once it has finished." >&2
    exit 4
fi
mv -T .config/ring1-backup .config/nas-backup
if test -e .local/state/ring1-backup; then mv -T .local/state/ring1-backup .local/state/nas-backup; fi
mv -T .local/share/ring1-backup .local/share/nas-backup
rm -f .config/systemd/user/ring1-backup@* .config/systemd/user/ring1-apps@*
systemctl --user daemon-reload
# Nextcloud is now discovered. Its marker keeps it in the weekly and monthly
# checks until the next daily pull would have written one.
for vault in %s/vault/*-nextcloud; do
    if test -d "$vault"; then
        mkdir -p -m 700 .local/state/nas-backup
        touch .local/state/nas-backup/nextcloud.enrolled
    fi
done
echo "Moved to ~/.config/nas-backup, ~/.local/state/nas-backup and ~/.local/share/nas-backup."
echo "Enable these timers again after installing code and timers:"
echo "$enabled" | sed 's/^ring1-backup@/nas-gallery@/; s/^ring1-apps@/nas-apps@/'
"""


def operator_storage(site):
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
        or value("backupAccessKeyId") not in ("", value("accessKeyId"))
    ):
        raise SystemExit("The cluster's object storage differs from the site settings")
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
        choices=["migrate", "site", "code", "timers", "key", "storage", "heartbeat"],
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
    if "migrate" in args.components:
        if args.components[0] != "migrate":
            raise SystemExit("migrate must come first")
        result = subprocess.run(SSH + [MIGRATE % shlex.quote(site["root"])])
        if result.returncode:
            raise SystemExit(f"migrate stopped on {SSH[-1]} (exit {result.returncode})")
    elif subprocess.run(SSH + ["test ! -e ~/.config/ring1-backup"]).returncode:
        raise SystemExit(
            f"{SSH[-1]} holds an installation under the ring1-* names. "
            "Run this tool with the component migrate first (README: Upgrading)."
        )
    for kind in args.components:
        if kind == "migrate":
            continue
        elif kind == "site":
            subprocess.run(SSH + ["mkdir -p -m 700 ~/.config/nas-backup"], check=True)
            send(".config/nas-backup/site.json", nas_copy(site))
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
                send(".local/share/nas-backup/" + name, (HERE / name).read_bytes())
        elif kind == "timers":
            subprocess.run(SSH + ["mkdir -p ~/.config/systemd/user"], check=True)
            for unit in sorted(
                [*HERE.glob("nas-gallery@*.*"), *HERE.glob("nas-apps@*.*")]
            ):
                send(".config/systemd/user/" + unit.name, unit.read_bytes())
        elif kind == "key":
            key = private(site["deploy"]["seed_key"])
            if not re.fullmatch(b"[0-9a-f]{64}", key):
                raise SystemExit("Unexpected key format")
            send(
                ".config/nas-backup/recovery.key",
                key + b"\n",
                True,
            )
        elif kind == "storage":
            access, secret, region = operator_storage(site)
            send(
                ".config/nas-backup/source.json",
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
            send(".config/nas-backup/heartbeat", url.strip().encode() + b"\n", True)
        else:
            raise SystemExit("Unknown installation component")
