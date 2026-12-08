#!/usr/bin/env python3
"""Make the Offline Bundle: every file an install of SmallWorlds downloads (docs/adr/0069).

    ./admin-tools/make-offline-bundle.py --out /run/media/me/usb/smallworlds-offline [--ref <commit|tag>]
                                         [--arch amd64|arm64]

Run it on a machine with internet. It takes the base at one commit (default:
this checkout's HEAD; choose one Ring 0 verified) and stores, for every Platform
Service and Community Application that commit supports, for one architecture
(--arch: amd64, the default, or arm64 — an Apple Silicon Mac's Linux VM, a
Raspberry Pi 5):

  git/smallworlds.bundle   the base repository; branch `offline-base` is the commit
  bootstrap/               K3s binary, air-gap archive and installer, Argo CD manifest,
                           bootstrap-pins.env (all checked against the Bootstrap Pins)
  charts/                  every Helm chart, charts.tsv says where each one is used
  remote/                  files kustomizations name by URL, remote.tsv says where
  applications.json        every Application's sources, in JSON (the node has no PyYAML)
  schemas/                 JSON schemas charts' values.schema.json reach by URL
                           (Helm fetches them to validate values); embedded into
                           the charts under their own $id when they are placed
  images/                  one archive per image, images.tsv says which and for what
  extras/nextcloud-apps/   the app-store apps Nextcloud's jobs install
  extras/ml-cache/         Gallery's default machine-learning models, laid out as its
                           /cache (proven: the image loads them all with no network)
  extras/tools/            age, which decrypts a data export's secrets offline
  architecture             the one word amd64 or arm64; a bundle without it is amd64
  README.md, SHA256SUMS

Choices this bundle makes for now (ADR 0069, Operator's decision 2026-12-02):
photos are Gallery (the `immich` Application reads tenants/gallery), the office
suite is Euro-Office (Collabora and Nextcloud's `richdocuments` are left out).

An image archive is an OCI layout holding the image's index or manifest list
byte for byte with only its instance for the bundle's architecture in it, so a
digest the manifests pin stays valid. The offline install imports each with
`ctr images import --platform linux/<arch>` (not K3s's agent/images directory,
which drops large layers). An image pinned to one platform's manifest instead
of its index cannot be bundled for another: pin the index.

Gallery's models are fetched by the ML image for the machine running this tool,
whatever --arch is: what is kept are the model files, which are the same for
every architecture; the graphs the service prepares for its own CPU are removed.

One directory holds one architecture: running it again into the same directory
fetches only what is missing, and refuses another --arch. Before
it finishes it renders every Application from the bundle alone, in a network
namespace without network (`unshare -rn`), and fails if one needs the internet.

Needs: git, kubectl, helm, curl, skopeo, tar, unshare, docker or podman (for the
models) and Python's PyYAML. Tests: admin-tools/test-offline-bundle.py.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

try:
    import yaml
except ImportError:  # checked in main(); the tests need no PyYAML
    yaml = None

REPO_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("base_repo", Path(__file__).resolve().parent / "lib" / "base_repo.py")
base_repo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base_repo)
# The base by every address it has had (lib/base_repo.py), as normalize_repo_url spells it.
BASE_REPO_KEYS = {f"github.com/{slug}" for slug in base_repo.SLUGS}
K3S_RELEASES = "https://github.com/k3s-io/k3s/releases/download"
NEXTCLOUD_APPS_API = "https://apps.nextcloud.com/api/v1/platform/{version}/apps.json"
ARCHITECTURES = ("amd64", "arm64")
ARCHITECTURE_FILE = "architecture"

# What "every application" means for now (docs/adr/0069).
EXCLUDED_APPLICATIONS = {
    "canary-follower": "Ring 0 only",
    "collabora": "the office suite is Euro-Office",
}
APPLICATION_PATHS = {"immich": "infrastructure/kubernetes/tenants/gallery"}  # photos are Gallery
EXCLUDED_NEXTCLOUD_APPS = {"richdocuments": "Collabora's connector"}
# age decrypts the data export's secrets offline (the node may not have it).
# Pinned like the Bootstrap Pins; the digest is the one GitHub lists for the asset.
AGE_URL = "https://github.com/FiloSottile/age/releases/download/v1.3.1/age-v1.3.1-linux-{arch}.tar.gz"
AGE_SHA256 = {
    "amd64": "bdc69c09cbdd6cf8b1f333d372a1f58247b3a33146406333e30c0f26e8f51377",
    "arm64": "c6878a324421b69e3e20b00ba17c04bc5c6dab0030cfe55bf8f68fa8d9e9093a",
}

# Gallery's default models (open-noodle/gallery server/src/dtos/config.dto.ts):
# search, faces and text are on by default; its own pet and depth models are off.
ML_IMAGE = "ghcr.io/open-noodle/gallery-ml"
ML_PRELOAD = {
    "MACHINE_LEARNING_PRELOAD__CLIP__TEXTUAL": "ViT-B-32__openai",
    "MACHINE_LEARNING_PRELOAD__CLIP__VISUAL": "ViT-B-32__openai",
    "MACHINE_LEARNING_PRELOAD__FACIAL_RECOGNITION__DETECTION": "buffalo_l",
    "MACHINE_LEARNING_PRELOAD__FACIAL_RECOGNITION__RECOGNITION": "buffalo_l",
    "MACHINE_LEARNING_PRELOAD__OCR__DETECTION": "PP-OCRv5_mobile",
    "MACHINE_LEARNING_PRELOAD__OCR__RECOGNITION": "PP-OCRv5_mobile",
}

# Every chart and image is public. Registries nevertheless get a stored login
# when one exists, and an expired one turns a public pull into "denied"; so
# helm, skopeo's retries and the container engine run without any.
ANONYMOUS: dict[str, str] = {}

# --- small helpers -------------------------------------------------------------


class BundleError(Exception):
    pass


def say(message: str) -> None:
    print(f">>> {message}", flush=True)


def warn(message: str) -> None:
    print(f"!!! {message}", file=sys.stderr, flush=True)


def run(cmd: list[str], *, env: dict | None = None, check: bool = True,
        timeout: int | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout)
    if check and result.returncode != 0:
        raise BundleError(f"{shlex.join(cmd)} failed:\n{result.stderr.strip()[-1500:]}")
    return result


def retried(cmd: list[str], *, env: dict | None = None, attempts: int = 4) -> subprocess.CompletedProcess:
    """Registries and chart hosts rate-limit bursts (429); wait and try again."""
    for attempt in range(attempts):
        result = run(cmd, env=env, check=attempt == attempts - 1)
        if result.returncode == 0:
            return result
        time.sleep(5 * (attempt + 1))
    return result


def anonymous_env() -> dict:
    return {**os.environ, **ANONYMOUS}


def git(repo: Path, *args: str, check: bool = True) -> str:
    return run(["git", "-c", "core.hooksPath=/dev/null", "-C", str(repo), *args], check=check).stdout.strip()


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


def write_tsv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join("\t".join(row) for row in [header] + sorted(rows)) + "\n")


def read_tsv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    lines = path.read_text().splitlines()
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"))) for line in lines[1:] if line]


def download(url: str, destination: Path, sha256: str | None = None) -> Path:
    if destination.exists() and (sha256 is None or sha256_of(destination) == sha256):
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    run(["curl", "-fsSL", "--retry", "5", "--retry-all-errors", "--retry-delay", "5",
         "--max-time", "1800", "-o", str(partial), url])
    if sha256 and sha256_of(partial) != sha256:
        partial.unlink()
        raise BundleError(f"{url} does not have its pinned SHA-256 {sha256}")
    partial.replace(destination)
    return destination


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


def split_reference(normalized: str) -> tuple[str, str, str]:
    """(repository, tag or '', digest or '') of a normalized reference."""
    name, _, digest = normalized.partition("@")
    repository, tag = name, ""
    if ":" in name.rsplit("/", 1)[-1]:
        repository, tag = name.rsplit(":", 1)
    return repository, tag, digest


def image_name(normalized: str) -> str:
    """The name an imported image carries: the reference without its digest,
    or the digest reference when there is no tag."""
    repository, tag, digest = split_reference(normalized)
    return f"{repository}:{tag}" if tag else f"{repository}@{digest}"


def source_reference(normalized: str) -> str:
    """What skopeo reads: by digest when there is one (it refuses tag+digest)."""
    repository, tag, digest = split_reference(normalized)
    return f"docker://{repository}@{digest}" if digest else f"docker://{repository}:{tag}"


def named_image(value: object) -> str | None:
    """`value` when it is a full image reference (registry path and a tag or digest)."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if is_image_ref(value) and "/" in value and (":" in value or "@" in value) else None


