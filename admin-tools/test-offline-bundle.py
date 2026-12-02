#!/usr/bin/env python3
"""Tests for make-offline-bundle.py: the parts that decide what is bundled.

    python3 admin-tools/test-offline-bundle.py

Rendering, downloads and image copies need the network and are exercised by
running the script itself (`--list-only` renders without filling a bundle).
"""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bundle", HERE / "make-offline-bundle.py")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)

DIGEST = "sha256:" + "ab" * 32


class NormalizeImage(unittest.TestCase):
    def test_docker_hub_defaults_are_written_out(self):
        self.assertEqual(bundle.normalize_image("alpine:3.24"), "docker.io/library/alpine:3.24")
        self.assertEqual(bundle.normalize_image("rclone/rclone:1.76"), "docker.io/rclone/rclone:1.76")
        self.assertEqual(bundle.normalize_image("busybox"), "docker.io/library/busybox:latest")
        self.assertEqual(bundle.normalize_image("index.docker.io/library/redis:8"),
                         "docker.io/library/redis:8")

    def test_other_registries_are_kept(self):
        self.assertEqual(bundle.normalize_image("ghcr.io/dexidp/dex:v2.45.1"), "ghcr.io/dexidp/dex:v2.45.1")
        self.assertEqual(bundle.normalize_image("localhost:5000/x:1"), "localhost:5000/x:1")

    def test_tag_and_digest_survive(self):
        self.assertEqual(bundle.normalize_image(f"alpine:3.24@{DIGEST}"),
                         f"docker.io/library/alpine:3.24@{DIGEST}")
        self.assertEqual(bundle.normalize_image(f"quay.io/keycloak/keycloak@{DIGEST}"),
                         f"quay.io/keycloak/keycloak@{DIGEST}")

    def test_skopeo_reads_by_digest_because_it_refuses_both(self):
        self.assertEqual(bundle.source_reference(f"docker.io/library/alpine:3.24@{DIGEST}"),
                         f"docker://docker.io/library/alpine@{DIGEST}")
        self.assertEqual(bundle.source_reference("ghcr.io/a/b:1"), "docker://ghcr.io/a/b:1")


class ImagesIn(unittest.TestCase):
    def found(self, doc):
        result = set()
        bundle.images_in(doc, result)
        return result

    def test_containers_and_init_containers(self):
        doc = {"kind": "Deployment", "spec": {"template": {"spec": {
            "initContainers": [{"name": "i", "image": "busybox:1.38.0"}],
            "containers": [{"name": "c", "image": "ghcr.io/a/b:1", "imagePullPolicy": "IfNotPresent"}]}}}}
        self.assertEqual(self.found(doc), {"busybox:1.38.0", "ghcr.io/a/b:1"})

    def test_cnpg_image_name_and_image_dicts(self):
        self.assertEqual(self.found({"kind": "Cluster", "spec": {"imageName": "ghcr.io/cloudnative-pg/postgresql:16"}}),
                         {"ghcr.io/cloudnative-pg/postgresql:16"})
        self.assertEqual(self.found({"spec": {"image": {"registry": "quay.io", "repository": "k/k", "tag": "1"}}}),
                         {"quay.io/k/k:1"})

    def test_operator_defaults_in_env_and_args(self):
        doc = {"containers": [{"image": "ghcr.io/op/op:1",
                               "env": [{"name": "POSTGRES_IMAGE_NAME", "value": "ghcr.io/pg/pg:17"},
                                       {"name": "IMAGE_PULL_POLICY", "value": "Always"},
                                       {"name": "LOG_LEVEL", "value": "x/y:1"}],
                               "args": ["--prometheus-config-reloader=quay.io/p/reloader:v1", "--log=info"]}]}
        self.assertEqual(self.found(doc), {"ghcr.io/op/op:1", "ghcr.io/pg/pg:17", "quay.io/p/reloader:v1"})

    def test_templates_and_prose_are_not_images(self):
        doc = {"image": "{{ .Values.image }}", "data": {"image": "not an image"}, "metadata": {"name": "image"}}
        self.assertEqual(self.found(doc), set())

    def test_application_image_overrides(self):
        source = {"kustomize": {"images": ["old/x=ghcr.io/new/x:2", f"redis@{DIGEST}"]}}
        self.assertEqual(bundle.argo_image_overrides(source), {"ghcr.io/new/x:2", f"redis@{DIGEST}"})


