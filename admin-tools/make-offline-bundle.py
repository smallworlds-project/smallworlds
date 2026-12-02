#!/usr/bin/env python3
"""Collect everything a SmallWorlds install downloads into one directory.

    ./admin-tools/make-offline-bundle.py --overlay ~/development/my-community \\
                                         --out /run/media/me/usb/smallworlds-offline

Run it on a machine with internet, against the overlay your community runs. It
renders that overlay the way Argo CD does and stores:

  git/          the base and overlay repositories as `git bundle`s, with the
                commits the overlay runs as the branches `offline-base` and
                `offline-overlay`
  bootstrap/    bootstrap-pins.env of that base commit, the K3s installer, the
                K3s binary and its air-gap image archive, the Argo CD manifest
  charts/       every Helm chart: Applications' charts and those kustomize pulls
  images/oci/   every container image as one OCI layout (shared layers once),
                manifests and digests byte-for-byte as upstream serves them
  images/registry.tar  a registry to serve them from, loadable without network
  rendered/     what each Application renders to, for reading and diffing
  push-images.sh, README.md, SHA256SUMS

Running it again into the same directory only fetches what is missing, so it
also refreshes a bundle after an update. It does NOT copy secrets or data:
README.md in the bundle lists what has to be kept separately.

`--kubeconfig` adds the images a running cluster actually uses (operators start
some pods from images the manifests name only indirectly). `--list-only`
renders and prints what would be bundled, downloading only what rendering needs.

Needs: git, kubectl, helm, curl, skopeo, tar and Python's PyYAML (`python3-pyyaml`
or `pip install pyyaml`). Tests: admin-tools/test-offline-bundle.py.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

try:
    import yaml
except ImportError:  # checked in main(); the tests need no PyYAML
    yaml = None

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_REPO_URL = "https://github.com/stephan271/smallworlds.git"
REGISTRY_IMAGE = "docker.io/library/registry:3"

# Every chart is public. Helm nevertheless sends a stored login when it has one,
# and an expired one turns a public pull into "403 denied", so helm runs without
# any (set up in main()).
ANONYMOUS: dict[str, str] = {}


def helm_env() -> dict:
    return {**os.environ, **ANONYMOUS}
K3S_RELEASES = "https://github.com/k3s-io/k3s/releases/download"

# --- small helpers -------------------------------------------------------------


class BundleError(Exception):
    pass


def say(message: str) -> None:
    print(f">>> {message}", flush=True)


def warn(message: str) -> None:
    print(f"!!! {message}", file=sys.stderr, flush=True)


def run(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None,
        check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise BundleError(f"{shlex.join(cmd)} failed:\n{result.stderr.strip()[-1500:]}")
    return result


def git(repo: Path, *args: str, check: bool = True) -> str:
    return run(["git", "-c", "core.hooksPath=/dev/null", "-C", str(repo), *args],
               check=check).stdout.strip()


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_docs(text: str) -> list[dict]:
    return [doc for doc in yaml.safe_load_all(text) if isinstance(doc, dict)]


def normalize_repo_url(url: str) -> str:
    """github.com/owner/name for any https/ssh spelling of a git remote."""
    url = url.strip().lower()
    url = re.sub(r"^git@([^:]+):", r"\1/", url)
    url = re.sub(r"^[a-z+]+://", "", url)
    url = re.sub(r"^[^@/]+@", "", url)
    return url.rstrip("/").removesuffix(".git")


def sanitize(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_")


# --- image references ----------------------------------------------------------

_IMAGE_REF = re.compile(
    r"^(?:[a-z0-9][a-z0-9.-]*(?::[0-9]+)?/)?"      # registry (or first path part)
    r"[a-z0-9][a-z0-9._/-]*"                         # path
    r"(?::[A-Za-z0-9_][A-Za-z0-9_.+-]{0,127})?"      # tag
    r"(?:@sha256:[a-f0-9]{64})?$")                   # digest
_FLAG_IMAGE = re.compile(r"^--[\w.-]*(?:image|reloader)[\w.-]*=(\S+)$")


def is_image_ref(value: object) -> bool:
    return isinstance(value, str) and bool(_IMAGE_REF.match(value)) and not value.endswith("/")


def normalize_image(ref: str) -> str:
    """registry/path[:tag][@digest] with Docker Hub's defaults written out."""
    name, digest = ref, ""
    if "@" in ref:
        name, digest = ref.split("@", 1)
        digest = "@" + digest
    tag = ""
    if ":" in name.rsplit("/", 1)[-1]:
        name, tag = name.rsplit(":", 1)
        tag = ":" + tag
    first, _, rest = name.partition("/")
    if rest and ("." in first or ":" in first or first == "localhost"):
        domain, path = first, rest
    else:
        domain, path = "docker.io", name
    if domain in ("index.docker.io", "registry-1.docker.io"):
        domain = "docker.io"
    if domain == "docker.io" and "/" not in path:
        path = "library/" + path
    if not tag and not digest:
        tag = ":latest"
    return f"{domain}/{path}{tag}{digest}"


