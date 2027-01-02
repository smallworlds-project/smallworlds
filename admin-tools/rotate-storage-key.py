#!/usr/bin/env python3
"""Give a cluster with external object storage a new S3 key (docs/adr/0053).

    rotate-storage-key.py --kubeconfig FILE --ssh root@NODE plan     reads only
    rotate-storage-key.py --kubeconfig FILE --ssh root@NODE switch   asks for the new key
    rotate-storage-key.py --kubeconfig FILE --ssh root@NODE verify   makes real backups

The key lives in k3s' manifests directory on the node, so it is replaced there:
a change to the Secret alone is undone when k3s restarts. The tenants' setup
jobs then copy it into their own Secrets on a full Argo CD sync.

With `switch --separate-backup` the cluster gets two keys, one for the
applications' buckets and one for the backups. Without it, one key for both.
Every new key is tried on every bucket before anything changes. A secret is
never printed and never on a command line.

The old key stays valid until you delete it at the provider. Run `verify` again
after that: only then does a success prove that nothing still uses the old one.
The whole procedure: doc/operations.md, §8.
"""
import argparse
import base64
import getpass
import json
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

MANIFEST = "/var/lib/rancher/k3s/server/manifests/smallworlds-secrets.yaml"
MAIN = ("default", "smallworlds-object-storage")

# Runs on the node. Reads {"old": current accessKeyId, "set": {field: value}} on
# stdin and replaces the file in one step, so k3s never reads half of it.
NODE_EDIT = r'''
import json, os, re, sys
path = sys.argv[1]
request = json.load(sys.stdin)
before = after = open(path).read()
for field, value in request["set"].items():
    line = re.compile(r'^(\s+' + field + r': )"([^"]*)"[ \t]*$', re.M)
    found = line.findall(before)
    if len(found) != 1:
        sys.exit("expected one line %s in the node's file, found %d" % (field, len(found)))
    if field == "accessKeyId" and found[0][1] not in (request["old"], value):
        sys.exit("the node's file does not hold the cluster's key")
    after = line.sub(lambda m: m.group(1) + '"' + value + '"', after)
if after == before:
    print("already replaced")
    sys.exit()
# Beside the manifests directory, not in it: k3s applies whatever lies there.
new = os.path.join(os.path.dirname(os.path.dirname(path)), ".smallworlds-secrets.new")
with os.fdopen(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write(after)
    f.flush()
    os.fsync(f.fileno())
os.replace(new, path)
print("replaced")
'''


def say(text):
    print(time.strftime("%H:%M:%S "), text, flush=True)


def mask(key):
    return f"{key[:4]}…{key[-4:]}" if key else "(none)"


class Cluster:
    def __init__(self, args):
        self.kubectl = ["kubectl", "--kubeconfig", str(Path(args.kubeconfig).expanduser())]
        if args.node_exec:
            self.ssh, self.sudo = args.node_exec.split(), []
        else:
            self.ssh = ["ssh", "-o", "ConnectTimeout=15", *shlex.split(args.ssh)]
            self.sudo = [] if "root@" in args.ssh else ["sudo", "-n"]

    def k(self, *args, stdin=None):
        result = subprocess.run([*self.kubectl, "--request-timeout=30s", *args],
                                input=stdin, text=True, capture_output=True)
        if result.returncode:
            sys.exit(f"kubectl {' '.join(args[:4])}: {result.stderr.strip()[-400:]}")
        return result.stdout

    def json(self, *args):
        return json.loads(self.k("get", *args, "-o", "json"))

    def secrets(self):
        """{(namespace, name): {field: value}} of every Secret that carries a storage key."""
        found = {}
        for item in self.json("secrets", "-A")["items"]:
            key = (item["metadata"]["namespace"], item["metadata"]["name"])
            if key == MAIN or key[1].startswith("garage-secret") or key[1] == "velero-s3-creds":
                found[key] = {field: base64.b64decode(value).decode()
                              for field, value in (item.get("data") or {}).items()}
        return found

    def apps(self, namespaces):
        """The Applications whose setup jobs write those namespaces' Secrets."""
        found = []
        for app in self.json("applications.argoproj.io", "-n", "argocd")["items"]:
            source = json.dumps([app["spec"].get("source"), app["spec"].get("sources")])
            tenant = app["spec"]["destination"].get("namespace") in namespaces and "tenants/" in source
            if tenant or app["metadata"]["name"] in namespaces:
                found.append(app)
        return found

    def consumers(self, names):
        """Deployments that name one of those Secrets; they read the key at start."""
        return [(d["metadata"]["namespace"], d["metadata"]["name"])
                for d in self.json("deployments", "-A")["items"]
                if any(f'"{name}"' in json.dumps(d["spec"]) for name in names)]


