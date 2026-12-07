#!/usr/bin/env python3
"""Tests for export-community-data.py: what it finds, what it leaves out, and
that a quiet period is always undone.

    python3 admin-tools/test-export-community-data.py

Against a real cluster the tool was proven on K3s v1.36.5 with CNPG 1.30
(2026-12-02): a dump restored with every row, volumes kept numeric owners, the
bucket mirrored through a port-forward, secrets decrypted, and after `kill -9`
in the quiet period `--resume-apps` started everything again.
"""
import base64
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("export", HERE / "export-community-data.py")
export = importlib.util.module_from_spec(spec)
sys.modules["export"] = export  # dataclasses look their module up while it loads
spec.loader.exec_module(export)


def secret(namespace, name, **values):
    return {"metadata": {"namespace": namespace, "name": name}, "type": "Opaque",
            "data": {k: base64.b64encode(v.encode()).decode() for k, v in values.items()}}


def claim(namespace, name, phase="Bound", labels=None):
    return {"metadata": {"namespace": namespace, "name": name, "labels": labels or {}},
            "spec": {"resources": {"requests": {"storage": "1Gi"}}}, "status": {"phase": phase}}


def app(name, namespace, repo="https://github.com/me/overlay.git", revision="HEAD", automated=True):
    policy = {"automated": {"prune": True, "selfHeal": True}} if automated else {}
    return {"metadata": {"name": name}, "spec": {"source": {"repoURL": repo, "targetRevision": revision},
                                                 "destination": {"namespace": namespace}, "syncPolicy": policy}}


class Buckets(unittest.TestCase):
    INHOUSE = "http://garage.garage-system.svc.cluster.local:3900"

    def test_application_buckets_are_kept_and_recovery_points_left_out(self):
        secrets = [
            secret("nextcloud", "garage-secret", bucket="nextcloud", endpointURL=self.INHOUSE, region="garage",
                   accessKeyId="ak", secretAccessKey="sk"),
            secret("immich", "garage-secret", bucket="sw-x-immich", endpointURL="https://s3.example", region="eu"),
            secret("keycloak", "garage-secret", bucket="postgres-backups-keycloak", endpointURL=self.INHOUSE),
            secret("pod-gateway", "garage-secret", bucket="pod-gateway",
                   endpointURL="http://garage-backup.garage-backup-system.svc.cluster.local:3900"),
            secret("nextcloud", "garage-secret-backup", bucket="nextcloud", endpointURL=self.INHOUSE),
            secret("nextcloud", "garage-secret-cnpg", bucket="postgres-backups", endpointURL=self.INHOUSE),
            secret("forgejo", "garage-secret", endpointURL=self.INHOUSE),  # not described yet
        ]
        found = export.buckets_in(secrets)
        self.assertEqual([(b.namespace, b.bucket) for b in found], [("immich", "sw-x-immich"), ("nextcloud", "nextcloud")])
        nextcloud = found[1]
        self.assertEqual((nextcloud.access_key, nextcloud.secret_key, nextcloud.region), ("ak", "sk", "garage"))
        self.assertNotIn("sk", repr(nextcloud))  # keys stay out of logs

    def test_in_house_endpoints_go_through_a_port_forward(self):
        self.assertEqual(export.cluster_service(self.INHOUSE), ("garage", "garage-system", 3900))
        self.assertEqual(export.cluster_service("http://garage.garage-system.svc"), ("garage", "garage-system", 80))
        self.assertIsNone(export.cluster_service("https://s3.fra.databucket.eu"))

    def test_rclone_gets_its_remote_from_the_environment(self):
        bucket = export.Bucket("n", "garage-secret", "b", "e", "garage", "ak", "sk")
        env = export.rclone_env(bucket, "http://127.0.0.1:9")
        self.assertEqual((env["RCLONE_CONFIG_SRC_ACCESS_KEY_ID"], env["RCLONE_CONFIG_SRC_ENDPOINT"],
                          env["RCLONE_CONFIG_SRC_FORCE_PATH_STYLE"]), ("ak", "http://127.0.0.1:9", "true"))


