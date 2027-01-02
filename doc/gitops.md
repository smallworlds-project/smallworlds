[Handbook](README.md) › 4. GitOps: base, overlay and Argo CD

# 4. GitOps: base, overlay and Argo CD

How the manifests in this repository become a running cluster: the root
Application, the base and the overlay, sync waves, the shared Kustomize bases
every tenant builds on, and the Argo CD behaviour that has to be known to change
any of it safely.

Decisions: ADR 0008 (the overlay is the durable source of truth), 0027 (pinned,
compatible releases), 0060 and 0067 (how overlays move).

## 1. The root Application

`smallworlds-root` is the "app of apps". Both bootstrap paths write it (cloud-init
and `bootstrap-local-node.sh`; `infrastructure/kubernetes/argocd-root-app.yaml`
is a reference copy, not applied by anything). It reads the overlay
repository's root and applies what it finds: the Applications and a few raw
resources.

- **Retry:** limit 20, exponential backoff from 15 s capped at 5 minutes. The
  default of 5 retries, which never re-attempts the same revision, used to park a
  fresh install for hours after one transient failure.
- **`SkipDryRunOnMissingResource=true`:** raw resources whose CRD arrives with a
  chart in the same sync (the `AlertmanagerConfig`s, `PrometheusRule`s) would
  otherwise fail the dry run of the whole root.
