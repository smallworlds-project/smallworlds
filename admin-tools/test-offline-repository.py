#!/usr/bin/env python3
"""Tests for generate_offline_repository.py.

    python3 admin-tools/test-offline-repository.py

The end-to-end test builds a repository from a small bundle made of this
checkout (its own commit as `offline-base`, no charts): prepare-community-repo.sh
runs for real, offline-style. Rendering everything without network needs
kubectl, helm and unprivileged network namespaces (`--check`), which CI runners
do not allow; it was run against the full bundle on 2026-12-02 (root and 20
Applications, none failed).
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("offline_repo", HERE / "generate_offline_repository.py")
repo = importlib.util.module_from_spec(spec)
sys.modules["offline_repo"] = repo
spec.loader.exec_module(repo)

GIT = repo.GIT_URL


class Rewriting(unittest.TestCase):
    def test_github_references_become_paths_under_base(self):
        text = ("resources:\n"
                "  - https://github.com/stephan271/smallworlds.git/infrastructure/kubernetes?ref=0f818c2\n"
                "  - https://raw.githubusercontent.com/stephan271/smallworlds/0f818c2/infrastructure/kubernetes/apps/immich.yaml\n")
        self.assertEqual(repo.rewrite_references(text, ""),
                         "resources:\n  - base/infrastructure/kubernetes\n"
                         "  - base/infrastructure/kubernetes/apps/immich.yaml\n")
        tenant = "  - https://github.com/stephan271/smallworlds.git/infrastructure/kubernetes/tenants/gallery?ref=v2.0.0\n"
        self.assertEqual(repo.rewrite_references(tenant, "immich"),
                         "  - ../base/infrastructure/kubernetes/tenants/gallery\n")
        component = ("  - https://github.com/stephan271/smallworlds.git/infrastructure/kubernetes/components/"
                     "member-network/gallery?ref=478c638\n")
        self.assertEqual(repo.rewrite_references(component, "immich"),
                         "  - ../base/infrastructure/kubernetes/components/member-network/gallery\n")

    def test_the_base_is_recognised_by_either_address(self):
        """The base moves to the organisation smallworlds-project (lib/base_repo.py)."""
        text = ("resources:\n"
                "  - https://github.com/smallworlds-project/smallworlds.git/infrastructure/kubernetes?ref=0f818c2\n"
                "  - https://raw.githubusercontent.com/smallworlds-project/smallworlds/0f818c2/infrastructure/kubernetes/apps/immich.yaml\n"
                "  - https://github.com/stephan271/smallworlds.git/infrastructure/kubernetes/apps?ref=0f818c2\n")
        self.assertEqual(repo.rewrite_references(text, ""),
                         "resources:\n  - base/infrastructure/kubernetes\n"
                         "  - base/infrastructure/kubernetes/apps/immich.yaml\n"
                         "  - base/infrastructure/kubernetes/apps\n")
        other = "  - https://github.com/stephan271/smallworlds-fork.git/infrastructure/kubernetes?ref=v1.0.0\n"
        self.assertEqual(repo.rewrite_references(other, ""), other, "a lookalike is not the base")

    def test_other_urls_are_left_for_the_remaining_check(self):
        text = "  - https://github.com/cloudnative-pg/plugin-barman-cloud/releases/download/v0.14.0/manifest.yaml\n"
        self.assertEqual(repo.rewrite_references(text, ""), text)
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "x").mkdir()
            (work / "x/kustomization.yaml").write_text("resources:\n" + text)
            (work / "base/t/charts/c").mkdir(parents=True)
            (work / "base/t/charts/c/kustomization.yaml").write_text("resources:\n - https://ignored\n")
            self.assertEqual(len(repo.remaining_remote_references(work)), 1)


class OfflineEdits(unittest.TestCase):
    def test_both_headscales_run_their_own_relay(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for relative, _, _ in repo.OFFLINE_EDITS:
                (base / relative).parent.mkdir(parents=True, exist_ok=True)
                (base / relative).write_text((HERE.parent / relative).read_text())
            repo.apply_offline_edits(base)
            for relative, _, _ in repo.OFFLINE_EDITS:
                text = (base / relative).read_text()
                self.assertNotIn("controlplane.tailscale.com", text)
                self.assertIn("    derp:\n      server:\n        enabled: true\n", text)
                self.assertIn("      urls: []\n", text)
            # a base that changed shape stops the build
            with self.assertRaises(repo.OfflineError):
                repo.apply_offline_edits(base)


class Extras(unittest.TestCase):
    IMAGES = ("reference\tarchive\tdigest\tused_by\n"
              "docker.io/library/nextcloud:35.0.3-apache\tnc.tar\tsha256:aa\tnextcloud\n"
              "docker.io/library/redis:8\tredis.tar\tsha256:bb\tnextcloud\n")

    def bundle_and_base(self, tmp: Path, images: str) -> tuple[Path, Path]:
        bundle, base = tmp / "bundle", tmp / "base"
        (bundle / "images").mkdir(parents=True)
        (bundle / "images/images.tsv").write_text(images)
        for tenant in ("nextcloud", "immich"):
            relative = f"infrastructure/kubernetes/tenants/{tenant}/kustomization.yaml"
            (base / relative).parent.mkdir(parents=True)
            (base / relative).write_text((HERE.parent / relative).read_text())
        return bundle, base

    def test_nextcloud_apps_and_gallery_models_come_from_the_node(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, base = self.bundle_and_base(Path(tmp), self.IMAGES)
            for _ in range(2):  # a second build replaces the block
                repo.apply_extras_patches(base, bundle)
            tenants = base / "infrastructure/kubernetes/tenants"
            nextcloud = (tenants / "nextcloud/kustomization.yaml").read_text()
            self.assertEqual(nextcloud.count(repo.MARK_BEGIN), 1)
            self.assertIn("image: docker.io/library/nextcloud:35.0.3-apache\n", nextcloud)
            self.assertIn(f"path: {repo.EXTRAS_DIR}/nextcloud-apps\n", nextcloud)
            self.assertIn('[ -d "/var/www/html/custom_apps/$name" ] && continue', nextcloud)
            immich = (tenants / "immich/kustomization.yaml").read_text()
            self.assertEqual(immich.count(repo.MARK_BEGIN), 1)
            self.assertIn("emptyDir: null\n", immich)
            self.assertIn(f"path: {repo.EXTRAS_DIR}/ml-cache\n", immich)

    def test_the_nextcloud_image_must_be_unambiguous(self):
        for images in (self.IMAGES.replace("library/nextcloud", "library/other"),
                       self.IMAGES + "docker.io/library/nextcloud:36.0.0-apache\tn2.tar\tsha256:cc\tnextcloud\n"):
            with tempfile.TemporaryDirectory() as tmp:
                bundle, base = self.bundle_and_base(Path(tmp), images)
                with self.assertRaises(repo.OfflineError):
                    repo.apply_extras_patches(base, bundle)

    def test_the_installer_fills_the_directory_the_patches_name(self):
        source = (HERE / "offline_install.py").read_text()
        self.assertIn('place_extras(args.bundle, STATE / "extras")', source)
        self.assertIn('STATE = Path("/var/lib/smallworlds-offline")', source)
        self.assertEqual(repo.EXTRAS_DIR, "/var/lib/smallworlds-offline/extras")


class Applications(unittest.TestCase):
    APPS = [
        {"name": "nextcloud", "covered": True,
         "sources": [{"repoURL": "https://github.com/stephan271/smallworlds.git", "targetRevision": "HEAD",
                      "path": "infrastructure/kubernetes/tenants/nextcloud"}]},
        {"name": "velero", "covered": True,
         "sources": [{"repoURL": "https://github.com/stephan271/smallworlds.git", "targetRevision": "HEAD",
                      "path": "infrastructure/kubernetes/tenants/velero"}]},
        {"name": "traefik", "covered": True,
         "sources": [{"repoURL": "https://helm.traefik.io/traefik", "targetRevision": "43.0.0", "chart": "traefik",
                      "helm": {"values": "x: 1\n"}}]},
        {"name": "collabora", "covered": False,
         "sources": [{"repoURL": "https://github.com/stephan271/smallworlds.git", "path": "p"}]},
    ]

    def test_routed_applications_are_read_from_the_root(self):
        root = ("patches:\n  - target:\n      group: argoproj.io\n      kind: Application\n      name: nextcloud\n"
                f"    patch: |-\n      - op: replace\n        path: /spec/source/repoURL\n        value: {GIT}\n"
                "  - target:\n      group: argoproj.io\n      kind: Application\n      name: join\n"
                "    patch: |-\n      - op: replace\n        path: /spec/source/targetRevision\n        value: HEAD\n")
        self.assertEqual(repo.routed_applications(root, GIT), {"nextcloud"})

    def test_every_other_covered_application_is_pointed_at_the_git_server(self):
        patches = {p["name"]: p["ops"] for p in repo.application_patches(self.APPS, {"nextcloud"}, GIT)}
        self.assertEqual(set(patches), {"velero", "traefik"})
        self.assertIn({"op": "replace", "path": "/spec/source/path",
                       "value": "base/infrastructure/kubernetes/tenants/velero"}, patches["velero"])
        self.assertIn({"op": "remove", "path": "/spec/source/chart"}, patches["traefik"])
        self.assertIn({"op": "add", "path": "/spec/source/path", "value": "charts/traefik-43.0.0/traefik"},
                      patches["traefik"])
        for ops in patches.values():
            self.assertIn({"op": "replace", "path": "/spec/source/repoURL", "value": GIT}, ops)

    def test_an_application_on_the_new_address_is_the_base_too(self):
        apps = [{**app, "sources": [{**source, "repoURL": source["repoURL"].replace(
                    "stephan271/smallworlds", "smallworlds-project/smallworlds")} for source in app["sources"]]}
                for app in self.APPS]
        patches = {p["name"]: p["ops"] for p in repo.application_patches(apps, {"nextcloud"}, GIT)}
        self.assertIn({"op": "replace", "path": "/spec/source/path",
                       "value": "base/infrastructure/kubernetes/tenants/velero"}, patches["velero"])

    def test_the_block_is_added_once_and_replaced_after(self):
        block = repo.patch_block(repo.application_patches(self.APPS, set(), GIT))
        text = "resources:\n  - base/x\n\npatches:\n  - target:\n      name: a\n"
        once = repo.with_patch_block(text, block)
        self.assertEqual(once.count(repo.MARK_BEGIN), 1)
        self.assertTrue(once.startswith("resources:\n  - base/x\n\npatches:\n" + repo.MARK_BEGIN))
        self.assertEqual(repo.with_patch_block(once, block), once)
        self.assertIn("patches:\n" + repo.MARK_BEGIN, repo.with_patch_block("resources: []\n", block))


class Answers(unittest.TestCase):
    def test_office_and_photos_follow_the_selection(self):
        answers = repo.choices(["nextcloud", "immich", "euro-office"], "gallery")
        self.assertEqual(answers["office"], "euro-office")
        self.assertEqual((answers["stored"]["STORED_APP_euro_office"], answers["stored"]["STORED_APP_collabora"],
                          answers["stored"]["STORED_APP_pod_gateway"]), ("y", "n", "n"))
        with self.assertRaises(repo.OfflineError):
            repo.choices(["collabora", "euro-office"], "gallery")
        with self.assertRaises(repo.OfflineError):
            repo.choices(["not-an-app"], "gallery")

    def test_every_question_has_a_stored_answer(self):
        stored = repo.stored_answers(Path("/w"), "example.org", "abc", GIT, {"STORED_APP_jitsi": "y"})
        script = (HERE / "prepare-community-repo.sh").read_text()
        for key in stored:
            if not key.startswith("STORED_APP_"):  # those names are built from the app name
                self.assertIn(key, script, f"{key} is not read by prepare-community-repo.sh")
        self.assertEqual((stored["STORED_PUSH_CHOICE"], stored["STORED_CREATE_REPO"], stored["STORED_OBJECT_STORAGE"],
                          stored["STORED_MEMBER_NETWORK"]), ("n", "n", "garage", "off"))


class EndToEnd(unittest.TestCase):
    """A repository from a bundle made of this checkout's own commit."""

    def test_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bundle = tmp / "bundle"
            (bundle / "git").mkdir(parents=True)
            # this checkout's commit, as the branch a bundle names offline-base
            clone = tmp / "clone"
            subprocess.run(["git", "clone", "-q", str(HERE.parent), str(clone)], check=True)
            subprocess.run(["git", "-C", str(clone), "checkout", "-q", "-B", "offline-base"], check=True)
            subprocess.run(["git", "-C", str(clone), "bundle", "create", str(bundle / "git/smallworlds.bundle"),
                            "offline-base"], check=True, capture_output=True)
            # the one file a kustomization names by URL, as the real bundle carries it
            url = "https://github.com/cloudnative-pg/plugin-barman-cloud/releases/download/v0.14.0/manifest.yaml"
            (bundle / "remote").mkdir()
            (bundle / "remote/manifest.yaml").write_text("apiVersion: v1\nkind: ConfigMap\nmetadata: {name: x}\n")
            (bundle / "remote/remote.tsv").write_text(
                f"url\tfile\tused_by\n{url}\tmanifest.yaml\tinfrastructure/kubernetes/tenants/cnpg-barman-plugin\n")
            # one chart a base kustomization uses, as the real bundle carries Velero's
            (bundle / "charts").mkdir()
            source = tmp / "chart-source/velero"
            source.mkdir(parents=True)
            (source / "Chart.yaml").write_text("apiVersion: v2\nname: velero\nversion: 1.0.0\n")
            subprocess.run(["tar", "-czf", str(bundle / "charts/velero-1.0.0.tgz"), "-C", str(source.parent), "velero"],
                           check=True)
            (bundle / "charts/charts.tsv").write_text(
                "repo\tchart\tversion\tfile\tused_by\n"
                "https://example.invalid\tvelero\t1.0.0\tvelero-1.0.0.tgz\tinfrastructure/kubernetes/tenants/velero\n")
            (bundle / "applications.json").write_text(json.dumps(Applications.APPS))
            (bundle / "images").mkdir()
            (bundle / "images/images.tsv").write_text(Extras.IMAGES)
            work = tmp / "repo"
            head = repo.build(bundle, work, "example.org", ["nextcloud", "jitsi"], "gallery", GIT)
            self.assertRegex(head, r"^[0-9a-f]{40}$")
            root = (work / "kustomization.yaml").read_text()
            self.assertIn("  - base/infrastructure/kubernetes\n", root)
            self.assertIn(repo.MARK_BEGIN, root)
            self.assertIn("../base/infrastructure/kubernetes/tenants/nextcloud",
                          (work / "nextcloud/kustomization.yaml").read_text())
            self.assertNotIn("github.com/stephan271", root)
            self.assertEqual(repo.remaining_remote_references(work), [])
            # Argo CD reads the commit, not this tree: a chart placed under base/
            # must be in it although the base's .gitignore lists charts/.
            committed = subprocess.run(["git", "-C", str(work), "ls-tree", "-r", "--name-only", "HEAD"],
                                       capture_output=True, text=True, check=True).stdout.splitlines()
            self.assertIn("base/infrastructure/kubernetes/tenants/velero/charts/velero-1.0.0/velero/Chart.yaml",
                          committed)
            ignored = subprocess.run(["git", "-C", str(work), "status", "--porcelain", "--ignored"],
                                     capture_output=True, text=True, check=True).stdout
            self.assertEqual(ignored, "", "files in the tree that the commit leaves out")
            self.assertIn(repo.MARK_BEGIN,
                          (work / "base/infrastructure/kubernetes/tenants/nextcloud/kustomization.yaml").read_text())
            self.assertIn("- manifest.yaml",
                          (work / "base/infrastructure/kubernetes/tenants/cnpg-barman-plugin/kustomization.yaml").read_text())


if __name__ == "__main__":
    unittest.main()