class VolumesSecretsWriters(unittest.TestCase):
    def test_volumes(self):
        claims = [claim("nextcloud", "nextcloud-nextcloud"), claim("headscale", "headscale-data"),
                  claim("nextcloud", "database-1", labels={"cnpg.io/cluster": "database"}),
                  claim("monitoring", "prometheus-db"), claim("garage-system", "garage-data"),
                  claim("join", "join-data", phase="Pending")]
        self.assertEqual([(v.namespace, v.claim) for v in export.volumes_in(claims)],
                         [("headscale", "headscale-data"), ("nextcloud", "nextcloud-nextcloud")])

    def test_only_the_secrets_restored_data_needs(self):
        databases = [export.Database("nextcloud", "database", "database-1", "img")]
        secrets = [secret("keycloak", "keycloak-admin-creds", **{"admin-password": "p"}),
                   secret("nextcloud", "keycloak-secret", clientId="nextcloud"),
                   secret("nextcloud", "database-app", password="x"),
                   secret("nextcloud", "database-superuser", password="y"),
                   secret("forgejo", "database-app", password="z"),  # no cluster there
                   secret("nextcloud", "garage-secret", bucket="nextcloud")]
        kept = [f"{s['metadata']['namespace']}/{s['metadata']['name']}" for s in export.secrets_in(secrets, databases)]
        self.assertEqual(kept, ["keycloak/keycloak-admin-creds", "nextcloud/database-app", "nextcloud/keycloak-secret"])

    def test_writers_spare_storage_operators_and_the_operators_network(self):
        def workload(namespace, name, replicas=1):
            return {"metadata": {"namespace": namespace, "name": name}, "spec": {"replicas": replicas}}
        deployments = [workload("nextcloud", "nextcloud"), workload("nextcloud", "redis", 0),
                       workload("headscale", "headscale"), workload("headscale", "private-gateway"),
                       workload("member-network", "member-gateway"), workload("garage-system", "garage"),
                       workload("dashboard", "homepage")]
        statefulsets = [workload("keycloak", "keycloak-keycloakx")]
        namespaces = {"nextcloud", "headscale", "member-network", "garage-system", "keycloak"}
        found = export.writers_in(deployments, statefulsets, namespaces)
        self.assertEqual([(w.kind, w.namespace, w.name) for w in found],
                         [("statefulset", "keycloak", "keycloak-keycloakx"), ("deployment", "nextcloud", "nextcloud")])


class Facts(unittest.TestCase):
    SHA = "0f818c22e9b175057297dc58aaa4819c17eb65b4"

    def test_domain_commits_and_images(self):
        applications = [app("smallworlds-root", "argocd", revision="1" * 40),
                        app("velero", "velero", "https://github.com/stephan271/smallworlds.git", self.SHA),
                        app("garage", "garage-system", "https://github.com/Stephan271/smallworlds", self.SHA),
                        app("nextcloud", "nextcloud")]
        ingresses = [{"spec": {"rules": [{"host": "cloud.example.org"}]}},
                     {"spec": {"rules": [{"host": "identity.example.org"}]}}]
        pods = [{"spec": {"containers": [{"image": "b:1"}], "initContainers": [{"image": "a:1"}]}}]
        facts = export.facts_in(applications, ingresses, pods)
        self.assertEqual((facts["domain"], facts["overlay"]["commit"], facts["base_commit"], facts["images"]),
                         ("example.org", "1" * 40, self.SHA, ["a:1", "b:1"]))

    def test_an_unpinned_or_mixed_base_is_not_guessed(self):
        mixed = [app("a", "a", "https://github.com/stephan271/smallworlds.git", self.SHA),
                 app("b", "b", "https://github.com/stephan271/smallworlds.git", "HEAD")]
        self.assertEqual(export.facts_in(mixed, [], [])["base_commit"], self.SHA)
        two = [app("a", "a", "https://github.com/stephan271/smallworlds.git", self.SHA),
               app("b", "b", "https://github.com/stephan271/smallworlds.git", "2" * 40)]
        self.assertEqual(export.facts_in(two, [], [])["base_commit"], "")

    def test_the_base_by_either_address(self):
        """The base moves to the organisation smallworlds-project (lib/base_repo.py):
        a cluster in the middle of the move names it both ways, still one commit."""
        both = [app("a", "a", "https://github.com/stephan271/smallworlds.git", self.SHA),
                app("b", "b", "https://github.com/smallworlds-project/smallworlds.git", self.SHA),
                app("c", "c", "https://github.com/stephan271/smallworlds-fork.git", "3" * 40)]
        self.assertEqual(export.facts_in(both, [], [])["base_commit"], self.SHA)

    def test_the_root_is_paused_first_with_every_application_of_a_stopped_namespace(self):
        applications = [app("nextcloud", "nextcloud"), app("velero", "velero"), app("smallworlds-root", "argocd"),
                        app("join", "join", automated=False)]
        paused = export.applications_to_pause(applications, {"nextcloud", "join"})
        self.assertEqual([a["metadata"]["name"] for a in paused], ["smallworlds-root", "nextcloud"])