def unfit(apps):
    """Applications that are not settled: a sync now would fail or hide a fault."""
    names = []
    for app in apps:
        status = app.get("status", {})
        phase = status.get("operationState", {}).get("phase")
        if (app.get("operation") or phase != "Succeeded"
                or status.get("sync", {}).get("status") != "Synced"
                or status.get("health", {}).get("status") != "Healthy"):
            names.append(app["metadata"]["name"])
    return names


def wait(what, seconds, left, advice=""):
    end = time.monotonic() + seconds
    reported = time.monotonic()
    while remaining := left():
        if time.monotonic() > end:
            sys.exit(f"Gave up after {seconds // 60} min, {what}: {remaining}\n{advice}".rstrip())
        if time.monotonic() - reported > 30:
            say(f"waiting, {what}: {remaining}")
            reported = time.monotonic()
        time.sleep(5)


def s3(main, key, secret, path, *extra):
    """HTTP status of one signed request. The key goes to curl on stdin."""
    result = subprocess.run(
        ["curl", "-sS", "-K", "-", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "30",
         "--aws-sigv4", f"aws:amz:{main['region']}:s3", *extra, f"{main['endpoint'].rstrip('/')}/{path}"],
        input=f'user = "{key}:{secret}"\n', text=True, capture_output=True)
    return result.stdout.strip() or result.stderr.strip()


def backup_side(secret):
    """Whether a tenant's Secret carries the backup key (bases/garage-init-job)."""
    namespace, name = secret
    return namespace in ("velero", "keycloak", "pod-gateway") or name != "garage-secret"


def key_id(fields):
    in_file = re.search(r"aws_access_key_id=(\S+)", fields.get("cloud", ""))
    return fields.get("accessKeyId") or fields.get("accessKey") or (in_file.group(1) if in_file else "")


def buckets(cluster, secrets, prefix):
    """(applications' buckets, backup buckets), from the Secrets and from what
    CNPG and Velero really use: an older cluster's databases share one bucket."""
    apps, backups = set(), {f"{prefix}-velero-backups"}
    for secret, fields in secrets.items():
        if secret != MAIN and fields.get("bucket"):
            (backups if backup_side(secret) else apps).add(fields["bucket"])
    for store in cluster.json("objectstores.barmancloud.cnpg.io", "-A")["items"]:
        path = store["spec"]["configuration"]["destinationPath"]
        backups.add(path.removeprefix("s3://").split("/")[0])
    for location in cluster.json("backupstoragelocations.velero.io", "-A")["items"]:
        backups.add(location["spec"]["objectStorage"]["bucket"])
    return sorted(apps), sorted(backups)


