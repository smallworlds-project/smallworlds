"""Run via exec in a temporary pod with /source mounted read-only. Never use pod logs."""

import hashlib
import io
from pathlib import Path
import sqlite3
import sys
import tarfile
import tempfile

FILES = {
    "headscale": "db.sqlite",
    "member-network": "db.sqlite",
    "join": "invitations.db",
}


def snapshot(namespace, source, output):
    db = source / FILES[namespace]
    if not db.is_file() or db.is_symlink() or db.stat().st_size > 64 * 1024**2:
        raise ValueError("Unexpected database")
    with tempfile.TemporaryDirectory(dir="/dev/shm") as tmp:
        target = Path(tmp) / "snapshot"
        src = sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=5)
        dst = sqlite3.connect(target)
        try:
            src.backup(dst, pages=128)
            dst.execute("pragma journal_mode=delete")
            if dst.execute("pragma integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Invalid snapshot")
            if not dst.execute(
                "select 1 from sqlite_master where type='table'"
            ).fetchone():
                raise ValueError("Empty database")
        finally:
            dst.close()
            src.close()
        files = {db.name: target.read_bytes()}
        if namespace != "join":
            key = source / "noise_private.key"
            if key.is_symlink() or not 32 <= key.stat().st_size <= 4096:
                raise ValueError("Unexpected identity file")
            files[key.name] = key.read_bytes()
        files["SHA256SUMS"] = "".join(
            hashlib.sha256(data).hexdigest() + "  " + name + "\n"
            for name, data in files.items()
        ).encode()
        with tarfile.open(fileobj=output, mode="w|") as archive:
            for name, data in files.items():
                entry = tarfile.TarInfo(name)
                entry.mode = 0o600
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))


if __name__ == "__main__":
    snapshot(sys.argv[1], Path("/source"), sys.stdout.buffer)
