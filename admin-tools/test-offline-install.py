#!/usr/bin/env python3
"""Tests for offline_install.py and the bootstrap's bundle mode.

    python3 admin-tools/test-offline-install.py

Needs openssl (the Cluster CA) and bash. The bootstrap's import, the pull
policy and the git server were run against K3s v1.36.5 with no network on
2026-12-02; the whole install is proven by the VM drill
(plans-and-walkthroughs/design-offline-install.md §6).
"""
import getpass
import importlib.util
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
spec = importlib.util.spec_from_file_location("offline_install", HERE / "offline_install.py")
install = importlib.util.module_from_spec(spec)
sys.modules["offline_install"] = install
spec.loader.exec_module(install)
BOOTSTRAP = ROOT / "infrastructure/local/bootstrap-local-node.sh"


def openssl(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["openssl", *args], capture_output=True, text=True, check=check)


class ClusterCA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ca = Path(cls.tmp.name) / "ca"
        install.make_cluster_ca(cls.ca, "example.org")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def leaf(self, name: str, san: str) -> str:
        """A server certificate the issuing CA signs, as cert-manager would."""
        out = Path(self.tmp.name) / name
        issuing = self.ca / "issuing"
        openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
                "-keyout", f"{out}.key", "-out", f"{out}.crt", "-days", "30", "-subj", "/O=test",
                "-CA", str(issuing / "tls.crt"), "-CAkey", str(issuing / "tls.key"),
                "-addext", f"subjectAltName={san}", "-addext", "basicConstraints=CA:FALSE")
        result = openssl("verify", "-CAfile", str(self.ca / "root.crt"), "-untrusted", str(issuing / "tls.crt"),
                         f"{out}.crt", check=False)
        return "ok" if result.returncode == 0 else result.stdout + result.stderr

    def test_the_community_names_verify(self):
        self.assertEqual(self.leaf("files", "DNS:files.example.org"), "ok")
        self.assertEqual(self.leaf("apex", "DNS:example.org"), "ok")

    def test_any_other_name_is_refused_by_the_root(self):
        self.assertIn("permitted subtree violation", self.leaf("bank", "DNS:www.bank.example"))
        self.assertIn("violation", self.leaf("lookalike", "DNS:example.org.evil.test"))
        self.assertIn("violation", self.leaf("mixed", "DNS:files.example.org,DNS:www.bank.example"))

    def test_and_so_is_every_ip_address(self):
        self.assertIn("excluded subtree violation", self.leaf("ip", "DNS:files.example.org,IP:192.168.1.10"))

    def test_the_issuing_ca_lives_two_years_and_signs_nothing_below_itself(self):
        text = openssl("x509", "-in", str(self.ca / "issuing/tls.crt"), "-noout", "-text").stdout
        self.assertIn("CA:TRUE, pathlen:0", text)
        days = openssl("x509", "-in", str(self.ca / "issuing/tls.crt"), "-noout", "-checkend",
                       str(729 * 86400), check=False).returncode
        self.assertEqual(days, 0)
        self.assertEqual((self.ca / "issuing/ca.crt").read_text(), (self.ca / "root.crt").read_text())

    def test_keys_are_root_only_and_a_second_run_keeps_them(self):
        self.assertEqual((self.ca / "root.key").stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.ca.stat().st_mode & 0o777, 0o700)
        before = (self.ca / "root.crt").read_text()
        install.make_cluster_ca(self.ca, "example.org")
        self.assertEqual((self.ca / "root.crt").read_text(), before)
        with self.assertRaises(install.InstallError):
            install.make_cluster_ca(self.ca, "other.org")


