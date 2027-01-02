#!/usr/bin/env python3
"""Who holds which cross-namespace right among the tenants' setup jobs.

The bindings in namespaces.yaml stay for the life of the cluster, so each goes to
the account of the jobs that need it: `setup-oidc-sa` reaches Keycloak,
`setup-storage-sa` object storage, `setup-sa` neither. Checked here:

  - a job that reaches another namespace runs as the account for it, and that
    account is bound in its tenant;
  - no account is bound where no job uses it;
  - exec is granted for named pods only.

    python3 admin-tools/test-setup-rbac.py
"""
import re
import unittest
from pathlib import Path

import yaml

K8S = Path(__file__).resolve().parent.parent / "infrastructure" / "kubernetes"
BASES = {"keycloak-client-job", "garage-init-job", "velero-garage-init-job"}
ACCOUNTS = {"setup-sa", "setup-oidc-sa", "setup-storage-sa", "keycloak-setup-sa"}


def load(path):
    return [d for d in yaml.safe_load_all(path.read_text()) if d]


def jobs():
    """(tenant, job name, account, script) of every job run as a setup account."""
    for kustomization in sorted(K8S.glob("tenants/*/kustomization.yaml")):
        tenant = kustomization.parent.name
        paths = [kustomization.parent / r for r in yaml.safe_load(kustomization.read_text()).get("resources", [])
                 if r.endswith(".yaml") and "://" not in r]
        paths += [next((K8S / "bases" / b).glob("*job.yaml")) for b in BASES
                  if f"bases/{b}\n" in kustomization.read_text() + "\n"]
        for path in paths:
            for doc in load(path):
                if doc["kind"] != "Job":
                    continue
                spec = doc["spec"]["template"]["spec"]
                if spec.get("serviceAccountName") in ACCOUNTS:
                    yield tenant, doc["metadata"]["name"], spec["serviceAccountName"], yaml.safe_dump(spec, width=10**6)


def reaches(tenant, script):
    """The Roles of namespaces.yaml a job's script needs."""
    roles = set()
    if tenant != "keycloak" and "keycloak-admin-creds" in script:
        roles.add("tenant-setup-keycloak")
    if "keycloak-stalwart-secret" in script:
        roles.add("stalwart-keycloak-secret-writer")
    if "smallworlds-object-storage" in script:
        roles |= {"tenant-setup-default-read", "tenant-setup-garage-backup"}
        if "TENANT_BUCKET_NAMESPACE" in script and tenant != "pod-gateway":
            roles.add("tenant-setup-garage")
    if "smallworlds-global-config" in script:
        roles.add("tenant-setup-default-config")
    return roles


class SetupRbacTest(unittest.TestCase):
    docs = load(K8S / "namespaces.yaml")
    jobs = list(jobs())

    def test_the_jobs_are_found(self):
        self.assertGreater(len(self.jobs), 20)
        self.assertEqual(ACCOUNTS, {account for _, _, account, _ in self.jobs})

    def test_bindings_are_exactly_what_the_jobs_need(self):
        bound = {(d["metadata"]["name"], s["name"], s["namespace"]) for d in self.docs
                 if d["kind"] == "RoleBinding" for s in d["subjects"]}
        needed = {(role, account, tenant) for tenant, _, account, script in self.jobs
                  for role in reaches(tenant, script)}
        self.assertEqual(needed, bound)

    def test_an_account_serves_one_purpose(self):
        allowed = {"setup-sa": {"tenant-setup-default-config"},
                   "setup-oidc-sa": {"tenant-setup-keycloak", "stalwart-keycloak-secret-writer"},
                   "setup-storage-sa": {"tenant-setup-default-read", "tenant-setup-garage", "tenant-setup-garage-backup"},
                   "keycloak-setup-sa": {"tenant-setup-default-read", "tenant-setup-garage-backup"}}
        for tenant, name, account, script in self.jobs:
            self.assertLessEqual(reaches(tenant, script), allowed[account], f"{tenant}/{name} runs as {account}")

    def test_exec_and_secrets_are_granted_by_name(self):
        for doc in self.docs:
            for rule in doc.get("rules", []) if doc["kind"] == "Role" else []:
                named = bool(rule.get("resourceNames"))
                self.assertNotIn("*", rule["resources"] + rule["verbs"])
                if "pods/exec" in rule["resources"] or ("secrets" in rule["resources"] and rule["verbs"] != ["create"]):
                    self.assertTrue(named, f"{doc['metadata']['name']}: {rule}")

    def test_the_local_role_covers_secrets_only(self):
        role = next(d for d in load(K8S / "bases/setup-rbac/setup-rbac.yaml") if d["kind"] == "Role")
        self.assertEqual([["secrets"]], [r["resources"] for r in role["rules"]])
        for tenant, name, account, script in self.jobs:
            if account == "keycloak-setup-sa":
                continue
            for line in re.findall(r"kubectl (?:get|exec|patch|delete|create|apply)[^\n|;]*", script):
                if re.search(r"-n [\"']?\$?\{?(?:TENANT_NAMESPACE|NAMESPACE|" + tenant + r")\b", line):
                    self.assertRegex(line, r"\bsecret\b", f"{tenant}/{name}: {line}")


if __name__ == "__main__":
    unittest.main()
