#!/usr/bin/env python3
"""rotate-storage-key.py against a made-up cluster and provider: no network.

The node's file is a real file, edited by the same Python the script runs on a
node. What matters most is what must NOT happen: a key that cannot do its job,
or can do too much, leaves the file as it was; no secret reaches the output.
"""
import contextlib
import importlib.util
import io
import json
import re
import stat
import subprocess
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("rotate", HERE / "rotate-storage-key.py")
rotate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rotate)
rotate.time = types.SimpleNamespace(strftime=rotate.time.strftime, monotonic=rotate.time.monotonic,
                                    sleep=lambda seconds: None)

SECRET = "new/Sec+1="
APPS = {"sw-immich"}
# sw-postgres-backups is named by an ObjectStore only, as on an older cluster.
BACKUPS = {"sw-postgres-backups", "sw-postgres-backups-immich", "sw-velero-backups"}


def node_file(key, secret, backup_key="", backup_secret=""):
    return (f'kind: Secret\nmetadata:\n  name: smallworlds-object-storage\nstringData:\n'
            f'  endpoint: "https://s3.example.com"\n  accessKeyId: "{key}"\n  secretAccessKey: "{secret}"\n'
            f'  backupEndpoint: ""\n  backupAccessKeyId: "{backup_key}"\n'
            f'  backupSecretAccessKey: "{backup_secret}"\n---\nstringData:\n  other: "keep"\n')


class FakeCluster(rotate.Cluster):
    """Secrets follow the node's file, as they do once the setup jobs have run."""
    manifest = None
    endpoint = {}
    stuck = {}
    health = "Healthy"

    def secrets(self):
        text = self.manifest.read_text()
        value = {f: re.search(rf'\s{f}: "([^"]*)"', text).group(1) for f in
                 ("accessKeyId", "secretAccessKey", "backupAccessKeyId")}
        key, backup = value["accessKeyId"], value["backupAccessKeyId"] or value["accessKeyId"]
        return {
            rotate.MAIN: {"endpoint": "https://s3.example.com", "region": "r1", "bucketPrefix": "sw",
                          **value, **self.endpoint},
            ("immich", "garage-secret"): {"accessKeyId": key, "bucket": "sw-immich"},
            ("immich", "garage-secret-cnpg"): {"accessKeyId": backup, "bucket": "sw-postgres-backups-immich"},
            ("keycloak", "garage-secret"): {"accessKeyId": backup},
            ("velero", "velero-s3-creds"): {"cloud": f"[default]\naws_access_key_id={backup}\n"},
            **self.stuck}

    def json(self, kind, *args):
        return {"items": {
            "objectstores.barmancloud.cnpg.io":
                [{"spec": {"configuration": {"destinationPath": "s3://sw-postgres-backups/"}}}],
            "backupstoragelocations.velero.io": [{"spec": {"objectStorage": {"bucket": "sw-velero-backups"}}}],
        }.get(kind, [])}

    def apps(self, namespaces):
        return [{"metadata": {"name": name}, "spec": {"destination": {"namespace": name},
                                                      "syncPolicy": {"syncOptions": ["ServerSideApply=true"]}},
                 "status": {"sync": {"status": "Synced"}, "health": {"status": self.health},
                            "operationState": {"phase": "Succeeded"}}} for name in sorted(namespaces)]

    def k(self, *args, stdin=None):
        self.calls.append(args)