class Helpers(unittest.TestCase):
    def test_helper_pods_mount_read_only_and_are_labelled(self):
        pod = export.helper_pod(export.Volume("nextcloud", "nextcloud-nextcloud", "8Gi"), "img")
        spec = pod["spec"]
        self.assertTrue(spec["volumes"][0]["persistentVolumeClaim"]["readOnly"])
        self.assertTrue(spec["containers"][0]["volumeMounts"][0]["readOnly"])
        self.assertEqual(pod["metadata"]["labels"]["app.kubernetes.io/managed-by"], "smallworlds-export")
        self.assertIn("alpine/k8s", export.helper_image())


class FakeKube:
    """Records commands; `fail` makes the matching command fail once."""

    def __init__(self, fail: str = ""):
        self.calls, self.fail = [], fail

    def run(self, *args, input_text=None, check=True, timeout=120):
        self.calls.append(" ".join(args))
        failed = bool(self.fail) and self.fail in " ".join(args)
        if failed:
            self.fail = ""
            if check:
                raise export.ExportError("injected")
        return type("Result", (), {"returncode": 1 if failed else 0, "stdout": "", "stderr": "injected" if failed else ""})()

    def json(self, *args):
        self.calls.append(" ".join(args))
        return {"status": {}}


class QuietPeriods(unittest.TestCase):
    def inventory(self):
        return export.Inventory(
            databases=[export.Database("nextcloud", "database", "database-1", "img")], buckets=[], volumes=[],
            secrets=[], applications=[app("nextcloud", "nextcloud"), app("smallworlds-root", "argocd")],
            writers=[export.Writer("deployment", "nextcloud", "nextcloud", 2)],
            cronjobs=[("nextcloud", "nextcloud-cron")], facts={})

    def test_start_then_end_restores_everything_and_removes_the_state(self):
        with tempfile.TemporaryDirectory() as out:
            kube = FakeKube()
            quiet = export.QuietPeriod(kube, Path(out))
            quiet.start(self.inventory())
            state = json.loads((Path(out) / "quiet-period.json").read_text())
            self.assertEqual([a["name"] for a in state["applications"]], ["smallworlds-root", "nextcloud"])
            self.assertIn("scale deployment nextcloud -n nextcloud --replicas=0", kube.calls)
            kube.calls.clear()
            quiet.end()
            self.assertEqual(kube.calls[0], "scale deployment nextcloud -n nextcloud --replicas=2")
            self.assertIn('patch cronjob nextcloud-cron -n nextcloud -p {"spec":{"suspend":false}}', kube.calls)
            self.assertTrue(kube.calls[-1].startswith("patch application smallworlds-root"))  # root last
            self.assertFalse((Path(out) / "quiet-period.json").exists())
            quiet.end()  # repeating is harmless

    def test_a_failed_start_still_leaves_what_end_needs(self):
        with tempfile.TemporaryDirectory() as out:
            kube = FakeKube(fail="scale deployment")
            quiet = export.QuietPeriod(kube, Path(out))
            with self.assertRaises(export.ExportError):
                quiet.start(self.inventory())
            self.assertTrue((Path(out) / "quiet-period.json").exists())
            quiet.end()
            self.assertFalse((Path(out) / "quiet-period.json").exists())

    def test_a_failure_while_ending_keeps_the_state_for_resume_apps(self):
        with tempfile.TemporaryDirectory() as out:
            quiet = export.QuietPeriod(FakeKube(), Path(out))
            quiet.start(self.inventory())
            quiet.kube = FakeKube(fail="scale deployment")
            with self.assertRaises(export.ExportError):
                quiet.end()
            self.assertTrue((Path(out) / "quiet-period.json").exists())

    def test_a_quiet_period_left_open_blocks_the_next_start(self):
        with tempfile.TemporaryDirectory() as out:
            (Path(out) / "quiet-period.json").write_text("{}")
            with self.assertRaises(export.ExportError):
                export.QuietPeriod(FakeKube(), Path(out)).start(self.inventory())


if __name__ == "__main__":
    unittest.main()