- **Revision:** on `local` and rented machines one exact overlay commit, so a push
  deploys nothing until the pin moves; on Hetzner the overlay's branch.
  The root is applied once by the bootstrap and is not managed by Argo CD
  itself, so a `kubectl patch` of its revision persists
  ([chapter 13](operations.md#2-rolling-out-a-change)).

## 2. The base

`infrastructure/kubernetes/kustomization.yaml` is the base's root: the
namespaces and the Applications every cluster gets.

| Group | Applications and resources |
|---|---|
| Routing, certificates | `traefik`, `cert-manager`, `cert-manager-webhook-hetzner`, `argocd-ingress` |
| Databases, storage | `cloudnative-pg`, `cnpg-barman-plugin`, `persistent-storage`, `garage`, `garage-backup` |
| Monitoring | `kube-prometheus-stack`, `logging`, `monitoring-private-middleware`, `priorityclasses` |
| Alert rules | `alertmanager-config`, `backup-alerts`, `update-alerts`, `node-disk-alerts`, `pod-archive-alerts` |
| Backup | `velero`, `backup-replicator` |
| Platform services | `keycloak`, `join`, `dashboard`, `headscale`, `operator-board` |

Optional Applications (each member application, `member-network`,
`pod-gateway`, and on Ring 0 `canary-follower`) are not in the base root. An
overlay adds the ones it selected. Stalwart is optional too: mail is opt-in
(ADR 0049).

Every Application has one of two shapes:

- **Upstream chart:** `repoURL` is a Helm repository and the values sit inline
  in the Application (Traefik, cert-manager, CloudNativePG, Garage,
  kube-prometheus-stack).
- **Tenant directory:** `repoURL` is this repository and `path` is
  `infrastructure/kubernetes/tenants/<name>`, rendered with Kustomize, often
  with a Helm chart inside (`--enable-helm`). On `main` these say
  `targetRevision: HEAD` (§3).

## 3. The overlay

An overlay created by `prepare-community-repo.sh`
([chapter 2](installation.md#3-the-overlay-that-prepare-community-reposh-writes))
has a root `kustomization.yaml` that

1. includes the base root at `?ref=<version>`,
2. includes the raw Application manifest of each selected optional application,
3. patches every Application it has a directory for, so that Argo CD reads
   `<overlay>/<name>/` from the overlay repository instead of the base. Each of
   those directories includes the base tenant at `?ref=<version>` and carries
   the overlay's patches for it.

**Why Applications on `main` say `HEAD`, and what keeps that safe.** A base
Application that is *not* routed to the overlay reads its tenant straight from
this repository at its `targetRevision`. On `main` that is `HEAD`, which would let
a push to `main` reach every such cluster. Three mechanisms close that:

| Mechanism | Where | Effect |
|---|---|---|
| Release commit beside `main` | `admin-tools/bump-version.sh` | the tag points at a commit in which those Applications say `targetRevision: <tag>`. From `v1.2.44` on, an overlay on a tag runs exactly the tag |
| Routed Applications follow the overlay | `admin-tools/lib/route_revision.py`, applied by `prepare-community-repo.sh` and `bump-overlay-release.sh` | an Application routed to the overlay reads the overlay's `HEAD`, never a base tag the overlay repository does not have |
| `smallworlds:base-pin` block | written by the Update Desk | an overlay that names a commit instead of a tag pins every base Application that says `HEAD` to that commit; the Desk renders the overlay and refuses if any base Application would still read something else |

Never add `targetRevision: <tag>` on `main` by hand; the release does it.

**The overlay's own additions.** Anything else a community wants deployed (an
extra application, a ConfigMap, a patch to a chart's values) goes into the
overlay as ordinary manifests or patches, listed in its root or a component's
`kustomization.yaml`. Argo CD deploys it like the rest. Patches go below the
generated, marker-fenced blocks, which the setup scripts rewrite on every run.

## 4. Sync waves

`argocd.argoproj.io/sync-wave` decides the order. Argo CD waits until a wave is
Healthy before it starts the next.

| Wave | What | Why there |
|---|---|---|
| `-20` | `priorityclasses` | before the monitoring workloads that use `smallworlds-monitoring` |
| `-10` | `cert-manager`, `cloudnative-pg`, `persistent-storage`, `traefik` | CRDs, storage classes, routing: everything else needs them |
| `-9` | `cert-manager-webhook-hetzner`, `cnpg-barman-plugin` | need cert-manager and CNPG's CRDs |
| `-5` | `garage`, `garage-backup` | S3, needed early by database and Velero backups |
| `0` | everything that does not need Keycloak: `keycloak` itself, `dashboard`, `headscale`, `operator-board`, the monitoring stacks, `velero`, `backup-replicator`, `argocd-ingress`, and `euro-office` when selected | Euro-Office creates its JWT here so Nextcloud's wave-1 hook can wire the connector |
| `1` | the member applications, `join`, `member-network`, `pod-gateway`, `canary-follower`, and the raw alert resources | they register OIDC clients in Keycloak; the `AlertmanagerConfig`/`PrometheusRule` CRDs arrive with `kube-prometheus-stack` at wave 0 |

Pick a new Application's wave by what it actually depends on, not by copying a
neighbour. Dependencies inside a wave are handled by the init jobs' poll-and-retry
loops and by sync retries, not by more waves. There used to be six serial tiers;
they were stricter than the real dependency graph, cost about five minutes per
fresh install, and let one transient failure early on stall everything behind it.

Inside a tenant, hook waves order the init jobs: `setup-rbac` at `-3`, the
Garage init jobs at `-2`, the Keycloak client job at `-1`, the application at
`0`.

## 5. Shared Kustomize bases (`infrastructure/kubernetes/bases/`)

Tenants consume these instead of copying them. Init Job images are pinned to
`alpine/k8s:<version>` (Bitnami's `kubectl:latest` is no longer maintained).

### `setup-rbac` (wave `-3`)

The ServiceAccounts the init jobs run as, one per thing a job has to reach
outside its own namespace:

| ServiceAccount | Reaches beyond the tenant's namespace | Used by |
|---|---|---|
| `setup-sa` | nothing (in `nextcloud` and `immich` also the ConfigMap `smallworlds-global-config`) | jobs that only write the tenant's own Secrets |
| `setup-oidc-sa` | the Keycloak admin credential and a shell in the Keycloak pod | `keycloak-client-job` and the other jobs that register clients |
| `setup-storage-sa` | the external storage credential and a shell in the Garage pods | `garage-init-job`, `velero-garage-init-job` |

All three may read and write Secrets by name in their own namespace, never list
them. What they reach elsewhere is granted in `namespaces.yaml`, per namespace
and only where a job needs it, so a new tenant adds its namespace to those
bindings. Give a new job the weakest account that works;
`admin-tools/test-setup-rbac.py` checks the split.

They are plain resources ordered by wave alone, **deliberately not hooks**: as a
`PreSync` hook with the default `BeforeHookCreation` policy, every sync retry
deleted the ServiceAccount while the previous attempt's jobs were still running
(`serviceaccount setup-sa not found`). Wave `-3` puts them strictly before the
wave `-2` jobs.

### `garage-init-job` (Sync hook, wave `-2`)

Provisions a tenant's object storage and writes three Secrets:

| Secret | Holds | Consumer |
|---|---|---|
| `garage-secret` | the tenant's own bucket and key | the application |
| `garage-secret-backup` | the tenant's bucket on the backup side | `pv-backup-job`, `backup-job` |
| `garage-secret-cnpg` | the tenant's own `postgres-backups-<tenant>` bucket and a dedicated key | CloudNativePG's barman `ObjectStore` |

Two keys rather than one keep the application away from its database backups.
Each Secret also carries `endpointURL`, `endpointHost`, `useSSL`, `region` and
`bucket`, re-applied on every run (also to a Secret that exists, without
rotating its key). **New S3 consumers read those; nobody hard-codes a Garage
address.**

- **Which Garage** (ADR 0048): `TENANT_BUCKET_NAMESPACE` (default
  `garage-system`), `GARAGE_BACKUP_NAMESPACE` (`garage-backup-system`) and
  `GARAGE_BACKUP_ENDPOINT` are all required, with no fallback, because a silent
  default would put Recovery Points on the volume the split exists to get them
  off. `pod-gateway` patches its tenant bucket onto the backup instance, since a
  member's archive is a Recovery Point.
- **External provider** (ADR 0053): when `default/smallworlds-object-storage`
  exists, the job never touches Garage. It creates `<prefix>-<tenant>`,
  `<prefix>-<tenant>-backup` and `<prefix>-postgres-backups-<tenant>` at the provider
  (signed with `curl --aws-sigv4`; an existing bucket is accepted), writes the
  same Secrets with the provider's key, and refuses to hand out a credential for
  a bucket it could not reach.
- **Layouts** are assigned per Garage instance; the two instances are
  independent clusters.

Keycloak has its own variant (its backups go to `postgres-backups-keycloak` with
a dedicated key), guarded so that a re-run does not rotate the key.

### `velero-garage-init-job` (Sync hook, wave `-2`)

The same pattern for Velero's cluster-scoped `velero-backups` bucket, entirely on
the backup instance. A `Sync` hook, not `PreSync`: a `PreSync` hook runs before
the wave `-3` ServiceAccount exists and failed every fresh install.

### `keycloak-client-job` (Sync hook, wave `-1`)

Registers the tenant's OIDC client in the `smallworlds` realm, named after the
namespace, with `REDIRECT_URIS` from the tenant's patch (optional
`OIDC_AUDIENCE_MAPPER`), and writes `keycloak-secret` with the keys `clientId`
and `client-secret`. **Every tenant reads exactly that Secret and those keys**
(`.agents/AGENTS.md`).

- The first run blocks until Keycloak answers, because the tenant cannot start
  without the secret.
- Later runs re-assert `redirectUris` on every sync, best effort: if Keycloak is
  not ready the reconciliation is skipped rather than waited for, so a tenant
  never hangs on a Keycloak that is down. This exists because Bulwark once moved
  its callback path and every existing community's sign-in broke until the
  client was fixed by hand.
- Post-logout redirect URIs live in the client's `attributes`; Keycloak 25 and
  later reject the old top-level field.

### `pre-update-backup` (PreSync)

A CloudNativePG `Backup` before an update changes what runs against a tenant's
database. Every tenant with a CNPG cluster uses it: Immich (and Gallery),
Nextcloud, Keycloak, Forgejo, Stalwart.

- Everything is a `PreSync` hook, its own ServiceAccount, Role and RoleBinding
  included (hook wave `-1`, the Job `0`), because on a fresh install nothing else
  exists yet when PreSync runs. Argo CD runs PreSync hooks on automated syncs
  too, so an overlay bump triggers it.
- It backs up **only when something changes**: the tenant's kustomization copies
  its main image into `DESIRED_IMAGE` and the Cluster's `imageName` into
  `DESIRED_DB_IMAGE` with `replacements`, and the hook compares them with what
  runs. Gallery repeats the replacement, because `../immich` copied the Immich
  image before Gallery's `images:` swapped it.
- A failed or overdue backup (`TIMEOUT_SECONDS`, 30 minutes) **holds the update
  back**: the hook fails, the sync stops in PreSync, the old version keeps
  running, and `ApplicationNotSynced` tells the Operator.
  `kubectl -n <ns> create configmap pre-update-backup-skip` lets the next sync
  through once.
- Backups are labelled `smallworlds.network/pre-update=<hash of the change>` (a
  retried update finds its backup) and annotated with the change; the newest
  three are kept. Deleting a `Backup` object does not delete its data.
- Restoring from one: [chapter 9](storage-and-backup.md), "Rolling an update back".

### `pv-backup-job` and `backup-job`

`pv-backup-job` mounts a tenant's volume read-only and `rclone sync`s it into
the tenant's backup bucket under `pv-backup/` (the Immich library, Forgejo's
repositories, Nextcloud's `/var/www/html`). Consumers patch the claim name and
`S3_DEST` and stagger the schedule (00:30, 00:45, 01:00). `backup-job` copies an
operational bucket to the backup side with dated `versions/` for overwritten and
deleted objects (Nextcloud's files, Gallery's photos). Both read their remotes
from environment variables only. [Chapter 9](storage-and-backup.md#4-backup-concept--what-exists-today)
has the schedule of the whole chain.

### `edge-protection`, `db-network-policy` and `app-egress`

The per-tenant rate limit and security headers, and the NetworkPolicy that
admits a database's ingress only from its own namespace, `cnpg-system` and
`monitoring` ([chapter 6](hardening.md), §2 and §4).
`app-egress` is the other direction, for applications that face the internet: what
their own pods may connect to. Each tenant patches in the labels it selects.

### `staging-test/smoke-test-job`

A Sync hook that polls a tenant's `/healthz` through its Service up to 30 times
and deletes itself on success (`HookSucceeded`), used by the staging pipeline.

## 6. Argo CD behaviour worth knowing

Each of these has cost real time at least once.

- **A remote base is cached under the overlay's revision.** An overlay that
  follows the base's `HEAD` through a fixed overlay commit does not see a base
  change until the Application gets a **hard refresh**
  (`argocd.argoproj.io/refresh=hard`).
- **Hooks run only on a full sync.** What a refresh finds counts as drift, and
  self-heal re-applies only the drifted objects. A changed Sync hook (Keycloak's
  `realm-config`, join's `join-keycloak-setup`) does not run until the
  Application is fully synced. The Canary Follower and the Update Desk do both.
- **Completed Jobs are immutable.** A plain `Job` whose spec changes in Git goes
  `OutOfSync` forever. One-shot setup work is a Sync hook with an idempotency
  guard instead.
- **`PreSync` runs before the sync's plain resources exist,** the ServiceAccount
  it would run as included. A `PreSync` Job brings its own RBAC as hooks
  (`pre-update-backup`) or is a `Sync` hook at a later wave.
- **An operation does not inherit `syncOptions`.** A sync triggered by patching
  `.operation` gets none of the Application's `syncOptions`; the installer's
  watchdog copies them in, or the root's re-sync aborts at the dry run on the
  `AlertmanagerConfig`.
- **CNPG health.** Argo CD calls a CNPG cluster in "Switchover in progress"
  Degraded, which can fail a sync for a moment during a Postgres minor update
  although CNPG finishes a moment later.
- **`server.insecure`** belongs in `argocd-cmd-params-cm`. Set in `argocd-cm`,
  Argo CD ignores it, redirects Traefik's plain-HTTP upstream to HTTPS in a loop,
  and `deploy.<domain>` never renders.
- **Never patch a chart-rendered env array by index.** The keycloakx chart puts
  six variables before `extraEnv`; a positional patch overwrote the wrong one and
  broke every application's sign-in on non-base domains. Patch by name.
- **One owner per object.** A tenant reached both through its Application and
  directly from the root kustomization is applied twice and its two owners fight
  over sync status. Tenants reach the cluster through their Application only.

## 7. Namespaces

`infrastructure/kubernetes/namespaces.yaml` declares the tenant namespaces
centrally, with the shared `tenant-setup-role`. Namespaces of upstream charts
come from their Application's `CreateNamespace=true`.

## 8. Validating a change

```bash
kubectl kustomize --enable-helm infrastructure/kubernetes/tenants/<name>   # render a tenant
kubectl kustomize --enable-helm infrastructure/kubernetes/tenants/gallery  # Gallery too, if immich changed
```

Rendering is not validation. A new kind of manifest is dry-run against Ring 0
before the pull request (`kubectl apply --dry-run=server`): an Ingress that
rendered fine was rejected by the API server once. [Chapter 14](development.md)
lists the tests.
