"""The Operator Board's state documents for capture/operator_board.mjs, built
by the Board's own state.build() from example readings of the river choir's
cluster: once with nothing to report, once with one critical alert firing.

    python3 operator_board_docs.py <ring0.json>   → {"green": {...}, "red": {...}} on stdout

Ring 0's part is the real ring0.json; the cluster runs its newest verified
commit. Nothing is contacted.
"""
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
TENANT = os.path.join(HERE, "..", "..", "infrastructure", "kubernetes", "tenants", "operator-board")
sys.path.insert(0, os.path.join(TENANT, "src"))

import state  # noqa: E402

DOMAIN = "riverchoir.example"
BASE = "https://github.com/smallworlds-project/smallworlds.git"
OVERLAY = "https://github.com/riverchoir-ops/riverchoir-config.git"

ring0 = json.load(open(sys.argv[1]))
NOW = datetime.fromisoformat(ring0["updated"].replace("Z", "+00:00")).timestamp() + 120
running = state.newest_verified(ring0)["commit"]


def ago(hours):
    return state.iso(NOW - hours * 3600)


def app(name, wave, repo=BASE, revision=None):
    return {"metadata": {"name": name, "namespace": "argocd",
                         "annotations": {"argocd.argoproj.io/sync-wave": str(wave)}},
            "spec": {"source": {"repoURL": repo, "path": f"infrastructure/kubernetes/tenants/{name}"}},
            "status": {"sync": {"status": "Synced", "revision": revision or running},
                       "health": {"status": "Healthy"},
                       "operationState": {"phase": "Succeeded", "finishedAt": ago(3)}}}


APPS = ([app("smallworlds-root", 0, OVERLAY, "4c1d2e9a7b3f5e6d8c0a1b2c3d4e5f6a7b8c9d0e")]
        + [app(n, -10) for n in ("cert-manager", "cloudnative-pg", "persistent-storage", "traefik")]
        + [app("garage", -5)]
        + [app(n, 0) for n in ("keycloak", "dashboard", "kube-prometheus-stack", "loki-stack", "velero",
                               "operator-board", "headscale")]
        + [app(n, 1) for n in ("nextcloud", "immich", "jitsi", "excalidraw", "forgejo", "join")])


def ingress(ingress_name, host, /, **board):
    return {"metadata": {"name": ingress_name, "annotations": {f"smallworlds.network/board-{k}": v for k, v in board.items()}},
            "spec": {"rules": [{"host": f"{host}.{DOMAIN}"}]}}


INGRESSES = [
    ingress("argocd-server-private", "deploy", id="argocd", name="Argo CD", group="Operate", order="10"),
    ingress("grafana-private", "monitoring", id="grafana", name="Grafana", group="Operate", order="20"),
    ingress("keycloak-admin-private", "identity", id="keycloak", name="Keycloak admin", group="Operate",
            path="/admin/master/console/", order="30"),
    ingress("join-desk-private", "join", id="desk", name="Invitation Desk", group="Members", path="/desk/",
            order="10"),
]
NODE = {"metadata": {"name": "riverchoir-node"},
        "status": {"nodeInfo": {"kubeletVersion": "v1.36.5+k3s1"},
                   "conditions": [{"type": "Ready", "status": "True"}, {"type": "DiskPressure", "status": "False"}]}}
METRICS = {"free_percent": [{"metric": {"mountpoint": "/"}, "value": 71.0},
                            {"metric": {"mountpoint": "/mnt/smallworlds-data"}, "value": 64.0}],
           "days_left": [], "pv_free_percent": [{"metric": {}, "value": 58.0}],
           "uptime_seconds": [{"metric": {}, "value": 23 * 86400}],
           "webhook_sent_15m": [{"metric": {}, "value": 3.0}], "webhook_failed_1h": [{"metric": {}, "value": 0.0}],
           "alertmanager_reload_ok": [{"metric": {}, "value": 1.0}]}
RECEIVERS = ["monitoring/smallworlds-alerts/discard", "monitoring/smallworlds-alerts/push",
             "monitoring/smallworlds-heartbeat/heartbeat", "null"]
WATCHDOG = {"labels": {"alertname": "Watchdog", "severity": "none"}, "annotations": {},
            "startsAt": ago(500), "status": {"state": "active", "silencedBy": [], "inhibitedBy": []}}
DATABASES = ("keycloak", "nextcloud", "immich", "forgejo")


def backups(stale=None):
    clusters = [{"metadata": {"namespace": n, "name": f"{n}-database"},
                 "spec": {"plugins": [{"name": "barman-cloud.cloudnative-pg.io", "enabled": True,
                                       "parameters": {"barmanObjectName": "postgres-backups"}}]},
                 "status": {"conditions": []}} for n in DATABASES]
    stores = [{"metadata": {"namespace": n, "name": "postgres-backups"},
               "status": {"serverRecoveryWindow": {f"{n}-database": {
                   "lastSuccessfulBackupTime": ago(40 if n == stale else 7 + k)}}}}
              for k, n in enumerate(DATABASES)]
    cron = [{"metadata": {"namespace": ns, "name": name}, "spec": {"schedule": "0 2 * * *"},
             "status": {"lastSuccessfulTime": ago(6), "lastScheduleTime": ago(6)}}
            for ns, name in (("nextcloud", "pv-backup"), ("immich", "pv-backup"),
                             ("backup-replicator", "backup-replicator"))]
    return {"clusters": clusters, "objectstores": stores,
            "schedules": [{"metadata": {"name": "velero-daily-cluster-state"}, "spec": {}}],
            "velero_backups": [{"metadata": {"name": "v-1", "creationTimestamp": ago(5),
                                             "labels": {"velero.io/schedule-name": "velero-daily-cluster-state"}},
                                "status": {"phase": "Completed", "completionTimestamp": ago(5)}}],
            "cronjobs": cron}


def reading(data):
    return state.Reading(data=data, error=None, fetched_at=NOW, last_good_at=NOW)


def document(alerts, stale=None):
    return state.build(
        {"applications": reading({"items": APPS}), "ingresses": reading({"items": INGRESSES}),
         "alerts": reading(alerts), "nodes": reading({"items": [NODE]}), "prometheus": reading(METRICS),
         "backups": reading(backups(stale)), "rings": reading({"ring0": ring0, "compare": None, "compare_error": None}),
         "receivers": reading(RECEIVERS)}, NOW,
        base_repo_url=BASE, root_app="smallworlds-root",
        ring0_board_url="https://smallworlds-project.github.io/smallworlds/", refresh_seconds=30, slow_minutes=10)


STALE = {"labels": {"alertname": "CNPGBackupStale", "severity": "critical", "namespace": "forgejo"},
         "annotations": {"summary": "No recent base backup for CNPG cluster in forgejo"},
         "startsAt": ago(3), "status": {"state": "active", "silencedBy": [], "inhibitedBy": []}}
print(json.dumps({"now": state.iso(NOW), "green": document([WATCHDOG]),
                  "red": document([WATCHDOG, STALE], stale="forgejo")}))