def source_reference(normalized: str) -> str:
    """What skopeo reads: by digest when there is one (it refuses tag+digest)."""
    if "@" in normalized:
        name, digest = normalized.split("@", 1)
        if ":" in name.rsplit("/", 1)[-1]:
            name = name.rsplit(":", 1)[0]
        return f"docker://{name}@{digest}"
    return f"docker://{normalized}"


def images_in(node: object, found: set[str]) -> None:
    """Every image a manifest names: `image:` (string or repository/tag), CNPG's
    `imageName`, `*IMAGE*` environment variables (operators' defaults) and
    `--…image…=`/`--…reloader…=` arguments (the Prometheus operator's)."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("image", "imageName") and is_image_ref(value):
                found.add(value)
            elif key == "image" and isinstance(value, dict) and isinstance(value.get("repository"), str):
                reference = value["repository"]
                if isinstance(value.get("registry"), str) and value["registry"]:
                    reference = f"{value['registry']}/{reference}"
                if value.get("tag"):
                    reference += f":{value['tag']}"
                if value.get("digest"):
                    reference += f"@{value['digest']}"
                if is_image_ref(reference):
                    found.add(reference)
            elif key == "env" and isinstance(value, list):
                for item in value:
                    if (isinstance(item, dict) and "IMAGE" in str(item.get("name", "")).upper()
                            and is_image_ref(item.get("value")) and "/" in item["value"]
                            and (":" in item["value"] or "@" in item["value"])):
                        found.add(item["value"])
            elif key in ("args", "command") and isinstance(value, list):
                for item in value:
                    match = _FLAG_IMAGE.match(item) if isinstance(item, str) else None
                    if match and is_image_ref(match.group(1)) and "/" in match.group(1):
                        found.add(match.group(1))
            images_in(value, found)
    elif isinstance(node, list):
        for item in node:
            images_in(item, found)


def argo_image_overrides(app_source: dict) -> set[str]:
    """Images an Application's `kustomize.images` ([old=]new[:tag|@digest]) brings."""
    found = set()
    for entry in (app_source.get("kustomize") or {}).get("images") or []:
        new = str(entry).split("=", 1)[-1]
        if is_image_ref(new):
            found.add(new)
    return found


# --- charts --------------------------------------------------------------------

_HELM_VALUE_FLAGS = {"--repo", "--version", "--untardir", "-d", "--destination", "--username",
                     "--password", "--ca-file", "--cert-file", "--key-file", "--keyring"}


def chart_from_helm_args(args: list[str]) -> tuple[str, str, str] | None:
    """(repo, chart, version) of a `helm pull` kustomize ran, else None."""
    if not args or args[0] != "pull":
        return None
    repo = version = ""
    positional = []
    index = 1
    while index < len(args):
        arg = args[index]
        if "=" in arg and arg.split("=", 1)[0] in _HELM_VALUE_FLAGS:
            flag, value = arg.split("=", 1)
            index += 1
        elif arg in _HELM_VALUE_FLAGS:
            flag, value = arg, args[index + 1] if index + 1 < len(args) else ""
            index += 2
        else:
            if not arg.startswith("-"):
                positional.append(arg)
            index += 1
            continue
        if flag == "--repo":
            repo = value
        elif flag == "--version":
            version = value
    if not positional:
        return None
    chart = positional[0]
    if chart.startswith("oci://"):
        repo, _, chart = chart.rpartition("/")
    return repo, chart, version


def chart_pull_ref(repo: str, chart: str) -> list[str]:
    if repo.startswith("oci://"):
        return [f"{repo.rstrip('/')}/{chart}"]
    if "://" not in repo:  # Argo CD names OCI Helm repositories without a scheme
        return [f"oci://{repo.rstrip('/')}/{chart}"]
    return [chart, "--repo", repo]


