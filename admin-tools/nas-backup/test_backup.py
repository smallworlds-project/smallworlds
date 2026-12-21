import io
import os
import tempfile
import unittest
from pathlib import Path

# Tests never read the installed settings.
os.environ["NAS_BACKUP_SITE"] = str(Path(__file__).with_name("site.example.json"))
import backup as b  # noqa: E402


class TestBackup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = b.Vault(Path(tmp.name), b"1" * 64)
        self.key = "bucket/upload/café #1.jpg"
        self.data = b"a" * 17000
        self.v.run("rcat", "v:" + self.key, data=self.data)
        self.item = dict(b.hashes(io.BytesIO(self.data)), path=self.key)
        self.doc = dict(
            id=b.now(), kind="local-seed", current={self.key: self.item}, history=[]
        )

    def test_local(self):
        self.v.publish(self.doc)
        self.assertEqual(self.doc, self.v.latest())
        self.assertEqual(b.verify(self.v, self.doc), 1)
        self.item["sha256"] = "invalid"
        with self.assertRaises(RuntimeError):
            b.verify(self.v, self.doc)

    def test_invalid_mac(self):
        with self.assertRaises(RuntimeError):
            self.v.unpack(self.v.pack(self.doc)[:-1])


class Fixture:
    def __init__(self, objects):
        self.objects = objects
        self.fetches = []

    def listing(self):
        return {
            k: dict(
                size=len(data), etag=b.hashlib.md5(data).hexdigest(), modified="today"
            )
            for k, data in self.objects.items()
        }

    def read(self, name, info):
        self.fetches.append(name)
        return {"Body": io.BytesIO(self.objects[name]), "ContentType": "image/jpeg"}

    def throttle(self, _):
        pass


