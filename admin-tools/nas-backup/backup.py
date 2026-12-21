"""NAS pull with separate encrypted application catalogs."""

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
import subprocess
import sys
import tempfile
import time
from urllib.parse import quote

from siteconfig import CONFIG, load, prefix, private, require

HOME = Path.home()
STATE = HOME / ".local/state/ring1-backup"
SITE = load()
POOL = Path(SITE["root"])
DATASET = SITE["dataset"]
ZPOOL = DATASET.split("/")[0]
PREFIX = prefix(SITE)
URL = SITE["endpoint"]
LIMITS = SITE["limits"]
# A tenant's database archive is in its own bucket. Installations from before
# per-tenant buckets keep it in the shared postgres-backups bucket instead;
# Source.resolve() takes whichever holds data and refuses both.
SHARED = {}


def archive(tenant, server):
    path = PREFIX + "postgres-backups-" + tenant + "/" + server
    SHARED[path] = PREFIX + "postgres-backups/" + server
    return path


SOURCES = (
    PREFIX + "immich",
    archive("immich", "immich-database-pg18"),
    # The archive of the PostgreSQL major before 18 exists only where Gallery
    # was upgraded across it.
    archive("immich", "immich-database"),
)
MAY_BE_ABSENT = {SOURCES[2]}
# Applications found by discovery: copied once their data exists, absent otherwise.
OPTIONAL = {
    "nextcloud": (
        PREFIX + "nextcloud",
        *(
            PREFIX + "nextcloud-backup/pv-backup/html/" + name
            for name in ("config", "custom_apps", "themes", "root", "data")
        ),
        archive("nextcloud", "nextcloud-database"),
    ),
    "forgejo": (
        PREFIX + "forgejo",
        PREFIX + "forgejo-backup/pv-backup/data",
        archive("forgejo", "forgejo-database"),
    ),
    "stalwart": (archive("stalwart", "stalwart-database"),),
}
# Live buckets stay empty until members store something.
MAY_BE_EMPTY = {OPTIONAL["nextcloud"][0], OPTIONAL["forgejo"][0]}
PROFILES = {
    **OPTIONAL,
    "gallery": SOURCES,
    "keycloak": (PREFIX + "postgres-backups-keycloak/keycloak-db",),
    "velero": (PREFIX + "velero-backups/backups",),
}


def vault_parent(create=False):
    """The directory holding every vault, on the configured dataset.

    Only `init` creates it, so a pull or a discovery on a NAS that was never
    set up, or whose dataset is not mounted, fails instead of writing elsewhere.
    """
    preflight(POOL, True)
    parent = POOL / "vault"
    if create and not parent.exists():
        parent.mkdir(mode=0o700)
    require(
        parent.is_dir() and not parent.is_symlink() and parent.resolve() == parent,
        "Missing vault directory: run init first",
    )
    return parent


def vault_path(key, app):
    require(app in PROFILES, "Unknown app")
    suffix = "" if app == "gallery" else "-" + app
    return POOL / "vault" / (hashlib.sha256(key).hexdigest()[:24] + suffix)


MIB = 1024**2
STAMP = "%Y%m%dT%H%M%SZ"


def now():
    return dt.datetime.now(dt.timezone.utc).strftime(STAMP)


def preflight(root, writing):
    def output(*cmd):
        return subprocess.check_output(cmd, text=True).strip()

    require(root.resolve() == root and root.is_dir(), "Missing vault")
    require(
        output("findmnt", "-n", "-o", "SOURCE", "-T", root) == DATASET,
        "Wrong mount",
    )
    require(
        output("zfs", "get", "-Hp", "-o", "value", "quota", DATASET)
        == str(SITE["quota_bytes"]),
        "Unexpected quota",
    )
    if writing:
        require(
            output("zpool", "list", "-H", "-o", "health", ZPOOL) == "ONLINE",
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
                ZPOOL,
                DATASET,
            ).split(),
        )
        return min(
            shared - LIMITS["pool_reserve_bytes"], avail - LIMITS["quota_reserve_bytes"]
        )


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
        # Fixed label: every catalog already written is signed under it.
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

    def has(self, path):
        """Whether the vault holds a directory at path. Any error counts as no."""
        parent, _, name = valid(path).rpartition("/")
        p = subprocess.run(
            self.base + ["lsf", "v:" + parent, "--dirs-only"],
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        return not p.returncode and name + "/" in p.stdout.decode().splitlines()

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


def baseline(vault, objects, size):
    """Adopt an encrypted Gallery copy made before this tool.

    The Operator states how many objects and bytes the seed holds, as counted
    when it was made; anything else is refused before a single byte is read.
    """
    require(
        "manifests/" not in vault.run("lsf", "v:", "--dirs-only").decode().splitlines(),
        "Baseline already exists",
    )
    sizes = {}
    for source in SOURCES:
        if source in SHARED:
            found = [p for p in (source, SHARED[source]) if vault.has(p)]
        else:
            found = [source]
        require(len(found) <= 1, "Ambiguous database archives")
        require(found or source in MAY_BE_ABSENT, "Missing in seed: " + source)
        for path in found:
            sizes.update(vault.list(path))
    print("Seed inventory", len(sizes), sum(sizes.values()), flush=True)
    require(
        sum(sizes.values()) == size and len(sizes) == objects,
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
    require(
        root.parent == vault_parent()
        and root.parent.resolve() == root.parent
        and not root.is_symlink(),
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


def execute(mode, app="gallery", expect=None):
    os.umask(0o077)
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        key = private(CONFIG / "recovery.key")
        require(re.fullmatch(b"[0-9a-f]{64}", key), "Invalid recovery key")
        root = vault_path(key, app)
        if mode == "discover":
            return discover(app, key, root)
        if mode in ("init", "baseline"):
            require(root.parent == vault_parent(create=True), "Invalid vault parent")
            root.mkdir(mode=0o700, exist_ok=True)
        available = preflight(root, mode in ("baseline", "pull", "plan", "init"))
        vault = Vault(root, key)
        if mode == "init":
            require(not vault.run("lsf", "v:"), "Vault already contains data")
            vault.publish(dict(id=now(), kind="empty", current={}, history=[]))
            return dict(initialized=app)
        if mode == "baseline":
            require(app == "gallery", "Seed is Gallery only")
            require(expect, "baseline needs --expect-objects and --expect-bytes")
            require(available > 100_000_000, "Insufficient capacity")
            doc = baseline(vault, *expect)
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
    parser.add_argument(
        "--expect-objects", type=int, help="baseline: objects in the seed"
    )
    parser.add_argument("--expect-bytes", type=int, help="baseline: bytes in the seed")
    args = parser.parse_args()
    mode = args.mode
    report = dict(app=args.app, mode=mode, start=now(), success=False)
    try:
        expect = None
        if args.expect_objects is not None and args.expect_bytes is not None:
            expect = (args.expect_objects, args.expect_bytes)
        report.update(execute(mode, args.app, expect))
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