class ClusterSecrets(unittest.TestCase):
    def test_the_same_secrets_as_online(self):
        """Every Secret, namespace and key the offline manifest writes is one
        smallworlds-init.sh writes, so the cluster cannot tell the routes apart."""
        online = (ROOT / "smallworlds-init.sh").read_text()
        manifest = install.secrets_manifest({key: "x" for key in install.SECRET_VALUES}, "example.org", "a@b")
        for doc in manifest.split("---\n")[1:]:
            kind = re.search(r"^kind: (\w+)", doc, re.M).group(1)
            name = re.search(r"^  name: (\S+)", doc, re.M).group(1)
            self.assertRegex(online, rf"kind: {kind}\nmetadata:\n  name: {re.escape(name)}\n")
            for key in re.findall(r"^  ([\w-]+): \"", doc, re.M):
                self.assertIn(f"  {key}: ", online, f"{name}.{key} is not written online")

    def test_values_are_made_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secrets.env"
            first = install.cluster_secret_values(path)
            self.assertEqual(install.cluster_secret_values(path), first)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertRegex(first["GARAGE_RPC_SECRET"], r"^[0-9a-f]{64}$")
            self.assertRegex(first["KC_PASS"], r"^[A-Za-z0-9]{32}$")


class Bootstrap(unittest.TestCase):
    def args(self):
        return type("Args", (), {"domain": "example.org", "data_dir": "/d", "backup_dir": "/b",
                                 "bundle": Path("/bundle"), "node_ip": None})()

    def test_every_setting_is_one_the_bootstrap_reads(self):
        script = BOOTSTRAP.read_text()
        config = install.bootstrap_config(self.args(), "a" * 40, Path("/s.yaml"), "run")
        for key in re.findall(r"^(\w+)=", config, re.M):
            self.assertRegex(script, rf'{key}="\$\{{{key}', f"the bootstrap does not read {key}")

    def test_one_disk_only_when_asked(self):
        config = install.bootstrap_config(self.args(), "a" * 40, Path("/s.yaml"), "run")
        self.assertIn("ALLOW_SHARED_BACKUP_DISK=''", config)
        args = self.args()
        args.backup_on_same_disk = True
        config = install.bootstrap_config(args, "a" * 40, Path("/s.yaml"), "run")
        self.assertIn("ALLOW_SHARED_BACKUP_DISK='1'", config)
        self.assertIn('[ "$ALLOW_SHARED_BACKUP_DISK" = "1" ]', BOOTSTRAP.read_text())

    def test_image_names_match_the_bundle(self):
        """The bootstrap names an imported image as make-offline-bundle.py's
        image_name does, and adds the digest as a second name."""
        function = re.search(r"^image_names\(\) \{$.*?^\}$", BOOTSTRAP.read_text(), re.M | re.S).group(0)
        cases = {
            "docker.io/alpine/k8s:1.37.3@sha256:13dc": "docker.io/alpine/k8s:1.37.3 docker.io/alpine/k8s",
            "quay.io/keycloak/keycloak@sha256:7e66": "quay.io/keycloak/keycloak@sha256:7e66 quay.io/keycloak/keycloak",
            "code.forgejo.org/forgejo/forgejo:15.0.12-rootless":
                "code.forgejo.org/forgejo/forgejo:15.0.12-rootless code.forgejo.org/forgejo/forgejo",
            "registry.local:5000/team/app:1": "registry.local:5000/team/app:1 registry.local:5000/team/app",
            "registry.local:5000/team/app@sha256:ab": "registry.local:5000/team/app@sha256:ab registry.local:5000/team/app",
        }
        for reference, expected in cases.items():
            out = subprocess.run(["bash", "-c", f"{function}\nimage_names '{reference}'"],
                                 capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(out, expected, reference)

    def test_no_default_route_still_finds_the_address(self):
        """Without a default route `ip route get` fails; under pipefail that once
        ended the bootstrap silently, before its fallback (VM drill, 2026-12-02)."""
        block = re.search(r"^if \[ -z \"\$NODE_IP\" \]; then\n.*?^\[ -z \"\$NODE_IP\" \] && NODE_IP=.*?$",
                          BOOTSTRAP.read_text(), re.M | re.S).group(0)
        with tempfile.TemporaryDirectory() as tmp:
            stubs = Path(tmp)
            (stubs / "ip").write_text("#!/bin/sh\necho 'RTNETLINK answers: Network is unreachable' >&2\nexit 2\n")
            (stubs / "hostname").write_text("#!/bin/sh\necho '192.168.1.20 fd00::20'\n")
            for stub in ("ip", "hostname"):
                (stubs / stub).chmod(0o755)
            out = subprocess.run(["bash", "-c", f"set -euo pipefail\nNODE_IP=\n{block}\necho \"$NODE_IP\""],
                                 capture_output=True, text=True, env={"PATH": f"{stubs}:/usr/bin:/bin"})
            self.assertEqual((out.returncode, out.stdout.strip()), (0, "192.168.1.20"), out.stderr)

    def run_block(self, block: str, machine: str, env: dict | None = None) -> subprocess.CompletedProcess:
        """`block` of the bootstrap under `set -euo pipefail`, on a machine whose uname -m says `machine`."""
        stubs = Path(self.tmp) / "stubs"
        stubs.mkdir(exist_ok=True)
        (stubs / "uname").write_text(f"#!/bin/sh\necho {machine}\n")
        (stubs / "uname").chmod(0o755)
        function = re.search(r"^machine_arch\(\) \{$.*?^\}$", BOOTSTRAP.read_text(), re.M | re.S).group(0)
        return subprocess.run(["bash", "-c", f"set -euo pipefail\nRED= NC=\n{function}\n{block}"],
                              capture_output=True, text=True,
                              env={"PATH": f"{stubs}:/usr/bin:/bin", **(env or {})})

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_the_machine_is_named_as_k3s_and_images_name_it(self):
        for machine, expected in (("x86_64", "amd64"), ("aarch64", "arm64"), ("arm64", "arm64"),
                                  ("riscv64", "riscv64")):
            out = self.run_block("machine_arch", machine)
            self.assertEqual(out.stdout.strip(), expected, machine)

    def test_a_bundle_is_only_for_its_own_architecture(self):
        block = re.search(r"^    BUNDLE_ARCH=amd64$.*?^    K3S_SUMS=.*?$", BOOTSTRAP.read_text(), re.M | re.S).group(0)
        block += '\necho "$BUNDLE_ARCH $K3S_BINARY $K3S_AIRGAP $K3S_SUMS"'
        bundle = Path(self.tmp) / "bundle"
        bundle.mkdir()
        env = {"SMALLWORLDS_BUNDLE": str(bundle)}
        out = self.run_block(block, "x86_64", env)
        self.assertEqual(out.stdout.strip(), "amd64 k3s k3s-airgap-images-amd64.tar.zst sha256sum-amd64.txt",
                         "a bundle without the file is amd64")
        out = self.run_block(block, "aarch64", env)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("is for linux/amd64, this machine is aarch64: make the bundle with --arch arm64", out.stderr)
        (bundle / "architecture").write_text("arm64\n")
        out = self.run_block(block, "aarch64", env)
        self.assertEqual(out.stdout.strip(), "arm64 k3s-arm64 k3s-airgap-images-arm64.tar.zst sha256sum-arm64.txt")
        self.assertNotEqual(self.run_block(block, "x86_64", env).returncode, 0)

    def test_k3s_is_checked_against_both_release_checksums(self):
        condition = re.search(r"^    k3s_sums=.*?; then$", BOOTSTRAP.read_text(), re.M | re.S).group(0)
        block = f"{condition}\n    echo refused\nelse\n    echo accepted\nfi"
        bootstrap = Path(self.tmp) / "bootstrap"
        bootstrap.mkdir()
        (bootstrap / "k3s-arm64").write_text("binary")
        (bootstrap / "k3s-airgap-images-arm64.tar.zst").write_text("images")
        sums = subprocess.run(["sha256sum", "k3s-arm64", "k3s-airgap-images-arm64.tar.zst"], cwd=bootstrap,
                              capture_output=True, text=True, check=True).stdout
        env = {"BUNDLE_BOOTSTRAP": str(bootstrap), "K3S_BINARY": "k3s-arm64",
               "K3S_AIRGAP": "k3s-airgap-images-arm64.tar.zst", "K3S_SUMS": "sha256sum-arm64.txt"}
        cases = {"accepted": sums + "0" * 64 + "  k3s\n",                       # other files are ignored
                 "refused": sums.splitlines()[1] + "\n"}                         # the binary's line is missing
        for expected, text in cases.items():
            (bootstrap / "sha256sum-arm64.txt").write_text(text)
            self.assertEqual(self.run_block(block, "aarch64", env).stdout.strip(), expected, text)
        (bootstrap / "sha256sum-arm64.txt").write_text(sums)
        (bootstrap / "k3s-arm64").write_text("changed")
        out = self.run_block(block, "aarch64", env).stdout.splitlines()
        self.assertEqual(out, ["k3s-arm64: FAILED", "refused"])

    def test_images_are_imported_for_the_bundles_architecture(self):
        script = BOOTSTRAP.read_text()
        self.assertNotIn("--platform linux/amd64", script)
        self.assertEqual(script.count('--platform "linux/$BUNDLE_ARCH"'), 2)

    def test_bundle_mode_never_leaves_images_to_k3s(self):
        script = BOOTSTRAP.read_text()
        self.assertNotIn("agent/images", re.sub(r"^\s*#.*$", "", script, flags=re.M),
                         "K3s's own import drops layers: images go through ctr")
        self.assertIn("ctr -n k8s.io", script)
        self.assertIn('$4 != "complete"', script)
        self.assertIn("io.cri-containerd.pinned=pinned", script)

    def test_no_container_may_ask_a_registry(self):
        script = BOOTSTRAP.read_text()
        self.assertIn("kind: MutatingAdmissionPolicy", script)
        self.assertIn('imagePullPolicy: "IfNotPresent"', script)
        for name in ("containers", "initContainers"):
            self.assertIn(f"for list in containers initContainers", script)


class Preflight(unittest.TestCase):
    def test_a_bundle_for_another_architecture_is_refused_before_its_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp)
            for part in ("bootstrap/bootstrap-pins.env", "git/smallworlds.bundle", "images/images.tsv",
                         "applications.json"):
                (bundle / part).parent.mkdir(parents=True, exist_ok=True)
                (bundle / part).write_text("")
            args = type("Args", (), {"bundle": bundle, "export": None})()
            uname = lambda machine: unittest.mock.patch.object(  # noqa: E731
                install.os, "uname", return_value=type("U", (), {"machine": machine})())
            with unittest.mock.patch.object(install.os, "geteuid", return_value=0), \
                    unittest.mock.patch.object(install, "missing_tools", return_value=[]), \
                    unittest.mock.patch.object(install, "verify_bundle") as verify:
                with uname("aarch64"), self.assertRaisesRegex(install.InstallError,
                                                              "for linux/amd64, this machine is aarch64.*--arch arm64"):
                    install.preflight(args)
                (bundle / "architecture").write_text("arm64\n")
                with uname("x86_64"), self.assertRaisesRegex(install.InstallError, "--arch amd64"):
                    install.preflight(args)
                verify.assert_not_called()
                self.assertEqual(install.bundle_architecture(bundle), "arm64")
                with uname("aarch64"):
                    self.assertEqual(install.machine_architecture(), "arm64")