def secret_image(value: object) -> str | None:
    """An image reference stored as a Secret's base64 value."""
    if not isinstance(value, str):
        return None
    try:
        return named_image(base64.b64decode("".join(value.split()), validate=True).decode())
    except (ValueError, UnicodeDecodeError):
        return None


def images_in(node: object, found: set[str]) -> None:
    """Every image a manifest names: `image:` (string or repository/tag), CNPG's
    `imageName`, `*IMAGE*` environment variables (operators' defaults),
    `*IMAGE*` keys of a ConfigMap or Secret (the barman-cloud plugin keeps the
    sidecar it injects into every database pod in a Secret, base64 like any
    Secret value — found by the offline drill) and `--…image…=`/`--…reloader…=`
    arguments (the Prometheus operator's)."""
    if isinstance(node, dict):
        if node.get("kind") in ("ConfigMap", "Secret"):
            for field in ("data", "stringData"):
                for name, value in (node.get(field) or {}).items():
                    if "IMAGE" in str(name).upper():
                        image = named_image(value) or (secret_image(value) if field == "data" else None)
                        if image:
                            found.add(image)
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


# --- which Applications --------------------------------------------------------


def sources_of(app: dict) -> list[dict]:
    spec = app.get("spec") or {}
    return spec.get("sources") or ([spec["source"]] if spec.get("source") else [])


def application_sources(tree: Path) -> list[dict]:
    """Every Application in apps/ as written (no bundle choices applied): name,
    file, sources, and whether this bundle covers it."""
    found = []
    for path in sorted((tree / "infrastructure/kubernetes/apps").glob("*.yaml")):
        for doc in load_docs(path.read_text()):
            if doc.get("kind") == "Application":
                name = doc["metadata"]["name"]
                found.append({"name": name, "file": f"infrastructure/kubernetes/apps/{path.name}",
                              "covered": name not in EXCLUDED_APPLICATIONS, "sources": sources_of(doc)})
    return found


def applications_in(tree: Path) -> tuple[list[dict], list[dict]]:
    """(Applications this bundle covers, other documents in apps/), with the
    bundle's choices applied: exclusions dropped, path overrides set."""
    applications, others = [], []
    for path in sorted((tree / "infrastructure/kubernetes/apps").glob("*.yaml")):
        for doc in load_docs(path.read_text()):
            if doc.get("kind") != "Application":
                others.append(doc)
                continue
            name = doc["metadata"]["name"]
            if name in EXCLUDED_APPLICATIONS:
                continue
            if name in APPLICATION_PATHS:
                for source in sources_of(doc):
                    if source.get("path"):
                        source["path"] = APPLICATION_PATHS[name]
            applications.append(doc)
    return applications, others


# --- charts and remote files ---------------------------------------------------

_HELM_VALUE_FLAGS = {"--repo", "--version", "--untardir", "-d", "--destination", "--username",
                     "--password", "--ca-file", "--cert-file", "--key-file", "--keyring"}


def parse_helm_pull(args: list[str]) -> dict | None:
    """repo, chart, version and untardir of a `helm pull` kustomize ran, else None."""
    if not args or args[0] != "pull":
        return None
    found = {"repo": "", "version": "", "untardir": ""}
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
        key = flag.lstrip("-")
        if key in found:
            found[key] = value
    if not positional:
        return None
    chart = positional[0]
    if chart.startswith("oci://"):
        found["repo"], _, chart = chart.rpartition("/")
    return {**found, "chart": chart}


