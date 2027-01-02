[Handbook](README.md) › 11. Monitoring, alerting and the Operator Board

# 11. Monitoring, alerting and the Operator Board

How the cluster watches itself, how it tells its Operator that something is
wrong, and the one page that shows the Operator where things stand.

Decisions: ADR 0049 (system notification is not mail), 0068 (the Operator
Board), 0072 (the NAS pull reports to healthchecks.io). Alert configuration: `apps/alertmanager-config.yaml`; rules:
`apps/*-alerts.yaml`.

## 1. The monitoring stack

| Component | From | Notes |
|---|---|---|
| Prometheus, Alertmanager, Grafana, node-exporter, kube-state-metrics | `apps/kube-prometheus-stack.yaml` (wave 0, namespace `monitoring`) | Prometheus 20 Gi, Alertmanager 2 Gi. Selects every `ServiceMonitor`/`PodMonitor` in the cluster, not only the chart's own. Grafana at `monitoring.<domain>`, private ([chapter 6](hardening.md), §1); its admin password is `grafana-admin-creds` |
| Loki and Alloy | `apps/logging.yaml` → `tenants/logging` (wave 0, namespace `monitoring`) | logs from every pod, kept 30 days, 20 Gi; Grafana reads them as the data source "Loki" (Explore). Only the `monitoring` namespace may reach Loki |
| `smallworlds-monitoring` PriorityClass | `apps/priorityclasses.yaml` (wave `-20`) | monitoring is the last thing to be evicted when the node runs short, so it can still report the shortage |

Every CNPG cluster sets `enablePodMonitor: true`, which is why the database
NetworkPolicies admit `monitoring` ([chapter 6](hardening.md), §4). Argo CD's own
metrics are scraped by `apps/update-alerts.yaml` (nothing collected them before
2026-11-12).

**Logs.** `tenants/logging` is our own manifests, not a chart: one Loki process
(`-target=all`, filesystem storage, `loki-config.yaml`) and an Alloy DaemonSet
that reads `/var/log/pods` on each node (`config.alloy`). Alloy sets the labels
Promtail set before it (`namespace`, `pod`, `container`, `app`, `instance`,
`component`, `job`, `node_name`), so older queries still work. The compactor
deletes logs after 30 days; nothing else bounds the claim. A change to
`schema_config` adds a period with a later `from` and never edits the existing
one, or Loki can no longer read what it wrote. The first period's `from` must lie
before the oldest line Loki accepts (7 days back): Alloy's first start sends every
log still on the node, and a line with no schema fails its whole batch with a 500,
which held up all of Ring 1's logs for its first hour. Until December 2026 this was the
`loki-stack` chart: abandoned upstream, still on Loki 2.6.1 and with no
retention at all. Grafana's own `grafana/loki` chart has served only its
Enterprise product since March 2026.

## 2. Alert rules

The chart brings the standard Kubernetes and node rules (`KubePodCrashLooping`,
`KubeJobFailed`, `NodeFilesystemAlmostOutOfSpace`, …). SmallWorlds adds:

| File | Alerts | About |
|---|---|---|
| `apps/backup-alerts.yaml` | `CNPGWALArchivingFailing`, `CNPGBackupStale`, `VeleroBackupStale` | the backup chain ([chapter 9](storage-and-backup.md), §4). `CNPGBackupStale` reads the Barman Cloud plugin's own timestamp; CNPG's collector metric stays 0 under the plugin |
| `apps/node-disk-alerts.yaml` | `NodeDiskSpaceEarlyWarning`, `NodeDiskWillFillIn3Days`, `NodeDiskSpaceCritical`, `PersistentVolumeSpaceHigh` | a node disk nothing else limits |
| `apps/update-alerts.yaml` | `ApplicationNotHealthy` (30 min), `ApplicationNotSynced` (45 min) | after an update, including one the pre-update backup held back |
| `apps/update-alerts.yaml` | `NodeRestartPending` (3 days) | an installed security update waits for a restart of the node ([chapter 6](hardening.md), §5) |
| `apps/pod-archive-alerts.yaml` | `PodArchiveDeviceStale`, `PodArchiveDeviceNeverReported`, `PodArchiveOrphanObjects` | members' home devices ([chapter 10](pod-archive.md)) |
| `tenants/canary-follower/alerting.yaml` | `CanaryCommitFailed`, `Ring0NeedsPerson` | Ring 0 only ([chapter 12](updates-and-releases.md)) |