class ClusterTrust(unittest.TestCase):
    """Every Pod is given the root (VM drill, 2026-12-02: without it OIDC discovery
    from Nextcloud's Pod failed verification; with it Python, Node, Deno, curl and
    Euro-Office verify, and Nextcloud once its job imports the root)."""

    def function(self, name: str) -> str:
        return re.search(rf"^{name}\(\) \{{$.*?^\}}$", BOOTSTRAP.read_text(), re.M | re.S).group(0)

    def test_the_trust_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root.crt"
            openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
                    "-keyout", str(Path(tmp) / "root.key"), "-out", str(root), "-subj", "/CN=test root",
                    "-days", "1")
            directory = Path(tmp) / "trust"
            for _ in range(2):  # a rerun replaces, never appends
                subprocess.run(["bash", "-c", f"set -euo pipefail\n{self.function('write_cluster_trust')}\n"
                                              f"write_cluster_trust '{root}' '{directory}'"], check=True)
            self.assertEqual((directory / "cluster-ca.crt").read_text(), root.read_text())
            bundle = (directory / "ca-certificates.crt").read_text()
            self.assertTrue(bundle.endswith(root.read_text()))
            self.assertEqual(bundle.count(root.read_text()), 1)
            for path in (directory, directory / "cluster-ca.crt", directory / "ca-certificates.crt"):
                self.assertTrue(path.stat().st_mode & 0o004, f"{path.name} must be readable by every container user")

    def test_the_policy_reaches_every_runtime(self):
        out = subprocess.run(["bash", "-c", f"{self.function('cluster_trust_policy')}\n"
                                            "cluster_trust_policy /var/lib/smallworlds-offline/trust"],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.count("kind: MutatingAdmissionPolicy\n"), 2)
        self.assertEqual(out.count("kind: MutatingAdmissionPolicyBinding\n"), 2)
        self.assertIn("object.spec.containers.filter", out)
        self.assertIn("object.spec.initContainers.filter", out)
        self.assertIn('path: "/var/lib/smallworlds-offline/trust", type: "Directory"', out)
        self.assertIn("values: [kube-system]", out)
        for variable in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "NODE_EXTRA_CA_CERTS", "DENO_CERT"):
            self.assertEqual(out.count(f'name: "{variable}"'), 2, variable)
        self.assertIn('mountPath: "/etc/ssl/certs/ca-certificates.crt", subPath: "ca-certificates.crt"', out)

    def test_written_only_with_a_cluster_ca_before_k3s_starts(self):
        script = BOOTSTRAP.read_text()
        written = script.index("> /var/lib/rancher/k3s/server/manifests/cluster-ca-trust.yaml")
        self.assertLess(written, script.index('sh "$K3S_INSTALLER" server'))
        block = script[script.rindex('if [ -n "$CLUSTER_CA_DIR" ]; then', 0, written):written]
        self.assertIn('write_cluster_trust "$CLUSTER_CA_DIR/ca.crt"', block)

    def test_nextcloud_imports_the_mounted_root(self):
        job = (ROOT / "infrastructure/kubernetes/tenants/nextcloud/oidc-config-job.yaml").read_text()
        imported = job.index("occ security:certificates:import /etc/smallworlds/trust/cluster-ca.crt")
        self.assertLess(imported, job.index("occ user_oidc:provider"))
        self.assertIn("test -s /etc/smallworlds/trust/cluster-ca.crt; then", job)