class Charts:
    """Chart archives under one directory, indexed in charts.tsv."""

    def __init__(self, directory: Path, env: dict | None = None):
        self.directory = directory
        self.env = env
        self.index: dict[tuple[str, str, str], str] = {}
        tsv = directory / "charts.tsv"
        if tsv.exists():
            for line in tsv.read_text().splitlines()[1:]:
                repo, chart, version, file = line.split("\t")
                if (directory / file).exists():
                    self.index[(repo, chart, version)] = file

    def get(self, repo: str, chart: str, version: str) -> Path:
        key = (repo, chart, version)
        if key not in self.index:
            target = self.directory / sanitize(normalize_repo_url(repo))
            target.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as pulled:
                cmd = ["helm", "pull", *chart_pull_ref(repo, chart), "-d", pulled]
                if version:
                    cmd += ["--version", version]
                for attempt in range(4):  # registries rate-limit bursts (429)
                    result = run(cmd, env=self.env, check=attempt == 3)
                    if result.returncode == 0:
                        break
                    time.sleep(5 * (attempt + 1))
                (archive,) = Path(pulled).iterdir()
                shutil.move(str(archive), target / archive.name)
            self.index[key] = str((target / archive.name).relative_to(self.directory))
            self.save()
        return self.directory / self.index[key]

    def save(self) -> None:
        lines = ["repo\tchart\tversion\tfile"] + [
            "\t".join([*key, file]) for key, file in sorted(self.index.items())]
        (self.directory / "charts.tsv").write_text("\n".join(lines) + "\n")


# --- rendering -----------------------------------------------------------------


class Renderer:
    """Renders sources the way Argo CD's repo server does (kustomize with
    --enable-helm, or helm template), recording every chart kustomize pulls."""

    def __init__(self, work: Path, charts: Charts, kube_version: str):
        self.work = work
        self.charts = charts
        self.kube_version = kube_version
        self.helm_log = work / "helm-calls.log"
        self.helm_log.touch()
        self.wrapper = work / "helm-logging"
        real_helm = shutil.which("helm") or "helm"
        log = shlex.quote(str(self.helm_log))
        # Kustomize gives helm an environment of its own, so the wrapper sets
        # what it needs itself rather than relying on what it inherits.
        self.wrapper.write_text(
            "#!/bin/sh\n"
            f"export DOCKER_CONFIG={shlex.quote(ANONYMOUS['DOCKER_CONFIG'])}\n"
            f"export HELM_REGISTRY_CONFIG={shlex.quote(ANONYMOUS['HELM_REGISTRY_CONFIG'])}\n"
            f"printf '%s\\t' \"$@\" >> {log}\n"
            f"printf '\\n' >> {log}\n"
            f"exec {shlex.quote(real_helm)} \"$@\"\n")
        self.wrapper.chmod(0o755)
        self.pulled: set[tuple[str, str, str]] = set()

    def kustomize(self, directory: Path, recurse: bool = False) -> str:
        if not any((directory / name).exists()
                   for name in ("kustomization.yaml", "kustomization.yml", "Kustomization")):
            # Argo CD applies a directory without a kustomization as plain manifests.
            pattern = "**/*" if recurse else "*"
            return "\n---\n".join(path.read_text() for path in sorted(directory.glob(pattern))
                                  if path.suffix in (".yaml", ".yml", ".json"))
        before = self.helm_log.read_text()
        for attempt in range(3):  # remote bases and charts come over the network
            result = run(["kubectl", "kustomize", "--enable-helm", "--helm-command", str(self.wrapper),
                          str(directory)], check=attempt == 2)
            if result.returncode == 0:
                break
            time.sleep(10 * (attempt + 1))
        for line in self.helm_log.read_text()[len(before):].splitlines():
            chart = chart_from_helm_args(line.rstrip("\t").split("\t"))
            if chart:
                self.pulled.add(chart)
        return result.stdout

    def helm(self, name: str, namespace: str, source: dict) -> str:
        archive = self.charts.get(source["repoURL"], source["chart"], str(source.get("targetRevision", "")))
        helm = source.get("helm") or {}
        cmd = ["helm", "template", helm.get("releaseName") or name, str(archive),
               "--namespace", namespace or "default", "--kube-version", self.kube_version]
        values_dir = self.work / "values" / sanitize(name)
        values_dir.mkdir(parents=True, exist_ok=True)
        if helm.get("values"):
            (values_dir / "values.yaml").write_text(helm["values"])
            cmd += ["--values", str(values_dir / "values.yaml")]
        if helm.get("valuesObject"):
            (values_dir / "values-object.yaml").write_text(yaml.safe_dump(helm["valuesObject"]))
            cmd += ["--values", str(values_dir / "values-object.yaml")]
        if helm.get("valueFiles"):
            warn(f"{name}: valueFiles are not read; images they set may be missing")
        for parameter in helm.get("parameters") or []:
            flag = "--set-string" if parameter.get("forceString") else "--set"
            cmd += [flag, f"{parameter['name']}={parameter['value']}"]
        return run(cmd, env=helm_env()).stdout


