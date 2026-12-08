#!/usr/bin/env python3
"""Tests for offline_restore.py (restoring a data export in the offline install).

    python3 admin-tools/test-offline-restore.py

The cluster is a fake that answers like kubectl; the gate itself (a Pod that
mounts a missing ConfigMap waits, one that does not mount it starts) and the
whole restore are proven by the VM drill
(plans-and-walkthroughs/design-offline-install.md §3.5).
"""
import base64
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("offline_restore", HERE / "offline_restore.py")
restore = importlib.util.module_from_spec(spec)
sys.modules["offline_restore"] = restore
spec.loader.exec_module(restore)
spec = importlib.util.spec_from_file_location("offline_install", HERE / "offline_install.py")
install = importlib.util.module_from_spec(spec)
sys.modules["offline_install"] = install
spec.loader.exec_module(install)


def b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


def secret(namespace: str, name: str, **data: str) -> dict:
    return {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": name, "namespace": namespace},
            "data": {key.replace("_", "-"): b64(value) for key, value in data.items()}}


MANIFEST = {
    "format": 1, "domain": "example.org", "consistent": True, "finished": "2026-12-03T10:00:00Z",
    "databases": [{"namespace": "nextcloud", "cluster": "database", "databases": ["nextcloud"],
                   "dir": "databases/nextcloud-database", "files": ["roles.sql", "nextcloud.dump"]},
                  {"namespace": "keycloak", "cluster": "keycloak-db", "databases": ["keycloak"],
                   "dir": "databases/keycloak-keycloak-db", "files": ["roles.sql", "keycloak.dump"]}],
    "buckets": [{"namespace": "nextcloud", "bucket": "nextcloud-files", "dir": "buckets/nextcloud-nextcloud-files",
                 "objects": 3}],
    "volumes": [{"namespace": "nextcloud", "claim": "nextcloud-nextcloud", "file": "volumes/nextcloud-nextcloud.tar",
                 "bytes": 2 ** 20},
                {"namespace": "member-network", "claim": "headscale", "file": "volumes/member-network-headscale.tar",
                 "bytes": 1}],
    "secrets": {"file": "secrets.json.age", "names": ["keycloak/keycloak-admin-creds", "nextcloud/database-app",
                                                      "nextcloud/keycloak-secret"]},
}
SECRETS = [secret("keycloak", "keycloak-admin-creds", admin_password="kc", operator_password="op",
                  bulk_invite_secret="inv"),
           secret("nextcloud", "database-app", password="oldpassword123"),
           secret("nextcloud", "keycloak-secret", client_secret="s3cret")]