class TestPull(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = b.Vault(Path(tmp.name), b"1" * 64)
        self.key = b.SOURCES[0] + "/upload/test.jpg"
        self.data = b"a" * 17000
        self.v.run("rcat", "v:" + self.key, data=self.data)
        self.item = dict(b.hashes(io.BytesIO(self.data)), path=self.key)
        self.doc = dict(
            id="20260101T000000Z",
            kind="local-seed",
            current={self.key: self.item},
            history=[],
        )
        self.v.publish(self.doc)

    def test_pull(self):
        import source

        key2 = b.SOURCES[0] + "/upload/test 2.jpg"
        source_data = Fixture({self.key: self.data, key2: b"second file"})
        source.reconcile(self.v, source_data, self.doc, 10**9, False)
        self.assertEqual(source_data.fetches, [key2])
        doc = self.v.latest()
        self.assertEqual(b.verify(self.v, doc), 2)
        source_data.objects = {self.key: b"b" * len(self.data)}
        from unittest.mock import patch

        with patch("source.now", return_value="20990101T000001Z"):
            source.reconcile(self.v, source_data, doc, 10**9, False)
        doc = self.v.latest()
        self.assertEqual(len(doc["history"]), 2)
        self.assertEqual(len(doc["current"]), 1)
        self.assertEqual(b.verify(self.v, doc), 3)
        self.assertEqual(self.v.run("cat", "v:" + self.key), self.data)

    def test_failure(self):
        import source
        from unittest.mock import patch

        src = Fixture({self.key: b"replacement"})
        with (
            patch.object(self.v, "run", return_value=b"bogus"),
            self.assertRaises(RuntimeError),
        ):
            source.reconcile(self.v, src, self.doc, 10**9, False)
        self.assertEqual(self.v.latest(), self.doc)
        with self.assertRaises(RuntimeError):
            source.reconcile(self.v, src, self.doc, 1, False)
        self.assertEqual(self.v.latest(), self.doc)

    def test_restore(self):
        from recover import restore

        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "restored"
            restore(self.v, self.item, target)
            self.assertEqual(target.read_bytes(), self.data)
            with self.assertRaises(RuntimeError):
                restore(self.v, self.item, target)
            bad = Path(d) / "bad"
            with self.assertRaises(RuntimeError):
                restore(self.v, dict(self.item, sha256="wrong"), bad)
            self.assertFalse(bad.exists())


class Profiles(unittest.TestCase):
    def test_isolation(self):
        import source

        key = b"a" * 64
        self.assertEqual(
            len(set(b.vault_path(key, a) for a in b.PROFILES)), len(b.PROFILES)
        )
        self.assertEqual(
            b.vault_path(key, "gallery"),
            b.POOL / "vault" / b.hashlib.sha256(key).hexdigest()[:24],
        )
        for app, prefixes in b.PROFILES.items():
            self.assertTrue(
                all("canary" not in p and "pod-gateway" not in p for p in prefixes)
            )
            for other, sources in b.PROFILES.items():
                if app != other:
                    shared = tuple(b.SHARED[p] for p in sources if p in b.SHARED)
                    for p in sources + shared:
                        with self.assertRaises(RuntimeError):
                            source.pull(
                                None, {"current": {p + "/file": {}}}, 10**9, True, app
                            )

    def test_retry_partial_range(self):
        from unittest.mock import Mock, patch
        import source

        date = b.dt.datetime.now(b.dt.timezone.utc)
        block = b"x" * (4 * b.MIB)
        info = dict(size=len(block) + 3, modified=date.isoformat(), etag="fixed")

        def obj(start, data, length):
            return dict(
                LastModified=date,
                Body=io.BytesIO(data),
                ContentLength=length,
                ETag='"fixed"',
                ContentRange=f"bytes {start}-{start + length - 1}/{info['size']}",
            )

        client = Mock()
        client.get_object.side_effect = [
            obj(0, block, len(block)),
            obj(len(block), b"y", 3),
            obj(len(block), b"yes", 3),
        ]
        with patch("source.time.sleep"):
            body = source.PinnedBody(
                Mock(client=client), "bucket", "path", info
            ).open()["Body"]
            self.assertEqual(body.read(len(block)), block)
            self.assertEqual(body.read(3), b"yes")
            self.assertEqual(body.read(1), b"")
        self.assertEqual(
            client.get_object.call_args_list[1], client.get_object.call_args_list[2]
        )
        self.assertEqual(client.get_object.call_args.kwargs["IfMatch"], '"fixed"')
        self.assertEqual(client.get_object.call_count, 3)

    def test_reject_changed_response(self):
        from unittest.mock import Mock
        import source

        date = b.dt.datetime.now(b.dt.timezone.utc)
        src = Mock()
        src.client.get_object.return_value = dict(
            Body=io.BytesIO(b"x"), LastModified=date, ContentLength=1, ETag='"other"'
        )
        with self.assertRaises(RuntimeError):
            source.PinnedBody(
                src, "b", "k", dict(size=1, modified=date.isoformat(), etag="fixed")
            ).open()

    def test_seed_part_boundaries(self):
        import source
        from unittest.mock import Mock
        from contextlib import nullcontext

        key = "bucket/file"
        data = b"abcdefghi"
        old = b.hashes(io.BytesIO(data))
        old["path"] = key
        records = {
            key: dict(size=len(data), etag=b.hashes(io.BytesIO(data), 4)["multi"])
        }
        src, v = Mock(), Mock()
        src.client.head_object.return_value = {"ContentLength": 4}
        v.reader.side_effect = lambda: nullcontext(
            lambda p, n: b.hashes(io.BytesIO(data), n)
        )

        def compare():
            return source.seed_matches(v, src, {key: old}, records, [key])

        self.assertEqual(compare(), {key})
        records[key]["etag"] = "other-3"
        self.assertEqual(compare(), set())
        old["sha256"] = "bad"
        with self.assertRaises(RuntimeError):
            compare()

    def test_optional_schedule(self):
        from profiles import scheduled

        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td)
            # Nextcloud is discovered, like Forgejo and Stalwart.
            default = ["keycloak", "velero"]
            self.assertEqual(scheduled(cfg), default)
            path = cfg / "enabled-apps"
            path.write_text("forgejo\nstalwart\nforgejo\n")
            path.chmod(0o600)
            self.assertEqual(scheduled(cfg), default + ["forgejo", "stalwart"])
            path.write_text("nextcloud\n")
            self.assertEqual(scheduled(cfg), default + ["nextcloud"])
            path.write_text("canary-forgejo")
            with self.assertRaises(RuntimeError):
                scheduled(cfg)

    def test_future_application_restore_inputs(self):
        import source

        for app, prefixes in b.OPTIONAL.items():
            db = prefixes[-1]
            data = database_fixture(db)
            if app in ("forgejo", "nextcloud"):
                data[prefixes[0] + "/lfs/object"] = b"binary"
                data[prefixes[1] + "/repo.git/HEAD"] = b"ref: refs/heads/main"
            records = Fixture(data).listing()
            for missing in data:
                if "/lfs/" in missing or "/repo.git/" in missing and app != "forgejo":
                    continue  # Valid empty live bucket on day one.
                with self.assertRaises(RuntimeError):
                    source.check_optional_inputs(
                        app, {k: v for k, v in records.items() if k != missing}
                    )
            with tempfile.TemporaryDirectory() as td:
                vault = b.Vault(Path(td), b"1" * 64)
                doc = dict(id="20260101T000000Z", kind="empty", current={}, history=[])
                source.reconcile(vault, Fixture(data), doc, 10**9, False, app)
                self.assertEqual(b.verify(vault, vault.latest()), len(data))