def export_tree(repo: Path, commit: str, destination: Path) -> Path:
    if not destination.exists():
        destination.mkdir(parents=True)
        archive = destination.with_suffix(".tar")
        run(["git", "-C", str(repo), "archive", "--format=tar", "-o", str(archive), commit])
        run(["tar", "-xf", str(archive), "-C", str(destination)])
        archive.unlink()
    return destination


def resolve_commit(repo: Path, ref: str) -> str:
    for candidate in (ref, f"origin/{ref}"):
        found = git(repo, "rev-parse", "--verify", "--quiet", f"{candidate}^{{commit}}", check=False)
        if found:
            return found
    say(f"fetching {ref} into {repo}")
    git(repo, "fetch", "--quiet", "origin", ref)
    return git(repo, "rev-parse", "FETCH_HEAD^{commit}")


def base_ref_of(applications: list[dict], overlay_tree: Path) -> str | None:
    """The base commit an overlay runs: its pinned base Applications, else the
    `?ref=` of its root kustomization."""
    base = normalize_repo_url(BASE_REPO_URL)
    revisions = {source.get("targetRevision") for app in applications for source in sources_of(app)
                 if normalize_repo_url(source.get("repoURL", "")) == base}
    revisions.discard("HEAD")
    revisions.discard(None)
    if len(revisions) == 1:
        return revisions.pop()
    root = overlay_tree / "kustomization.yaml"
    if root.exists():
        match = re.search(r"smallworlds\.git/infrastructure/kubernetes/?\?ref=([\w./-]+)", root.read_text())
        if match:
            return match.group(1)
    return None


def sources_of(app: dict) -> list[dict]:
    spec = app.get("spec") or {}
    return spec.get("sources") or ([spec["source"]] if spec.get("source") else [])


# --- downloads -----------------------------------------------------------------


def parse_pins(text: str) -> dict[str, str]:
    pins = {}
    for line in text.splitlines():
        match = re.match(r"^([A-Z0-9_]+)=(\S+)$", line.strip())
        if match:
            pins[match.group(1)] = match.group(2)
    return pins


def download(url: str, destination: Path, sha256: str | None = None) -> Path:
    if destination.exists() and (sha256 is None or sha256_of(destination) == sha256):
        return destination
    partial = destination.with_name(destination.name + ".part")
    run(["curl", "-fsSL", "--retry", "5", "--retry-all-errors", "--retry-delay", "5",
         "-o", str(partial), url])
    if sha256 and sha256_of(partial) != sha256:
        partial.unlink()
        raise BundleError(f"{url} does not have its pinned SHA-256 {sha256}")
    partial.replace(destination)
    return destination


def k3s_files(arch: str) -> tuple[str, str, str]:
    """(binary, air-gap archive, checksum file) names on a K3s release."""
    binary = "k3s" if arch == "amd64" else f"k3s-{arch}"
    return binary, f"k3s-airgap-images-{arch}.tar.zst", f"sha256sum-{arch}.txt"


