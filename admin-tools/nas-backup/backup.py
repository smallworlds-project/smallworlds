"""Ring 1 NAS pull with separate encrypted application catalogs."""

import argparse
import concurrent.futures
import contextlib
import datetime as dt
import fcntl
import gzip
import hashlib
import hmac
import http.client
import json
import os
from pathlib import Path
import random
import re
import socket
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import quote

HOME = Path.home()
CONFIG = HOME / ".config/ring1-backup"
STATE = HOME / ".local/state/ring1-backup"
POOL = Path("/datapool/ring1-backup")
PREFIX = "sw-smallworlds-network-"
URL = "https://s3.fra.databucket.eu"
SOURCES = (
    PREFIX + "immich",
    PREFIX + "postgres-backups/immich-database-pg18",
    PREFIX + "postgres-backups/immich-database",
)
# Only these optional applications are eligible for automatic enrollment.
OPTIONAL = {
    "forgejo": (
        PREFIX + "forgejo",
        PREFIX + "forgejo-backup/pv-backup/data",
        PREFIX + "postgres-backups-forgejo/forgejo-database",
    ),
    "stalwart": (PREFIX + "postgres-backups-stalwart/stalwart-database",),
}
PROFILES = {
    **OPTIONAL,
    "gallery": SOURCES,
    "nextcloud": tuple(
        PREFIX + name
        for name in (
            "nextcloud-backup/current",
            "nextcloud-backup/versions",
            "nextcloud-backup/pv-backup/html/config",
            "nextcloud-backup/pv-backup/html/custom_apps",
            "nextcloud-backup/pv-backup/html/themes",
            "nextcloud-backup/pv-backup/html/root",
            "nextcloud-backup/pv-backup/html/data",
            "postgres-backups/nextcloud-database",
        )
    ),
    "keycloak": (PREFIX + "postgres-backups-keycloak/keycloak-db",),
    "velero": (PREFIX + "velero-backups/backups",),
}


def vault_path(key, app):
    require(app in PROFILES, "Unknown app")
    suffix = "" if app == "gallery" else "-" + app
    return POOL / "vault" / (hashlib.sha256(key).hexdigest()[:24] + suffix)


MIB = 1024**2
STAMP = "%Y%m%dT%H%M%SZ"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def now():
    return dt.datetime.now(dt.timezone.utc).strftime(STAMP)


def private(path):
    info = path.lstat()
    require(
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.getuid()
        and not info.st_mode & 0o077,
        "Unsafe credential permissions",
    )
    return path.read_bytes().strip()


def preflight(root, writing):
    def output(*cmd):
        return subprocess.check_output(cmd, text=True).strip()

    require(root.resolve() == root and root.is_dir(), "Missing vault")
    require(
        output("findmnt", "-n", "-o", "SOURCE", "-T", root) == "datapool/ring1-backup",
        "Wrong mount",
    )
    require(
        output("zfs", "get", "-Hp", "-o", "value", "quota", "datapool/ring1-backup")
        == "900000000000",
        "Unexpected quota",
    )
    if writing:
        require(
            output("zpool", "list", "-H", "-o", "health", "datapool") == "ONLINE",
            "Pool requires attention",
        )
        shared, avail = map(
            int,
            output(
                "zfs",
                "get",
                "-Hp",
                "-o",
                "value",
                "available",
                "datapool",
                "datapool/ring1-backup",
            ).split(),
        )
        return min(shared - 500_000_000_000, avail - 20_000_000_000)


def valid(path):
    require(
        all(
            p not in ("", ".", "..") and len(p.encode()) <= 143 for p in path.split("/")
        )
        and not any(ord(c) < 32 for c in path)
        and "\\" not in path,
        "Unsupported path",
    )
    return path


class LocalConnection(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=180)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def hashes(stream, part_size=5 * MIB):
    digest = hashlib.sha256()
    md5 = hashlib.md5()
    parts = hashlib.md5()
    size = 0
    count = 0
    while block := stream.read(part_size):
        size += len(block)
        digest.update(block)
        md5.update(block)
        parts.update(hashlib.md5(block).digest())
        count += 1
    return dict(
        size=size,
        sha256=digest.hexdigest(),
        md5=md5.hexdigest(),
        multi=parts.hexdigest() + "-" + str(count),
    )


