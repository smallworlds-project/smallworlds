"""List encrypted manifest IDs, inspect a version or restore one file locally."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from backup import (
    PROFILES,
    vault_path,
    POOL,
    CONFIG,
    Vault,
    preflight,
    private,
    require,
    valid,
)


def restore(vault, item, dest):
    require(not dest.exists() and not dest.is_symlink(), "Destination exists")
    h = hashlib.sha256()
    size = 0
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        target = Path(tmp) / "restored"
        with (
            target.open("xb") as out,
            subprocess.Popen(
                vault.base + ["cat", "v:" + valid(item["path"])],
                env=vault.env,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as proc,
        ):
            while block := proc.stdout.read(1024**2):
                h.update(block)
                size += len(block)
                out.write(block)
            require(
                proc.wait() == 0
                and size == item["size"]
                and h.hexdigest() == item["sha256"],
                "Restore verification failed",
            )
            out.flush()
            os.fsync(out.fileno())
        os.link(target, dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", choices=PROFILES, default="gallery")
    parser.add_argument("--manifest")
    parser.add_argument("--prefix", default="")
    parser.add_argument("--object")
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    os.umask(0o077)
    key = private(CONFIG / "recovery.key")
    root = vault_path(key, options.app)
    preflight(root, False)
    vault = Vault(root, key)
    if not options.manifest:
        print(vault.run("lsf", "v:manifests", "--files-only").decode(), end="")
        return
    require(re.fullmatch(r"\d{8}T\d{6}Z", options.manifest), "Invalid manifest ID")
    doc = vault.unpack(
        vault.run("cat", "v:manifests/" + options.manifest + ".json.gz.mac")
    )
    require(doc["id"] == options.manifest, "Wrong manifest")
    if options.object:
        require(
            options.output and not options.output.resolve().is_relative_to(POOL),
            "Choose an output outside the backup",
        )
        restore(vault, doc["current"][options.object], options.output)
        print("Restored file matches its SHA-256")
    else:
        for name, item in doc["current"].items():
            if name.startswith(options.prefix):
                print(
                    json.dumps(
                        {"name": name, "size": item["size"], "path": item["path"]}
                    )
                )


if __name__ == "__main__":
    main()
