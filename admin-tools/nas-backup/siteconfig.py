"""Site settings: the values that differ from one installation to the next.

One JSON file per installation, kept in the community's private overlay and
installed on the NAS by `deploy.py --site FILE site`. The NAS reads
~/.config/ring1-backup/site.json, or the file named by NAS_BACKUP_SITE. The
"deploy" block is used only on the workstation and is not installed.
"""

import json
import os
import re
import stat
from pathlib import Path

CONFIG = Path.home() / ".config/ring1-backup"

LIMITS = dict(
    # A pull stops for review beyond these.
    max_media_removals=500,
    max_media_replacements=1000,
    max_pull_bytes=75_000_000_000,
    # Space a pull leaves free in the pool and inside the dataset quota.
    pool_reserve_bytes=500_000_000_000,
    quota_reserve_bytes=20_000_000_000,
    # Shared download rate across workers.
    read_bytes_per_second=8 * 1024**2,
)
DEPLOY = ("nas_host", "kubeconfig", "seed_key")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def private(path):
    info = path.lstat()
    require(
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.getuid()
        and not info.st_mode & 0o077,
        "Unsafe credential permissions",
    )
    return path.read_bytes().strip()


def positive(value):
    return type(value) is int and value > 0


def load(path=None, deploy=False):
    path = Path(path or os.environ.get("NAS_BACKUP_SITE") or CONFIG / "site.json")
    try:
        info = path.stat()
    except FileNotFoundError:
        raise RuntimeError("Missing site settings: " + str(path)) from None
    # Not secret, but it decides what is read and where it is written.
    require(
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.getuid()
        and not info.st_mode & 0o022,
        "Site settings must be a file of yours that others cannot write",
    )
    site = json.loads(path.read_text())
    known = {
        "endpoint",
        "bucket_prefix",
        "dataset",
        "root",
        "quota_bytes",
        "limits",
        "deploy",
    }
    require(
        set(site) <= known,
        "Unknown site settings: " + ", ".join(sorted(set(site) - known)),
    )
    require(
        re.fullmatch(r"https://[a-z0-9.-]+(:[0-9]+)?", site.get("endpoint", "")),
        "endpoint must be https://host[:port], without a path",
    )
    require(
        re.fullmatch(r"([a-z0-9][a-z0-9-]*[a-z0-9])?", site.get("bucket_prefix", "-")),
        "bucket_prefix must be the cluster's bucketPrefix, or empty",
    )
    require(
        re.fullmatch(r"[A-Za-z0-9_.:-]+(/[A-Za-z0-9_.:-]+)+", site.get("dataset", "")),
        "dataset must name a ZFS dataset below its pool",
    )
    root = site.get("root", "")
    require(
        root.startswith("/")
        and Path(root) == Path(root).resolve(strict=False)
        and ".." not in root,
        "root must be an absolute path",
    )
    require(positive(site.get("quota_bytes")), "quota_bytes must be a positive integer")
    limits = site.get("limits", {})
    require(
        set(limits) <= LIMITS.keys(),
        "Unknown limits: " + ", ".join(sorted(set(limits) - LIMITS.keys())),
    )
    require(
        all(positive(v) for v in limits.values()), "Limits must be positive integers"
    )
    site["limits"] = {**LIMITS, **limits}
    work = site.pop("deploy", {})
    if deploy:
        require(set(work) == set(DEPLOY), "deploy needs exactly: " + ", ".join(DEPLOY))
        require(re.fullmatch(r"[A-Za-z0-9_.-]+", work["nas_host"]), "Invalid nas_host")
        site["deploy"] = {
            "nas_host": work["nas_host"],
            "kubeconfig": Path(work["kubeconfig"]).expanduser(),
            "seed_key": Path(work["seed_key"]).expanduser(),
        }
    return site


def prefix(site):
    return site["bucket_prefix"] + "-" if site["bucket_prefix"] else ""


def nas_copy(site):
    """The settings as installed on the NAS: no workstation paths."""
    out = {k: v for k, v in site.items() if k != "deploy"}
    return (json.dumps(out, indent=2, sort_keys=True) + "\n").encode()
