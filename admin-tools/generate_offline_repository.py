#!/usr/bin/env python3
"""Write the Offline Repository: what Argo CD reads on a cluster without internet.

    python3 admin-tools/generate_offline_repository.py --bundle <dir> --work <dir> \\
        --domain example.org --apps nextcloud,immich,jitsi,euro-office [--photos gallery] \\
        [--bare /var/lib/smallworlds-offline/repo.git] [--check]

Decision: docs/adr/0069. Design: plans-and-walkthroughs/design-offline-install.md §3.3.
Python standard library only; it runs on the Cluster Node, which has neither
PyYAML nor Helm. One repository holds:

  base/                     the base at the bundle's commit (branch offline-base),
                            with every chart, remote file and remote schema placed
                            where kustomize looks before it would reach the network
  <app>/, kustomization.yaml  the GitOps Overlay, written by prepare-community-repo.sh
                            (the same script as online) with every reference to
                            GitHub rewritten into a path in this repository
  charts/<chart>-<version>/ the charts Applications name a chart repository for

and a `smallworlds:offline` patch block in the root kustomization that points
every Application at the in-cluster git server (`--git-url`): base paths gain
`base/`, chart Applications read their chart from `charts/`.

`--check` (on a machine with kubectl, helm and unshare: a test, not the node)
renders the root and every Application from the repository with no network.
Tests: admin-tools/test-offline-repository.py.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _load_base_repo():
    """admin-tools/lib/base_repo.py: every address the base repository has had."""
    spec = importlib.util.spec_from_file_location("base_repo", Path(__file__).resolve().parent / "lib" / "base_repo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base_repo = _load_base_repo()

HERE = Path(__file__).resolve().parent
GIT_URL = "git://offline-git.smallworlds-offline.svc.cluster.local/repo.git"
# The optional applications prepare-community-repo.sh asks about (its OPTIONAL_APPS).
OPTIONAL_APPS = ["forgejo", "immich", "nextcloud", "stalwart", "bulwark", "excalidraw", "jitsi", "collabora",
                 "euro-office", "pod-gateway"]
# A reference to the base by any of its addresses (base_repo.py).
GITHUB_DIR = re.compile(r"https://github\.com/" + base_repo.PATTERN + r"(?:\.git)?/([^?\s]*?)/?\?ref=\S+")
GITHUB_FILE = re.compile(r"https://raw\.githubusercontent\.com/" + base_repo.PATTERN + r"/[^/\s]+/(\S+)")
MARK_BEGIN, MARK_END = "  # >>> smallworlds:offline", "  # <<< smallworlds:offline"


class OfflineError(Exception):
    pass


def say(message: str) -> None:
    print(f">>> {message}", flush=True)


def run(cmd: list[str], *, cwd: Path | None = None, env: dict | None = None, check: bool = True,
        input_bytes: bytes | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, input=input_bytes)
    if check and result.returncode != 0:
        raise OfflineError(f"{' '.join(cmd[:3])} …: {result.stderr.decode(errors='replace').strip()[-1500:]}")
    return result


def bundle_module():
    """make-offline-bundle.py, for its placement code (no PyYAML needed for it)."""
    spec = importlib.util.spec_from_file_location("make_offline_bundle", HERE / "make-offline-bundle.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["make_offline_bundle"] = module
    spec.loader.exec_module(module)
    return module


# --- answers for prepare-community-repo.sh -------------------------------------


def choices(apps: list[str], photos: str) -> dict[str, str]:
    """What prepare-community-repo.sh reads: its stored answers (one per optional
    application, plus Office and Photos) and its environment answers."""
    unknown = set(apps) - set(OPTIONAL_APPS)
    if unknown:
        raise OfflineError(f"not an optional application: {', '.join(sorted(unknown))}")
    if "collabora" in apps and "euro-office" in apps:
        raise OfflineError("choose one Office editor: collabora or euro-office")
    office = "euro-office" if "euro-office" in apps else "collabora" if "collabora" in apps else "none"
    stored = {"STORED_APP_" + re.sub(r"[^A-Za-z0-9_]", "_", app): "y" if app in apps else "n"
              for app in OPTIONAL_APPS}
    stored["STORED_PHOTO_BACKEND"] = photos
    return {"stored": stored, "office": office}


def stored_answers(work: Path, domain: str, version: str, git_url: str, stored_apps: dict) -> dict[str, str]:
    """Non-interactive, prepare-community-repo.sh takes each question's default,
    and its defaults come from its stored answers (admin-tools/lib/ask.sh), so
    every answer goes there, as the Setup Wizard writes them."""
    return {"STORED_TARGET_DOMAIN": domain, "STORED_ENV_EXT": "", "STORED_REPO_PATH": str(work),
            "STORED_REMOTE_URL": git_url, "STORED_CREATE_REPO": "n", "STORED_VERSION": version,
            "STORED_FOLLOW_POLICY": "manual", "STORED_OBJECT_STORAGE": "garage", "STORED_MEMBER_NETWORK": "off",
            "STORED_PUSH_CHOICE": "n", **stored_apps}


def prepare_environment(home: Path) -> dict:
    return {**os.environ, "HOME": str(home), "SMALLWORLDS_NONINTERACTIVE": "1", "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "SmallWorlds offline install", "GIT_AUTHOR_EMAIL": "offline@smallworlds.invalid",
            "GIT_COMMITTER_NAME": "SmallWorlds offline install",
            "GIT_COMMITTER_EMAIL": "offline@smallworlds.invalid"}


# --- rewriting the overlay -----------------------------------------------------


def rewrite_references(text: str, directory: str) -> str:
    """GitHub references of a kustomization in `directory` (relative to the
    repository root) become paths to the same thing under base/."""
    def local(path: str) -> str:
        return os.path.relpath(f"base/{path.rstrip('/')}", start=directory or ".")
    text = GITHUB_DIR.sub(lambda m: local(m.group(1)), text)
    return GITHUB_FILE.sub(lambda m: local(m.group(1)), text)


# Settings in the base that reach the internet at run time, and what they become
# offline. Each must match exactly: a base that changed shape stops the build
# instead of quietly going online again.
#
# Headscale fetches Tailscale's relay map at start and shuts down when it cannot
# (found by the VM drill, 2026-12-02); offline it runs its own relay, which it
# adds to the map itself, reached through its server_url like everything else.
TAILSCALE_DERP = re.compile(
    r"^(?P<i> *)derp:\n(?P=i)  server:\n(?P=i)    enabled: false\n(?P=i)  urls:\n"
    r"(?P=i)    - https://controlplane\.tailscale\.com/derpmap/default\n"
    r"(?P=i)  auto_update_enabled: true\n(?P=i)  update_frequency: 24h\n", re.M)


def embedded_derp(match: re.Match) -> str:
    i = match.group("i")
    return "".join(f"{i}{line}\n" for line in [
        "derp:", "  server:", "    enabled: true", "    region_id: 999", "    region_code: smallworlds",
        "    region_name: SmallWorlds", "    stun_listen_addr: 0.0.0.0:3478",
        "    private_key_path: /var/lib/headscale/derp_server_private.key",
        "    automatically_add_embedded_derp_region: true", "  urls: []", "  paths: []",
        "  auto_update_enabled: false"])


OFFLINE_EDITS = [
    ("infrastructure/kubernetes/tenants/headscale/configmap.yaml", TAILSCALE_DERP, embedded_derp),
    ("infrastructure/kubernetes/tenants/member-network/headscale.yaml", TAILSCALE_DERP, embedded_derp),
]


def apply_offline_edits(base: Path) -> list[str]:
    edited = []
    for relative, pattern, replacement in OFFLINE_EDITS:
        path = base / relative
        text, count = pattern.subn(replacement, path.read_text())
        if count != 1:
            raise OfflineError(f"{relative}: expected one setting to change for offline use, found {count}")
        path.write_text(text)
        edited.append(relative)
    return edited


# What applications download while running comes from the bundle's extras/,
# which the offline install puts on the node under EXTRAS_DIR before K3s starts
# (one node, so a host directory is reachable from every Pod):
#
# - Nextcloud's app-store apps. Its OIDC job's `occ app:install` asks the app
#   store; with the app already in custom_apps it says "already installed" and
#   the job's `occ app:enable` takes it from there (VM drill, 2026-12-02;
#   Nextcloud's integrity check passes). An init container copies each missing
#   app in, so a restored custom_apps keeps its own.
# - Gallery's models: its machine-learning cache, an emptyDir online, becomes
#   the directory that holds them.
EXTRAS_DIR = "/var/lib/smallworlds-offline/extras"
NEXTCLOUD_IMAGE = "docker.io/library/nextcloud:"


def bundle_image(bundle: Path, prefix: str) -> str:
    """The one image of the bundle whose reference starts with `prefix`."""
    rows = bundle_module().read_tsv(bundle / "images" / "images.tsv")
    found = sorted({row["reference"] for row in rows if row["reference"].startswith(prefix)})
    if len(found) != 1:
        raise OfflineError(f"the bundle should hold exactly one {prefix}* image, found {found or 'none'}")
    return found[0]


def nextcloud_apps_patch(image: str, extras: str) -> str:
    return f"""  - target:
      kind: Deployment
      name: nextcloud
    patch: |-
      apiVersion: apps/v1
      kind: Deployment
      metadata:
        name: nextcloud
      spec:
        template:
          spec:
            initContainers:
              - name: offline-apps
                image: {image}
                command:
                  - /bin/sh
                  - -c
                  - |
                    for app in /offline-apps/*/; do
                      name=$(basename "$app")
                      [ -d "/var/www/html/custom_apps/$name" ] && continue
                      echo "adding $name from the Offline Bundle"
                      cp -a "$app" /var/www/html/custom_apps/ && chown -R 33:33 "/var/www/html/custom_apps/$name"
                    done
                volumeMounts:
                  - name: nextcloud-main
                    mountPath: /var/www/html/custom_apps
                    subPath: custom_apps
                  - name: offline-apps
                    mountPath: /offline-apps
                    readOnly: true
            volumes:
              - name: offline-apps
                hostPath:
                  path: {extras}/nextcloud-apps
                  type: Directory"""


def gallery_models_patch(extras: str) -> str:
    return f"""  - target:
      kind: Deployment
      name: immich-machine-learning
    patch: |-
      apiVersion: apps/v1
      kind: Deployment
      metadata:
        name: immich-machine-learning
      spec:
        template:
          spec:
            volumes:
              - name: cache
                emptyDir: null
                hostPath:
                  path: {extras}/ml-cache
                  type: Directory"""


def tenant_block(*patches: str) -> str:
    return "\n".join([MARK_BEGIN + " — generated by generate_offline_repository.py, do not edit",
                      f"  # What this application would download comes from {EXTRAS_DIR} (docs/adr/0069).",
                      *patches, MARK_END])


def apply_extras_patches(base: Path, bundle: Path, extras: str = EXTRAS_DIR) -> list[str]:
    tenants = base / "infrastructure/kubernetes/tenants"
    blocks = {
        tenants / "nextcloud/kustomization.yaml":
            tenant_block(nextcloud_apps_patch(bundle_image(bundle, NEXTCLOUD_IMAGE), extras)),
        # tenants/immich, not gallery: both variants render its chart.
        tenants / "immich/kustomization.yaml": tenant_block(gallery_models_patch(extras)),
    }
    for path, block in blocks.items():
        text = path.read_text()
        if not re.search(r"^patches:\s*$", text, re.M):
            raise OfflineError(f"{path.relative_to(base)} has no patches: list to add to")
        path.write_text(with_patch_block(text, block))
    return [str(path.relative_to(base)) for path in blocks]


def remaining_remote_references(work: Path) -> list[str]:
    """Any kustomization (outside charts) that still names something by URL."""
    found = []
    for path in sorted(work.rglob("kustomization.yaml")):
        relative = path.relative_to(work)
        if "charts" in relative.parts or ".git" in relative.parts:
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if re.match(r"^\s*-\s*https?://", line):
                found.append(f"{relative}:{number}: {line.strip()}")
    return found


def routed_applications(root_kustomization: str, git_url: str) -> set[str]:
    """Applications the overlay already routes to itself (repoURL = the git server)."""
    routed = set()
    for entry in re.split(r"\n  - target:\n", root_kustomization):
        name = re.search(r"^      name: (\S+)$", entry, re.M)
        if name and "path: /spec/source/repoURL" in entry and f"value: {git_url}" in entry:
            routed.add(name.group(1))
    return routed


def chart_dir(source: dict) -> str:
    return f"charts/{source['chart']}-{source.get('targetRevision', '')}/{source['chart']}"


def application_patches(applications: list[dict], routed: set[str], git_url: str) -> list[dict]:
    """JSON patches pointing every other covered Application at the git server."""
    patches = []
    for app in applications:
        if not app["covered"] or app["name"] in routed or len(app["sources"]) != 1:
            continue
        source = app["sources"][0]
        ops = [{"op": "replace", "path": "/spec/source/repoURL", "value": git_url},
               {"op": "replace", "path": "/spec/source/targetRevision", "value": "HEAD"}]
        if source.get("chart"):
            ops += [{"op": "remove", "path": "/spec/source/chart"},
                    {"op": "add", "path": "/spec/source/path", "value": chart_dir(source)}]
        elif base_repo.is_base(source.get("repoURL")):
            ops += [{"op": "replace", "path": "/spec/source/path", "value": f"base/{source['path']}"}]
        else:
            continue
        patches.append({"name": app["name"], "ops": ops})
    return patches


def patch_block(patches: list[dict]) -> str:
    lines = [MARK_BEGIN + " — generated by generate_offline_repository.py, do not edit",
             "  # Every Application reads the Offline Repository (docs/adr/0069)."]
    for patch in patches:
        lines += ["  - target:", "      group: argoproj.io", "      kind: Application",
                  f"      name: {patch['name']}", "    patch: |-"]
        for op in patch["ops"]:
            lines.append(f"      - op: {op['op']}")
            lines.append(f"        path: {op['path']}")
            if "value" in op:
                lines.append(f"        value: {json.dumps(op['value'])}")
    lines.append(MARK_END)
    return "\n".join(lines)


def with_patch_block(text: str, block: str) -> str:
    """Replace the block, or add it to the root kustomization's patches."""
    pattern = re.compile(re.escape(MARK_BEGIN) + r".*?" + re.escape(MARK_END), re.S)
    if pattern.search(text):
        return pattern.sub(lambda _: block, text)
    if re.search(r"^patches:\s*$", text, re.M):
        return re.sub(r"^patches:\s*$", lambda _: "patches:\n" + block, text, count=1, flags=re.M)
    return text.rstrip("\n") + "\n\npatches:\n" + block + "\n"


# --- building it -----------------------------------------------------------------


def checkout_base(bundle: Path, destination: Path, clone: Path) -> tuple[str, Path]:
    """The base at offline-base in `destination`, without .git, and a clone of
    it in `clone` (its admin-tools run the overlay); returns the commit."""
    run(["git", "clone", "-q", "--branch", "offline-base", str(bundle / "git" / "smallworlds.bundle"), str(clone)])
    commit = run(["git", "-C", str(clone), "rev-parse", "HEAD"]).stdout.decode().strip()
    destination.mkdir(parents=True)
    archive = run(["git", "-C", str(clone), "archive", "--format=tar", "HEAD"]).stdout
    run(["tar", "-x", "-C", str(destination)], input_bytes=archive)
    return commit, clone


def build(bundle: Path, work: Path, domain: str, apps: list[str], photos: str, git_url: str) -> str:
    if work.exists() and any(work.iterdir()):
        raise OfflineError(f"{work} is not empty")
    work.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="sw-offline-repo-"))
    try:
        commit, clone = checkout_base(bundle, work / "base", scratch / "base-clone")
        say(f"base at {commit[:12]} from the bundle")

        answers = choices(apps, photos)
        home = scratch / "home"
        (home / ".config/smallworlds").mkdir(parents=True)
        stored = stored_answers(work, domain, commit, git_url, answers["stored"])
        (home / ".config/smallworlds/community-setup.conf").write_text(
            "".join(f'{key}="{value}"\n' for key, value in stored.items()))
        env = prepare_environment(home)
        # The bundle's own prepare-community-repo.sh: the overlay it writes is the
        # one its commit expects.
        result = run(["bash", str(clone / "admin-tools/prepare-community-repo.sh")], cwd=work, env=env, check=False)
        if result.returncode != 0:
            raise OfflineError("prepare-community-repo.sh failed:\n" + result.stdout.decode(errors="replace")[-1500:]
                               + result.stderr.decode(errors="replace")[-1500:])
        say(f"overlay written for {domain}: {', '.join(apps)} (photos: {photos}, office: {answers['office']})")

        for path in sorted(work.glob("**/kustomization.yaml")):
            relative = path.relative_to(work)
            if relative.parts[0] in ("base", "charts", ".git"):
                continue
            path.write_text(rewrite_references(path.read_text(), str(relative.parent)))

        edited = apply_offline_edits(work / "base")
        edited += apply_extras_patches(work / "base", bundle)
        say(f"set for offline use: {', '.join(Path(p).parent.name for p in edited)}")
        bundle_tools = bundle_module()
        bundle_tools.place_offline_inputs(work / "base", bundle)
        schemas = bundle_tools.bundled_schemas(bundle)
        applications = json.loads((bundle / "applications.json").read_text())
        for row in bundle_tools.read_tsv(bundle / "charts" / "charts.tsv"):
            if any(user.startswith("application:") for user in row["used_by"].split(",")):
                bundle_tools.unpack_chart(bundle / "charts" / row["file"],
                                          work / "charts" / f"{row['chart']}-{row['version']}", schemas)

        root = work / "kustomization.yaml"
        routed = routed_applications(root.read_text(), git_url)
        patches = application_patches(applications, routed, git_url)
        root.write_text(with_patch_block(root.read_text(), patch_block(patches)))
        say(f"{len(routed)} Applications read their overlay directory, {len(patches)} were pointed at "
            f"the git server")

        remaining = remaining_remote_references(work)
        if remaining:
            raise OfflineError("references to the network remain:\n" + "\n".join(remaining))

        env_git = {**env, "HOME": str(home)}
        # --force: the base's .gitignore lists charts/ (kustomize's download cache
        # online), which here would leave every chart placed under base/ out of
        # the commit Argo CD reads — the working tree rendered, Argo CD could
        # not (VM drill, 2026-12-02). Everything in this tree was put there on
        # purpose.
        run(["git", "-C", str(work), "add", "--all", "--force", "."], env=env_git)
        run(["git", "-C", str(work), "commit", "-q", "-m", f"Offline Repository at base {commit[:12]}"], env=env_git)
        head = run(["git", "-C", str(work), "rev-parse", "HEAD"]).stdout.decode().strip()
        shutil.rmtree(clone, ignore_errors=True)
        return head
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def publish(work: Path, bare: Path) -> None:
    """The bare repository git daemon serves (replaced on every build)."""
    if bare.exists():
        shutil.rmtree(bare)
    run(["git", "clone", "-q", "--bare", str(work), str(bare)])
    run(["git", "-C", str(bare), "update-server-info"])