class HelmCalls(unittest.TestCase):
    def test_kustomize_http_pull(self):
        args = ["pull", "--untar", "--untardir", "/tmp/charts/x", "--repo", "https://charts.example/",
                "nextcloud", "--version", "9.4.5"]
        self.assertEqual(bundle.chart_from_helm_args(args), ("https://charts.example/", "nextcloud", "9.4.5"))

    def test_kustomize_oci_pull(self):
        args = ["pull", "--untar", "--untardir", "/tmp/c", "oci://ghcr.io/immich-app/immich-charts/immich",
                "--version", "0.13.4"]
        self.assertEqual(bundle.chart_from_helm_args(args), ("oci://ghcr.io/immich-app/immich-charts", "immich", "0.13.4"))

    def test_other_calls_are_not_pulls(self):
        self.assertIsNone(bundle.chart_from_helm_args(["version", "-c", "--short"]))
        self.assertIsNone(bundle.chart_from_helm_args(["template", "x", "chart"]))

    def test_pull_reference_by_repository_kind(self):
        self.assertEqual(bundle.chart_pull_ref("https://charts.jetstack.io", "cert-manager"),
                         ["cert-manager", "--repo", "https://charts.jetstack.io"])
        self.assertEqual(bundle.chart_pull_ref("oci://ghcr.io/a", "b"), ["oci://ghcr.io/a/b"])
        self.assertEqual(bundle.chart_pull_ref("ghcr.io/a", "b"), ["oci://ghcr.io/a/b"])


class Overlay(unittest.TestCase):
    def test_repo_urls_compare_across_spellings(self):
        for url in ("git@github.com:stephan271/smallworlds.git", "https://github.com/stephan271/smallworlds",
                    "https://github.com/Stephan271/smallworlds.git/", "ssh://git@github.com/stephan271/smallworlds.git"):
            self.assertEqual(bundle.normalize_repo_url(url), "github.com/stephan271/smallworlds", url)

    def app(self, repo, revision):
        return {"kind": "Application", "metadata": {"name": "a"},
                "spec": {"source": {"repoURL": repo, "targetRevision": revision, "path": "p"}}}

    def test_base_ref_from_pinned_applications(self):
        apps = [self.app(bundle.BASE_REPO_URL, "abc123"), self.app("https://github.com/x/overlay.git", "HEAD"),
                {"kind": "Application", "metadata": {"name": "h"},
                 "spec": {"source": {"repoURL": "https://charts.jetstack.io", "chart": "c", "targetRevision": "v1"}}}]
        self.assertEqual(bundle.base_ref_of(apps, Path("/nonexistent")), "abc123")

    def test_base_ref_from_root_kustomization(self):
        with tempfile.TemporaryDirectory() as tree:
            Path(tree, "kustomization.yaml").write_text(
                "resources:\n  - https://github.com/stephan271/smallworlds.git/infrastructure/kubernetes?ref=v2.0.0\n")
            self.assertEqual(bundle.base_ref_of([self.app(bundle.BASE_REPO_URL, "HEAD")], Path(tree)), "v2.0.0")

    def test_pins_file(self):
        pins = bundle.parse_pins((HERE.parent / "infrastructure/bootstrap-pins.env").read_text())
        for key in ("K3S_VERSION", "K3S_INSTALLER_URL", "K3S_INSTALLER_SHA256",
                    "ARGOCD_VERSION", "ARGOCD_MANIFEST_URL", "ARGOCD_MANIFEST_SHA256"):
            self.assertIn(key, pins)
        self.assertEqual(bundle.k3s_files("amd64"), ("k3s", "k3s-airgap-images-amd64.tar.zst", "sha256sum-amd64.txt"))
        self.assertEqual(bundle.k3s_files("arm64")[0], "k3s-arm64")


class PushScript(unittest.TestCase):
    """push-images.sh maps every reference to <registry>/<upstream registry>/<path>."""

    def test_destinations(self):
        with tempfile.TemporaryDirectory() as out:
            out = Path(out)
            (out / "images").mkdir()
            (out / "images/images.txt").write_text(
                f"docker.io/library/alpine:3.24@{DIGEST}\nghcr.io/a/b:1\n")
            bin_dir = out / "bin"
            bin_dir.mkdir()
            (bin_dir / "skopeo").write_text('#!/bin/sh\nfor a; do last2=$prev; prev=$a; done\n'
                                            'echo "COPY $last2 -> $prev" >&2\n')
            (bin_dir / "skopeo").chmod(0o755)
            script = out / "push-images.sh"
            script.write_text(bundle.PUSH_IMAGES)
            script.chmod(0o755)
            result = subprocess.run([str(script), "10.0.0.5:5000"], capture_output=True, text=True,
                                    env={"PATH": f"{bin_dir}:/usr/bin:/bin"})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f"-> docker://10.0.0.5:5000/docker.io/library/alpine@{DIGEST}", result.stderr)
            self.assertIn("-> docker://10.0.0.5:5000/ghcr.io/a/b:1", result.stderr)
            self.assertIn(f"COPY oci:{out}/images/oci:docker.io/library/alpine:3.24@{DIGEST}", result.stderr)
            self.assertIn('  "ghcr.io":\n    endpoint:\n      - "http://10.0.0.5:5000"\n'
                          '    rewrite:\n      "^(.*)$": "ghcr.io/$1"', result.stdout)


if __name__ == "__main__":
    unittest.main()
