import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import siteconfig as s

HERE = Path(__file__).resolve().parent
EXAMPLE = json.loads((HERE / "site.example.json").read_text())


class SiteConfig(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "site.json"

    def write(self, **changes):
        site = {**EXAMPLE, **changes}
        site = {k: v for k, v in site.items() if v is not None}
        self.path.write_text(json.dumps(site))
        os.chmod(self.path, 0o644)

    def test_example_loads_with_default_limits(self):
        self.write()
        site = s.load(self.path)
        self.assertEqual(s.prefix(site), "sw-example-community-")
        self.assertEqual(site["limits"]["max_media_removals"], 500)
        self.assertNotIn("deploy", site)

    def test_deploy_block_only_on_request(self):
        self.write()
        site = s.load(self.path, deploy=True)
        self.assertEqual(site["deploy"]["nas_host"], "nas.example.lan")
        self.assertTrue(site["deploy"]["kubeconfig"].is_absolute())
        installed = json.loads(s.nas_copy(site))
        self.assertNotIn("deploy", installed)
        self.assertEqual(installed["endpoint"], EXAMPLE["endpoint"])

    def test_installed_copy_loads_on_the_nas(self):
        self.write()
        self.path.write_bytes(s.nas_copy(s.load(self.path, deploy=True)))
        self.assertEqual(s.load(self.path)["dataset"], EXAMPLE["dataset"])
        with self.assertRaises(RuntimeError):
            s.load(self.path, deploy=True)

    def test_empty_prefix(self):
        self.write(bucket_prefix="")
        self.assertEqual(s.prefix(s.load(self.path)), "")

    def test_refusals(self):
        for changes in (
            dict(endpoint="http://s3.example.net"),
            dict(endpoint="https://s3.example.net/path"),
            dict(bucket_prefix="Bad_Prefix"),
            dict(bucket_prefix="trailing-"),
            dict(bucket_prefix=None),
            dict(dataset="tank"),
            dict(root="relative/path"),
            dict(root="/tank/../etc"),
            dict(quota_bytes=0),
            dict(quota_bytes="900"),
            dict(limits={"max_pull_bytes": -1}),
            dict(limits={"unknown": 1}),
            dict(extra=True),
        ):
            with self.subTest(changes=changes):
                self.write(**changes)
                with self.assertRaises(RuntimeError):
                    s.load(self.path)

    def test_bad_deploy_host(self):
        self.write(deploy={**EXAMPLE["deploy"], "nas_host": "nas; rm -rf ~"})
        with self.assertRaises(RuntimeError):
            s.load(self.path, deploy=True)

    def test_writable_by_others_refused(self):
        self.write()
        os.chmod(self.path, 0o666)
        with self.assertRaises(RuntimeError):
            s.load(self.path)

    def test_missing_file_named(self):
        with self.assertRaisesRegex(RuntimeError, "Missing site settings"):
            s.load(self.path)

    def test_backup_takes_its_values_from_the_site(self):
        self.write(bucket_prefix="other", dataset="pool2/set", root="/pool2/set")
        code = "import backup as b; print(b.PREFIX, b.DATASET, b.ZPOOL, b.POOL, b.PROFILES['velero'][0])"
        out = subprocess.run(
            [sys.executable, "-B", "-c", code],
            cwd=HERE,
            check=True,
            text=True,
            capture_output=True,
            env={**os.environ, "NAS_BACKUP_SITE": str(self.path)},
        ).stdout.split()
        self.assertEqual(
            out,
            [
                "other-",
                "pool2/set",
                "pool2",
                "/pool2/set",
                "other-velero-backups/backups",
            ],
        )


if __name__ == "__main__":
    unittest.main()