def chart_home_user(untardir: str, tree: Path) -> str:
    """The kustomization directory (relative to the tree) a pull was for:
    kustomize untars into <dir>/charts/<name>-<version>."""
    try:
        parts = Path(untardir).relative_to(tree).parts
    except ValueError:
        return ""
    return str(Path(*parts[:parts.index("charts")])) if "charts" in parts else str(Path(*parts))


def chart_pull_ref(repo: str, chart: str) -> list[str]:
    if repo.startswith("oci://"):
        return [f"{repo.rstrip('/')}/{chart}"]
    if "://" not in repo:  # Argo CD names OCI Helm repositories without a scheme
        return [f"oci://{repo.rstrip('/')}/{chart}"]
    return [chart, "--repo", repo]


class Charts:
    """Chart archives under charts/, indexed in charts.tsv with where they are used."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.rows: dict[tuple[str, str, str], dict] = {}
        for row in read_tsv(directory / "charts.tsv"):
            if (directory / row["file"]).exists():
                self.rows[(row["repo"], row["chart"], row["version"])] = {
                    "file": row["file"], "used_by": set(filter(None, row["used_by"].split(",")))}

    def get(self, repo: str, chart: str, version: str, used_by: str) -> Path:
        key = (repo, chart, version)
        if key not in self.rows:
            target = self.directory / sanitize(normalize_repo_url(repo))
            target.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory() as pulled:
                cmd = ["helm", "pull", *chart_pull_ref(repo, chart), "-d", pulled]
                if version:
                    cmd += ["--version", version]
                retried(cmd, env=anonymous_env())
                (archive,) = Path(pulled).iterdir()
                shutil.move(str(archive), target / archive.name)
            self.rows[key] = {"file": str((target / archive.name).relative_to(self.directory)), "used_by": set()}
        if used_by:
            self.rows[key]["used_by"].add(used_by)
        self.save()
        return self.directory / self.rows[key]["file"]

    def save(self) -> None:
        write_tsv(self.directory / "charts.tsv", ["repo", "chart", "version", "file", "used_by"],
                  [[*key, row["file"], ",".join(sorted(row["used_by"]))] for key, row in self.rows.items()])


def remote_resources(tree: Path) -> list[tuple[str, str]]:
    """(kustomization dir relative to the tree, URL) for every resource or
    component a kustomization names by URL: kustomize fetches those each time."""
    found = []
    for kustomization in sorted(tree.rglob("kustomization.yaml")):
        if "charts" in kustomization.relative_to(tree).parts:
            continue
        doc = yaml.safe_load(kustomization.read_text()) or {}
        for key in ("resources", "components", "bases"):
            for entry in doc.get(key) or []:
                if isinstance(entry, str) and re.match(r"^https?://", entry):
                    found.append((str(kustomization.parent.relative_to(tree)), entry))
    return found


def json_refs(node: object):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str):
                yield value
            else:
                yield from json_refs(value)
    elif isinstance(node, list):
        for value in node:
            yield from json_refs(value)


def remote_schema_refs(schema: object, base: str = "") -> set[str]:
    """Documents a JSON schema refers to by URL (relative references resolved
    against `base`, the URL the schema itself came from)."""
    found = set()
    for ref in json_refs(schema):
        if ref.startswith("#"):  # within the same document
            continue
        target = (urllib.parse.urljoin(base, ref) if base else ref).split("#")[0]
        if re.match(r"^https?://", target):
            found.add(target)
    return found


def fetch_schemas(chart_archives: list[Path], directory: Path) -> list[list[str]]:
    """Every schema a chart's values.schema.json reaches by URL, with the ones
    those reach in turn. Helm fetches them each time it validates values (the
    Immich chart's points at bjw-s's common library on GitHub, 25 files)."""
    stored = {row["url"]: row["file"] for row in read_tsv(directory / "schemas.tsv")
              if (directory / row["file"]).exists()}
    todo: set[str] = set()
    for archive in chart_archives:
        with tarfile.open(archive) as tar:
            for member in tar.getmembers():
                if member.isfile() and member.name.endswith("values.schema.json"):
                    try:
                        todo |= remote_schema_refs(json.load(tar.extractfile(member)))
                    except json.JSONDecodeError:
                        warn(f"{archive.name}: {member.name} is not JSON")
    seen: set[str] = set()
    while todo:
        url = todo.pop()
        seen.add(url)
        file = stored.get(url) or sanitize(urllib.parse.urlparse(url).netloc + urllib.parse.urlparse(url).path)
        download(url, directory / file)
        stored[url] = file
        todo |= remote_schema_refs(json.loads((directory / file).read_text()), url) - seen
    return [[url, stored[url]] for url in sorted(seen)]


def embed_remote_schemas(chart: Path, schemas: dict[str, Path]) -> int:
    """Make a chart's schemas validate without network: every document they
    reach by URL goes inside them, under its own `$id`, so a validator resolves
    the unchanged references from the embedded copy. (A path cannot work: Helm
    resolves relative references against file:///, and Argo CD renders from a
    random directory.) Returns how many schema files were changed."""
    changed = 0
    for path in sorted(chart.rglob("values.schema.json")):
        schema = json.loads(path.read_text())
        todo, seen = remote_schema_refs(schema), set()
        while todo:
            url = todo.pop()
            seen.add(url)
            if url not in schemas:
                raise BundleError(f"{path}: {url} is not in the bundle")
            todo |= remote_schema_refs(json.loads(schemas[url].read_text()), url) - seen
        if not seen:
            continue
        # draft-07 and older keep subschemas under `definitions`
        key = "definitions" if "draft-0" in str(schema.get("$schema", "")) else "$defs"
        for number, url in enumerate(sorted(seen)):
            document = json.loads(schemas[url].read_text())
            document["$id"] = url
            schema.setdefault(key, {})[f"offline-{number}"] = document
        path.write_text(json.dumps(schema, indent=2))
        changed += 1
    return changed


def is_git_url(url: str) -> bool:
    """A kustomize remote *base* (a git repository) rather than a single file."""
    path = urllib.parse.urlparse(url).path
    return "?ref=" in url or "//" in path or not re.search(r"\.(ya?ml|json)$", path)


# --- rendering -----------------------------------------------------------------


class Renderer:
    """Renders as Argo CD's repo server does (kustomize --enable-helm, or helm
    template), recording every chart kustomize pulls and for which directory."""

    def __init__(self, work: Path, charts: Charts, kube_version: str):
        self.work = work
        self.charts = charts
        self.kube_version = kube_version
        self.helm_log = work / "helm-calls.log"
        self.helm_log.touch()
        self.wrapper = work / "helm-logging"
        log = shlex.quote(str(self.helm_log))
        # Kustomize gives helm an environment of its own, so the wrapper sets
        # what it needs itself rather than relying on what it inherits.
        self.wrapper.write_text(
            "#!/bin/sh\n"
            + "".join(f"export {key}={shlex.quote(value)}\n" for key, value in ANONYMOUS.items())
            + f"printf '%s\\t' \"$@\" >> {log}\nprintf '\\n' >> {log}\n"
            + f"exec {shlex.quote(shutil.which('helm') or 'helm')} \"$@\"\n")
        self.wrapper.chmod(0o755)
        self.pulled: list[dict] = []

    def kustomize(self, directory: Path, recurse: bool = False) -> str:
        if not any((directory / name).exists()
                   for name in ("kustomization.yaml", "kustomization.yml", "Kustomization")):
            pattern = "**/*" if recurse else "*"  # Argo CD applies such a directory as it is
            return "\n---\n".join(path.read_text() for path in sorted(directory.glob(pattern))
                                  if path.suffix in (".yaml", ".yml", ".json"))
        before = self.helm_log.read_text()
        for attempt in range(3):  # remote files and charts come over the network
            result = run(["kubectl", "kustomize", "--enable-helm", "--helm-command", str(self.wrapper),
                          str(directory)], check=attempt == 2)
            if result.returncode == 0:
                break
            time.sleep(10 * (attempt + 1))
        for line in self.helm_log.read_text()[len(before):].splitlines():
            pull = parse_helm_pull(line.rstrip("\t").split("\t"))
            if pull:
                self.pulled.append(pull)
        return result.stdout

    def helm(self, name: str, namespace: str, source: dict) -> str:
        archive = self.charts.get(source["repoURL"], source["chart"], str(source.get("targetRevision", "")),
                                  f"application:{name}")
        return helm_template(name, namespace, source, archive, self.kube_version, self.work, anonymous_env())


def helm_template(name: str, namespace: str, source: dict, archive: Path, kube_version: str,
                  work: Path, env: dict | None, prefix: list[str] | None = None) -> str:
    helm = source.get("helm") or {}
    cmd = [*(prefix or []), "helm", "template", helm.get("releaseName") or name, str(archive),
           "--namespace", namespace or "default", "--kube-version", kube_version]
    values_dir = work / "values" / sanitize(name)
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
    return run(cmd, env=env).stdout


def export_tree(repo: Path, commit: str, destination: Path) -> Path:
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
    say(f"fetching {ref}")
    git(repo, "fetch", "--quiet", "origin", ref)
    return git(repo, "rev-parse", "FETCH_HEAD^{commit}")


# --- bootstrap -----------------------------------------------------------------


def parse_pins(text: str) -> dict[str, str]:
    pins = {}
    for line in text.splitlines():
        match = re.match(r"^([A-Z0-9_]+)=(\S+)$", line.strip())
        if match:
            pins[match.group(1)] = match.group(2)
    return pins


def k3s_files(arch: str) -> tuple[str, str, str]:
    """(binary, air-gap archive, checksum file) names on a K3s release."""
    binary = "k3s" if arch == "amd64" else f"k3s-{arch}"
    return binary, f"k3s-airgap-images-{arch}.tar.zst", f"sha256sum-{arch}.txt"


def fetch_bootstrap(pins: dict[str, str], directory: Path, arch: str) -> Path:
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


# --- image archives ------------------------------------------------------------


# The variants containerd's `--platform linux/<arch>` accepts: arm64 images are
# published as plain `arm64` or as `arm64/v8` (Docker's official images).
ACCEPTED_VARIANTS = {"amd64": {""}, "arm64": {"", "v8"}}


def platform_instance(index: dict, arch: str) -> dict | None:
    """The linux/<arch> entry of an index, the plain one before a variant."""
    found = [entry for entry in index.get("manifests") or []
             if (entry.get("platform") or {}).get("os") == "linux"
             and entry["platform"].get("architecture") == arch
             and entry["platform"].get("variant", "") in ACCEPTED_VARIANTS[arch]]
    return min(found, key=lambda entry: entry["platform"].get("variant", ""), default=None)


def bundle_architecture(out: Path) -> str | None:
    """What an existing bundle directory was made for; None for a new one.
    Bundles made before the architecture was written down are amd64."""
    if (out / ARCHITECTURE_FILE).exists():
        return (out / ARCHITECTURE_FILE).read_text().strip()
    if (out / "images").exists() or (out / "bootstrap").exists():
        return "amd64"
    return None


def sparse_index_json(media_type: str, digest: str, size: int, name: str) -> dict:
    """The layout's index.json: one entry, the upstream index or list itself."""
    return {"schemaVersion": 2, "manifests": [{
        "mediaType": media_type, "digest": digest, "size": size,
        "annotations": {"io.containerd.image.name": name, "org.opencontainers.image.ref.name": name}}]}