def fetch_bootstrap(pins: dict[str, str], arch: str, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    download(pins["K3S_INSTALLER_URL"], directory / "k3s-install.sh", pins["K3S_INSTALLER_SHA256"])
    manifest = download(pins["ARGOCD_MANIFEST_URL"], directory / "argocd-install.yaml",
                        pins["ARGOCD_MANIFEST_SHA256"])
    release = f"{K3S_RELEASES}/{urllib.parse.quote(pins['K3S_VERSION'], safe='')}"
    binary, airgap, sums = k3s_files(arch)
    sums_file = download(f"{release}/{sums}", directory / sums)
    expected = dict(reversed(line.split()) for line in sums_file.read_text().splitlines() if line.strip())
    for name in (binary, airgap):
        if name not in expected:
            raise BundleError(f"K3s {pins['K3S_VERSION']} publishes no {name}")
        download(f"{release}/{name}", directory / name, expected[name])
    return manifest


# --- images --------------------------------------------------------------------


def stored_images(layout: Path) -> set[str]:
    index = layout / "index.json"
    if not index.exists():
        return set()
    import json
    return {entry.get("annotations", {}).get("org.opencontainers.image.ref.name", "")
            for entry in json.loads(index.read_text()).get("manifests", [])}


def copy_image(normalized: str, layout: Path, arch: str) -> str | None:
    """Copy one image into the OCI layout; returns an error text or None.

    A digest-pinned reference names a multi-arch index, so all of it is kept
    (otherwise the digest would no longer exist); a tag keeps one architecture."""
    cmd = ["skopeo", "copy", "--quiet", "--retry-times", "3", "--preserve-digests"]
    cmd += ["--multi-arch", "all"] if "@" in normalized else [
        "--override-os", "linux", "--override-arch", arch]
    cmd += [source_reference(normalized), f"oci:{layout}:{normalized}"]
    result = run(cmd, check=False)
    if result.returncode != 0 and re.search(r"unauthorized|invalid username|denied", result.stderr, re.I):
        # A stale stored login makes Docker Hub refuse what it serves anonymously.
        result = run(cmd[:2] + ["--src-no-creds"] + cmd[2:], check=False)
    return None if result.returncode == 0 else result.stderr.strip().splitlines()[-1]


def registry_targets(images: list[str]) -> list[str]:
    return sorted({image.split("/", 1)[0] for image in images})


# --- the bundle's own files ----------------------------------------------------

PUSH_IMAGES = r"""#!/bin/sh
# Copy every image of this bundle into a registry on your network and print the
# /etc/rancher/k3s/registries.yaml that sends K3s there. Images are stored under
# <registry>/<upstream registry>/<path>, so docker.io/grafana/loki and
# ghcr.io/grafana/loki cannot collide; the printed rewrite rules map them back.
#
#   ./push-images.sh 192.168.1.10:5000
set -eu
REGISTRY=${1:?usage: $0 <registry host:port>}
HERE=$(cd "$(dirname "$0")" && pwd)
failed=0
while IFS= read -r ref; do
    [ -n "$ref" ] || continue
    domain=${ref%%/*}
    rest=${ref#*/}
    case "$rest" in
        *@sha256:*) name=${rest%%@*}; dest="$REGISTRY/$domain/${name%:*}@${rest#*@}" ;;
        *) dest="$REGISTRY/$domain/$rest" ;;
    esac
    echo ">>> $ref"
    skopeo copy --quiet --all --preserve-digests --dest-tls-verify=false \
        "oci:$HERE/images/oci:$ref" "docker://$dest" || failed=$((failed + 1))
done < "$HERE/images/images.txt"
echo
echo "# /etc/rancher/k3s/registries.yaml (then: systemctl restart k3s)"
echo "mirrors:"
cut -d/ -f1 "$HERE/images/images.txt" | sort -u | while read -r domain; do
    printf '  "%s":\n    endpoint:\n      - "http://%s"\n    rewrite:\n      "^(.*)$": "%s/$1"\n' \
        "$domain" "$REGISTRY" "$domain"
done
[ "$failed" -eq 0 ] || { echo "!!! $failed image(s) failed" >&2; exit 1; }
"""


def readme(facts: dict) -> str:
    return f"""# SmallWorlds offline bundle

Made {facts['date']} by `admin-tools/make-offline-bundle.py` for the overlay
`{facts['overlay_url']}` at `{facts['overlay_commit']}`, which runs the base at
`{facts['base_commit']}`. Architecture: `{facts['arch']}`.
{facts['applications']} Applications, {facts['charts']} Helm charts, {facts['images']} container images.

## What is in here

| Path | Contents |
|---|---|
| `git/smallworlds.bundle` | The base repository; branch `offline-base` is the commit this overlay runs |
| `git/overlay.bundle` | The overlay repository; branch `offline-overlay` is the commit bundled |
| `bootstrap/` | `bootstrap-pins.env` of that commit, the K3s installer, `{facts['k3s_binary']}`, `{facts['k3s_airgap']}`, `argocd-install.yaml` |
| `charts/` | Every Helm chart, listed in `charts/charts.tsv` |
| `images/oci/` | Every container image (one OCI layout), listed in `images/images.txt`; `images/images.tsv` says which Application needs it |
| `images/registry.tar` | `{REGISTRY_IMAGE}` as a Docker archive, to serve the images from |
| `rendered/` | What each Application rendered to when the bundle was made |
| `push-images.sh` | Copies `images/oci/` into a registry and prints K3s' `registries.yaml` |

Check it after copying: `sha256sum -c SHA256SUMS` (the OCI layout checks
itself: every blob is named by its digest).

## Using it on a machine without internet

1. **K3s.** As root on the server:
   `install -m 755 bootstrap/{facts['k3s_binary']} /usr/local/bin/k3s`,
   `mkdir -p /var/lib/rancher/k3s/agent/images && cp bootstrap/{facts['k3s_airgap']} /var/lib/rancher/k3s/agent/images/`,
   then run the installer with `INSTALL_K3S_SKIP_DOWNLOAD=true`
   (and `INSTALL_K3S_SKIP_SELINUX_RPM=true` on Fedora/RHEL, with `k3s-selinux`
   installed from your own package mirror).
2. **Registry.** `podman load -i images/registry.tar` (or `docker load`), then
   `podman run -d --restart=always -p 5000:5000 -v /srv/registry:/var/lib/registry {REGISTRY_IMAGE}`.
   `./push-images.sh <server-ip>:5000` fills it and prints the
   `/etc/rancher/k3s/registries.yaml` to install; restart K3s afterwards.
3. **Git.** `git clone --mirror git/smallworlds.bundle` and the same for the
   overlay, served from a git server on the LAN that does not run inside the
   cluster (Argo CD needs it before anything else exists).
4. **Charts.** Serve `charts/` as a Helm repository (`helm repo index charts/`
   and any web server), or vendor them into the repositories.

## Not in here — keep these separately

- **Secrets**: `.smallworlds-cache.env` of the installer, `~/.smallworlds/`
  (kubeconfigs, hosts line, `cert-backups/`), and the cluster's Secrets.
  Keep them encrypted, apart from this bundle.
- **Data**: the backup disk (`BACKUP_DIR`) is what a restore reads; see
  `doc/storage-and-backup.md` §7.5 and §7.6.
- **Operating system packages**: `curl`, `git`, `nftables`, `python3`,
  `skopeo`, `podman`, and `k3s-selinux` where SELinux enforces.
- **Immich's machine-learning models**: downloaded at first use; copy the
  model cache of a running cluster if you need smart search offline.

## Still needing internet in SmallWorlds itself

The installer does not use this bundle yet. Before an offline install works:
`bootstrap-local-node.sh` downloads K3s and Argo CD itself; the base
Applications name `{BASE_REPO_URL}` and the overlay names its own remote, so
both must point at your LAN git server; and certificates come from Let's
Encrypt through Hetzner DNS, while self-signed certificates break single
sign-on (`doc/local-deployment.md`, "TLS"). A private certificate authority
trusted by every application and device is the missing piece.
"""


def write_checksums(out: Path) -> None:
    lines = []
    for path in sorted(out.rglob("*")):
        relative = path.relative_to(out)
        if (path.is_file() and relative.parts[:2] != ("images", "oci")
                and relative.name != "SHA256SUMS" and not relative.name.endswith(".part")):
            lines.append(f"{sha256_of(path)}  {relative}")
    (out / "SHA256SUMS").write_text("\n".join(lines) + "\n")


def bundle_repo(repo: Path, destination: Path, pins: dict[str, str], work: Path) -> None:
    """A bundle of the published branches, the tags, and `pins` as branches —
    through a scratch bare repository, so nothing in `repo` changes."""
    bare = work / f"bare-{destination.stem}"
    run(["git", "init", "--quiet", "--bare", str(bare)])
    remote_refs = [ref for ref in git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes/origin").split()
                   if ref != "refs/remotes/origin/HEAD"]
    refspecs = ([f"+{ref}:refs/heads/{ref.removeprefix('refs/remotes/origin/')}" for ref in remote_refs]
                or ["+refs/heads/*:refs/heads/*"])
    refspecs += ["+refs/tags/*:refs/tags/*"] + [f"+{commit}:refs/heads/{name}" for name, commit in pins.items()]
    git(repo, "push", "--quiet", "--no-verify", str(bare), *refspecs)
    destination.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "-C", str(bare), "bundle", "create", "--quiet", str(destination), "--all"])
    run(["git", "-C", str(bare), "bundle", "verify", "--quiet", str(destination)])