class Export(unittest.TestCase):
    def write(self, tmp: Path, **changes) -> Path:
        (tmp / "manifest.json").write_text(json.dumps({**MANIFEST, **changes}))
        return tmp

    def test_a_matching_export_is_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(restore.read_manifest(self.write(Path(tmp)), "example.org", False)["domain"],
                             "example.org")

    def test_refusals(self):
        cases = [({"domain": "other.org"}, False), ({"consistent": False}, False), ({"format": 2}, False),
                 ({"finished": None}, False)]
        for changes, accept in cases:
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(restore.RestoreError, msg=changes):
                restore.read_manifest(self.write(Path(tmp), **changes), "example.org", accept)
        with tempfile.TemporaryDirectory() as tmp:  # told to
            restore.read_manifest(self.write(Path(tmp), consistent=False), "example.org", True)

    def test_keycloak_first_and_only_what_this_install_runs(self):
        todo, skipped = restore.restorable(MANIFEST, lambda ns: install.deployed_namespace(ns, ["nextcloud"],
                                                                                           ["nextcloud", "immich"]))
        self.assertEqual(todo, ["keycloak", "nextcloud"])
        self.assertEqual(skipped, ["member-network"])
        self.assertFalse(install.deployed_namespace("immich", ["nextcloud"], ["nextcloud", "immich"]))
        self.assertTrue(install.deployed_namespace("join", ["nextcloud"], ["nextcloud", "immich"]))

    def test_keycloaks_passwords_come_from_the_export(self):
        self.assertEqual(restore.cluster_values(SECRETS),
                         {"KC_PASS": "kc", "KC_OPERATOR_PASS": "op", "INVITE_SECRET": "inv"})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secrets.env"
            install.cluster_secret_values(path)  # an earlier run generated others
            values = install.cluster_secret_values(path, restore.cluster_values(SECRETS))
            self.assertEqual(values["KC_PASS"], "kc")
            self.assertEqual(install.cluster_secret_values(path)["KC_PASS"], "kc", "kept for the next run")

    def test_decrypted_secrets_must_be_the_listed_ones(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            fake_age = tmp / "age"
            payload = json.dumps({"items": SECRETS[:2]})
            fake_age.write_text(f"#!/bin/sh\ncat <<'EOF'\n{payload}\nEOF\n")
            fake_age.chmod(0o755)
            with self.assertRaises(restore.RestoreError):
                restore.decrypt_secrets(tmp, MANIFEST, str(fake_age), tmp / "identity")
            fake_age.write_text(f"#!/bin/sh\ncat <<'EOF'\n{json.dumps({'items': SECRETS})}\nEOF\n")
            self.assertEqual(len(restore.decrypt_secrets(tmp, MANIFEST, str(fake_age), tmp / "identity")), 3)


class Gate(unittest.TestCase):
    def test_policy(self):
        text = restore.gate_policy(["keycloak", "nextcloud"])
        self.assertEqual(text.count("kind: MutatingAdmissionPolicy\n"), 2)
        self.assertEqual(text.count("kind: MutatingAdmissionPolicyBinding\n"), 2)
        self.assertIn('values: ["keycloak", "nextcloud"]', text)
        self.assertIn('o.kind == "ReplicaSet" || o.kind == "StatefulSet"', text)
        # mounted, not only declared: an unmounted volume does not hold a Pod
        self.assertIn(f'mountPath: "{restore.GATE_MOUNT}"', text)
        self.assertIn("object.spec.containers.map", text)
        self.assertIn("object.spec.initContainers.map", text)
        self.assertIn("failurePolicy: Fail", text)


class FakeCluster:
    """Just enough kubectl: objects by (kind, namespace, name), Pods succeed."""

    def __init__(self):
        self.objects: dict[tuple, dict] = {}
        self.calls: list[tuple] = []
        self.applied: list[dict] = []

    def json(self, *args):
        _, kind, name, *rest = args
        namespace = rest[1] if rest[:1] == ["-n"] else ""
        return self.objects.get((kind, namespace, name))

    def apply(self, manifest):
        self.applied.append(manifest)
        if manifest["kind"] == "Pod":
            self.objects[("pod", manifest["metadata"]["namespace"], manifest["metadata"]["name"])] = {
                "status": {"phase": "Succeeded"}}

    def __call__(self, *args, input_bytes=None, stdin_file=None, check=True):
        self.calls.append(args)
        out = b""
        if "select datname from pg_database" in args:
            out = b"postgres\nnextcloud\nkeycloak\n"
        if args[:2] == ("create", "configmap"):
            self.objects[("configmap", args[4], args[2])] = {}
        return subprocess.CompletedProcess(args, 0, out, b"")


class Steps(unittest.TestCase):
    def test_each_step_waits_for_the_cluster_and_is_done_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            export = tmp / "export"
            (export / "databases/nextcloud-database").mkdir(parents=True)
            for name in ("roles.sql", "nextcloud.dump"):
                (export / "databases/nextcloud-database" / name).write_text("x")
            images = {"rclone": "rclone:1", "helper": "k8s:1"}
            cluster = FakeCluster()
            work = restore.NamespaceRestore("nextcloud", MANIFEST, SECRETS, export, tmp, images)
            self.assertFalse(work.advance(cluster), "no namespace yet")
            cluster.objects[("namespace", "", "nextcloud")] = {}
            self.assertFalse(work.advance(cluster), "database not healthy yet")
            self.assertEqual(work.done, ["secrets"])
            self.assertEqual(cluster.applied[0]["metadata"]["name"], "keycloak-secret")
            cluster.objects[("clusters.postgresql.cnpg.io", "nextcloud", "database")] = {
                "status": {"phase": restore.HEALTHY, "currentPrimary": "database-1"}}
            self.assertFalse(work.advance(cluster), "no bucket yet")
            self.assertTrue(any("pg_restore" in call for call in cluster.calls))
            cluster.objects[("secret", "nextcloud", "garage-secret")] = {"data": {"bucket": b64("nextcloud-files")}}
            self.assertFalse(work.advance(cluster), "claim not bound yet")
            cluster.objects[("pvc", "nextcloud", "nextcloud-nextcloud")] = {"status": {"phase": "Bound"}}
            self.assertTrue(work.advance(cluster))
            self.assertEqual(work.done, ["secrets", "database:database", "bucket:nextcloud-files",
                                         "volume:nextcloud-nextcloud", "release"])
            self.assertIn(("configmap", "nextcloud", restore.GATE), cluster.objects)
            volume_pod = cluster.applied[-1]
            env = {e["name"]: e for e in volume_pod["spec"]["containers"][0]["env"]}
            self.assertEqual(env["OLD_PASSWORD"]["value"], "oldpassword123")
            self.assertEqual(env["NEW_PASSWORD"]["valueFrom"]["secretKeyRef"]["name"], "database-app")
            self.assertIn("--numeric-owner -xpf", volume_pod["spec"]["containers"][0]["command"][2])
            # a rerun continues from the record, and does nothing twice
            again = restore.NamespaceRestore("nextcloud", MANIFEST, SECRETS, export, tmp, images)
            calls = len(cluster.calls)
            self.assertTrue(again.advance(cluster))
            self.assertEqual(len(cluster.calls), calls)

    def volume_script(self, namespace: str, old_password: str, tmp: Path) -> tuple[str, dict]:
        """The volume step's script and environment, pointed at tmp instead of /data and /export."""
        manifest = json.loads(json.dumps(MANIFEST))
        manifest["volumes"] = [{"namespace": namespace, "claim": "data", "file": "volumes/claim.tar", "bytes": 1}]
        manifest["databases"] = [d for d in manifest["databases"] if d["namespace"] == namespace]
        exported = [secret(namespace, "database-app", password=old_password)] if namespace == "nextcloud" else []
        cluster = FakeCluster()
        cluster.objects[("pvc", namespace, "data")] = {"status": {"phase": "Bound"}}
        work = restore.NamespaceRestore(namespace, manifest, exported, tmp / "export", tmp, {"helper": "k8s:1"})
        self.assertTrue(work.step_volume(cluster, "data"))
        container = cluster.applied[-1]["spec"]["containers"][0]
        script = container["command"][2].replace("/data", str(tmp / "data")).replace("/export", str(tmp / "export"))
        env = {e["name"]: e.get("value", "") for e in container.get("env") or []}
        return script, env

    def test_the_volume_script_runs(self):
        """In a real shell: without a database (headscale), and with passwords
        full of characters sed would read as its own."""
        old, new = "a/b&c.*[x]^$\\d|e", "n/e&w\\1.*"
        for namespace in ("headscale", "nextcloud"):
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                source = tmp / "source/config"
                source.mkdir(parents=True)
                (source / "config.php").write_text(f"'dbpassword' => '{old}',\n'dbhost' => 'database-rw',\n")
                (tmp / "export/volumes").mkdir(parents=True)
                subprocess.run(["tar", "-cf", str(tmp / "export/volumes/claim.tar"), "-C", str(tmp / "source"), "."],
                               check=True)
                (tmp / "data").mkdir()
                (tmp / "data/stale").write_text("from the empty install")
                script, env = self.volume_script(namespace, old, tmp)
                env = {**env, "NEW_PASSWORD": new} if env else {}
                result = subprocess.run(["sh", "-c", script], env={"PATH": "/usr/bin:/bin", **env},
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, f"{namespace}: {result.stderr}")
                self.assertFalse((tmp / "data/stale").exists())
                config = (tmp / "data/config/config.php").read_text()
                if namespace == "nextcloud":
                    self.assertIn(f"'dbpassword' => '{new}',", config)
                    self.assertIn("config.php: database password updated", result.stdout)
                else:
                    self.assertIn(f"'dbpassword' => '{old}',", config)

    def test_cronjobs_wait_with_their_namespace(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            cluster = FakeCluster()
            cluster.objects[("namespace", "", "nextcloud")] = {}
            cronjobs = {"items": [{"metadata": {"name": "nextcloud-cron"}, "spec": {}},
                                  {"metadata": {"name": "kept-off"}, "spec": {"suspend": True}}]}
            jobs = {"items": [{"metadata": {"name": "nextcloud-cron-1", "ownerReferences": [
                                  {"kind": "CronJob", "name": "nextcloud-cron"}]}, "status": {"active": 1}},
                              {"metadata": {"name": "init", "ownerReferences": []}, "status": {"active": 1}}]}
            plain = cluster.json
            cluster.json = lambda *a: cronjobs if a[1] == "cronjobs" else jobs if a[1] == "jobs" else plain(*a)
            manifest = {"databases": [{"namespace": "nextcloud", "cluster": "database", "databases": ["nextcloud"],
                                       "dir": "d", "files": []}]}
            work = restore.NamespaceRestore("nextcloud", manifest, [], tmp, tmp, {})
            self.assertFalse(work.advance(cluster), "database not healthy yet")
            patch = ("patch", "cronjob", "nextcloud-cron", "-n", "nextcloud", "--type", "merge", "-p")
            self.assertIn(patch + ('{"spec":{"suspend":true}}',), cluster.calls)
            self.assertIn(("delete", "job", "nextcloud-cron-1", "-n", "nextcloud", "--wait=false"), cluster.calls)
            self.assertNotIn(("delete", "job", "init", "-n", "nextcloud", "--wait=false"), cluster.calls)
            self.assertFalse(any(c[:3] == ("patch", "cronjob", "kept-off") for c in cluster.calls))
            cronjobs["items"][0]["spec"]["suspend"] = True  # as the cluster now says
            work.advance(cluster)
            self.assertEqual(sum(1 for c in cluster.calls if c[:3] == patch[:3]), 1, "suspended once")
            work.step_release(cluster, "")
            self.assertIn(patch + ('{"spec":{"suspend":false}}',), cluster.calls)
            self.assertFalse(any(c[:3] == ("patch", "cronjob", "kept-off") for c in cluster.calls),
                             "the Operator's own suspension stays")
            self.assertEqual(work.held_cronjobs(), [])

    def test_a_database_this_base_lacks_stops_the_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            manifest = json.loads(json.dumps(MANIFEST))
            manifest["databases"][0]["databases"] = ["nextcloud", "missing"]
            (tmp / "export/databases/nextcloud-database").mkdir(parents=True)
            for name in ("roles.sql", "nextcloud.dump", "missing.dump"):
                (tmp / "export/databases/nextcloud-database" / name).write_text("x")
            cluster = FakeCluster()
            cluster.objects[("namespace", "", "nextcloud")] = {}
            cluster.objects[("clusters.postgresql.cnpg.io", "nextcloud", "database")] = {
                "status": {"phase": restore.HEALTHY, "currentPrimary": "database-1"}}
            work = restore.NamespaceRestore("nextcloud", manifest, SECRETS, tmp / "export", tmp, {})
            with self.assertRaises(restore.RestoreError):
                work.advance(cluster)


class RestoreOnly(unittest.TestCase):
    """--restore-only: into the community this machine already runs."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name)
        self.saved = install.STATE, install.INSTALL_RECORD, install.KUBECONFIG
        install.STATE, install.INSTALL_RECORD = self.state, self.state / "install.json"
        install.KUBECONFIG = str(self.state / "k3s.yaml")

    def tearDown(self):
        install.STATE, install.INSTALL_RECORD, install.KUBECONFIG = self.saved
        self.tmp.cleanup()

    def test_it_needs_an_export(self):
        with self.assertRaises(SystemExit):
            install.main(["--restore-only"])

    def test_an_install_needs_bundle_domain_and_apps(self):
        with self.assertRaises(SystemExit):
            install.main(["--domain", "example.org", "--apps", "nextcloud"])

    def test_the_install_is_remembered_for_it(self):
        bundle = self.state / "bundle"
        (bundle / "images").mkdir(parents=True)
        (bundle / "images/images.tsv").write_text(
            "image\tfile\ndocker.io/rclone/rclone:1.7@sha256:a\tr.tar\ndocker.io/alpine/k8s:1.37@sha256:b\tk.tar\n")
        args = type("Args", (), {"domain": "example.org", "apps": ["nextcloud"], "photos": "gallery",
                                 "admin_email": "admin@example.org", "base_commit": "abc", "bundle": bundle})()
        with unittest.mock.patch.object(restore.shutil, "which", return_value="/usr/bin/age"):
            install.keep_for_restore(args)
        Path(install.KUBECONFIG).write_text("")
        record = install.read_install_record()
        self.assertEqual(record["images"], {"rclone": "docker.io/rclone/rclone:1.7@sha256:a",
                                            "helper": "docker.io/alpine/k8s:1.37@sha256:b"})
        self.assertEqual((record["domain"], record["apps"], record["base_commit"]), ("example.org", ["nextcloud"], "abc"))

    def test_without_an_install_it_says_so(self):
        with self.assertRaises(install.InstallError):
            install.read_install_record()

    def test_age_kept_by_the_install_needs_no_bundle(self):
        (self.state / "tools").mkdir()
        (self.state / "tools/age").write_text("")
        with unittest.mock.patch.object(restore.shutil, "which", return_value=None):
            self.assertEqual(restore.age_binary(None, self.state, None, "amd64"), str(self.state / "tools/age"))
            (self.state / "tools/age").unlink()
            with self.assertRaises(restore.RestoreError):
                restore.age_binary(None, self.state, None, "amd64")

    def test_age_from_the_bundle_is_the_one_for_this_machine(self):
        bundle = self.state / "bundle"
        (bundle / "extras/tools").mkdir(parents=True)
        for arch in ("amd64", "arm64"):
            (bundle / f"extras/tools/age-v1.3.1-linux-{arch}.tar.gz").write_text("")
        calls = []
        with unittest.mock.patch.object(restore.shutil, "which", return_value=None):
            restore.age_binary(bundle, self.state, lambda cmd: calls.append(cmd), "arm64")
            self.assertIn(str(bundle / "extras/tools/age-v1.3.1-linux-arm64.tar.gz"), calls[0])
            (bundle / "extras/tools/age-v1.3.1-linux-arm64.tar.gz").unlink()
            with self.assertRaisesRegex(restore.RestoreError, "linux/arm64"):
                restore.age_binary(bundle, self.state, lambda cmd: None, "arm64")

    def test_released_namespaces_are_not_held_again(self):
        (self.state / "restore").mkdir()
        (self.state / "restore/keycloak.json").write_text(json.dumps(["secrets", "release"]))
        (self.state / "restore/nextcloud.json").write_text(json.dumps(["secrets"]))
        self.assertEqual(install.pending_namespaces(["keycloak", "nextcloud", "immich"]), ["nextcloud", "immich"])

    def test_another_export_starts_over(self):
        cluster = FakeCluster()
        (self.state / "restore").mkdir()
        (self.state / "restore/nextcloud.json").write_text(json.dumps(["secrets", "release"]))
        restore.clear_previous_restore(cluster, self.state, ["nextcloud"], "digest-1")
        self.assertFalse((self.state / "restore/nextcloud.json").exists())
        self.assertIn(("delete", "configmap", restore.GATE, "-n", "nextcloud", "--ignore-not-found"), cluster.calls)
        (self.state / "restore/nextcloud.json").write_text(json.dumps(["secrets"]))
        restore.clear_previous_restore(cluster, self.state, ["nextcloud"], "digest-1")
        self.assertTrue((self.state / "restore/nextcloud.json").exists(), "the same export continues")
        (self.state / "restore/nextcloud.cronjobs.json").write_text(json.dumps(["nextcloud-cron"]))
        restore.clear_previous_restore(cluster, self.state, ["nextcloud"], "digest-2")
        self.assertIn(("patch", "cronjob", "nextcloud-cron", "-n", "nextcloud", "--type", "merge",
                       "-p", '{"spec":{"suspend":false}}'), cluster.calls, "an interrupted restore's CronJobs resume")

    def test_running_pods_are_held_at_the_gate(self):
        def pod(name, gate):
            return {"metadata": {"name": name, "ownerReferences": [{"kind": "ReplicaSet"}]},
                    "spec": {"volumes": [{"name": restore.GATE}] if gate else []}}
        cluster = FakeCluster()
        cluster.objects[("pods", "nextcloud", None)] = None
        rounds = iter([[pod("web-1", False), {"metadata": {"name": "job-1", "ownerReferences": [{"kind": "Job"}]},
                                              "spec": {}}],
                       [pod("web-2", True)]])
        cluster.json = lambda *args: {"items": next(rounds)}
        with unittest.mock.patch.object(restore.time, "sleep"):
            restore.hold_running_applications(cluster, ["nextcloud"])
        deleted = [c for c in cluster.calls if c[:2] == ("delete", "pod")]
        self.assertEqual(deleted, [("delete", "pod", "web-1", "-n", "nextcloud", "--wait=false")])

    def test_applications_without_data_get_the_exported_client_secret(self):
        exported = SECRETS + [secret("jitsi", "keycloak-secret", client_secret="j"),
                              secret("forgejo", "keycloak-secret", client_secret="f")]
        others = restore.client_secret_namespaces(exported, ["keycloak", "nextcloud"], lambda ns: ns != "forgejo")
        self.assertEqual(others, ["jitsi"])
        cluster = FakeCluster()
        restore.restore_client_secrets(cluster, exported, others, restart=True)
        self.assertEqual(cluster.applied[0]["metadata"]["namespace"], "jitsi")
        self.assertIn(("rollout", "restart", "deployment", "-n", "jitsi"), cluster.calls)

    def test_clients_the_export_lacks_are_named(self):
        cluster = FakeCluster()
        cluster.json = lambda *args: {"items": [{"metadata": {"namespace": "nextcloud"}},
                                                {"metadata": {"namespace": "excalidraw"}}]}
        self.assertEqual(install.unregistered_clients(cluster, SECRETS), ["excalidraw"])


if __name__ == "__main__":
    unittest.main()