def skopeo(args: list[str]) -> subprocess.CompletedProcess:
    """skopeo with the caller's stored logins, and once more without them when
    a registry refuses one (a stale login makes public images 'unauthorized')."""
    result = run(["skopeo", *args], check=False, timeout=3600)
    # Docker Hub says "unauthorized", ghcr.io "403 Forbidden" when fetching the
    # bearer token for a stale login.
    if result.returncode != 0 and re.search(r"unauthorized|invalid username|denied|forbidden|\b40[13]\b",
                                            result.stderr, re.I):
        flag = "--src-no-creds" if args[0] == "copy" else "--no-creds"
        result = run(["skopeo", args[0], flag, *args[1:]], check=False, timeout=3600)
    if result.returncode != 0:
        raise BundleError(result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "skopeo failed")
    return result


def write_image_archive(normalized: str, destination: Path, work: Path, arch: str) -> str:
    """Write one image's archive; returns the digest of what it holds at the top."""
    repository, _, pinned = split_reference(normalized)
    source = source_reference(normalized)
    raw = skopeo(["inspect", "--raw", "--retry-times", "3", source]).stdout.encode()
    top_digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    if pinned and pinned != top_digest:
        raise BundleError(f"{normalized}: the registry serves {top_digest}")
    top = json.loads(raw)
    media_type = top.get("mediaType") or ("application/vnd.oci.image.index.v1+json" if "manifests" in top
                                          else "application/vnd.oci.image.manifest.v1+json")
    layout = Path(tempfile.mkdtemp(prefix="layout-", dir=work))
    try:
        name = image_name(normalized)
        if "manifests" in top:
            instance = platform_instance(top, arch)
            if not instance:
                raise BundleError(f"{normalized} has no linux/{arch} image")
            skopeo(["copy", "--quiet", "--retry-times", "3", "--preserve-digests",
                    f"docker://{repository}@{instance['digest']}", f"oci:{layout}:instance"])
            # skopeo will not write a Docker manifest list into an OCI layout
            # without converting it (new digest); the list's bytes go in as they are.
            (layout / "blobs/sha256" / top_digest.removeprefix("sha256:")).write_bytes(raw)
            (layout / "index.json").write_text(json.dumps(sparse_index_json(media_type, top_digest, len(raw), name)))
        else:
            config = json.loads(skopeo(["inspect", "--config", "--raw", "--retry-times", "3", source]).stdout)
            if config.get("architecture") != arch:
                raise BundleError(f"{normalized} names a single linux/{config.get('architecture')} image, "
                                  f"not an index: pin the index digest (it may carry linux/{arch})")
            skopeo(["copy", "--quiet", "--retry-times", "3", "--preserve-digests", source, f"oci:{layout}:{name}"])
            index = json.loads((layout / "index.json").read_text())
            for entry in index["manifests"]:
                entry.setdefault("annotations", {})["io.containerd.image.name"] = name
            (layout / "index.json").write_text(json.dumps(index))
        partial = destination.with_name(destination.name + ".part")
        with tarfile.open(partial, "w") as archive:
            for path in sorted(layout.rglob("*")):
                archive.add(path, arcname=str(path.relative_to(layout)), recursive=False)
        partial.replace(destination)
    finally:
        shutil.rmtree(layout, ignore_errors=True)
    return top_digest


