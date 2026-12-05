#!/usr/bin/env python3
"""Every certificate cert-manager issues for an Ingress has an ECDSA key.

Run: python3 admin-tools/test-certificate-keys.py

cert-manager's ingress-shim makes a Certificate for each Ingress annotated with
`cert-manager.io/cluster-issuer`, and without `cert-manager.io/private-key-algorithm`
that Certificate gets an RSA 2048 key. So every such annotation must have
`cert-manager.io/private-key-algorithm: ECDSA` on the next line, in the
manifests and in the Grafana values generate_domain_patches.py writes into
overlays (they replace the base's values whole).

Where `kubectl` is installed, each tenant carrying the annotation is also
rendered, so a Helm chart that drops annotations fails here.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
KUBERNETES = REPO / "infrastructure" / "kubernetes"
GENERATORS = [REPO / "admin-tools" / "generate_domain_patches.py"]

ISSUER = re.compile(r"^(\s*)cert-manager\.io/cluster-issuer:")
ALGORITHM = re.compile(r"cert-manager\.io/private-key-algorithm:\s*(\S+)")

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}" + (f"\n  {detail}" if detail else ""))


def sources():
    yield from sorted(KUBERNETES.rglob("*.yaml"))
    yield from GENERATORS


# 1. In the sources: the algorithm follows every issuer annotation.
tenants_with_issuer = set()
for path in sources():
    lines = path.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines):
        found = ALGORITHM.search(line)
        if found:
            check(f"{path.relative_to(REPO)}:{number + 1} names ECDSA",
                  found.group(1).strip("\"'") == "ECDSA", line.strip())
        issuer = ISSUER.match(line)
        if not issuer:
            continue
        following = lines[number + 1] if number + 1 < len(lines) else ""
        check(f"{path.relative_to(REPO)}:{number + 1} asks for an ECDSA key",
              following == f"{issuer.group(1)}cert-manager.io/private-key-algorithm: ECDSA",
              f"the next line is {following.strip()!r}")
        relative = path.relative_to(REPO).parts
        if relative[:3] == ("infrastructure", "kubernetes", "tenants"):
            tenants_with_issuer.add(relative[3])

check("some Ingress asks for a certificate at all", tenants_with_issuer)

# 2. Rendered: what the Helm charts make of it.
if shutil.which("kubectl"):
    for tenant in sorted(tenants_with_issuer):
        result = subprocess.run(["kubectl", "kustomize", "--enable-helm", str(KUBERNETES / "tenants" / tenant)],
                                capture_output=True, text=True)
        if result.returncode != 0:
            check(f"tenants/{tenant} renders", False, result.stderr.strip()[-400:])
            continue
        ingresses = [doc for doc in re.split(r"(?m)^---\s*$", result.stdout)
                     if re.search(r"(?m)^kind: Ingress\s*$", doc) and "cert-manager.io/cluster-issuer:" in doc]
        check(f"tenants/{tenant} renders an Ingress with an issuer", ingresses)
        for doc in ingresses:
            name = re.search(r"(?m)^  name: (\S+)", doc)
            check(f"tenants/{tenant} Ingress {name.group(1) if name else '?'} renders ECDSA",
                  re.search(r"(?m)^\s+cert-manager\.io/private-key-algorithm: ECDSA\s*$", doc))
else:
    print("SKIP rendering: kubectl not installed")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