def plan(cluster):
    secrets = cluster.secrets()
    if MAIN not in secrets:
        sys.exit("No default/smallworlds-object-storage: this cluster has no external object storage.")
    main = secrets[MAIN]
    if main.get("backupEndpoint") and main["backupEndpoint"] != main["endpoint"]:
        sys.exit("This cluster's backups go to another provider; that is not handled here.")
    copies = [secret for secret, fields in secrets.items() if secret != MAIN and key_id(fields)]
    namespaces = {namespace for namespace, _ in copies}
    apps = cluster.apps(namespaces)
    missing = namespaces - {app["spec"]["destination"]["namespace"] for app in apps}
    if missing:
        sys.exit(f"No Application found for {sorted(missing)}")
    users = cluster.consumers({name for _, name in copies})
    app_buckets, backup_buckets = buckets(cluster, secrets, main["bucketPrefix"])
    busy = unfit(apps)
    say(f"key, apps        {mask(main['accessKeyId'])}   {', '.join(app_buckets)}")
    say(f"key, backups     {mask(main.get('backupAccessKeyId') or main['accessKeyId'])}   {', '.join(backup_buckets)}")
    say(f"copies           {len(copies)} Secrets in {', '.join(sorted(namespaces))}")
    say(f"to sync          {', '.join(sorted(app['metadata']['name'] for app in apps))}")
    say(f"to restart       {', '.join('/'.join(user) for user in users)}")
    say(f"not settled      {', '.join(busy) if busy else 'nothing, ready to switch'}")
    return main, secrets, apps, users, busy


def ask(what):
    key = input(f"New access key{what}: ").strip()
    secret = getpass.getpass(f"New secret key{what} (hidden): ").strip()
    for value in (key, secret):
        if not re.fullmatch(r"[A-Za-z0-9+/=_.-]{8,}", value):
            sys.exit("That does not look like an S3 key. Nothing was changed.")
    return key, secret


def test_key(main, key, secret, allowed, refused, what):
    """Exit unless the key can use every bucket of its side and none of the other."""
    def listing(bucket):
        return s3(main, key, secret, f"{bucket}?list-type=2&max-keys=1")

    denied = [f"{bucket} ({code})" for bucket in allowed if (code := listing(bucket)) != "200"]
    if denied:
        sys.exit(f"The {what} key cannot list: {', '.join(denied)}. Nothing was changed.")
    for bucket in allowed:
        probe = f"{bucket}/key-rotation-probe"
        put = s3(main, key, secret, probe, "-X", "PUT", "-d", "probe")
        delete = s3(main, key, secret, probe, "-X", "DELETE")
        if put != "200" or delete not in ("200", "204"):
            sys.exit(f"The {what} key cannot write or delete in {bucket} ({put}/{delete}). Nothing was changed.")
    too_wide = [f"{bucket} ({code})" for bucket in refused if (code := listing(bucket)) != "403"]
    if too_wide:
        sys.exit(f"The {what} key should be refused, but is not: {', '.join(too_wide)}. Nothing was changed.")
    say(f"{what} key {mask(key)}: reads, writes and deletes in {len(allowed)} buckets"
        + (f", refused in {len(refused)}" if refused else ""))


def update_answers(path, main, key, secret, backup_key, backup_secret):
    """Keep the installer's saved answers in step, or its next run plants the old key."""
    if not path.exists() or main["accessKeyId"] not in path.read_text():
        say(f"installer answers NOT updated, the old key is not in {path}")
        return
    answers = {"S3_ACCESS_KEY_ID": key, "S3_SECRET_ACCESS_KEY": secret,
               "S3_BACKUP_ENDPOINT": main["endpoint"] if backup_key else "",
               "S3_BACKUP_REGION": main["region"] if backup_key else "",
               "S3_BACKUP_ACCESS_KEY_ID": backup_key, "S3_BACKUP_SECRET_ACCESS_KEY": backup_secret}
    text = path.read_text()
    for name, value in answers.items():
        text = re.sub(rf"(?m)^((?:export )?{name}=).*$", lambda m: f'{m.group(1)}"{value}"', text)
    path.write_text(text)
    say(f"installer answers updated: {path}")


