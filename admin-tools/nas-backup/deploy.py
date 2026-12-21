"""Install Ring 1 files over trusted SSH. Secrets travel on stdin only."""

from pathlib import Path
import subprocess
import sys
import shlex
import json

import base64
import getpass
import re
from backup import PREFIX, URL, private

HERE = Path(__file__).resolve().parent
SSH = [
    "ssh",
    "-x",
    "-o",
    "StrictHostKeyChecking=yes",
    "-o",
    "BatchMode=yes",
    "nas-server.fritz.box",
]
KEYFILE = Path.home() / ".local/state/ring1-seed/recovery.key"


def operator_storage():
    raw = subprocess.check_output(
        [
            "kubectl",
            "--kubeconfig",
            str(Path.home() / ".smallworlds/kubeconfigs/local.yaml"),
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
        value("bucketPrefix") + "-" != PREFIX
        or value("endpoint").rstrip("/") != URL
        or value("backupEndpoint").rstrip("/") not in ("", URL)
        or value("backupAccessKeyId") not in ("", value("accessKeyId"))
    ):
        raise SystemExit("Check Ring 1 storage settings")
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
    subprocess.run(SSH + [script], input=content, check=True)


if __name__ == "__main__":
    for kind in sys.argv[1:]:
        if kind == "code":
            for name in (
                "backup.py",
                "source.py",
                "test_backup.py",
                "probe.py",
                "recover.py",
                "profiles.py",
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
            key = private(KEYFILE)
            if not re.fullmatch(b"[0-9a-f]{64}", key):
                raise SystemExit("Unexpected key format")
            send(
                ".config/ring1-backup/recovery.key",
                key + b"\n",
                True,
            )
        elif kind == "storage":
            access, secret, region = operator_storage()
            send(
                ".config/ring1-backup/source.json",
                json.dumps(dict(access=access, secret=secret, region=region)).encode(),
                True,
            )
        elif kind == "heartbeat":
            # Typed, not passed as an argument: the ping key is a credential.
            url = getpass.getpass("healthchecks.io ping URL (https://hc-ping.com/<ping-key>): ")
            if not re.fullmatch(r"https://\S+", url.strip()):
                raise SystemExit("Expected one https:// address")
            send(".config/ring1-backup/heartbeat", url.strip().encode() + b"\n", True)
        else:
            raise SystemExit("Unknown installation component")