# --- the check -------------------------------------------------------------------


def check(work: Path, git_url: str) -> list[str]:
    """Render the root and every Application with no network (unshare -rn), from
    a fresh clone of the commit — what Argo CD reads, not the working tree, which
    can hold files the commit left out. For tests; the node has no Helm."""
    home = Path(tempfile.mkdtemp(prefix="sw-offline-check-"))
    env = {"PATH": os.environ["PATH"], "HOME": str(home)}
    failures = []
    try:
        run(["git", "clone", "-q", str(work), str(home / "clone")])
        work = home / "clone"
        root = run(["unshare", "-rn", "kubectl", "kustomize", str(work)], env=env, check=False)
        if root.returncode:
            return [f"root: {root.stderr.decode(errors='replace').strip()[-400:]}"]
        rendered = root.stdout.decode()
        apps = [doc for doc in re.split(r"^---\s*$", rendered, flags=re.M) if re.search(r"^kind: Application$", doc, re.M)]
        for doc in apps:
            name = re.search(r"^  name: (\S+)$", doc, re.M).group(1)
            repo = re.search(r"repoURL: (\S+)", doc).group(1).strip("'\"")
            path = re.search(r"^    path: (\S+)$", doc, re.M)
            if repo != git_url or not path:
                failures.append(f"{name}: reads {repo} {path.group(1) if path else '(no path)'}")
                continue
            target = work / path.group(1).strip("'\"")
            if (target / "Chart.yaml").exists():
                cmd = ["unshare", "-rn", "helm", "template", name, str(target)]
            else:
                cmd = ["unshare", "-rn", "kubectl", "kustomize", "--enable-helm", str(target)]
            result = run(cmd, env=env, check=False)
            if result.returncode:
                failures.append(f"{name}: {result.stderr.decode(errors='replace').strip().splitlines()[-1][:300]}")
        say(f"rendered the root and {len(apps)} Applications without network: {len(failures)} failed")
    finally:
        shutil.rmtree(home, ignore_errors=True)
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--bundle", required=True, help="the Offline Bundle")
    parser.add_argument("--work", required=True, help="an empty directory for the repository's working tree")
    parser.add_argument("--domain", required=True)
    parser.add_argument("--apps", required=True, help="optional applications, comma-separated")
    parser.add_argument("--photos", default="gallery", choices=["gallery", "immich"])
    parser.add_argument("--git-url", default=GIT_URL)
    parser.add_argument("--bare", help="also publish it as this bare repository")
    parser.add_argument("--check", action="store_true", help="render everything without network (tests)")
    args = parser.parse_args(argv)
    work = Path(args.work).resolve()
    head = build(Path(args.bundle).resolve(), work, args.domain,
                 [a for a in args.apps.split(",") if a], args.photos, args.git_url)
    say(f"Offline Repository at {head}")
    if args.bare:
        publish(work, Path(args.bare))
        say(f"published as {args.bare}")
    if args.check:
        failures = check(work, args.git_url)
        for failure in failures:
            print(f"!!! {failure}", file=sys.stderr)
        return 1 if failures else 0
    print(head)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OfflineError as error:
        print(f"!!! {error}", file=sys.stderr)
        sys.exit(1)
