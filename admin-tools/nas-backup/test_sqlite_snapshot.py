import io
from pathlib import Path
import sqlite3
import tarfile
import tempfile
import unittest
from sqlite_snapshot import snapshot


class TestSQLite(unittest.TestCase):
    def test_committed_wal_and_identity(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db = sqlite3.connect(root / "db.sqlite")
            try:
                db.execute("pragma journal_mode=wal")
                db.execute("create table sample(value integer)")
                db.execute("insert into sample values(42)")
                db.commit()
                db.execute("insert into sample values(43)")
                (root / "noise_private.key").write_bytes(b"x" * 64)
                out = io.BytesIO()
                snapshot("headscale", root, out)
                out.seek(0)
                with tarfile.open(fileobj=out) as archive:
                    self.assertEqual(
                        set(archive.getnames()),
                        {"db.sqlite", "noise_private.key", "SHA256SUMS"},
                    )
                    path = root / "restored"
                    path.write_bytes(archive.extractfile("db.sqlite").read())
                    recovered = sqlite3.connect(path)
                    try:
                        self.assertEqual(
                            recovered.execute("select * from sample").fetchall(),
                            [(42,)],
                        )
                    finally:
                        recovered.close()
            finally:
                db.close()