class Extras(unittest.TestCase):
    def bundle(self, tmp: Path, app_dir: str = "user_oidc") -> Path:
        bundle = tmp / "bundle"
        source = tmp / "app" / app_dir / "appinfo"
        source.mkdir(parents=True)
        (source / "info.xml").write_text("<info/>")
        apps = bundle / "extras/nextcloud-apps"
        apps.mkdir(parents=True)
        subprocess.run(["tar", "-czf", str(apps / "user_oidc-8.13.0.tar.gz"), "-C", str(tmp / "app"), app_dir],
                       check=True)
        (apps / "apps.tsv").write_text("app\tversion\tnextcloud\tfile\tsignature\n"
                                       "user_oidc\t8.13.0\t35.0.3\tuser_oidc-8.13.0.tar.gz\tx.sig\n")
        (bundle / "extras/ml-cache/clip/ViT-B-32__openai").mkdir(parents=True)
        (bundle / "extras/ml-cache/clip/ViT-B-32__openai/model.onnx").write_text("weights")
        (bundle / "extras/ml-cache").chmod(0o777)  # as the bundle's model container left it
        (bundle / "SHA256SUMS").write_text("one\n")
        return bundle

    def test_unpacked_once_and_replaced_by_a_new_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bundle, extras = self.bundle(tmp), tmp / "state/extras"
            extras.parent.mkdir()
            install.place_extras(bundle, extras)
            self.assertTrue((extras / "nextcloud-apps/user_oidc/appinfo/info.xml").exists())
            self.assertEqual((extras / "ml-cache/clip/ViT-B-32__openai/model.onnx").read_text(), "weights")
            for path in (extras / "nextcloud-apps", extras / "ml-cache", extras / "ml-cache/clip/ViT-B-32__openai/model.onnx"):
                self.assertTrue(path.stat().st_mode & 0o004, f"{path} must be readable by the Pods")
                self.assertFalse(path.stat().st_mode & 0o022, f"{path} must be writable by root only")
            (extras / "nextcloud-apps/user_oidc/kept").write_text("")
            install.place_extras(bundle, extras)  # same bundle: skipped
            self.assertTrue((extras / "nextcloud-apps/user_oidc/kept").exists())
            (bundle / "SHA256SUMS").write_text("two\n")
            install.place_extras(bundle, extras)  # new bundle: replaced whole
            self.assertFalse((extras / "nextcloud-apps/user_oidc/kept").exists())
            self.assertEqual(sorted(p.name for p in extras.parent.iterdir()), ["extras"])

    def test_an_app_must_unpack_under_its_own_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bundle = self.bundle(tmp, app_dir="something_else")
            (tmp / "state").mkdir()
            with self.assertRaises(install.InstallError):
                install.place_extras(bundle, tmp / "state/extras")


