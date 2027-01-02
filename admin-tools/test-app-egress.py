#!/usr/bin/env python3
"""bases/app-egress limits the applications it is meant for, and nothing else.

Run: python3 admin-tools/test-app-egress.py

The tenants are rendered, because the labels the policy selects come from their
charts: a chart that renames one would leave the application unlimited without
any error. That the rules themselves do what they say is proven in a real K3s by
bases/app-egress/tests/live.sh.
"""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is needed: pip install PyYAML")

KUBERNETES = Path(__file__).resolve().parent.parent / "infrastructure" / "kubernetes"
TENANTS = KUBERNETES / "tenants"
# tenant -> (tenant whose policy covers it, the workloads that must be limited)
LIMITED = {
    "nextcloud": ("nextcloud", {"nextcloud"}),
    "euro-office": ("nextcloud", {"euro-office"}),
    "collabora": ("nextcloud", {"collabora"}),
    "immich": ("immich", {"immich-server", "immich-machine-learning"}),
    "gallery": ("gallery", {"immich-server", "immich-machine-learning"}),
    "jitsi": ("jitsi", {"jitsi-jitsi-meet-web", "jitsi-jitsi-meet-prosody",
                        "jitsi-jitsi-meet-jicofo", "jitsi-jitsi-meet-jvb-0"}),
}
WORKLOADS = ("Deployment", "StatefulSet", "DaemonSet", "Job", "CronJob")
_rendered = {}


def render(tenant):
    if tenant not in _rendered:
        out = subprocess.run(["kubectl", "kustomize", "--enable-helm", str(TENANTS / tenant)],
                             text=True, capture_output=True)
        if out.returncode:
            raise AssertionError(f"{tenant} does not render: {out.stderr[-500:]}")
        _rendered[tenant] = [doc for doc in yaml.safe_load_all(out.stdout) if doc]
    return _rendered[tenant]


def destination(tenant):
    """Where Argo CD puts what names no namespace. Newer kustomize versions leave
    it out of everything a chart renders. Gallery is Immich's Application."""
    app = "immich" if tenant == "gallery" else tenant
    return yaml.safe_load((KUBERNETES / "apps" / f"{app}.yaml").read_text())["spec"]["destination"]["namespace"]


def selected(policy, labels):
    selector = policy["spec"]["podSelector"]
    return all(labels.get(key) == value for key, value in selector.get("matchLabels", {}).items()) and all(
        labels.get(e["key"]) in e["values"] for e in selector.get("matchExpressions", []))


def template(workload):
    spec = workload["spec"]
    return (spec["jobTemplate"]["spec"] if workload["kind"] == "CronJob" else spec)["template"]


def limited_by(policy, docs):
    return {d["metadata"]["name"] for d in docs if d["kind"] in WORKLOADS
            and selected(policy, (template(d).get("metadata") or {}).get("labels") or {})}


@unittest.skipUnless(shutil.which("kubectl") and shutil.which("helm"), "needs kubectl and helm")
class AppEgress(unittest.TestCase):
    def policy(self, tenant, name="app-egress"):
        found = [d for d in render(tenant) if d["kind"] == "NetworkPolicy" and d["metadata"]["name"] == name]
        self.assertEqual(len(found), 1, f"{tenant}: one NetworkPolicy {name}")
        return found[0]

    def test_exactly_the_applications_are_limited(self):
        """Databases and jobs need the Kubernetes API: a limited one would hang."""
        for tenant, (owner, expected) in LIMITED.items():
            with self.subTest(tenant):
                self.assertEqual(limited_by(self.policy(owner), render(tenant)), expected)

    def test_same_namespace(self):
        for tenant, (owner, _) in LIMITED.items():
            namespace = self.policy(owner)["metadata"]["namespace"]
            self.assertEqual({d["metadata"].get("namespace") or destination(tenant)
                              for d in render(tenant) if d["kind"] == "Deployment"}, {namespace}, tenant)

    def test_the_video_bridge_alone_gets_more(self):
        media = self.policy("jitsi", "jvb-media-egress")
        self.assertEqual(limited_by(media, render("jitsi")), {"jitsi-jitsi-meet-jvb-0"})

    def test_no_limited_application_holds_a_kubernetes_token(self):
        for tenant, (_, names) in LIMITED.items():
            for doc in render(tenant):
                if doc["kind"] in WORKLOADS and doc["metadata"]["name"] in names:
                    self.assertIs(template(doc)["spec"].get("automountServiceAccountToken"), False,
                                  f"{tenant}: {doc['metadata']['name']}")


if __name__ == "__main__":
    unittest.main()
