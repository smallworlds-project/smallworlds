"""Read only the configured application prefixes from Ring 1 object storage."""

import contextlib
import hashlib
import json
import subprocess
import threading
import time

from backup import (
    CONFIG,
    MIB,
    OPTIONAL,
    PROFILES,
    URL,
    now,
    private,
    require,
    valid,
    walk,
)


class Source:
    def __init__(self, app="gallery"):
        self.sources = PROFILES[app]
        import boto3
        from botocore.config import Config

        settings = json.loads(private(CONFIG / "source.json"))
        self.client = boto3.client(
            "s3",
            endpoint_url=URL,
            region_name=settings["region"],
            aws_access_key_id=settings["access"],
            aws_secret_access_key=settings["secret"],
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                retries={"mode": "standard", "max_attempts": 4},
                read_timeout=90,
            ),
        )
        self.lock = threading.Lock()
        self.next_read = 0

    def listing(self):
        records = {}
        for source in self.sources:
            bucket, sep, prefix = source.partition("/")
            prefix += sep
            pages = self.client.get_paginator("list_objects_v2").paginate(
                Bucket=bucket, Prefix=prefix
            )
            start = len(records)
            for page in pages:
                for obj in page.get("Contents", []):
                    if source.endswith("/pv-backup/html/data") and obj["Key"].split(
                        "/"
                    )[-1].startswith(("nextcloud.log", "flow.log")):
                        continue
                    name = valid(bucket + "/" + obj["Key"])
                    require(
                        name.startswith(source + "/") and name not in records,
                        "Ambiguous S3 key",
                    )
                    records[name] = dict(
                        size=obj["Size"],
                        etag=obj["ETag"].strip('"'),
                        modified=obj["LastModified"].isoformat(),
                    )
            require(len(records) > start, "Empty source prefix")
            print(now(), source, len(records) - start, flush=True)
        return records

    def read(self, name, info):
        bucket, path = name.split("/", 1)
        require(
            any(name.startswith(source + "/") for source in self.sources),
            "Invalid source",
        )
        return PinnedBody(self, bucket, path, info).open()

    def throttle(self, size):
        # Shared 8 MiB/s limit across workers.
        with self.lock:
            start = max(time.monotonic(), self.next_read)
            self.next_read = start + size / (8 * MIB)
        time.sleep(max(0, start - time.monotonic()))


class PinnedBody:
    """Retry a bounded GET before handing its bytes to the encryptor."""

    def __init__(self, source, bucket, path, info):
        self.source, self.info = source, info
        self.request = dict(Bucket=bucket, Key=path, IfMatch='"' + info["etag"] + '"')
        self.offset = 0
        self.buffer = b""

    def refill(self):
        from botocore.exceptions import BotoCoreError

        size = self.info["size"]
        length = min(4 * MIB, size - self.offset)
        req = self.request.copy()
        if length < size:
            req["Range"] = f"bytes={self.offset}-{self.offset + length - 1}"
        for attempt in range(5):
            try:
                obj = self.source.client.get_object(**req)
                with contextlib.closing(obj["Body"]) as body:
                    require(
                        obj["ContentLength"] == length
                        and obj["LastModified"].isoformat() == self.info["modified"]
                        and obj["ETag"].strip('"') == self.info["etag"],
                        "Source changed",
                    )
                    if "Range" in req:
                        require(
                            obj.get("ContentRange")
                            == f"bytes {self.offset}-{self.offset + length - 1}/{size}",
                            "Wrong source range",
                        )
                    data = body.read()
                    if len(data) != length:
                        raise IOError("Truncated S3 read")
                    self.buffer = data
                    self.offset += length
                    return obj
            except (BotoCoreError, IOError):
                if attempt == 4:
                    raise
                time.sleep(2**attempt)

    def open(self):
        obj = self.refill()
        obj["Body"] = self
        return obj

    def read(self, n):
        if not self.buffer and self.offset < self.info["size"]:
            self.refill()
        data, self.buffer = self.buffer[:n], self.buffer[n:]
        return data

    def close(self):
        self.buffer = b""


def copy_verified(source, vault, name, info, dest):
    # A revision is referenced only after re-reading it through rclone crypt.
    obj = source.read(name, info)
    h = hashlib.sha256()
    size = 0
    with (
        contextlib.closing(obj["Body"]) as body,
        subprocess.Popen(
            vault.base
            + ["rcat", "--immutable", "--size", str(info["size"]), "v:" + valid(dest)],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=vault.env,
        ) as proc,
    ):
        while block := body.read(MIB):
            source.throttle(len(block))
            h.update(block)
            size += len(block)
            proc.stdin.write(block)
        proc.stdin.close()
        require(proc.wait() == 0 and size == info["size"], "Encrypted transfer failed")
    out = vault.run("hashsum", "SHA256", "--download", "v:" + dest).split()
    require(out and out[0].decode() == h.hexdigest(), "Decrypted SHA-256 mismatch")
    meta = {
        k: obj[k]
        for k in (
            "ContentType",
            "ContentEncoding",
            "ContentDisposition",
            "CacheControl",
            "Metadata",
        )
        if k in obj
    }
    return dict(info, path=dest, sha256=h.hexdigest(), metadata=meta)