def switch(cluster, args):
    main, secrets, apps, users, busy = plan(cluster)
    if busy:
        sys.exit("Applications are still busy or unhealthy. Try again when they have settled.")
    app_buckets, backup_buckets = buckets(cluster, secrets, main["bucketPrefix"])
    if args.separate_backup:
        key, secret = ask(", applications")
        backup_key, backup_secret = ask(", backups")
        if key == backup_key:
            sys.exit("Both keys are the same. Nothing was changed.")
        test_key(main, key, secret, app_buckets, backup_buckets, "application")
        test_key(main, backup_key, backup_secret, backup_buckets, app_buckets, "backup")
        new = f"applications {mask(key)}, backups {mask(backup_key)}"
    else:
        if main.get("backupAccessKeyId"):
            sys.exit("This cluster has a separate backup key: use --separate-backup.")
        key, secret = ask("")
        backup_key = backup_secret = ""
        test_key(main, key, secret, sorted({*app_buckets, *backup_buckets}), [], "new")
        new = mask(key)
    if input(f"Replace {mask(main['accessKeyId'])} on this cluster by: {new}? [yes/no] ").strip() != "yes":
        sys.exit("Nothing was changed.")

    fields = {"accessKeyId": key, "secretAccessKey": secret,
              "backupAccessKeyId": backup_key, "backupSecretAccessKey": backup_secret}
    command = " ".join(shlex.quote(word) for word in [*cluster.sudo, "python3", "-c", NODE_EDIT, args.manifest])
    result = subprocess.run([*cluster.ssh, command], text=True, capture_output=True,
                            input=json.dumps({"old": main["accessKeyId"], "set": fields}))
    if result.returncode:
        sys.exit(f"On the node: {(result.stderr or result.stdout).strip()[-400:]}\nNothing was changed.")
    say(f"node file: {result.stdout.strip()}")

    def stale(wanted):
        now = cluster.secrets()
        old = []
        for name in wanted:
            expected = backup_key if backup_key and name != MAIN and backup_side(name) else key
            have = now.get(name, {})
            if key_id(have) != expected or name == MAIN and have.get("backupAccessKeyId", "") != backup_key:
                old.append("/".join(name))
        return old

    again = "The old key is still valid, nothing is broken: fix this and run `switch` again."
    wait("k3s applies the node's file", 300, lambda: stale([MAIN]), again)
    if args.cache:
        update_answers(Path(args.cache).expanduser(), main, key, secret, backup_key, backup_secret)
    roll_out(cluster, apps, users, secrets, stale, again)
    if backup_key:
        say("Before the installer runs again: STORED_S3_BACKUP_ENDPOINT and STORED_S3_BACKUP_REGION in "
            f"~/.config/smallworlds/community-setup.conf must be {main['endpoint']} and {main['region']}. "
            "Left empty, the installer drops the backup key.")
    say("Done. Next: run `verify`; if it is good, delete the old key at the provider and run `verify` once more.")


def roll_out(cluster, apps, users, secrets, stale, again):
    """Full syncs, because hooks run on nothing less; then restart what reads the key."""
    namespaces = {namespace for namespace, _ in secrets}
    names = [app["metadata"]["name"] for app in apps]
    for app in apps:
        sync = {"prune": True}
        if options := app["spec"].get("syncPolicy", {}).get("syncOptions"):
            sync["syncOptions"] = options
        operation = {"initiatedBy": {"username": "rotate-storage-key"}, "sync": sync}
        cluster.k("patch", "applications.argoproj.io", app["metadata"]["name"], "-n", "argocd",
                  "--type", "merge", "-p", json.dumps({"operation": operation}))
    say(f"syncing {', '.join(names)}")
    copies = [secret for secret, fields in secrets.items() if secret != MAIN and key_id(fields)]
    wait("setup jobs write the new key", 1200, lambda: stale(copies), again)
    wait("syncs finish", 1200, lambda: unfit(
        [app for app in cluster.apps(namespaces) if app["metadata"]["name"] in names]), again)
    for namespace, name in users:
        cluster.k("rollout", "restart", f"deployment/{name}", "-n", namespace)
    for namespace, name in users:
        # Without the request timeout: this call waits on purpose.
        result = subprocess.run([*cluster.kubectl, "rollout", "status", f"deployment/{name}",
                                 "-n", namespace, "--timeout=600s"], text=True, capture_output=True)
        if result.returncode:
            sys.exit(f"{namespace}/{name} did not come back: {result.stderr.strip()[-300:]}")
    say("restarted " + ", ".join("/".join(user) for user in users))


