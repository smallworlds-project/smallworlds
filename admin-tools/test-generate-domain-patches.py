#!/usr/bin/env python3
"""generate_domain_patches.py must be safe to run twice.

The setup wizard's "Install again" reruns prepare-community-repo.sh, which calls
the generator for every application. It used to append every patch a second
time (2026-11-10, Ring 0), and three of them `add` env entries, which then
appeared twice in the container.
"""

import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
GENERATOR = ROOT / "admin-tools" / "generate_domain_patches.py"
APPS = ["dashboard", "keycloak", "join", "headscale", "forgejo", "immich", "nextcloud",
        "stalwart", "bulwark", "excalidraw", "jitsi", "pod-gateway",
        "euro-office", "argocd", "monitoring", "operator-board"]
# Applications whose router pair must both follow the domain: a pair that loses
# one keeps smallworlds.network on that router (CLAUDE.md, doc/hardening.md).
ROUTER_PAIRS = {"operator-board": ["operator-board", "operator-board-private"],
                "argocd": ["argocd-server", "argocd-server-private"],
                "join": ["join-desk", "join-desk-private"]}


def run(app: str, path: pathlib.Path) -> None:
    extra = ["--office-backend", "euro-office"] if app == "nextcloud" else []
    subprocess.run([sys.executable, str(GENERATOR), "--app", app,
                    "--domain", "example.org", "--ext=.canary",
                    "--kustomization-file", str(path), *extra],
                   check=True, capture_output=True, text=True)


def monitoring_values_survive(tmp: pathlib.Path) -> int:
    """The overlay sets Grafana's hostname and leaves the chart values alone; the
    copy of the values that older overlays carry goes away, and nothing else."""
    path = tmp / "old-overlay.yaml"
    before = "resources:\n  - ../base\n\npatches:\n  - target:\n      kind: Ingress\n      name: first\n    patch: |-\n      - op: remove\n        path: /a\n"
    copy = ("  - target:\n      group: argoproj.io\n      kind: Application\n      name: kube-prometheus-stack\n"
            "    patch: |-\n      - op: replace\n        path: /spec/source/helm/values\n        value: |\n"
            "          # a comment\n          grafana:\n\n            ingress:\n              enabled: true\n")
    after = "  - target:\n      kind: Ingress\n      name: last\n    patch: |-\n      - op: remove\n        path: /b\n"
    path.write_text(before + copy + after)
    run("monitoring", path)
    text = path.read_text()
    problems = []
    if not text.startswith(before + after):
        problems.append("the old copy of the chart values is not removed cleanly")
    if "helm/values" in text:
        problems.append("the chart values are replaced; later changes in apps/ would not arrive")
    if "name: grafana.ingress.hosts[0]\n            value: monitoring.canary.example.org" not in text:
        problems.append("Grafana's hostname is not set")
    for problem in problems:
        print(f"FAIL monitoring: {problem}")
    return len(problems)


def main() -> int:
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        for app in APPS:
            path = pathlib.Path(tmp) / f"{app}.yaml"
            path.write_text(f"resources:\n  - ../base/{app}\n")
            run(app, path)
            first = path.read_text()
            run(app, path)
            if path.read_text() != first:
                print(f"FAIL {app}: a second run changed the kustomization")
                failures += 1
            elif "target:" not in first and app != "euro-office":
                print(f"FAIL {app}: the first run wrote no patch")
                failures += 1
            for ingress in ROUTER_PAIRS.get(app, []):
                if f"      name: {ingress}\n" not in first:
                    print(f"FAIL {app}: no host patch for Ingress {ingress}")
                    failures += 1
            if app == "operator-board" and "ops.canary.example.org" not in first:
                print("FAIL operator-board: the host is not ops.<ext>.<domain>")
                failures += 1
        failures += monitoring_values_survive(pathlib.Path(tmp))
    if not failures:
        print(f"PASS a second run leaves all {len(APPS)} kustomizations unchanged")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