def archive_name(normalized: str) -> str:
    repository, tag, digest = split_reference(normalized)
    suffix = tag or digest.removeprefix("sha256:")[:16]
    return sanitize(f"{repository}_{suffix}") + ".tar"


# --- Nextcloud apps and models -------------------------------------------------


def nextcloud_apps_installed(tree: Path) -> list[str]:
    """Apps Nextcloud's jobs install from the app store, minus excluded ones."""
    found = set()
    for path in (tree / "infrastructure/kubernetes/tenants/nextcloud").glob("*.yaml"):
        found.update(re.findall(r"occ app:install ([a-z0-9_]+)", path.read_text()))
    return sorted(found - set(EXCLUDED_NEXTCLOUD_APPS))


def nextcloud_version(images: list[str]) -> str | None:
    for image in images:
        repository, tag, _ = split_reference(image)
        if repository == "docker.io/library/nextcloud":
            match = re.match(r"^(\d+\.\d+\.\d+)", tag)
            if match:
                return match.group(1)
    return None


def _version_key(version: str) -> tuple:
    return tuple(int(part) if part.isdigit() else -1 for part in re.split(r"[.-]", version))


def newest_release(app: dict) -> dict | None:
    """The newest stable release of an app-store entry."""
    stable = [r for r in app.get("releases") or [] if not r.get("isNightly")
              and not re.search(r"alpha|beta|rc", r.get("version", ""), re.I)]
    return max(stable, key=lambda r: _version_key(r["version"]), default=None)


def fetch_nextcloud_apps(version: str, apps: list[str], directory: Path, work: Path) -> list[list[str]]:
    rows = [r for r in read_tsv(directory / "apps.tsv") if (directory / r["file"]).exists()
            and r["nextcloud"] == version and r["app"] in apps]
    have = {r["app"] for r in rows}
    result = [[r["app"], r["version"], r["nextcloud"], r["file"], r["signature"]] for r in rows]
    missing = [app for app in apps if app not in have]
    if not missing:
        return result
    catalog_file = download(NEXTCLOUD_APPS_API.format(version=version), work / "nextcloud-apps.json")
    catalog = {entry["id"]: entry for entry in json.loads(catalog_file.read_text())}
    for app in missing:
        release = newest_release(catalog.get(app, {}))
        if not release:
            raise BundleError(f"the Nextcloud app store has no release of {app} for Nextcloud {version}")
        file = f"{app}-{release['version']}.tar.gz"
        download(release["download"], directory / file)
        (directory / f"{file}.sig").write_text(release.get("signature", "") + "\n")
        result.append([app, release["version"], version, file, f"{file}.sig"])
    return result


def container_engine() -> str | None:
    return next((engine for engine in ("podman", "docker") if shutil.which(engine)), None)