class Rotation(unittest.TestCase):
    OLD = ("OLDKEY01", "old/S+==")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.manifest = Path(tmp.name, "server", "manifests", "smallworlds-secrets.yaml")
        self.manifest.parent.mkdir(parents=True)
        self.cache = Path(tmp.name, "cache.env")
        self.start(*self.OLD)

    def start(self, *keys):
        self.before = node_file(*keys)
        self.manifest.write_text(self.before)
        self.manifest.chmod(0o600)

    def run_switch(self, typed, access, separate=True, **cluster):
        """(exit message or "", output). access: {key: buckets it may use}."""
        answers = iter(typed)
        rotate.input = lambda prompt="": next(answers)
        rotate.getpass = types.SimpleNamespace(getpass=lambda prompt: SECRET)
        rotate.s3 = lambda main, key, secret, path, *extra: (
            "200" if re.split(r"[?/]", path)[0] in access[key] else "403")
        args = types.SimpleNamespace(kubeconfig="unused", node_exec="sh -c", ssh="", cache=str(self.cache),
                                     separate_backup=separate, manifest=str(self.manifest))
        fake = type("Fake", (FakeCluster,), {"manifest": self.manifest, "calls": [], **cluster})
        self.cluster = fake(args)
        output, message = io.StringIO(), ""
        try:
            with contextlib.redirect_stdout(output):
                rotate.switch(self.cluster, args)
        except SystemExit as stop:
            message = str(stop)
        self.assertNotIn(SECRET, output.getvalue() + message, "a secret was printed")
        return message, output.getvalue()

    def refused(self, expected, *args, **kwargs):
        message, _ = self.run_switch(*args, **kwargs)
        self.assertIn(expected, message)
        self.assertEqual(self.manifest.read_text(), self.before, "the node's file was changed")
        self.assertEqual(self.cluster.calls, [], "the cluster was changed")

    def test_one_key_becomes_two(self):
        message, output = self.run_switch(["APPKEY99", "BAKKEY99", "yes"], {"APPKEY99": APPS, "BAKKEY99": BACKUPS})
        self.assertEqual(message, "")
        self.assertEqual(self.manifest.read_text(), node_file("APPKEY99", SECRET, "BAKKEY99", SECRET))
        self.assertEqual(stat.S_IMODE(self.manifest.stat().st_mode), 0o600)
        self.assertEqual([p.name for p in self.manifest.parent.iterdir()], [self.manifest.name])
        synced = {call[2]: json.loads(call[-1])["operation"]["sync"] for call in self.cluster.calls}
        self.assertEqual(sorted(synced), ["immich", "keycloak", "velero"])
        self.assertEqual(synced["immich"], {"prune": True, "syncOptions": ["ServerSideApply=true"]})
        self.assertIn("STORED_S3_BACKUP_ENDPOINT", output)

    def test_two_keys_are_rotated_again(self):
        self.start("APPKEY01", "s1", "BAKKEY01", "s2")
        message, _ = self.run_switch(["APPKEY99", "BAKKEY99", "yes"], {"APPKEY99": APPS, "BAKKEY99": BACKUPS})
        self.assertEqual(message, "")
        self.assertEqual(self.manifest.read_text(), node_file("APPKEY99", SECRET, "BAKKEY99", SECRET))

    def test_one_key_stays_one(self):
        message, output = self.run_switch(["ONEKEY99", "yes"], {"ONEKEY99": APPS | BACKUPS}, separate=False)
        self.assertEqual(message, "")
        self.assertEqual(self.manifest.read_text(), node_file("ONEKEY99", SECRET))
        self.assertNotIn("STORED_S3_BACKUP_ENDPOINT", output)

    def test_an_interrupted_switch_can_be_repeated(self):
        typed, access = ["APPKEY99", "BAKKEY99", "yes"], {"APPKEY99": APPS, "BAKKEY99": BACKUPS}
        self.run_switch(typed, access)
        message, output = self.run_switch(typed, access)
        self.assertEqual(message, "")
        self.assertIn("already replaced", output)

    def test_refusals_change_nothing(self):
        two = ["APPKEY99", "BAKKEY99", "yes"]
        good = {"APPKEY99": APPS, "BAKKEY99": BACKUPS}
        for title, expected, typed, access, more in (
                ("application key reaches the backups", "should be refused", two, {**good, "APPKEY99": APPS | BACKUPS}, {}),
                ("backup key reaches the applications", "should be refused", two, {**good, "BAKKEY99": APPS | BACKUPS}, {}),
                ("bucket only an ObjectStore names", "cannot list: sw-postgres-backups (403)", two,
                 {**good, "BAKKEY99": BACKUPS - {"sw-postgres-backups"}}, {}),
                ("keys swapped", "cannot list", ["BAKKEY99", "APPKEY99", "yes"], good, {}),
                ("the same key twice", "Both keys are the same", ["APPKEY99", "APPKEY99", "yes"], good, {}),
                ("declined", "Nothing was changed", two[:2] + ["no"], good, {}),
                ("typing slip", "does not look like", ['KEY"; x', "", ""], good, {}),
                ("unhealthy application", "still busy or unhealthy", two, good, {"health": "Degraded"}),
                ("backups at another provider", "another provider", two, good,
                 {"endpoint": {"backupEndpoint": "https://other.example.com"}})):
            with self.subTest(title):
                self.refused(expected, typed, access, **more)

    def test_a_separate_backup_key_is_not_dropped_by_accident(self):
        self.start("APPKEY01", "s1", "BAKKEY01", "s2")
        self.refused("use --separate-backup", ["ONEKEY99", "yes"], {"ONEKEY99": APPS | BACKUPS}, separate=False)

    def test_the_node_file_must_hold_the_clusters_key(self):
        request = json.dumps({"old": "ANOTHER1", "set": {"accessKeyId": "APPKEY99"}})
        result = subprocess.run(["python3", "-c", rotate.NODE_EDIT, str(self.manifest)],
                                input=request, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.manifest.read_text(), self.before)

    def test_installer_answers_follow(self):
        names = ("S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY", "S3_BACKUP_ENDPOINT", "S3_BACKUP_REGION",
                 "S3_BACKUP_ACCESS_KEY_ID", "S3_BACKUP_SECRET_ACCESS_KEY")
        self.cache.write_text('DOMAIN="example.org"\nS3_ENDPOINT="https://s3.example.com"\n'
                              + "".join(f'{n}="{v}"\n' for n, v in zip(names, [*self.OLD, "", "", "", ""])))
        self.run_switch(["APPKEY99", "BAKKEY99", "yes"], {"APPKEY99": APPS, "BAKKEY99": BACKUPS})
        # With an empty backup endpoint the installer drops the backup key.
        self.assertEqual(self.cache.read_text(), 'DOMAIN="example.org"\nS3_ENDPOINT="https://s3.example.com"\n'
                         + "".join(f'{n}="{v}"\n' for n, v in zip(
                             names, ["APPKEY99", SECRET, "https://s3.example.com", "r1", "BAKKEY99", SECRET])))

    def test_another_clusters_answers_are_left_alone(self):
        self.cache.write_text('S3_ACCESS_KEY_ID="ELSEWHERE"\n')
        _, output = self.run_switch(["ONEKEY99", "yes"], {"ONEKEY99": APPS | BACKUPS}, separate=False)
        self.assertEqual(self.cache.read_text(), 'S3_ACCESS_KEY_ID="ELSEWHERE"\n')
        self.assertIn("NOT updated", output)

    def test_verify_notices_a_copy_with_the_old_key(self):
        args = types.SimpleNamespace(kubeconfig="unused", node_exec="sh -c", ssh="")
        fake = type("Fake", (FakeCluster,), {"manifest": self.manifest, "calls": [], "stuck": {
            ("nextcloud", "garage-secret"): {"accessKeyId": "FORGOTTEN", "bucket": "sw-nextcloud"}}})
        cluster = fake(args)
        with self.assertRaisesRegex(SystemExit, "nextcloud/garage-secret"), contextlib.redirect_stdout(io.StringIO()):
            rotate.verify(cluster)
        self.assertEqual(cluster.calls, [])


if __name__ == "__main__":
    unittest.main()
