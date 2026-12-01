[Handbook](README.md) › 1. Architecture

# 1. Architecture

SmallWorlds is a self-hosted platform for a small community: one Linux machine
runs a single-node Kubernetes cluster (K3s), and Argo CD keeps everything on it
in the state declared in Git. Identity, storage, databases, monitoring, private
networks and the member applications are all Kubernetes manifests in this
repository. This chapter is the map; every later chapter zooms into one part of
it.

## 1. The layers

```mermaid
flowchart TB
    subgraph Operator's computer
        W[Setup Wizard / smallworlds-init.sh]
        UD[Update Desk]
    end
    subgraph Git
        BASE[Base repository: this one, public]
        OVL[GitOps Overlay: the community's own, private]
    end
    subgraph Node [Cluster Node: one Linux machine]
        K3S[K3s + embedded etcd]
        ARGO[Argo CD]
        ROOT[Root Application smallworlds-root]
        APPS[One Application per component]
        WL[Workloads: platform services and member applications]
    end
    W -->|creates| OVL
    W -->|bootstraps over Terraform/cloud-init or SSH| K3S
    K3S --> ARGO --> ROOT
    ROOT -->|reads, at a pinned overlay commit| OVL
    OVL -->|references at a pinned ref| BASE
    ROOT --> APPS --> WL
    UD -->|moves pins, commits, pushes| OVL
```

1. **The node.** A Hetzner Cloud VM built by Terraform and cloud-init (target
   `hetzner`), or any existing Linux machine bootstrapped over SSH (target
   `local`, which also covers servers rented from other providers). Both paths
   install the same pinned K3s and Argo CD and leave the node in the same state
   ([chapter 2](installation.md), [chapter 3](local-deployment.md)).
2. **Argo CD's root Application** (`smallworlds-root`) points at the
   community's overlay repository and applies its root `kustomization.yaml`:
   one Argo CD `Application` per component, plus a few raw resources (alert
   rules, priority classes).
3. **Each Application** renders either an upstream Helm chart (Traefik,
   cert-manager, CloudNativePG, Garage, the monitoring stacks) or a tenant
   directory of this repository through the overlay's patches
   ([chapter 4](gitops.md)).
4. **Workloads** come up in sync waves: storage, routing and operators first,
   then everything that does not need Keycloak, then the applications that do.

There is no agent in the cluster that changes it on its own initiative, no
operator console and no in-cluster Renovate. What changes a cluster is a commit
in its overlay and a moved root pin.

## 2. Two repositories

| Repository | Role | Changed by |
|---|---|---|
| **`smallworlds`** (this one, public) | The **base**: every manifest under `infrastructure/kubernetes/`, the installer, the admin tools. Released as tags (`vX.Y.Z`). | The project, and Ring 0's merge queue |
| **The GitOps Overlay** (one per community, private) | What Argo CD deploys. A Kustomize overlay that references the base at a pinned ref and adds the community's own patches (domain, storage, Member Network, Office choice). Created by the Setup Wizard or `admin-tools/prepare-community-repo.sh`. | The community's Operator |