class Handover(unittest.TestCase):
    def test_hosts_line(self):
        names = install.hostnames("example.org", ["nextcloud", "immich", "euro-office", "jitsi"])
        self.assertEqual(names[:3], ["identity.example.org", "dashboard.example.org", "join.example.org"])
        for sub in ("files", "photos", "office", "meet"):
            self.assertIn(f"{sub}.example.org", names)

    def test_unready_applications(self):
        listing = {"items": [
            {"metadata": {"name": "a"}, "status": {"health": {"status": "Healthy"}, "sync": {"status": "Synced"}}},
            {"metadata": {"name": "b"}, "status": {"health": {"status": "Progressing"}, "sync": {"status": "Synced"}}},
            {"metadata": {"name": "c"}, "status": {}}]}
        self.assertEqual(install.unready_applications(listing), ["b (Progressing, Synced)", "c (Unknown, Unknown)"])


class LanDns(unittest.TestCase):
    """smallworlds-lan-dns: phones have no hosts file, so the node names the community."""
    NAMES = install.hostnames("example.org", ["nextcloud", "immich"])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        tmp = Path(self.tmp.name)
        self.saved = install.LAN_DNS_CONF, install.LAN_DNS_UNIT, install.run, install.ask_dns, install.shutil.which
        install.LAN_DNS_CONF, install.LAN_DNS_UNIT = tmp / "lan-dns.conf", tmp / "smallworlds-lan-dns.service"
        self.calls = []

        def run(cmd, **_):
            self.calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 1, "", "")
        install.run = run
        install.ask_dns = lambda server, name, **_: [server]
        install.shutil.which = lambda tool: "/usr/sbin/dnsmasq" if tool == "dnsmasq" else None
        self.args = type("Args", (), {"no_lan_dns": False, "domain": "example.org", "apps": ["nextcloud", "immich"]})

    def tearDown(self):
        (install.LAN_DNS_CONF, install.LAN_DNS_UNIT, install.run, install.ask_dns, install.shutil.which) = self.saved
        self.tmp.cleanup()

    def test_it_names_exactly_the_hosts_line(self):
        config = install.lan_dns_config("192.168.1.20", self.NAMES)
        named = re.findall(r"^address=/([^/]+)/192\.168\.1\.20$", config, re.M)
        self.assertEqual(named, self.NAMES)
        self.assertNotIn("address=/example.org/", config, "the whole domain would hide its other names")
        self.assertIn("listen-address=192.168.1.20\n", config)

    @unittest.skipUnless(shutil.which("dnsmasq"), "no dnsmasq here")
    def test_a_real_dnsmasq_answers_and_the_query_reads_it(self):
        conf = Path(self.tmp.name) / "real.conf"
        conf.write_text(install.lan_dns_config("127.0.0.1", self.NAMES, port=15353,
                                               pid_file=str(Path(self.tmp.name) / "pid")))
        ask = self.saved[3]
        dnsmasq = subprocess.Popen([shutil.which("dnsmasq"), "--keep-in-foreground", f"--conf-file={conf}",
                                    f"--user={getpass.getuser()}"], stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                if ask("127.0.0.1", self.NAMES[0], port=15353, timeout=0.2):
                    break
            for name in self.NAMES + ["deeper." + self.NAMES[-1]]:
                self.assertEqual(ask("127.0.0.1", name, port=15353), ["127.0.0.1"], name)
        finally:
            dnsmasq.terminate()
            dnsmasq.wait()

    def test_written_once_then_only_started(self):
        self.assertTrue(install.lan_dns(self.args, "192.168.1.20"))
        self.assertIn("ExecStart=/usr/sbin/dnsmasq --keep-in-foreground", install.LAN_DNS_UNIT.read_text())
        self.assertIn(["systemctl", "restart", "smallworlds-lan-dns.service"], self.calls)
        self.calls.clear()
        self.assertTrue(install.lan_dns(self.args, "192.168.1.20"))
        self.assertIn(["systemctl", "start", "smallworlds-lan-dns.service"], self.calls)
        self.assertNotIn(["systemctl", "daemon-reload"], self.calls)

    def test_a_new_address_rewrites_and_restarts(self):
        install.lan_dns(self.args, "192.168.1.20")
        self.calls.clear()
        install.lan_dns(self.args, "192.168.1.21")
        self.assertIn("listen-address=192.168.1.21", install.LAN_DNS_CONF.read_text())
        self.assertIn(["systemctl", "restart", "smallworlds-lan-dns.service"], self.calls)

    def test_without_dnsmasq_the_install_goes_on(self):
        install.shutil.which = lambda tool: None
        self.assertFalse(install.lan_dns(self.args, "192.168.1.20"))
        self.assertFalse(install.LAN_DNS_UNIT.exists())

    def test_an_unknown_address_is_skipped(self):
        self.assertFalse(install.lan_dns(self.args, "<node address>"))
        self.assertEqual(self.calls, [])

    def test_no_answer_is_reported_not_fatal(self):
        install.ask_dns = lambda server, name, **_: []
        sleep, install.time.sleep = install.time.sleep, (lambda _: None)
        try:
            self.assertFalse(install.lan_dns(self.args, "192.168.1.20"))
        finally:
            install.time.sleep = sleep

    def test_no_lan_dns_removes_it(self):
        install.lan_dns(self.args, "192.168.1.20")
        self.args.no_lan_dns = True
        self.assertFalse(install.lan_dns(self.args, "192.168.1.20"))
        self.assertFalse(install.LAN_DNS_UNIT.exists() or install.LAN_DNS_CONF.exists())
        self.assertIn(["systemctl", "disable", "--now", "smallworlds-lan-dns.service"], self.calls)


if __name__ == "__main__":
    unittest.main()