def unchanged(old, new):
    if old["size"] != new["size"]:
        return False
    if "etag" in old:
        return (old["etag"], old["modified"]) == (new["etag"], new["modified"])
    # The original seed lacked source timestamps. Match content tags once.
    return new["etag"] in (old.get("md5"), old.get("multi"))


def seed_matches(vault, source, current, records, candidates):
    # Barman and the Gallery client use different multipart boundaries.
    # An ETag mismatch is never sufficient evidence to reuse local bytes.
    multipart = [
        name
        for name in candidates
        if name in current
        and "etag" not in current[name]
        and current[name]["size"] == records[name]["size"]
        and "-" in records[name]["etag"]
    ]
    if not multipart:
        return set()
    matched = set()
    with vault.reader() as digest:
        for name in multipart:
            old, info = current[name], records[name]
            bucket, key = name.split("/", 1)
            part = source.client.head_object(
                Bucket=bucket, Key=key, PartNumber=1, IfMatch='"' + info["etag"] + '"'
            )
            length = part["ContentLength"]
            if not (0 < length <= 64 * MIB and length < info["size"]):
                continue
            actual = digest(old["path"], length)
            require(
                actual["sha256"] == old["sha256"] and actual["size"] == old["size"],
                "Seed checksum mismatch",
            )
            if actual["multi"] == info["etag"]:
                matched.add(name)
    return matched


def check_optional_inputs(app, records):
    if app not in OPTIONAL:
        return
    for prefix in OPTIONAL[app]:
        require(
            any(
                k.startswith(prefix + "/") and v["size"] > 0 for k, v in records.items()
            ),
            "Missing app data",
        )
    pg = OPTIONAL[app][-1] + "/"
    require(
        any(k.startswith(pg + "wals/") and v["size"] > 0 for k, v in records.items()),
        "Missing WAL archive",
    )
    require(
        any(
            k.startswith(pg + "base/")
            and k.endswith("/backup.info")
            and v["size"] > 0
            and records.get(k.removesuffix("backup.info") + "data.tar", {}).get(
                "size", 0
            )
            > 0
            for k, v in records.items()
        ),
        "Missing uncompressed Barman base backup",
    )


def reconcile(vault, source, doc, available, dry, app="gallery"):
    records = source.listing()
    check_optional_inputs(app, records)
    current = doc["current"]
    removed = current.keys() - records.keys()
    changed = [
        name
        for name, info in records.items()
        if name not in current or not unchanged(current[name], info)
    ]
    matched = seed_matches(vault, source, current, records, changed)
    changed = [name for name in changed if name not in matched]
    total = sum(records[name]["size"] for name in changed)
    report = dict(
        download_bytes=total,
        seed_matches=len(matched),
        changed=len(changed),
        removed=len(removed),
        listed=len(records),
    )
    print("Plan", json.dumps(report), flush=True)
    if dry:
        return report
    require(available > total * 1.1 + 200_000_000, "Insufficient headroom")
    media = tuple(
        p + "/"
        for app in PROFILES.values()
        for p in app
        if "postgres-backups" not in p and "velero-backups" not in p
    )
    require(
        sum(k.startswith(media) for k in removed) <= 500,
        "Unexpected media deletion count",
    )
    require(
        sum(k.startswith(media) and k in current for k in changed) <= 1000,
        "Unexpected media replacement count",
    )
    require(total <= 75_000_000_000, "Large pull requires review")
    stamp = now()
    require(stamp > doc["id"], "Check clock or retry later")
    history = doc["history"].copy()
    new = {}
    for name in removed | (set(changed) & current.keys()):
        history.append(dict(current[name], name=name, retired=stamp))
    for name in records.keys() - set(changed):
        new[name] = dict(current[name], **records[name])

    def copy(name):
        return copy_verified(
            source, vault, name, records[name], "versions/" + stamp + "/" + name
        )

    for name, item in zip(changed, walk(changed, copy)):
        new[name] = item
    # Nothing is deleted. Earlier manifests can still locate every prior object.
    vault.publish(
        dict(id=stamp, kind="pull", parent=doc["id"], current=new, history=history)
    )
    return dict(report, manifest=stamp, verified=len(changed))


def pull(vault, doc, available, dry, app="gallery"):
    require(
        all(any(k.startswith(p + "/") for p in PROFILES[app]) for k in doc["current"]),
        "Cross-app manifest",
    )
    return reconcile(vault, Source(app), doc, available, dry, app)
