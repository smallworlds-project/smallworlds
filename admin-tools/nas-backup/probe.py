"""Read one small real object per prefix and exercise encrypted delivery in isolation."""

import tempfile
import secrets
from pathlib import Path
from backup import Vault, valid
from source import Source, copy_verified


def main():
    source = Source()
    source.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        vault = Vault(Path(tmp), secrets.token_hex(32).encode())
        for path in source.sources:
            bucket, sep, prefix = path.partition("/")
            response = source.client.list_objects_v2(
                Bucket=bucket, Prefix=prefix + sep, MaxKeys=500
            )
            obj = min(
                (item for item in response["Contents"] if item["Size"] > 0),
                key=lambda obj: obj["Size"],
            )
            if obj["Size"] > 10000000:
                raise RuntimeError("Probe object too large")
            info = dict(
                size=obj["Size"],
                etag=obj["ETag"].strip('"'),
                modified=obj["LastModified"].isoformat(),
            )
            result = copy_verified(
                source, vault, valid(bucket + "/" + obj["Key"]), info, "probe/" + path
            )
            print("Verified", path, result["size"], "bytes", flush=True)


if __name__ == "__main__":
    main()