def database_fixture(prefix):
    segment = "000000010000000000000003"
    return {
        prefix
        + "/base/run/backup.info": f"status=DONE\nbegin_wal={segment}\nend_wal={segment}\n".encode(),
        prefix + "/base/run/data.tar": b"archive",
        prefix + "/wals/" + segment[:16] + "/" + segment + ".gz": b"log",
    }


class Discovery(unittest.TestCase):
    def test_detection(self):
        from source import Source
        from unittest.mock import Mock
        from botocore.exceptions import ClientError

        src = Source.__new__(Source)
        src.client = Mock()
        src.client.list_objects_v2.side_effect = ClientError(
            {"Error": {"Code": "NoSuchBucket"}}, "ListObjectsV2"
        )
        self.assertFalse(src.discover("forgejo"))
        self.assertFalse(src.discover("stalwart"))
        src.client.list_objects_v2.side_effect = ClientError(
            {"Error": {"Code": "AccessDenied"}}, "ListObjectsV2"
        )
        with self.assertRaises(ClientError):
            src.discover("forgejo")
        for checks in (
            [True, False, True, False],
            [None, False, False, True],
            [True, True, True, True],
            [True, False, None, True],
        ):
            src.probe = Mock(side_effect=checks)
            with self.assertRaises(RuntimeError):
                src.discover("forgejo")
        src.probe = Mock(side_effect=[None, True, False, True])
        self.assertTrue(src.discover("forgejo"))
        self.assertEqual(
            src.sources[-1], b.PREFIX + "postgres-backups/forgejo-database"
        )
        src.probe = Mock(side_effect=[True, False])
        self.assertTrue(src.discover("stalwart"))
        self.assertEqual(src.sources, b.OPTIONAL["stalwart"])

    def test_incomplete(self):
        from source import inventory

        paths = b.OPTIONAL["stalwart"]
        for replacement in (
            b"status=FAILED",
            b"status=DONE",
            b"status=DONE\nbegin_wal=" + b"A" * 24,
        ):
            data = database_fixture(paths[-1])
            data[paths[-1] + "/base/run/backup.info"] = replacement
            with self.assertRaises(RuntimeError):
                inventory(Fixture(data), "stalwart")

    def test_automatic_enrollment(self):
        from unittest.mock import patch, Mock
        from profiles import jobs

        key = b"1" * 64
        with (
            tempfile.TemporaryDirectory() as td,
            patch.object(b, "STATE", Path(td).resolve()),
            patch.object(b, "POOL", Path(td).resolve()),
            patch.object(b, "preflight", return_value=10**9),
        ):
            state = Path(td).resolve()
            (state / "vault").mkdir()
            self.assertEqual(list(jobs("sample", [], state)), [])
            self.assertEqual(
                list(jobs("hourly", [], state)), [("stalwart", "discover")]
            )
            for app, paths in b.OPTIONAL.items():
                root = state / "vault" / app
                data = database_fixture(paths[-1])
                if app in ("forgejo", "nextcloud"):
                    data[paths[1] + "/repo.git/HEAD"] = b"ref"
                src = Fixture(data)
                src.sources = paths
                src.discover = Mock(return_value=False)
                with patch("source.Source", return_value=src):
                    self.assertEqual(
                        b.discover(app, key, root), {"discovery": "absent"}
                    )
                    self.assertFalse(root.exists())
                    src.discover.return_value = True
                    with patch("source.now", return_value="20990101T000000Z"):
                        self.assertEqual(
                            b.discover(app, key, root)["discovery"], "enrolled"
                        )
                    self.assertIn((app, "sample"), list(jobs("sample", [], state)))
                    self.assertIn((app, "full"), list(jobs("full", [], state)))
                    with patch("source.now", return_value="20990101T000001Z"):
                        self.assertEqual(b.discover(app, key, root)["changed"], 0)
                    src.discover.return_value = False
                    with self.assertRaises(RuntimeError):
                        b.discover(app, key, root)
                    v = b.Vault(root, key)
                    self.assertEqual(b.verify(v, v.latest()), len(data))