# --- main ----------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--overlay", required=True, help="checkout of the overlay repository")
    parser.add_argument("--out", help="bundle directory (created, or refreshed if it exists)")
    parser.add_argument("--base-repo", default=str(REPO_ROOT), help="checkout of the base (default: this one)")
    parser.add_argument("--base-ref", help="base commit, when the overlay does not say")
    parser.add_argument("--kubeconfig", help="also take the images a running cluster uses")
    parser.add_argument("--arch", default="amd64", choices=["amd64", "arm64"])
    parser.add_argument("--list-only", action="store_true", help="print what would be bundled")
    parser.add_argument("--skip-images", action="store_true", help="everything but the images")
    args = parser.parse_args(argv)
    if not args.list_only and not args.out:
        parser.error("--out is required unless --list-only")

    if yaml is None:
        raise BundleError("needs PyYAML (dnf install python3-pyyaml, or pip install pyyaml)")
    needed = ["git", "kubectl", "helm", "curl", "tar"] + ([] if args.list_only or args.skip_images else ["skopeo"])
    missing = [tool for tool in needed if not shutil.which(tool)]
    if missing:
        raise BundleError("missing tools: " + ", ".join(missing))

    overlay = Path(args.overlay).expanduser().resolve()
    base = Path(args.base_repo).expanduser().resolve()
    work = Path(tempfile.mkdtemp(prefix="sw-offline-"))
    (work / "anonymous").mkdir()
    ANONYMOUS.update(DOCKER_CONFIG=str(work / "anonymous"),
                     HELM_REGISTRY_CONFIG=str(work / "anonymous" / "registry.json"))
    try:
        return build(args, overlay, base, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def build(args, overlay: Path, base: Path, work: Path) -> int:
    out = Path(args.out).expanduser().resolve() if args.out else work / "out"
    out.mkdir(parents=True, exist_ok=True)

    # 1. The overlay, as Argo CD reads it: committed and pushed.
    overlay_commit = git(overlay, "rev-parse", "HEAD")
    overlay_url = git(overlay, "remote", "get-url", "origin", check=False) or "(no origin)"
    if git(overlay, "status", "--porcelain", "--untracked-files=no"):
        warn("the overlay has uncommitted changes; the bundle takes the last commit")
    if git(overlay, "rev-list", "--count", "@{u}..HEAD", check=False) not in ("", "0"):
        warn("the overlay has commits that are not pushed; Argo CD would not see them")
    overlay_tree = export_tree(overlay, overlay_commit, work / "src" / "overlay")
    say(f"overlay {overlay_url} at {overlay_commit[:12]}")

    (out / "charts").mkdir(exist_ok=True)
    charts = Charts(out / "charts", helm_env())

    # The base commit decides the K3s version helm templates against, so read the
    # pins before rendering anything but the root.
    renderer = Renderer(work, charts, "1.36.0")
    root_text = renderer.kustomize(overlay_tree)
    root_docs = load_docs(root_text)
    applications = [doc for doc in root_docs if doc.get("kind") == "Application"]
    base_ref = args.base_ref or base_ref_of(applications, overlay_tree)
    if not base_ref:
        raise BundleError("cannot tell which base commit the overlay runs; pass --base-ref")
    base_commit = resolve_commit(base, base_ref)
    say(f"base at {base_commit[:12]} ({base_ref})")
    pins = parse_pins(git(base, "show", f"{base_commit}:infrastructure/bootstrap-pins.env"))
    renderer.kube_version = pins["K3S_VERSION"].lstrip("v").split("+")[0]

    # 2. Render every Application and collect its images.
    rendered_dir = out / "rendered"
    rendered_dir.mkdir(exist_ok=True)
    (rendered_dir / "_root.yaml").write_text(root_text)
    needs: dict[str, set[str]] = {}

    def need(found: set[str], who: str) -> None:
        for image in found:
            needs.setdefault(normalize_image(image), set()).add(who)

    root_images: set[str] = set()
    images_in(root_docs, root_images)
    need(root_images, "root")
    overlay_key, base_key = normalize_repo_url(overlay_url), normalize_repo_url(BASE_REPO_URL)
    for app in sorted(applications, key=lambda doc: doc["metadata"]["name"]):
        name = app["metadata"]["name"]
        namespace = ((app.get("spec") or {}).get("destination") or {}).get("namespace", "")
        texts = []
        for source in sources_of(app):
            if source.get("chart"):
                texts.append(renderer.helm(name, namespace, source))
                continue
            repo_key = normalize_repo_url(source.get("repoURL", ""))
            if repo_key == overlay_key:
                tree = overlay_tree
            elif repo_key == base_key:
                revision = source.get("targetRevision") or "HEAD"
                commit = base_commit if revision == "HEAD" else resolve_commit(base, revision)
                tree = export_tree(base, commit, work / "src" / f"base-{commit[:12]}")
            else:
                warn(f"{name}: {source.get('repoURL')} is neither the base nor the overlay; skipped")
                continue
            recurse = bool((source.get("directory") or {}).get("recurse"))
            texts.append(renderer.kustomize(tree / source.get("path", ""), recurse))
            need(argo_image_overrides(source), name)
        text = "\n---\n".join(texts)
        (rendered_dir / f"{sanitize(name)}.yaml").write_text(text)
        found: set[str] = set()
        images_in(load_docs(text), found)
        need(found, name)
        say(f"rendered {name}: {len(found)} images")

    # 3. What every node installs before Argo CD, and Argo CD's own images.
    bootstrap = out / "bootstrap"
    if args.list_only:
        manifest = download(pins["ARGOCD_MANIFEST_URL"], work / "argocd-install.yaml",
                            pins["ARGOCD_MANIFEST_SHA256"])
    else:
        say(f"K3s {pins['K3S_VERSION']} and Argo CD {pins['ARGOCD_VERSION']}")
        manifest = fetch_bootstrap(pins, args.arch, bootstrap)
        (bootstrap / "bootstrap-pins.env").write_text(
            git(base, "show", f"{base_commit}:infrastructure/bootstrap-pins.env") + "\n")
    argocd_images: set[str] = set()
    images_in(load_docs(manifest.read_text()), argocd_images)
    need(argocd_images, "argocd")
    need({REGISTRY_IMAGE}, "offline-registry")

    if args.kubeconfig:
        import json
        pods = json.loads(run(["kubectl", "--kubeconfig", args.kubeconfig, "get", "pods", "-A", "-o", "json"]).stdout)
        live = {container["image"] for pod in pods["items"]
                for kind in ("containers", "initContainers", "ephemeralContainers")
                for container in pod["spec"].get(kind) or []}
        only_live = {normalize_image(image) for image in live} - set(needs)
        need(live, "running-cluster")
        if only_live:
            say(f"{len(only_live)} images only the running cluster names: " + ", ".join(sorted(only_live)))

    # 4. Charts kustomize pulled while rendering (Applications' own are in already).
    for repo, chart, version in sorted(renderer.pulled):
        charts.get(repo, chart, version)
    images = sorted(needs)

    if args.list_only:
        print("\n# charts")
        for (repo, chart, version) in sorted(charts.index):
            print(f"{repo}\t{chart}\t{version}")
        print("\n# images")
        for image in images:
            print(f"{image}\t{','.join(sorted(needs[image]))}")
        return 0

    # 5. Git.
    say("git bundles")
    bundle_repo(base, out / "git" / "smallworlds.bundle", {"offline-base": base_commit}, work)
    bundle_repo(overlay, out / "git" / "overlay.bundle", {"offline-overlay": overlay_commit}, work)

    # 6. Images.
    image_dir = out / "images"
    layout = image_dir / "oci"
    image_dir.mkdir(exist_ok=True)
    (image_dir / "images.txt").write_text("\n".join(images) + "\n")
    (image_dir / "images.tsv").write_text("".join(
        f"{image}\t{','.join(sorted(needs[image]))}\n" for image in images))
    failures = {}
    if args.skip_images:
        warn("--skip-images: images/oci is not filled")
    else:
        have = stored_images(layout)
        todo = [image for image in images if image not in have]
        say(f"images: {len(images) - len(todo)} already stored, {len(todo)} to copy")
        for number, image in enumerate(todo, 1):
            say(f"[{number}/{len(todo)}] {image}")
            error = copy_image(image, layout, args.arch)
            if error:
                failures[image] = error
                warn(f"{image}: {error}")
        registry_tar = image_dir / "registry.tar"
        if not registry_tar.exists():
            run(["skopeo", "copy", "--quiet", f"oci:{layout}:{REGISTRY_IMAGE}",
                 f"docker-archive:{registry_tar}:{REGISTRY_IMAGE}"])

    # 7. The bundle's own files.
    push = out / "push-images.sh"
    push.write_text(PUSH_IMAGES)
    push.chmod(0o755)
    binary, airgap, _ = k3s_files(args.arch)
    from datetime import datetime, timezone
    (out / "README.md").write_text(readme({
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "overlay_url": overlay_url, "overlay_commit": overlay_commit, "base_commit": base_commit,
        "arch": args.arch, "applications": len(applications), "charts": len(charts.index),
        "images": len(images), "k3s_binary": binary, "k3s_airgap": airgap}))
    write_checksums(out)

    say(f"bundle in {out}: {len(applications)} Applications, {len(charts.index)} charts, "
        f"{len(images)} images")
    if failures:
        warn(f"{len(failures)} images could not be copied; run again to retry:")
        for image, error in failures.items():
            warn(f"  {image}: {error}")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BundleError as error:
        warn(str(error))
        sys.exit(1)
