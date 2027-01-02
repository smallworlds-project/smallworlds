"""Which storage key the NAS gets."""

import base64
import json
import unittest
from unittest import mock

import deploy

SITE = {
    "endpoint": "https://s3.example.org",
    "bucket_prefix": "sw-example",
    "deploy": {"kubeconfig": "/nowhere"},
}


class StorageKey(unittest.TestCase):
    def key(self, own_key=False, typed=("NASKEY", "nas-secret"), **changed):
        values = {
            "endpoint": "https://s3.example.org",
            "region": "default",
            "bucketPrefix": "sw-example",
            "accessKeyId": "APPKEY",
            "secretAccessKey": "app-secret",
            **changed,
        }
        data = {k: base64.b64encode(v.encode()).decode() for k, v in values.items()}
        with (
            mock.patch.object(
                deploy.subprocess,
                "check_output",
                return_value=json.dumps({"data": data}),
            ),
            mock.patch("builtins.input", return_value=typed[0]),
            mock.patch.object(deploy.getpass, "getpass", return_value=typed[1]),
        ):
            return deploy.operator_storage(SITE, own_key)

    def test_the_cluster_key_when_it_has_one(self):
        self.assertEqual(self.key(), ("APPKEY", "app-secret", "default"))

    def test_separate_keys_need_one_for_the_nas(self):
        with self.assertRaisesRegex(SystemExit, "--own-key"):
            self.key(backupAccessKeyId="BACKUPKEY")

    def test_own_key(self):
        for backup in ("", "BACKUPKEY"):
            self.assertEqual(
                self.key(own_key=True, backupAccessKeyId=backup),
                ("NASKEY", "nas-secret", "default"),
            )

    def test_own_key_is_not_one_of_the_clusters(self):
        for typed in ("APPKEY", "BACKUPKEY", ""):
            with self.assertRaises(SystemExit):
                self.key(True, (typed, "x"), backupAccessKeyId="BACKUPKEY")

    def test_another_cluster_is_refused(self):
        for changed in ({"bucketPrefix": "sw-other"}, {"endpoint": "https://x.org"}):
            with self.assertRaisesRegex(SystemExit, "differs"):
                self.key(own_key=True, **changed)


if __name__ == "__main__":
    unittest.main()
