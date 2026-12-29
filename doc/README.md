# SmallWorlds Technical Handbook

How SmallWorlds is built, installed, run, updated and developed. The handbook
describes the platform: the node, the GitOps machinery, networking, identity,
storage, monitoring and the update process. It is written for Operators who
need to understand what they run, and for developers who change it.

The repository's [README](../README.md) is the front door (what SmallWorlds is
and how to install it in a few commands). This handbook is the reference
behind it.

## Chapters

| # | Chapter | What it answers |
|---|---|---|
| 1 | [Architecture](architecture.md) | What runs where, the two repositories, the moving parts at a glance |
| 2 | [Installation](installation.md) | How an install works: the wizard, the two scripts, the targets, the Hetzner path, the bootstrap contract |
| 3 | [Local machines and rented servers](local-deployment.md) | The `local` target: LAN machines, internet exposure, VPSs at other providers, the host firewall |
| 4 | [GitOps: base, overlay and Argo CD](gitops.md) | How the base and the overlay combine, sync waves, the shared Kustomize bases, Argo CD's quirks |
| 5 | [Networking](networking.md) | Traefik and its entrypoints, certificates, DNS, the Private Network, the Member Network |
| 6 | [Exposure and hardening](hardening.md) | What is public and what is not, edge protection, authentication, containment, the node |
| 7 | [Identity: Keycloak](tenant-keycloak.md) | Realms, passkeys, recovery codes, how administrators sign in, the Keycloak extension |
| 8 | [Member invitations: join](tenant-join.md) | The join page and the Invitation Desk |
| 9 | [Storage and backup](storage-and-backup.md) | Where data lives, the backup chain, restores, scaling |
| 10 | [Personal data pods](pod-archive.md) | The append-only archive on members' own devices |
| 11 | [Monitoring, alerting and the Operator Board](alerting.md) | Metrics, logs, alert rules, how alerts reach the Operator, the Operator Board |
| 12 | [Updates and releases](updates-and-releases.md) | Release rings, Renovate, Ring 0 and its Steward, the Update Desk, cutting a release |
| 13 | [Day-2 operations](operations.md) | Access, rolling out a change, rebuilding, certificates, kernels, troubleshooting |
| 14 | [Developing SmallWorlds](development.md) | Repository layout, conventions, adding an application, the tests |

## Where to start

- **You want the picture first:** four short videos for operators, about ten
  minutes in all:
  [1. Your own cloud on one server: how it is built](https://www.youtube.com/watch?v=33kXADVH_Ys),
  [2. Passkeys, backups and a private network](https://www.youtube.com/watch?v=Zp1CGIc5A9E),
  [3. Self-hosted updates that prove themselves first](https://www.youtube.com/watch?v=zE1s9jcjW70),
  [4. Running a community without internet](https://www.youtube.com/watch?v=Ovk85aVFw1w).
- **You are about to install a community:** chapters 1, 2 and 3, then the
  step-by-step guide [Installing on a Contabo VPS with Datalix S3](install-contabo-datalix.md)
  if that is your combination. Its steps 7–14 are the post-install order for
  every rented server.
- **You run a community:** chapters 13, 11 and 12, then 9 before you need a
  restore.
- **You change the code:** chapters 1, 4 and 14, then the chapter of the
  subsystem you touch.

## Other documents

| Document | Kind |
|---|---|
| [`CONTEXT.md`](../CONTEXT.md) | Glossary: the words the project uses (Operator, Ring 0, Member Invitation, …) |
| [`docs/adr/`](../docs/adr/) | Decision records: why things are the way they are. Chapters cite them as "ADR 00NN" |
| [`plans-and-walkthroughs/`](../plans-and-walkthroughs/) | Designs and walkthroughs, including designs not built yet |
| [Installing on a Contabo VPS with Datalix S3](install-contabo-datalix.md) | Operator guide for one fixed combination, start to finish |
| [The Member Network: a guide for members](member-network-guide.md) | For members, not Operators |
| [Mail](mail.md) | Who sends mail, and the target design for mail without a mail server (ADR 0049, largely not built) |
| Component READMEs | Deep detail kept next to the code: [Canary Follower](../infrastructure/kubernetes/tenants/canary-follower/README.md), [Ring 0 Steward](../admin-tools/canary/steward/README.md), [Update Desk](../admin-tools/update-desk/README.md), [offsite replicator](../infrastructure/kubernetes/tenants/backup-replicator/README.md), [pod gateway](../infrastructure/kubernetes/tenants/pod-gateway/README.md) |
| [`docs/restore-drills/`](../docs/restore-drills/) | Records of restore drills |

The member applications (Nextcloud, Immich and Gallery, Forgejo, Stalwart and
Bulwark, Jitsi, Excalidraw, Collabora, Euro-Office) are not described in this
handbook beyond how they plug into the platform. Notes on their manifests and
past pitfalls are in `tenant-nextcloud.md`, `tenant-immich.md`,
`tenant-forgejo.md`, `tenant-stalwart.md` and `tenant-other.md` in this
directory.

## Conventions

- **Paths** are relative to the repository root. `tenants/x` means
  `infrastructure/kubernetes/tenants/x`, `apps/x.yaml` means
  `infrastructure/kubernetes/apps/x.yaml`, `bases/x` means
  `infrastructure/kubernetes/bases/x`.
- **`<domain>`** is the community's domain including its environment
  extension: `identity.<domain>` is `identity.smallworlds.network` in
  production and `identity.dev.smallworlds.network` on a `.dev` cluster.
- **Capitalised terms** (Operator, Member Network, Update Unit, …) are defined
  in `CONTEXT.md`.
- **Dates** record when something was found or proven. A paragraph that says
  "drilled on 2026-09-01" means exactly that and no more.
- **Sections numbered `§n`** are referenced from manifests, scripts and
  decision records. Do not renumber them; add new sections at the end.
