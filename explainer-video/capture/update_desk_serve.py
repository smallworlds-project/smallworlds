"""Starts the real Update Desk for capture/update_desk.mjs, with nothing
outside this machine involved:

- the base is this checkout's own main history, read up to a fixed commit;
- Ring 0's verdicts come from the Desk's own verdict cache
  (~/.smallworlds/update-desk/verdicts.json, written by a real run), never
  from GitHub;
- the overlay is a throwaway one in the shape prepare-community-repo.sh
  writes, pinned to START, with a bare remote of its own;
- kubectl is the Desk's test stand-in (tests/fake_kubectl.py), and rendering
  is replaced as in test_desk.py, since the overlay names github.com.

Prints one line, the Desk's URL, then serves until killed.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import http.server

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DESK_DIR = os.path.join(REPO, "admin-tools", "update-desk")
sys.path.insert(0, DESK_DIR)

import basegit  # noqa: E402
import desk  # noqa: E402
import engine  # noqa: E402
import pins  # noqa: E402

START = "3eadc13e9"   # 2026-11-22, the community's base commit
MAIN = "21917d4"      # 2026-11-24, the newest commit shown as main
B = "https://github.com/smallworlds-project/smallworlds.git"
APPS = ("nextcloud", "immich", "jitsi", "excalidraw", "forgejo")
CACHE = os.path.expanduser("~/.smallworlds/update-desk/verdicts.json")


def git(cwd, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "ops", "GIT_AUTHOR_EMAIL": "ops@riverchoir.example",
           "GIT_COMMITTER_NAME": "ops", "GIT_COMMITTER_EMAIL": "ops@riverchoir.example"}
    return subprocess.run(["git", "-C", cwd, *args], check=True, capture_output=True, text=True, env=env).stdout.strip()


class CachedVerdicts:
    """Ring 0's final verdicts from the cache; Ring 0 itself up to date."""

    def __init__(self):
        with open(CACHE) as handle:
            self.known = json.load(handle)
        self.lookup_error = None

    def lookup(self, shas, since):
        pass

    def of(self, sha):
        return self.known.get(sha) or {"state": None}

    def load_ring0(self):
        pass

    def now(self):
        return {"now": {"state": "up-to-date"}, "updated": None, "error": None}


tmp = tempfile.mkdtemp(prefix="update-desk-capture-")
start = git(REPO, "rev-parse", START)
main = git(REPO, "rev-parse", MAIN)

# The overlay, as prepare-community-repo.sh writes it, on the base commit START.
src = os.path.join(tmp, "riverchoir-config-src")
os.makedirs(os.path.join(src, "keycloak"))
os.makedirs(os.path.join(src, "dashboard"))
# The Desk reads the community's domain from the dashboard's host patch.
with open(os.path.join(src, "dashboard", "kustomization.yaml"), "w") as handle:
    handle.write("resources:\n  - ../base-dashboard\npatches:\n  - patch: |-\n      - op: replace\n"
                 "        path: /spec/rules/0/host\n        value: dashboard.riverchoir.example\n")
with open(os.path.join(src, "kustomization.yaml"), "w") as handle:
    handle.write("resources:\n"
                 f"  - https://github.com/smallworlds-project/smallworlds.git/infrastructure/kubernetes?ref={start}\n"
                 + "".join(f"  - https://raw.githubusercontent.com/smallworlds-project/smallworlds/{start}/infrastructure/kubernetes/apps/{a}.yaml\n" for a in APPS))
with open(os.path.join(src, "keycloak", "kustomization.yaml"), "w") as handle:
    handle.write(f"resources:\n  - https://github.com/smallworlds-project/smallworlds.git/infrastructure/kubernetes/tenants/keycloak?ref={start}\n")
git(src, "init", "-q", "-b", "main")
git(src, "add", "-A")
git(src, "commit", "-q", "-m", "riverchoir.example")
bare = os.path.join(tmp, "riverchoir-config.git")
git(tmp, "clone", "-q", "--bare", src, bare)
overlay = os.path.join(tmp, "riverchoir-config")
git(tmp, "clone", "-q", bare, overlay)
overlay_sha = git(overlay, "rev-parse", "HEAD")

# The cluster: the Desk's test stand-in for kubectl.
bin_dir = os.path.join(tmp, "bin")
os.makedirs(bin_dir)
with open(os.path.join(bin_dir, "kubectl"), "w") as handle:
    handle.write(f"#!/bin/sh\nexec {sys.executable} {os.path.join(DESK_DIR, 'tests', 'fake_kubectl.py')} \"$@\"\n")
os.chmod(os.path.join(bin_dir, "kubectl"), 0o755)
apps = [{"name": "smallworlds-root", "repoURL": "https://github.com/riverchoir-ops/riverchoir-config.git",
         "targetRevision": overlay_sha, "revision": overlay_sha, "namespace": "argocd"},
        {"name": "keycloak", "repoURL": "https://github.com/riverchoir-ops/riverchoir-config.git",
         "targetRevision": "HEAD", "revision": overlay_sha}]
apps += [{"name": a, "repoURL": B, "targetRevision": start, "revision": start} for a in APPS]
for app in apps:
    app.update(sync="Synced", health="Healthy")
state = os.path.join(tmp, "kube.json")
with open(state, "w") as handle:
    json.dump({"applications": apps, "tags": {}, "databases": [
        {"namespace": n, "name": f"{n}-db"} for n in ("keycloak", "nextcloud", "immich", "forgejo")]}, handle)
os.environ.update({"PATH": bin_dir + os.pathsep + os.environ["PATH"], "FAKE_KUBE_STATE": state,
                   "FAKE_KUBE_OVERLAY": overlay})


def render(overlay_path, timeout=180):
    ref = pins.read(overlay_path).ref
    return "".join(f"---\nkind: Application\nmetadata:\n  name: {a}\nspec:\n  source:\n"
                   f"    repoURL: {B}\n    targetRevision: {ref}\n" for a in APPS)


pins.render = render
base = basegit.BaseRepo(REPO, main=main)
base.fetch = lambda: None
desk.DESK = engine.Desk(REPO, overlay, None, base=base, verdicts=CachedVerdicts())
desk.DESK.refresh(fetch=False)
if desk.DESK.path_error:
    print("path error:", desk.DESK.path_error, file=sys.stderr)
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), desk.Handler)
server.daemon_threads = True
print(json.dumps({"url": f"http://localhost:{server.server_address[1]}/?t={desk.TOKEN}", "tmp": tmp}), flush=True)
threading.Thread(target=server.serve_forever, daemon=True).start()
threading.Event().wait()