def verify(cluster):
    main, secrets, *_ = plan(cluster)
    key = main["accessKeyId"]
    backup_key = main.get("backupAccessKeyId") or key
    other = ["/".join(secret) for secret, fields in secrets.items() if secret != MAIN and key_id(fields)
             and key_id(fields) != (backup_key if backup_side(secret) else key)]
    if other:
        sys.exit(f"Another key than expected in: {', '.join(other)}")

    stamp = time.strftime("%m%d%H%M%S")
    backups = [{"apiVersion": "postgresql.cnpg.io/v1", "kind": "Backup",
                "metadata": {"name": f"key-check-{stamp}", "namespace": db["metadata"]["namespace"]},
                "spec": {"cluster": {"name": db["metadata"]["name"]}, "method": "plugin",
                         "pluginConfiguration": {"name": "barman-cloud.cloudnative-pg.io"}}}
               for db in cluster.json("clusters.postgresql.cnpg.io", "-A")["items"]]
    backups.append({"apiVersion": "velero.io/v1", "kind": "Backup",
                    "metadata": {"name": f"key-check-{stamp}", "namespace": "velero"},
                    "spec": {"includedNamespaces": ["dashboard"], "snapshotVolumes": False, "ttl": "24h0m0s"}})
    cluster.k("create", "-f", "-", stdin=json.dumps({"apiVersion": "v1", "kind": "List", "items": backups}))
    jobs = []
    for cronjob in cluster.json("cronjobs", "-A")["items"]:
        namespace, name = cronjob["metadata"]["namespace"], cronjob["metadata"]["name"]
        if "garage-secret" in json.dumps(cronjob["spec"]) and not cronjob["spec"].get("suspend"):
            job = f"key-check-{name}-{stamp}"[:63]
            cluster.k("create", "job", job, f"--from=cronjob/{name}", "-n", namespace)
            jobs.append((namespace, job))
    say(f"started {len(backups) - 1} database backups, 1 Velero backup, {len(jobs)} file backups")

    def unfinished():
        failed, left = [], []
        for backup in backups:
            kind = "backups." + backup["apiVersion"].split("/")[0]
            namespace = backup["metadata"]["namespace"]
            status = cluster.json(kind, backup["metadata"]["name"], "-n", namespace).get("status", {})
            phase = status.get("phase", "")
            if phase.lower() in ("failed", "partiallyfailed", "failedvalidation"):
                failed.append(f"{namespace} backup {phase}")
            elif phase.lower() != "completed":
                left.append(f"{namespace} {phase or 'new'}")
        for namespace, job in jobs:
            conditions = cluster.json("job", job, "-n", namespace).get("status", {}).get("conditions", [])
            reached = {condition["type"] for condition in conditions if condition["status"] == "True"}
            if "Failed" in reached:
                failed.append(f"{namespace}/{job}")
            elif "Complete" not in reached:
                left.append(f"{namespace}/{job}")
        if failed:
            sys.exit("FAILED: " + ", ".join(failed))
        return left

    wait("backups", 2400, unfinished)
    say(f"All backups written with {mask(backup_key)}."
        + (f" Applications use {mask(key)}." if backup_key != key else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kubeconfig", required=True)
    parser.add_argument("--ssh", default="", help='how to reach the node: root@NODE or "-p 2222 admin@NODE"')
    parser.add_argument("--cache", help="this cluster's .smallworlds-cache.env, if you keep one: updated too")
    parser.add_argument("--separate-backup", action="store_true", help="switch: ask for two keys")
    parser.add_argument("--manifest", default=MANIFEST, help=argparse.SUPPRESS)
    parser.add_argument("--node-exec", help=argparse.SUPPRESS)
    parser.add_argument("action", choices=["plan", "switch", "verify"])
    args = parser.parse_args()
    if args.action == "switch" and not (args.ssh or args.node_exec):
        parser.error("switch needs --ssh")
    cluster = Cluster(args)
    if args.action == "switch":
        switch(cluster, args)
    else:
        {"plan": plan, "verify": verify}[args.action](cluster)


if __name__ == "__main__":
    main()