class Vault:
    def __init__(self, root, key):
        self.root = root
        self.sign = hmac.digest(key, b"ring1-manifest-v1", "sha256")
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(HOME),
            "RCLONE_CONFIG_V_TYPE": "crypt",
            "RCLONE_CONFIG_V_REMOTE": str(root),
            "RCLONE_CONFIG_V_PASSWORD": subprocess.check_output(
                ["rclone", "obscure", "-"], input=key + b"\n"
            )
            .decode()
            .strip(),
        }
        self.base = [
            "rclone",
            "--config",
            "/dev/null",
            "--retries",
            "1",
            "--log-level",
            "ERROR",
        ]

    def run(self, *args, data=None):
        p = subprocess.run(
            self.base + list(args),
            env=self.env,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        require(not p.returncode, "rclone " + args[0] + " failed")
        return p.stdout

    @contextlib.contextmanager
    def reader(self):
        # A private Unix socket keeps decrypted data off the network and disk.
        with tempfile.TemporaryDirectory() as tmp:
            path = tmp + "/read.sock"
            proc = subprocess.Popen(
                self.base
                + [
                    "serve",
                    "http",
                    "v:",
                    "--addr",
                    "unix://" + path,
                    "--read-only",
                    "--vfs-read-chunk-size",
                    "0",
                    "--dir-cache-time",
                    "1h",
                ],
                env=self.env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                for _ in range(200):
                    if Path(path).exists():
                        break
                    require(proc.poll() is None, "Local reader exited")
                    time.sleep(0.05)
                require(Path(path).exists(), "Local reader timeout")

                def digest(name, part_size=5 * MIB):
                    with contextlib.closing(LocalConnection(path)) as conn:
                        conn.request("GET", "/" + quote(valid(name)))
                        with conn.getresponse() as response:
                            require(
                                response.status == 200, "Unreadable encrypted object"
                            )
                            result = hashes(response, part_size)
                            require(
                                int(response.getheader("Content-Length"))
                                == result["size"],
                                "Truncated data",
                            )
                            return result

                yield digest
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=30)

    def list(self, source):
        files = json.loads(
            self.run(
                "lsjson",
                "v:" + source,
                "-R",
                "--files-only",
                "--no-modtime",
                "--no-mimetype",
            )
        )
        result = {valid(source + "/" + f["Path"]): f["Size"] for f in files}
        require(
            result and len(result) == len(files), "Empty or ambiguous seed inventory"
        )
        return result

    def pack(self, doc):
        raw = gzip.compress(
            json.dumps(doc, separators=(",", ":")).encode(), compresslevel=2
        )
        return hmac.digest(self.sign, raw, "sha256") + raw

    def unpack(self, blob):
        require(
            hmac.compare_digest(blob[:32], hmac.digest(self.sign, blob[32:], "sha256")),
            "Invalid manifest authentication",
        )
        return json.loads(gzip.decompress(blob[32:]))

    def publish(self, doc):
        blob = self.pack(doc)
        path = "manifests/" + doc["id"] + ".json.gz.mac"
        self.run("rcat", "--immutable", "v:" + path, data=blob)
        require(self.run("cat", "v:" + path) == blob, "Manifest readback failed")
        return path

    def latest(self):
        names = self.run("lsf", "v:manifests", "--files-only").decode().splitlines()
        require(
            names
            and all(re.fullmatch(r"\d{8}T\d{6}Z\.json\.gz\.mac", n) for n in names),
            "Missing or invalid catalog",
        )
        doc = self.unpack(self.run("cat", "v:manifests/" + max(names)))
        require(
            doc["id"] + ".json.gz.mac" == max(names), "Manifest identifier mismatch"
        )
        return doc


def walk(items, work):
    # Bound queued work and memory even for a full library.
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for i in range(0, len(items), 256):
            yield from pool.map(work, items[i : i + 256])
            if i % 4096 == 0 or i + 256 >= len(items):
                print(
                    now(),
                    "processed",
                    min(i + 256, len(items)),
                    "of",
                    len(items),
                    flush=True,
                )


def baseline(vault):
    require(
        "manifests/" not in vault.run("lsf", "v:", "--dirs-only").decode().splitlines(),
        "Baseline already exists",
    )
    sizes = {}
    for source in SOURCES:
        sizes.update(vault.list(source))
    print("Seed inventory", len(sizes), sum(sizes.values()), flush=True)
    require(
        sum(sizes.values()) == 344046539012 + 6232767736 + 6907010162
        and len(sizes) == 125402,
        "Unexpected seed totals",
    )
    current = {}
    with vault.reader() as digest:
        for name, result in zip(sizes, walk(list(sizes), digest)):
            require(result["size"] == sizes[name], "Seed size mismatch")
            current[name] = dict(result, path=name)
    return dict(id=now(), kind="local-seed", current=current, history=[])


def verify(vault, doc, sample=False):
    items = list(doc["current"].values()) + doc["history"]
    if sample:
        items = random.SystemRandom().sample(items, max(1, (len(items) + 99) // 100))
    require(items, "Empty catalog")
    with vault.reader() as digest:
        for item, actual in zip(items, walk([i["path"] for i in items], digest)):
            require(
                actual["sha256"] == item["sha256"] and actual["size"] == item["size"],
                "Local checksum mismatch",
            )
    return len(items)


def discover(app, key, root):
    """Run under the same exclusive NAS lock as manual pulls and verification."""
    from source import Source, inventory, pull

    require(app in OPTIONAL, "Unsupported discovery profile")
    marker = STATE / (app + ".enrolled")
    preflight(vault_path(key, "gallery"), True)
    require(
        root.parent.resolve() == root.parent and not root.is_symlink(),
        "Invalid vault path",
    )
    exists = root.exists()
    require(exists or not marker.exists(), "Enrolled vault missing")
    source = Source(app)
    if not source.discover(app):
        require(not exists, "Previously configured application missing")
        return {"discovery": "absent"}
    records = inventory(source, app)
    if not exists:
        root.mkdir(mode=0o700)
    available = preflight(root, True)
    vault = Vault(root, key)
    if not exists:
        vault.publish(dict(id=now(), kind="empty", current={}, history=[]))
    doc = vault.latest()
    if doc["kind"] == "empty" and doc["id"] == now():
        time.sleep(1)
    result = pull(vault, doc, available, False, app, source, records)
    marker.touch(mode=0o600)
    return dict(result, discovery="updated" if doc["current"] else "enrolled")


def execute(mode, app="gallery"):
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        key = private(CONFIG / "recovery.key")
        require(re.fullmatch(b"[0-9a-f]{64}", key), "Invalid recovery key")
        root = vault_path(key, app)
        if mode == "discover":
            return discover(app, key, root)
        if app != "gallery" and mode == "init":
            require(root.parent.resolve() == root.parent, "Invalid vault parent")
            preflight(vault_path(key, "gallery"), True)
            root.mkdir(mode=0o700, exist_ok=True)
        available = preflight(root, mode in ("baseline", "pull", "plan", "init"))
        vault = Vault(root, key)
        if mode == "init":
            require(app != "gallery", "Gallery requires seed")
            require(not vault.run("lsf", "v:"), "Vault already contains data")
            vault.publish(dict(id=now(), kind="empty", current={}, history=[]))
            return dict(initialized=app)
        if mode == "baseline":
            require(app == "gallery", "Seed is Gallery only")
            require(available > 100_000_000, "Insufficient capacity")
            doc = baseline(vault)
            vault.publish(doc)
            return dict(manifest=doc["id"], files=len(doc["current"]))
        doc = vault.latest()
        if mode in ("full", "sample"):
            return dict(
                manifest=doc["id"], verified=verify(vault, doc, mode == "sample")
            )
        from source import pull

        return pull(vault, doc, available, mode == "plan", app)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        choices=["baseline", "sample", "full", "plan", "pull", "init", "discover"],
    )
    parser.add_argument("--app", choices=PROFILES, default="gallery")
    args = parser.parse_args()
    mode = args.mode
    report = dict(app=args.app, mode=mode, start=now(), success=False)
    try:
        report.update(execute(mode, args.app))
        report["success"] = True
    except Exception as exc:
        report["error"] = str(exc) if type(exc) is RuntimeError else type(exc).__name__
        return 1
    finally:
        report["end"] = now()
        line = json.dumps(report, sort_keys=True)
        print(line, flush=True)
        with (STATE / "runs.jsonl").open("a") as log:
            log.write(line + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
