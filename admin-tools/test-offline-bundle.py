#!/usr/bin/env python3
"""Tests for make-offline-bundle.py: the parts that decide what is bundled and how.

    python3 admin-tools/test-offline-bundle.py

Rendering, downloads and image copies need the network and are exercised by
running the script itself (`--list-only` renders without writing a bundle).
Tests that read YAML are skipped where PyYAML is not installed.
"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bundle", HERE / "make-offline-bundle.py")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)

DIGEST = "sha256:" + "ab" * 32
needs_yaml = unittest.skipIf(bundle.yaml is None, "PyYAML is not installed")


class References(unittest.TestCase):
    def test_docker_hub_defaults_are_written_out(self):
        self.assertEqual(bundle.normalize_image("alpine:3.24"), "docker.io/library/alpine:3.24")
        self.assertEqual(bundle.normalize_image("rclone/rclone:1.76"), "docker.io/rclone/rclone:1.76")
        self.assertEqual(bundle.normalize_image("busybox"), "docker.io/library/busybox:latest")
        self.assertEqual(bundle.normalize_image("index.docker.io/library/redis:8"), "docker.io/library/redis:8")

    def test_other_registries_and_digests_are_kept(self):
        self.assertEqual(bundle.normalize_image("ghcr.io/dexidp/dex:v2.45.1"), "ghcr.io/dexidp/dex:v2.45.1")
        self.assertEqual(bundle.normalize_image(f"alpine:3.24@{DIGEST}"), f"docker.io/library/alpine:3.24@{DIGEST}")
        self.assertEqual(bundle.normalize_image(f"quay.io/keycloak/keycloak@{DIGEST}"),
                         f"quay.io/keycloak/keycloak@{DIGEST}")

    def test_split_and_names(self):
        self.assertEqual(bundle.split_reference(f"docker.io/library/alpine:3.24@{DIGEST}"),
                         ("docker.io/library/alpine", "3.24", DIGEST))
        self.assertEqual(bundle.split_reference("localhost:5000/x/y:2"), ("localhost:5000/x/y", "2", ""))
        # an imported image is named by its tag, or by its digest when it has none
        self.assertEqual(bundle.image_name(f"docker.io/library/alpine:3.24@{DIGEST}"), "docker.io/library/alpine:3.24")
        self.assertEqual(bundle.image_name(f"quay.io/keycloak/keycloak@{DIGEST}"), f"quay.io/keycloak/keycloak@{DIGEST}")

    def test_skopeo_reads_by_digest_because_it_refuses_both(self):
        self.assertEqual(bundle.source_reference(f"docker.io/library/alpine:3.24@{DIGEST}"),
                         f"docker://docker.io/library/alpine@{DIGEST}")
        self.assertEqual(bundle.source_reference("ghcr.io/a/b:1"), "docker://ghcr.io/a/b:1")

    def test_archive_names_are_distinct_and_safe(self):
        self.assertEqual(bundle.archive_name("docker.io/library/alpine:3.24"), "docker.io_library_alpine_3.24.tar")
        self.assertEqual(bundle.archive_name(f"quay.io/keycloak/keycloak@{DIGEST}"),
                         "quay.io_keycloak_keycloak_abababababababab.tar")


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

    def test_images_kept_in_a_secret_or_config_map(self):
        """The barman-cloud plugin names the sidecar it injects into every database
        pod only in a Secret, base64 like any Secret value (offline drill)."""
        secret = {"kind": "Secret", "data": {"SIDECAR_IMAGE": "Z2hjci5pby9jbG91ZG5hdGl2ZS1wZy9wbHVnaW4tYmFybWFuLWNsb3VkLXNpZGVjYXI6dj\n"
                                                              "AuMTQuMA==\n",
                                             "password": "c2VjcmV0"}}
        self.assertEqual(self.found(secret), {"ghcr.io/cloudnative-pg/plugin-barman-cloud-sidecar:v0.14.0"})
        self.assertEqual(self.found({"kind": "ConfigMap", "data": {"DEFAULT_IMAGE": "quay.io/a/b:2", "IMAGE_TAG": "3"}}),
                         {"quay.io/a/b:2"})
        self.assertEqual(self.found({"kind": "Secret", "data": {"IMAGE_PULL_SECRET": "bm90IGFuIGltYWdl"}}), set())

    def test_templates_and_prose_are_not_images(self):
        doc = {"image": "{{ .Values.image }}", "data": {"image": "not an image"}, "metadata": {"name": "image"}}
        self.assertEqual(self.found(doc), set())


class SparseArchives(unittest.TestCase):
    INDEX = {"mediaType": "application/vnd.docker.distribution.manifest.list.v2+json", "manifests": [
        {"digest": "sha256:arm", "platform": {"os": "linux", "architecture": "arm", "variant": "v7"}},
        {"digest": "sha256:v8", "platform": {"os": "linux", "architecture": "amd64", "variant": "v8"}},
        {"digest": "sha256:amd", "platform": {"os": "linux", "architecture": "amd64"}},
        {"digest": "sha256:att", "platform": {"os": "unknown", "architecture": "unknown"}}]}

    def test_the_plain_amd64_instance_is_chosen(self):
        self.assertEqual(bundle.platform_instance(self.INDEX, "amd64")["digest"], "sha256:amd")
        self.assertIsNone(bundle.platform_instance({"manifests": [self.INDEX["manifests"][0]]}, "amd64"))

    def test_arm64_with_or_without_its_v8_variant(self):
        """Docker's official images say arm64/v8, most others plain arm64; 32-bit arm is not arm64."""
        plain = {"digest": "sha256:a64", "platform": {"os": "linux", "architecture": "arm64"}}
        v8 = {"digest": "sha256:a64v8", "platform": {"os": "linux", "architecture": "arm64", "variant": "v8"}}
        self.assertEqual(bundle.platform_instance({"manifests": [*self.INDEX["manifests"], v8]}, "arm64")["digest"],
                         "sha256:a64v8")
        self.assertEqual(bundle.platform_instance({"manifests": [v8, plain]}, "arm64")["digest"], "sha256:a64")
        self.assertIsNone(bundle.platform_instance(self.INDEX, "arm64"))

    def test_one_directory_holds_one_architecture(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertIsNone(bundle.bundle_architecture(out))
            (out / "images").mkdir()
            self.assertEqual(bundle.bundle_architecture(out), "amd64", "bundles made before the file are amd64")
            (out / "architecture").write_text("arm64\n")
            self.assertEqual(bundle.bundle_architecture(out), "arm64")
            args = type("Args", (), {"out": str(out), "arch": "amd64", "list_only": False, "ref": "HEAD"})()
            with self.assertRaisesRegex(bundle.BundleError, "linux/arm64"):
                bundle.build(args, Path(tmp) / "no-base", Path(tmp))
            self.assertEqual((out / "architecture").read_text(), "arm64\n")

    def test_every_architecture_has_its_tools(self):
        for arch in bundle.ARCHITECTURES:
            self.assertRegex(bundle.AGE_SHA256[arch], r"^[0-9a-f]{64}$")
            self.assertIn(f"linux-{arch}.tar.gz", bundle.AGE_URL.format(arch=arch))
            self.assertIn(arch, bundle.ACCEPTED_VARIANTS)

    def test_the_layout_names_the_upstream_index_itself(self):
        index = bundle.sparse_index_json(self.INDEX["mediaType"], DIGEST, 1051, "docker.io/collabora/code:24")
        (entry,) = index["manifests"]
        self.assertEqual((entry["mediaType"], entry["digest"], entry["size"]),
                         (self.INDEX["mediaType"], DIGEST, 1051))
        self.assertEqual(entry["annotations"]["io.containerd.image.name"], "docker.io/collabora/code:24")


class HelmCalls(unittest.TestCase):
    def test_kustomize_http_pull_and_where_it_was_for(self):
        args = ["pull", "--untar", "--untardir", "/work/tree/infrastructure/kubernetes/tenants/nextcloud/charts/"
                "nextcloud-9.4.6", "--repo", "https://nextcloud.github.io/helm/", "nextcloud", "--version", "9.4.6"]
        pull = bundle.parse_helm_pull(args)
        self.assertEqual((pull["repo"], pull["chart"], pull["version"]),
                         ("https://nextcloud.github.io/helm/", "nextcloud", "9.4.6"))
        self.assertEqual(bundle.chart_home_user(pull["untardir"], Path("/work/tree")),
                         "infrastructure/kubernetes/tenants/nextcloud")
        self.assertEqual(bundle.chart_home_user("/elsewhere/charts/x", Path("/work/tree")), "")

    def test_kustomize_oci_pull(self):
        pull = bundle.parse_helm_pull(["pull", "--untar", "--untardir", "/x/charts/immich-0.13.4",
                                       "oci://ghcr.io/immich-app/immich-charts/immich", "--version", "0.13.4"])
        self.assertEqual((pull["repo"], pull["chart"]), ("oci://ghcr.io/immich-app/immich-charts", "immich"))

    def test_other_calls_are_not_pulls(self):
        self.assertIsNone(bundle.parse_helm_pull(["version", "-c", "--short"]))
        self.assertIsNone(bundle.parse_helm_pull(["template", "x", "chart"]))

    def test_pull_reference_by_repository_kind(self):
        self.assertEqual(bundle.chart_pull_ref("https://charts.jetstack.io", "cert-manager"),
                         ["cert-manager", "--repo", "https://charts.jetstack.io"])
        self.assertEqual(bundle.chart_pull_ref("oci://ghcr.io/a", "b"), ["oci://ghcr.io/a/b"])
        self.assertEqual(bundle.chart_pull_ref("ghcr.io/a", "b"), ["oci://ghcr.io/a/b"])


@needs_yaml
class TheBase(unittest.TestCase):
    """Against this checkout's own tree."""
    TREE = HERE.parent

    def test_the_bundle_choices(self):
        applications, _ = bundle.applications_in(self.TREE)
        names = {app["metadata"]["name"] for app in applications}
        self.assertNotIn("collabora", names)
        self.assertNotIn("canary-follower", names)
        self.assertIn("euro-office", names)
        (photos,) = [app for app in applications if app["metadata"]["name"] == "immich"]
        self.assertEqual(bundle.sources_of(photos)[0]["path"], "infrastructure/kubernetes/tenants/gallery")
        self.assertNotIn("richdocuments", bundle.nextcloud_apps_installed(self.TREE))
        self.assertIn("user_oidc", bundle.nextcloud_apps_installed(self.TREE))

    def test_remote_files_are_found_and_are_files(self):
        found = bundle.remote_resources(self.TREE)
        self.assertTrue(any(user.endswith("tenants/cnpg-barman-plugin") for user, _ in found), found)
        for _, url in found:
            self.assertFalse(bundle.is_git_url(url), url)
        self.assertTrue(bundle.is_git_url("https://github.com/x/y.git/path?ref=v1"))

    def test_pins_file(self):
        pins = bundle.parse_pins((self.TREE / "infrastructure/bootstrap-pins.env").read_text())
        for key in ("K3S_VERSION", "K3S_INSTALLER_URL", "K3S_INSTALLER_SHA256",
                    "ARGOCD_VERSION", "ARGOCD_MANIFEST_URL", "ARGOCD_MANIFEST_SHA256"):
            self.assertIn(key, pins)
        self.assertEqual(bundle.k3s_files("amd64"), ("k3s", "k3s-airgap-images-amd64.tar.zst", "sha256sum-amd64.txt"))
        self.assertEqual(bundle.k3s_files("arm64"),
                         ("k3s-arm64", "k3s-airgap-images-arm64.tar.zst", "sha256sum-arm64.txt"))


class NextcloudApps(unittest.TestCase):
    def test_newest_stable_release(self):
        app = {"releases": [{"version": "8.9.0"}, {"version": "8.13.0"}, {"version": "8.14.0-beta.1"},
                            {"version": "8.15.0", "isNightly": True}, {"version": "8.12.2"}]}
        self.assertEqual(bundle.newest_release(app)["version"], "8.13.0")
        self.assertIsNone(bundle.newest_release({}))

    def test_version_from_the_image(self):
        self.assertEqual(bundle.nextcloud_version(["docker.io/library/nextcloud:35.0.3-apache",
                                                   "docker.io/library/redis:8"]), "35.0.3")
        self.assertIsNone(bundle.nextcloud_version(["ghcr.io/a/b:1"]))


class OfflineInputs(unittest.TestCase):
    def test_charts_and_remote_files_are_placed_where_kustomize_looks(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            tree, out = tmp / "tree", tmp / "out"
            app = tree / "infrastructure/kubernetes/tenants/x"
            app.mkdir(parents=True)
            url = "https://github.com/o/r/releases/download/v1/manifest.yaml"
            (app / "kustomization.yaml").write_text(f"resources:\n  - {url}\n")
            chart_src = tmp / "chart-src/demo"
            chart_src.mkdir(parents=True)
            (chart_src / "Chart.yaml").write_text("name: demo\nversion: 1.2.3\n")
            (out / "charts/repo").mkdir(parents=True)
            bundle.run(["tar", "-czf", str(out / "charts/repo/demo-1.2.3.tgz"), "-C", str(tmp / "chart-src"), "demo"])
            bundle.write_tsv(out / "charts/charts.tsv", ["repo", "chart", "version", "file", "used_by"],
                             [["https://r", "demo", "1.2.3", "repo/demo-1.2.3.tgz",
                               "application:a,infrastructure/kubernetes/tenants/x"]])
            (out / "remote").mkdir()
            (out / "remote/manifest.yaml").write_text("kind: ConfigMap\n")
            bundle.write_tsv(out / "remote/remote.tsv", ["url", "file", "used_by"],
                             [[url, "manifest.yaml", "infrastructure/kubernetes/tenants/x"]])
            bundle.place_offline_inputs(tree, out)
            self.assertTrue((app / "charts/demo-1.2.3/demo/Chart.yaml").exists())
            self.assertEqual((app / "kustomization.yaml").read_text(), "resources:\n  - manifest.yaml\n")
            self.assertTrue((app / "manifest.yaml").exists())


class RemoteSchemas(unittest.TestCase):
    """Helm validates values against values.schema.json and fetches what it
    references by URL; the bundle embeds those documents under their $id."""
    BASE = "https://raw.example/lib/common-5/values.schema.json"

    def test_references_resolve_against_where_a_schema_came_from(self):
        schema = {"properties": {"a": {"$ref": "schemas/pod.json#/x"}, "b": {"$ref": "#/$defs/local"},
                                 "c": {"$ref": "https://other.example/s.json"}}}
        self.assertEqual(bundle.remote_schema_refs(schema, self.BASE),
                         {"https://raw.example/lib/common-5/schemas/pod.json", "https://other.example/s.json"})
        self.assertEqual(bundle.remote_schema_refs(schema), {"https://other.example/s.json"})

    def test_the_closure_is_embedded_and_references_stay(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            common = tmp / "common.json"
            common.write_text('{"properties": {"pod": {"$ref": "schemas/pod.json"}}}')
            pod = tmp / "pod.json"
            pod.write_text('{"type": "object"}')
            pod_url = "https://raw.example/lib/common-5/schemas/pod.json"
            chart = tmp / "chart/demo"
            chart.mkdir(parents=True)
            (chart / "values.schema.json").write_text(
                '{"$schema": "https://json-schema.org/draft/2020-12/schema",'
                f' "properties": {{"common": {{"$ref": "{self.BASE}"}}}}}}')
            (chart / "charts/sub").mkdir(parents=True)
            (chart / "charts/sub/values.schema.json").write_text('{"type": "object"}')
            changed = bundle.embed_remote_schemas(tmp / "chart", {self.BASE: common, pod_url: pod})
            self.assertEqual(changed, 1)
            schema = bundle.json.loads((chart / "values.schema.json").read_text())
            self.assertEqual(schema["properties"]["common"]["$ref"], self.BASE)
            self.assertEqual({doc["$id"] for doc in schema["$defs"].values()}, {self.BASE, pod_url})

    def test_a_missing_schema_is_an_error_and_draft_07_uses_definitions(self):
        with tempfile.TemporaryDirectory() as tmp:
            chart = Path(tmp)
            (chart / "values.schema.json").write_text(
                '{"$schema": "http://json-schema.org/draft-07/schema#", "$ref": "https://x.example/a.json"}')
            with self.assertRaises(bundle.BundleError):
                bundle.embed_remote_schemas(chart, {})
            (Path(tmp) / "a.json").write_text("{}")
            bundle.embed_remote_schemas(chart, {"https://x.example/a.json": Path(tmp) / "a.json"})
            self.assertIn("definitions", bundle.json.loads((chart / "values.schema.json").read_text()))


class Tables(unittest.TestCase):
    def test_tsv_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a/t.tsv"
            bundle.write_tsv(path, ["x", "y"], [["2", "b"], ["1", "a"]])
            self.assertEqual(bundle.read_tsv(path), [{"x": "1", "y": "a"}, {"x": "2", "y": "b"}])
            self.assertEqual(bundle.read_tsv(Path(tmp) / "missing.tsv"), [])

    def test_repo_urls_compare_across_spellings(self):
        for url in ("git@github.com:stephan271/smallworlds.git", "https://github.com/stephan271/smallworlds",
                    "https://github.com/Stephan271/smallworlds.git/", "ssh://git@github.com/stephan271/smallworlds.git"):
            self.assertEqual(bundle.normalize_repo_url(url), "github.com/stephan271/smallworlds", url)

    def test_the_base_is_known_by_either_address(self):
        """The base moves to the organisation smallworlds-project (lib/base_repo.py)."""
        for url in ("https://github.com/stephan271/smallworlds.git",
                    "https://github.com/smallworlds-project/smallworlds.git",
                    "git@github.com:SmallWorlds-Project/smallworlds.git"):
            self.assertIn(bundle.normalize_repo_url(url), bundle.BASE_REPO_KEYS, url)
        self.assertNotIn(bundle.normalize_repo_url("https://github.com/someone/smallworlds.git"),
                         bundle.BASE_REPO_KEYS)


if __name__ == "__main__":
    unittest.main()