Prometheus loads these only with the chart values `ruleSelectorNilUsesHelmValues:
false` and its siblings in `apps/kube-prometheus-stack.yaml`. Overlays for any
domain but `smallworlds.network` prepared before 2027-01 replace those values by an
older copy without the switches, and none of the alerts above fires there. Running
`admin-tools/prepare-community-repo.sh` again removes the copy. To check:

```bash
kubectl -n monitoring get prometheus -o jsonpath='{.items[0].spec.ruleSelector}'   # must print {}
```

Rings 1 and 2 are never rolled back automatically; the update alerts tell the
Operator to look, and their descriptions point at the way back.

## 3. Why delivery exists

On 2026-11-05 an unattended reboot into a new kernel left the Gallery database
unable to start. For 102 hours Prometheus fired `KubePodCrashLooping`,
`KubePodNotReady` and the critical `CNPGBackupStale`, and nobody heard. Every
alert went to an email receiver that pointed at an in-cluster Stalwart (not
installed on that server) and at the placeholder `alerts@example.com`. The rules
were right; delivery was missing. Members found the outage first.

## 4. Shape

```
Prometheus ──► Alertmanager ──┬─► smallworlds-alerts      ──► ntfy topic ──► Operator's phone
                              └─► smallworlds-heartbeat   ──► healthchecks.io ── (silence) ──► Operator
```

Two `AlertmanagerConfig` resources, not one. prometheus-operator gives each its
own top-level route with `continue: true`, so every alert is offered to both, and
each is validated on its own: a receiver added later in a config of its own
cannot silence the Operator's phone by being broken.

| Config | Receives | Sends to |
|---|---|---|
| `smallworlds-alerts` | every alert except severity `none`/`info` | `alerts-url` (ntfy, `?template=alertmanager`); repeats every 12 h while firing; sends *resolved* |
| `smallworlds-heartbeat` | `Watchdog` only | `heartbeat-url`, every 5 minutes |

Severity `none` is `Watchdog`; `info` is `InfoInhibitor` and similar. Both fire
continuously by design, so the push route drops them.

**Both endpoints live outside the cluster.** A notification service that dies
with the node cannot report the node, and Alertmanager cannot report its own
death. That is what the heartbeat is for: healthchecks.io alerts when the pings
*stop*, so total loss of the server (power, disk, network, kernel) also reaches
the Operator.

## 5. The Secret

The two URLs are credentials (anyone who knows an ntfy topic can read it and post
to it), so they are not in Git. Both configs read `monitoring/smallworlds-notify`:

| Key | Value |
|---|---|
| `alerts-url` | `https://ntfy.sh/<topic>?template=alertmanager` |
| `heartbeat-url` | `https://hc-ping.com/<uuid>` |

`?template=alertmanager` makes ntfy render Alertmanager's webhook JSON as
"🚨 Alert: KubePodCrashLooping" with status, severity, summary and description.

**New installs:** `smallworlds-init.sh` asks for both (cached as `ALERT_PUSH_URL`
and `HEARTBEAT_URL`), and the Setup Wizard has the two fields on its first panel.
The installer appends `template=alertmanager` itself and plants the Secret with
the other cluster secrets. Both are optional, but a topic without a heartbeat is
refused.

**Without the Secret** prometheus-operator rejects both configs and alerts go
nowhere: the honest state of a cluster that was given no way to reach its
Operator. The Operator Board shows it (§8).

## 6. Setting it up

1. **ntfy.** Pick a long random topic name, e.g. `openssl rand -hex 16` →
   `sw-<that>`. Install the ntfy app (Android/iOS) and subscribe to
   `https://ntfy.sh/<topic>`. No account is needed.
2. **healthchecks.io.** Create a free account and a check with **period 5
   minutes, grace 10 minutes**. Under *Integrations*, add ntfy with the same
   topic, so "the server went silent" arrives on the same phone. Copy the check's
   ping URL.
3. **Existing cluster:** create the Secret once:

   ```bash
   kubectl -n monitoring create secret generic smallworlds-notify \
     --from-literal=alerts-url='https://ntfy.sh/<topic>?template=alertmanager' \
     --from-literal=heartbeat-url='https://hc-ping.com/<uuid>'
   ```

   prometheus-operator picks it up within a minute; no restart is needed.

## 7. Checking it works

- `kubectl -n monitoring get alertmanagerconfig` lists the two configs. Rejected
  ones are logged by the operator:
  `kubectl -n monitoring logs deploy/kube-prometheus-stack-operator | grep -i alertmanagerconfig`.