class NextcloudDirect(unittest.TestCase):
    def test_direct_pull_preserves_mirror_and_history(self):
        import source
        from unittest.mock import patch

        old = b.PREFIX + "nextcloud-backup/"
        live = b.PREFIX + "nextcloud/urn:oid:123"
        config = old + "pv-backup/html/config/config.php"
        db = database_fixture(b.PREFIX + "postgres-backups/nextcloud-database")
        sources = b.PROFILES["nextcloud"][:-1] + (
            b.SHARED[b.PROFILES["nextcloud"][-1]],
        )
        mirror = old + "current/urn:oid:123"
        prior = old + "versions/2026-01-01/urn:oid:123"
        data = {mirror: b"file", prior: b"older", config: b"config", **db}
        with tempfile.TemporaryDirectory() as td:
            vault = b.Vault(Path(td), b"1" * 64)
            doc = dict(id="20260101T000000Z", kind="empty", current={}, history=[])
            first_src = Fixture(data)
            first_src.sources = sources
            with patch("source.now", return_value="20260101T000001Z"):
                source.reconcile(vault, first_src, doc, 10**9, False, "nextcloud")
            first = vault.latest()
            src = Fixture({live: b"file", config: b"config", **db})
            src.sources = sources
            self.assertIn(b.PREFIX + "nextcloud", src.sources)
            self.assertFalse(
                any(k.startswith(p + "/") for k in (mirror, prior) for p in src.sources)
            )
            with patch("source.now", return_value="20260101T000002Z"):
                source.pull(vault, first, 10**9, False, "nextcloud", src)
            # Apart from the Barman catalog the readiness check reads, only the
            # live object is fetched: the mirrored copy is already on the NAS.
            self.assertEqual(
                [f for f in src.fetches if not f.endswith("/backup.info")], [live]
            )
            doc = vault.latest()
            self.assertEqual(set(doc["current"]), {live, config, *db})
            self.assertEqual({r["name"] for r in doc["history"]}, {mirror, prior})
            self.assertEqual(b.verify(vault, doc), 7)
            with patch("source.now", return_value="20260101T000003Z"):
                result = source.pull(vault, doc, 10**9, False, "nextcloud", src)
            self.assertEqual(result["changed"], 0)
            self.assertEqual(vault.latest()["history"], doc["history"])

    def test_no_access_to_old_mirror(self):
        import source

        client = source.Source.__new__(source.Source)
        client.sources = b.PROFILES["nextcloud"]
        with self.assertRaises(RuntimeError):
            client.read(b.PREFIX + "nextcloud-backup/current/urn:oid:123", {})


class EmptyStart(unittest.TestCase):
    """A community without a seed starts every vault, Gallery included, empty."""

    def setUp(self):
        from unittest.mock import patch

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pool = Path(tmp.name).resolve() / "pool"
        self.pool.mkdir()
        config = Path(tmp.name).resolve() / "config"
        config.mkdir()
        self.key = b"2" * 64
        (config / "recovery.key").write_bytes(self.key + b"\n")
        (config / "recovery.key").chmod(0o600)
        for target, value in (
            ("POOL", self.pool),
            ("STATE", Path(tmp.name).resolve() / "state"),
            ("CONFIG", config),
        ):
            p = patch.object(b, target, value)
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(b, "preflight", return_value=10**9)
        p.start()
        self.addCleanup(p.stop)

    def test_gallery_init_then_pull(self):
        import source
        from unittest.mock import patch

        self.assertEqual(b.execute("init", "gallery"), {"initialized": "gallery"})
        root = b.vault_path(self.key, "gallery")
        self.assertEqual(root.parent, self.pool / "vault")
        self.assertEqual((self.pool / "vault").stat().st_mode & 0o777, 0o700)
        vault = b.Vault(root, self.key)
        self.assertEqual(vault.latest()["kind"], "empty")
        with self.assertRaisesRegex(RuntimeError, "already contains data"):
            b.execute("init", "gallery")

        media = b.PREFIX + "immich/upload/a/photo.jpg"
        db = (
            b.PREFIX
            + "postgres-backups-immich/immich-database-pg18/base/run/backup.info"
        )
        self.assertTrue(db.startswith(b.SOURCES[1] + "/"))
        src = Fixture({media: b"pixels", db: b"catalog"})
        src.sources = b.SOURCES[:2]  # resolve() leaves out the absent older archive
        with patch("source.now", return_value="20990101T000000Z"):
            result = source.pull(vault, vault.latest(), 10**9, False, "gallery", src)
        self.assertEqual(result["seed_matches"], 0)
        doc = vault.latest()
        self.assertEqual(set(doc["current"]), {media, db})
        self.assertEqual(b.verify(vault, doc), 2)

    def test_other_apps_no_longer_need_gallery(self):
        self.assertEqual(b.execute("init", "keycloak"), {"initialized": "keycloak"})
        self.assertFalse(b.vault_path(self.key, "gallery").exists())

    def test_pull_without_init_refused(self):
        with self.assertRaisesRegex(RuntimeError, "run init first"):
            b.vault_parent()
        self.assertFalse((self.pool / "vault").exists())

    def test_baseline_needs_expected_totals(self):
        with self.assertRaisesRegex(RuntimeError, "expect-objects"):
            b.execute("baseline", "gallery")