A change merged into the base reaches no community on its own. It arrives when
an Operator moves the overlay's base ref, either to a release tag or, with the
Update Desk, to a commit Ring 0 verified ([chapter 12](updates-and-releases.md)).
On `local` and rented machines the root Application additionally names one
exact overlay commit, so even a push to the overlay deploys nothing until the
root pin is moved ([chapter 13](operations.md#2-rolling-out-a-change)).

One caveat follows from how Argo CD resolves Applications: on `main`, the base's
Applications say `targetRevision: HEAD`. A release tag therefore points at a
commit *beside* `main` in which those Applications name the tag, and the Update
Desk adds a generated `smallworlds:base-pin` block that pins them to the chosen
commit. An overlay on a tag older than `v1.2.44`, or on `?ref=HEAD`, takes those
tenants straight from `main` ([chapter 4](gitops.md#3-the-overlay)).

## 3. Components

### Platform services (every cluster)

| Component | Namespace | Address | Purpose |
|---|---|---|---|
| Traefik | `traefik-system` | — | Ingress controller; three entrypoints: public, `operators`, `members` ([chapter 5](networking.md)) |
| cert-manager + Hetzner webhook | `cert-manager` | — | Let's Encrypt certificates (DNS-01 or HTTP-01) |
| CloudNativePG + Barman Cloud plugin | `cnpg-system` | — | PostgreSQL operator; one database cluster per stateful tenant, WAL archived to S3 |
| Garage, Garage backup | `garage-system`, `garage-backup-system` | — | In-house S3 on the operational and the backup volume. Absent with an external S3 provider |
| Persistent storage | — | — | The `static-local` StorageClass and the static volumes |
| Keycloak | `keycloak` | `identity` | Single sign-on for every application; passkeys only ([chapter 7](tenant-keycloak.md)) |
| join | `join` | `join` | The public join page and the Operator's Invitation Desk ([chapter 8](tenant-join.md)) |
| Dashboard (Homepage) | `dashboard` | `dashboard` | The Member Dashboard: one tile per application, discovered from Ingress annotations |
| Headscale + Private Gateway | `headscale` | `vpn` | The Operator's Private Network and its way onto the `operators` entrypoint |
| Operator Board | `operator-board` | `ops` (private) | Read-only page: is the cluster well, why not, links to every operator tool ([chapter 11](alerting.md#8-the-operator-board)) |
| Argo CD | `argocd` | `deploy` (private) | GitOps controller |
| kube-prometheus-stack, Loki | `monitoring` | `monitoring` (private) | Prometheus, Alertmanager, Grafana, logs |
| Velero | `velero` | — | Daily dump of cluster resources, Secrets included |
| Backup replicator | `backup-replicator` | — | Nightly copy of the backup buckets offsite (Garage mode only) |

### Optional platform services

| Component | Namespace | Address | Purpose |
|---|---|---|---|
| Member Network | `member-network` | `network` | A second Headscale for members' devices, the Member Gateway and the member reconciler (ADR 0066) |
| Pod gateway | `pod-gateway` | `pod` | Append-only personal archives pulled by members' home devices ([chapter 10](pod-archive.md)) |
| Canary Follower | `canary-follower` | — | Ring 0 only: follows `main`, verifies each commit, runs the merge queue ([chapter 12](updates-and-releases.md)) |

### Member applications (each optional)

| Application | Address | Plugs into |
|---|---|---|
| Nextcloud | `files` | Keycloak (OIDC), CNPG, S3 primary storage, Office editor |
| Collabora **or** Euro-Office | `office` | Nextcloud; never both |
| Immich **or** Gallery | `photos` | Keycloak, CNPG; Immich keeps photos on the node's disk, Gallery in S3 (ADR 0054) |
| Forgejo | `git` | Keycloak, CNPG, S3 for LFS and attachments |
| Stalwart + Bulwark | `mail`, `webmail` | Keycloak as directory; Bulwark needs Stalwart (ADR 0049: mail is opt-in) |
| Jitsi Meet | `meet` | Keycloak |
| Excalidraw | `whiteboard` | — |

A selected application gets its DNS record, its overlay directory and its
Application; an unselected one gets none of them. Which subdomain belongs to
which application is kept in four places that must agree
([chapter 5](networking.md#5-dns)).

## 4. How a request is served

```mermaid
flowchart LR
    V[Visitor or member] -->|443| WS[websecure entrypoint]
    MD[Member device on the Member Network] -->|tailnet| MG[Member Gateway] -->|9444| MEM[members entrypoint]
    OD[Operator device on the Private Network] -->|tailnet| PG[Private Gateway] -->|9443| OPS[operators entrypoint]
    subgraph Traefik
        WS
        MEM
        OPS
    end
    WS --> APPS[Member applications, join page, sign-in]
    MEM --> APPS
    OPS --> PRIV[Argo CD, Grafana, Keycloak admin, Invitation Desk, Operator Board]
    APPS -->|OIDC| KC[Keycloak]
    APPS --> DB[(CNPG)]
    APPS --> S3[(S3)]
```

Every hostname terminates TLS at Traefik with a Let's Encrypt certificate.
Operator interfaces answer only on the `operators` entrypoint (and to the
node's LAN), so they answer `403` or `404` from the internet. With the Member
Network on, the full member applications move to the `members` entrypoint and
the public one keeps only what guests need. [Chapter 6](hardening.md) has the
exact table.

## 5. Identity

Keycloak's `smallworlds` realm is the only place a member has an account. Every
application signs in through OpenID Connect; the OIDC client is registered by
the shared `bases/keycloak-client-job`, which writes the credentials into the
Secret `keycloak-secret` (`clientId`, `client-secret`) in the application's
namespace. That name and those keys are a project-wide contract. Members are
invited through `join`, register a passkey and take down recovery codes; nobody
has a password. Keycloak's own administration lives in the `master` realm and is
reachable only from the Private Network.

**The Member Dashboard** (`tenants/dashboard`, Homepage) is where members start.
It has no configuration of its own to maintain: a ClusterRole lets it read
namespaces, pods, Services and Ingresses, and every Ingress annotated
`gethomepage.dev/enabled: "true"` becomes a tile. The dashboard has no sign-in,
so every tile is visible to anyone who opens it; backends that are no place to
start from (Keycloak, Headscale, the Office editor) carry
`gethomepage.dev/enabled: "false"`. Homepage writes into its own configuration
directory at runtime, so its configuration files are mounted one by one rather
than as a read-only directory.

## 6. Data

| Kind | Where |
|---|---|
| Relational data | One CloudNativePG cluster per stateful tenant (Keycloak, Nextcloud, Immich, Forgejo, Stalwart), two instances each |
| Objects | S3: the in-house Garage, or an external provider chosen at install (ADR 0053). Credentials, endpoint, region and bucket travel in the `garage-secret*` Secrets |
| Files on the node | `local-path` volumes and static volumes under `/mnt/smallworlds-data` |
| Recovery Points | A second volume (`/mnt/smallworlds-backup`, in-house mode) or the provider's buckets, then offsite |
| Cluster datastore | etcd on the machine's own disk, never on the data volume |

[Chapter 9](storage-and-backup.md) is the full map.

## 7. Updates

```mermaid
flowchart LR
    UP[Upstream releases] -->|Renovate PR| Q[ring0-queue]
    Q -->|merged one at a time| MAIN[main]
    MAIN -->|followed within minutes| R0[Ring 0: Canary Cluster]
    R0 -->|ring0/verified| MAIN
    MAIN -->|tag after 72 h green| TAG[Release tag]
    MAIN -->|Update Desk, step by step| R1[Ring 1 and Ring 2 communities]
    TAG -->|Renovate PR in the overlay| R1
```

Ring 0 is a real cluster with example data that follows `main` automatically,
verifies every commit and takes back what fails. Real communities never update
by themselves: their Operator adopts what Ring 0 verified, with the Update Desk
or by merging a release tag ([chapter 12](updates-and-releases.md)).

## 8. Where to read the reasons

Each decision above has a record in `docs/adr/`. The ones that shape the
architecture most: 0008 (the overlay is the durable source of truth), 0010
(secret values stay out of Git), 0048 (backups on a separate volume), 0053
(in-house or external object storage), 0057 (bootstrap pins), 0060 (release
rings), 0066 (Member Network and entrypoints), 0067 (local Update Desk).