def preload_models(engine: str, image: str, cache: Path, timeout: int = 1800) -> None:
    """Let Gallery's own ML image fetch its default models into `cache`: it knows
    where each comes from (Hugging Face, and RapidOCR's addresses for OCR)."""
    cache.mkdir(parents=True, exist_ok=True)
    cache.chmod(0o777)
    name = f"sw-offline-ml-{os.getpid()}"
    env = anonymous_env()
    run([engine, "pull", "-q", image], env=env, timeout=1800)
    cmd = [engine, "run", "-d", "--name", name, "-v", f"{cache}:/cache:z"]
    for key, value in ML_PRELOAD.items():
        cmd += ["-e", f"{key}={value}"]
    run(cmd + [image], env=env)
    try:
        deadline = time.time() + timeout
        while time.time() < deadline:
            result = run([engine, "logs", name], check=False)
            logs = result.stdout + result.stderr
            if "Application startup complete" in logs:
                # Keep what was downloaded, nothing else: Hugging Face's own
                # caches, and the graphs the service prepared for *this* CPU
                # (<task>/<model>/<type>/cpu/), which the server prepares again
                # for its own CPU without network. Docker (rootful) wrote them as
                # root, so they go to the caller; under rootless podman the
                # container's root already is the caller.
                prune = "rm -rf /cache/hf-cache /cache/*/*/models--* /cache/*/*/.cache /cache/*/*/*/cpu"
                if engine == "docker":
                    prune += f" && chown -R {os.getuid()}:{os.getgid()} /cache"
                run([engine, "exec", name, "sh", "-c", prune])
                return
            if "Traceback" in logs:
                raise BundleError("Gallery's ML image failed while preloading:\n" + logs[-1500:])
            if not run([engine, "ps", "-q", "--filter", f"name={name}"], check=False).stdout.strip():
                raise BundleError("Gallery's ML image stopped while preloading:\n" + logs[-1500:])
            time.sleep(10)
        raise BundleError("Gallery's ML image did not finish preloading in time")
    finally:
        run([engine, "rm", "-f", name], check=False)


# --- the offline render check --------------------------------------------------


def bundled_schemas(out: Path) -> dict[str, Path]:
    return {row["url"]: out / "schemas" / row["file"] for row in read_tsv(out / "schemas" / "schemas.tsv")}


def unpack_chart(archive: Path, destination: Path, schemas: dict[str, Path]) -> Path:
    """A chart archive unpacked for use without network (schemas embedded)."""
    destination.mkdir(parents=True)
    run(["tar", "-xzf", str(archive), "-C", str(destination)])
    embed_remote_schemas(destination, schemas)
    return destination


def place_offline_inputs(tree: Path, out: Path) -> None:
    """Put every chart where kustomize looks before it would pull, and every
    remote file beside its kustomization with the URL replaced by the file.
    The offline install does the same in the Offline Repository."""
    schemas = bundled_schemas(out)
    for row in read_tsv(out / "charts" / "charts.tsv"):
        for user in row["used_by"].split(","):
            if not user or user.startswith("application:"):
                continue
            home = tree / user / "charts" / f"{row['chart']}-{row['version']}"
            if not home.exists():
                unpack_chart(out / "charts" / row["file"], home, schemas)
    for row in read_tsv(out / "remote" / "remote.tsv"):
        directory = tree / row["used_by"]
        shutil.copy(out / "remote" / row["file"], directory / row["file"])
        kustomization = directory / "kustomization.yaml"
        kustomization.write_text(kustomization.read_text().replace(row["url"], row["file"]))


def check_offline(applications: list[dict], tree: Path, out: Path, kube_version: str, work: Path) -> list[str]:
    """Render every Application from the bundle alone, without network."""
    place_offline_inputs(tree, out)
    schemas = bundled_schemas(out)
    charts = {}
    for row in read_tsv(out / "charts" / "charts.tsv"):
        if any(user.startswith("application:") for user in row["used_by"].split(",")):
            unpacked = unpack_chart(out / "charts" / row["file"], work / "app-charts" / sanitize(row["file"]), schemas)
            charts[(row["repo"], row["chart"], row["version"])] = unpacked / row["chart"]
    home = work / "offline-home"
    home.mkdir(exist_ok=True)
    env = {"PATH": os.environ["PATH"], "HOME": str(home)}
    failures = []
    for app in applications:
        name = app["metadata"]["name"]
        namespace = ((app.get("spec") or {}).get("destination") or {}).get("namespace", "")
        for source in sources_of(app):
            try:
                if source.get("chart"):
                    archive = charts[(source["repoURL"], source["chart"], str(source.get("targetRevision", "")))]
                    helm_template(name, namespace, source, archive, kube_version, work, env, ["unshare", "-rn"])
                else:
                    run(["unshare", "-rn", "kubectl", "kustomize", "--enable-helm",
                         str(tree / source.get("path", ""))], env=env)
            except (BundleError, KeyError) as error:
                failures.append(f"{name}: {str(error).strip().splitlines()[-1]}")
    return failures


# --- the bundle's own files ----------------------------------------------------


def readme(facts: dict) -> str:
    excluded = ", ".join(f"`{name}` ({why})" for name, why in sorted(EXCLUDED_APPLICATIONS.items()))
    return f"""# SmallWorlds Offline Bundle

Made {facts['date']} by `admin-tools/make-offline-bundle.py` from the base at
`{facts['commit']}` ({facts['ref']}), for linux/{facts['arch']} (`architecture`). Decision:
`docs/adr/0069`. {facts['applications']} Applications, {facts['charts']} Helm charts,
{facts['images']} images ({facts['image_bytes']}), {facts['remote']} remote files.

Covers every Application of that commit except {excluded}. Photos are
Gallery; the office suite is Euro-Office.

| Path | Contents |
|---|---|
| `git/smallworlds.bundle` | The base repository; branch `offline-base` is `{facts['commit'][:12]}` |
| `bootstrap/` | `bootstrap-pins.env`, `{k3s_files(facts['arch'])[0]}`, `{k3s_files(facts['arch'])[1]}`, `k3s-install.sh`, `argocd-install.yaml` |
| `charts/` | Every Helm chart; `charts.tsv` names the kustomization or Application that uses it |
| `remote/` | Files kustomizations name by URL; `remote.tsv` gives the URL and the kustomization |
| `applications.json` | Every Application of the base as written, in JSON, for the offline install |
| `schemas/` | JSON schemas that charts' `values.schema.json` reach by URL (`schemas.tsv`). Helm fetches them to validate values, so a chart is placed with them embedded under their own `$id`; a file path cannot work, as Helm resolves relative references against `file:///` |
| `images/` | One archive per image; `images.tsv` gives reference, archive, digest and users |
| `extras/nextcloud-apps/` | App-store apps for Nextcloud {facts['nextcloud'] or '?'}, with signatures (`apps.tsv`) |
| `extras/ml-cache/` | Gallery's default models, laid out as its `/cache` (model files only: the same for every architecture) |
| `extras/tools/` | `age`'s release archive (pinned digest), to decrypt a data export's secrets offline |

Before the bundle was finished, every Application was rendered from these
files alone without network.

## Importing an image (offline install)

Each archive holds the image's index or manifest list unchanged, with only its
linux/{facts['arch']} image inside. K3s's own `agent/images` directory loses large
layers, so import directly, name the image by its digest, and pin it:

```sh
k3s ctr -n k8s.io images import --platform linux/{facts['arch']} images/<archive>
k3s ctr -n k8s.io images tag --force <name> <repository>@<digest>   # references with a digest
k3s ctr -n k8s.io images label <name> io.cri-containerd.pinned=pinned
```

## Not in here

- Cluster Secrets and Recovery Points (the data export).
- Operating system packages (`curl`, `git`, `python3`, `nftables`,
  `k3s-selinux` where SELinux enforces).
"""