class Layouts(unittest.TestCase):
    """Database archives in their own buckets (new) or the shared one (older)."""

    def source(self, app, data):
        from source import Source

        src = Source.__new__(Source)
        src.sources = b.PROFILES[app]
        src.probe = lambda path: data.get(path)
        return src

    def test_new_community(self):
        own = {b.SOURCES[1]: True}
        src = self.source("gallery", own)
        src.resolve()
        self.assertEqual(src.sources, b.SOURCES[:2])
        own[b.SOURCES[2]] = True
        src = self.source("gallery", own)
        src.resolve()
        self.assertEqual(src.sources, b.SOURCES)

    def test_older_installation(self):
        src = self.source("gallery", {b.SHARED[p]: True for p in b.SOURCES[1:]})
        src.resolve()
        self.assertEqual(
            src.sources, (b.SOURCES[0], *(b.SHARED[p] for p in b.SOURCES[1:]))
        )
        # An empty per-tenant bucket beside the shared archive is no conflict.
        data = {b.SHARED[b.SOURCES[1]]: True, b.SOURCES[1]: False}
        src = self.source("gallery", data)
        src.resolve()
        self.assertEqual(src.sources, (b.SOURCES[0], b.SHARED[b.SOURCES[1]]))

    def test_both_or_none(self):
        both = {b.SOURCES[1]: True, b.SHARED[b.SOURCES[1]]: True}
        with self.assertRaisesRegex(RuntimeError, "Ambiguous"):
            self.source("gallery", both).resolve()
        src = self.source("gallery", {})
        src.resolve()  # The required archive stays, so listing it fails loudly.
        self.assertEqual(src.sources, b.SOURCES[:2])
        src = self.source("keycloak", {})
        src.resolve()
        self.assertEqual(src.sources, b.PROFILES["keycloak"])

    def test_pull_accepts_older_catalog(self):
        import source

        shared = b.SHARED[b.SOURCES[1]]
        doc = dict(current={shared + "/base/x": {}}, history=[])
        src = self.source("gallery", {shared: True})
        src.resolve()
        with __import__("unittest.mock").mock.patch(
            "source.reconcile", return_value="ok"
        ):
            self.assertEqual(source.pull(None, doc, 1, True, "gallery", src), "ok")
        src = self.source("gallery", {b.SOURCES[1]: True})
        src.resolve()
        with self.assertRaisesRegex(RuntimeError, "layout changed"):
            source.pull(None, doc, 1, True, "gallery", src)


class NoNextcloud(unittest.TestCase):
    def test_daily_run_without_nextcloud(self):
        from profiles import jobs, scheduled

        with tempfile.TemporaryDirectory() as td:
            apps = scheduled(Path(td))
            self.assertNotIn("nextcloud", apps)
            run = list(jobs("pull", apps, Path(td)))
        self.assertIn(("nextcloud", "discover"), run)
        self.assertIn(("keycloak", "pull"), run)

    def test_detection(self):
        from source import Source
        from unittest.mock import Mock

        src = Source.__new__(Source)
        paths = b.OPTIONAL["nextcloud"]
        src.probe = Mock(return_value=None)
        self.assertFalse(src.discover("nextcloud"))
        # Order: own archive, shared archive, then each other prefix.
        src.probe = Mock(side_effect=[False, True, False, True, True, True, True, True])
        self.assertTrue(src.discover("nextcloud"))
        self.assertEqual(src.sources[-1], b.SHARED[paths[-1]])
        self.assertEqual(src.sources[0], paths[0])
        src.probe = Mock(side_effect=[True, False, None, True, True, True, True, True])
        with self.assertRaisesRegex(RuntimeError, "Nextcloud object bucket"):
            src.discover("nextcloud")
        src.probe = Mock(
            side_effect=[True, False, False, False, True, True, True, True]
        )
        with self.assertRaisesRegex(RuntimeError, "Nextcloud volume copy"):
            src.discover("nextcloud")