- The healthchecks.io check turns green within five minutes of the Secret
  existing. That proves the whole path Prometheus → Alertmanager → outside.
- A test push without waiting for a real fault:

  ```bash
  kubectl -n monitoring exec alertmanager-kube-prometheus-stack-alertmanager-0 -c alertmanager -- \
    amtool alert add alertname=SmallWorldsTestAlert severity=warning namespace=monitoring \
    --annotation=summary='Test alert — delete me' --alertmanager.url=http://localhost:9093
  ```

  It arrives after the 30 s group wait and resolves on its own after five
  minutes.
- `AlertmanagerFailedToSendAlerts` firing means an endpoint refused delivery,
  usually a typo in one of the URLs.

## 8. The Operator Board

`tenants/operator-board` (namespace `operator-board`, wave 0, every cluster) is a
read-only page at `ops.<domain>`, on the `operators` entrypoint like every
operator interface. It says in one line whether the cluster is well, shows why
not, and links to each tool where the work is done: Argo CD, Grafana, the
Keycloak admin console, the Invitation Desk, the alert receivers, the Ring 0
board and the Update Desk. **It reads and links; it never acts.** Built like
`join`: Python standard library, source from a ConfigMap, no image build
([chapter 14](development.md), §3).

It reads every source on one schedule (`REFRESH_SECONDS`, 30) and serves the
result at `/api/state`, which the page polls:

| Source | Read for |
|---|---|
| Alertmanager | firing alerts, `Watchdog` |
| Argo CD (the Kubernetes API) | Applications' sync and health, the root's revision |
| Prometheus | node load, disk, backup timestamps |
| The Kubernetes API | CNPG clusters and backups, the barman object stores |
| Ring State (`ring0.json`), the GitHub API | what Ring 0 verified, how far behind this community is |

| Colour | Means |
|---|---|
| **red** | an alert of severity `critical` or `warning` fires; Alertmanager is the only source of red |
| **amber** | something has not settled or is close to a limit, and no alert fires for it yet (a missing `Watchdog` is amber: no alert can say the alert pipeline is broken) |
| **grey** | this source did not answer; its last good answer is shown with its age |
| **green** | the source answered and nothing above holds |

Each alert lands on one tile by a fixed table (Backups, Node, Applications,
Certificates, Updates, Alerts), by alert name first and namespace second. A test
checks that every rule in `apps/*-alerts.yaml` and the Canary Follower's
`alerting.yaml` lands on the tile its name suggests, so a new rule has to be
placed on purpose. Silenced and inhibited alerts are shown greyed, never counted.
The Certificates tile is a placeholder: the Board does not read certificates
yet.

Its ServiceAccount can read, never write; its NetworkPolicy admits only Traefik.
Configuration is `tenants/operator-board/config.properties`. Tests:
`admin-tools/test-operator-board.sh` and e2e spec 13. The design, including what
is not built yet, is `plans-and-walkthroughs/design-operator-board.md`.

## 9. Not covered yet

- **Priority:** every alert arrives at ntfy's default priority. Splitting critical
  alerts into a high-priority receiver needs a second URL in the Secret.
- **A pending-reboot alert** for kernel updates ([chapter 6](hardening.md), §5).
- **Certificates:** no rule fires on a certificate that does not renew, and the
  Board's Certificates tile is not built yet.

## 10. Alerts from outside the cluster

The NAS pull ([chapter 9](storage-and-backup.md), §10) runs on the Operator's own
machine, which neither Prometheus nor the Operator Board can see. It reports to
healthchecks.io directly, the same account as the cluster's heartbeat (§4):

- Each of its seven timers (`ring1-backup-pull`, `ring1-apps-hourly`, …) pings
  its own check when a run ends, and the check's `/fail` URL when the run failed,
  was killed or timed out. The ping carries only systemd's result codes.
- A NAS that is off, asleep or offline sends nothing; the check goes late and
  healthchecks.io alerts on the integration the Operator chose there, typically
  the same ntfy topic as Alertmanager.
- The checks use cron schedules in the NAS's timezone, with grace periods long
  enough for a run queued behind the monthly full check. The list, the
  schedules and how the ping URL is installed are in
  `admin-tools/nas-backup/README.md`, "Alerts".

Without the ping URL installed the units still run and write "No heartbeat
configured" to the NAS journal; their failures then alert nobody. These alerts
do not reach the Operator Board, and no tile shows the NAS.