def write_checksums(out: Path) -> None:
    lines = []
    for path in sorted(out.rglob("*")):
        relative = path.relative_to(out)
        if path.is_file() and relative.name != "SHA256SUMS" and not relative.name.endswith(".part"):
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


def human(size: int) -> str:
    return f"{size / 1e9:.1f} GB" if size >= 1e9 else f"{size / 1e6:.0f} MB"


# --- main ----------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", help="bundle directory (created, or completed if it exists)")
    parser.add_argument("--ref", default="HEAD", help="base commit or tag to bundle (default: HEAD)")
    parser.add_argument("--base-repo", default=str(REPO_ROOT), help="checkout of the base (default: this one)")
    parser.add_argument("--list-only", action="store_true", help="print what would be bundled")
    parser.add_argument("--skip-images", action="store_true", help="everything but the image archives")
    parser.add_argument("--skip-models", action="store_true", help="leave out Gallery's models")
    parser.add_argument("--arch", choices=ARCHITECTURES, default="amd64",
                        help="the architecture of the machine it installs on (default: amd64)")
    args = parser.parse_args(argv)
    if not args.list_only and not args.out:
        parser.error("--out is required unless --list-only")
    if yaml is None:
        raise BundleError("needs PyYAML (dnf install python3-pyyaml, or pip install pyyaml)")
    needed = ["git", "kubectl", "helm", "curl", "tar"]
    if not args.list_only:
        needed += ["unshare"] + ([] if args.skip_images else ["skopeo"])
    missing = [tool for tool in needed if not shutil.which(tool)]
    if missing:
        raise BundleError("missing tools: " + ", ".join(missing))

    work = Path(tempfile.mkdtemp(prefix="sw-offline-"))
    (work / "anonymous").mkdir()
    (work / "anonymous" / "auth.json").write_text("{}")
    ANONYMOUS.update(DOCKER_CONFIG=str(work / "anonymous"),
                     HELM_REGISTRY_CONFIG=str(work / "anonymous" / "registry.json"),
                     REGISTRY_AUTH_FILE=str(work / "anonymous" / "auth.json"))
    try:
        return build(args, Path(args.base_repo).expanduser().resolve(), work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def build(args, base: Path, work: Path) -> int:
    out = Path(args.out).expanduser().resolve() if args.out else work / "out"
    out.mkdir(parents=True, exist_ok=True)
    made_for = bundle_architecture(out)
    if made_for and made_for != args.arch:
        raise BundleError(f"{out} holds a bundle for linux/{made_for}; make the linux/{args.arch} one "
                          "in another directory")
    if not args.list_only:
        (out / ARCHITECTURE_FILE).write_text(args.arch + "\n")

    # 1. The base, at one commit.
    if args.ref == "HEAD" and git(base, "status", "--porcelain", "--untracked-files=no"):
        warn("the checkout has uncommitted changes; the bundle takes the last commit")
    commit = resolve_commit(base, args.ref)
    tree = export_tree(base, commit, work / "tree")
    pins = parse_pins((tree / "infrastructure/bootstrap-pins.env").read_text())
    kube_version = pins["K3S_VERSION"].lstrip("v").split("+")[0]
    say(f"base at {commit[:12]} ({args.ref}), K3s {pins['K3S_VERSION']}, Argo CD {pins['ARGOCD_VERSION']}, "
        f"linux/{args.arch}")

    # 2. Render every Application this bundle covers.
    charts = Charts(out / "charts")
    renderer = Renderer(work, charts, kube_version)
    applications, others = applications_in(tree)
    needs: dict[str, set[str]] = {}

    def need(found: set[str], who: str) -> None:
        for image in found:
            needs.setdefault(normalize_image(image), set()).add(who)

    found: set[str] = set()
    images_in(others, found)
    need(found, "apps")
    for app in applications:
        name = app["metadata"]["name"]
        namespace = ((app.get("spec") or {}).get("destination") or {}).get("namespace", "")
        texts = []
        for source in sources_of(app):
            if source.get("chart"):
                texts.append(renderer.helm(name, namespace, source))
            elif normalize_repo_url(source.get("repoURL", "")) in BASE_REPO_KEYS:
                texts.append(renderer.kustomize(tree / source.get("path", ""),
                                                bool((source.get("directory") or {}).get("recurse"))))
            else:
                raise BundleError(f"{name} reads {source.get('repoURL')}, which is not the base")
        found = set()
        images_in(load_docs("\n---\n".join(texts)), found)
        need(found, name)
        say(f"rendered {name}: {len(found)} images")
    for pull in renderer.pulled:  # charts kustomize pulled, recorded with where they are used
        charts.get(pull["repo"], pull["chart"], pull["version"], chart_home_user(pull["untardir"], tree))

    # The Applications as the base declares them, in JSON: the offline install
    # rewrites their sources on a node that has neither PyYAML nor Helm.
    (out / "applications.json").write_text(json.dumps(application_sources(tree), indent=1) + "\n")

    # 3. Files kustomizations name by URL.
    remote_rows = []
    for user, url in remote_resources(tree):
        if is_git_url(url):
            raise BundleError(f"{user} names a remote base {url}; only single files can be bundled")
        parsed = urllib.parse.urlparse(url)
        file = sanitize(parsed.netloc + parsed.path)
        download(url, out / "remote" / file)
        remote_rows.append([url, file, user])
    write_tsv(out / "remote" / "remote.tsv", ["url", "file", "used_by"], remote_rows)

    # 4. What a node installs before Argo CD, and Argo CD's own images.
    bootstrap = out / "bootstrap"
    if args.list_only:
        manifest = download(pins["ARGOCD_MANIFEST_URL"], work / "argocd-install.yaml", pins["ARGOCD_MANIFEST_SHA256"])
    else:
        manifest = fetch_bootstrap(pins, bootstrap, args.arch)
        shutil.copy(tree / "infrastructure/bootstrap-pins.env", bootstrap / "bootstrap-pins.env")
    found = set()
    images_in(load_docs(manifest.read_text()), found)
    need(found, "argocd")
    images = sorted(needs)
    nc_version = nextcloud_version(images)
    nc_apps = nextcloud_apps_installed(tree)

    if args.list_only:
        print(f"\n# applications ({len(applications)})\n" + " ".join(a["metadata"]["name"] for a in applications))
        print(f"\n# charts ({len(charts.rows)})")
        for key, row in sorted(charts.rows.items()):
            print("\t".join([*key, ",".join(sorted(row["used_by"]))]))
        print(f"\n# remote files ({len(remote_rows)})")
        for row in remote_rows:
            print("\t".join(row))
        print(f"\n# images ({len(images)})")
        for image in images:
            print(f"{image}\t{','.join(sorted(needs[image]))}")
        print(f"\n# nextcloud {nc_version} apps\n" + " ".join(nc_apps))
        return 0

    # 5. Schemas charts reach by URL, then the image archives.
    schema_rows = fetch_schemas([out / "charts" / row["file"] for row in charts.rows.values()], out / "schemas")
    write_tsv(out / "schemas" / "schemas.tsv", ["url", "file"], schema_rows)
    if schema_rows:
        say(f"{len(schema_rows)} schemas the charts' values.schema.json reach by URL")
    image_dir = out / "images"
    image_dir.mkdir(exist_ok=True)
    known = {row["reference"]: row for row in read_tsv(image_dir / "images.tsv")
             if (image_dir / row["archive"]).exists()}
    failures: dict[str, str] = {}
    todo = [image for image in images if image not in known]
    if args.skip_images:
        warn("--skip-images: no image archives written")
        todo = []
    say(f"images: {len(images) - len(todo) if not args.skip_images else len(known)} archived already, "
        f"{len(todo)} to fetch")
    for number, image in enumerate(todo, 1):
        say(f"[{number}/{len(todo)}] {image}")
        try:
            digest = write_image_archive(image, image_dir / archive_name(image), work, args.arch)
            known[image] = {"archive": archive_name(image), "digest": digest}
            rows = [[i, known[i]["archive"], known[i]["digest"], ",".join(sorted(needs[i]))]
                    for i in images if i in known]
            write_tsv(image_dir / "images.tsv", ["reference", "archive", "digest", "used_by"], rows)
        except (BundleError, subprocess.TimeoutExpired) as error:
            failures[image] = str(error)
            warn(f"{image}: {error}")
    rows = [[i, known[i]["archive"], known[i]["digest"], ",".join(sorted(needs[i]))] for i in images if i in known]
    write_tsv(image_dir / "images.tsv", ["reference", "archive", "digest", "used_by"], rows)
    total = sum((image_dir / row[1]).stat().st_size for row in rows)
    for stale in sorted({path.name for path in image_dir.glob("*.tar")} - {row[1] for row in rows}):
        warn(f"images/{stale} is not needed by this commit; remove it to save space")

    # 6. What applications would download while running.
    if nc_version:
        say(f"Nextcloud {nc_version} apps: {', '.join(nc_apps)}")
        app_rows = fetch_nextcloud_apps(nc_version, nc_apps, out / "extras/nextcloud-apps", work)
        write_tsv(out / "extras/nextcloud-apps/apps.tsv", ["app", "version", "nextcloud", "file", "signature"],
                  app_rows)
    ml_image = next((image for image in images if split_reference(image)[0] == ML_IMAGE), None)
    ml_cache = out / "extras/ml-cache"
    ml_stamp = out / "extras/ml-cache.made-by"
    if args.skip_models:
        warn("--skip-models: Gallery's models are not in the bundle")
    elif not ml_image:
        warn(f"no {ML_IMAGE} image in this commit; no models")
    elif ml_stamp.exists() and ml_stamp.read_text().strip() == ml_image:
        say("Gallery's models are in the bundle already")
    else:
        engine = container_engine()
        if not engine:
            raise BundleError("Gallery's models need docker or podman (or pass --skip-models)")
        say(f"Gallery's models, fetched by {split_reference(ml_image)[0]} itself ({engine})")
        preload_models(engine, source_reference(ml_image).removeprefix("docker://"), ml_cache)
        ml_stamp.write_text(ml_image + "\n")

    say("age, for the data export's secrets")
    age_url = AGE_URL.format(arch=args.arch)
    download(age_url, out / "extras/tools" / age_url.rsplit("/", 1)[1], AGE_SHA256[args.arch])

    # 7. Git.
    say("git bundle")
    bundle_repo(base, out / "git" / "smallworlds.bundle", {"offline-base": commit}, work)

    # 8. Prove that the bundle renders without network.
    say("rendering every Application from the bundle without network")
    offline_failures = check_offline(applications, export_tree(base, commit, work / "check"), out,
                                     kube_version, work)
    for failure in offline_failures:
        warn(f"needs the network: {failure}")

    (out / "README.md").write_text(readme({
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "commit": commit, "ref": args.ref,
        "arch": args.arch,
        "applications": len(applications), "charts": len(charts.rows), "images": len(rows),
        "image_bytes": human(total), "remote": len(remote_rows), "nextcloud": nc_version}))
    write_checksums(out)
    say(f"bundle in {out}: {len(applications)} Applications, {len(charts.rows)} charts, "
        f"{len(rows)}/{len(images)} images ({human(total)})")
    if failures:
        warn(f"{len(failures)} images could not be fetched; run again to retry")
    return 1 if failures or offline_failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BundleError as error:
        warn(str(error))
        sys.exit(1)
