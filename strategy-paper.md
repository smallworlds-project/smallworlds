# SmallWorlds: Strategy

## Massive Transformative Purpose

> **Sovereignty now: every community in control of its digital world.**

This is the change SmallWorlds exists to advance. It is broader than providing a
self-hosted application bundle: communities should be able to choose their digital
spaces, govern them, and retain control of their identities and data without
depending on a dominant platform. It is intentionally open-ended—there will always
be more communities to reach and more of digital life to bring under their control.

The MTP is also a strategy filter: prefer work that gives more communities meaningful
control, makes that control easier to exercise, or expands the parts of digital life
they can govern for themselves.

## 1. The approach

A "small world" is a family, a club or a village running its own digital
platform: files, photos, video calls, Git, mail and a whiteboard, with one
sign-in, on one machine the community controls. One person, the Operator, looks
after it. Members need no technical knowledge, and the Operator should not need
to be a Kubernetes expert either.

SmallWorlds gets there by automating what a community cannot afford to do by
hand: installing, updating, backing up and checking the platform. Everything a
community runs is declared in Git and kept in that state by the cluster itself,
and every update is tried on a canary cluster before any community is offered it.

SmallWorlds is a prototype. One community runs on it today, beside the canary
cluster, but it does not yet promise stability or upgrade guarantees.

## 2. Principles

- **The community holds the keys.** The machine, the domain, the private
  configuration repository and every credential belong to the community. The
  machine can be a Hetzner Cloud VM, a server rented anywhere else, a computer
  in someone's home, or one on a network with no internet at all
  ([ADR 0055](docs/adr/0055-a-rented-server-is-the-local-target-with-its-own-firewall.md),
  [ADR 0069](docs/adr/0069-a-community-can-be-installed-and-run-without-internet.md)).
  No provider is required, and none is special.
- **Everything is declared in Git.** The public base repository holds every
  manifest; each community's private overlay adds its own settings. Argo CD keeps
  the cluster in the state the overlay names, and nothing else changes it: there
  is no agent inside a community's cluster acting on its own initiative
  ([ADR 0063](docs/adr/0063-hermes-and-remediation-are-removed.md)).
- **Nothing changes a community unless its Operator decides so.** Updates move
  through release rings and are adopted deliberately (§4).
- **Private by default.** Members join by invitation
  ([ADR 0058](docs/adr/0058-members-are-invited-through-a-join-page.md)) and sign
  in with passkeys only. Operator tools are reachable only through the
  Operator's private network, and member applications can sit on a private
  member network of their own
  ([ADR 0066](docs/adr/0066-member-applications-can-sit-on-a-member-network-chosen-at-install.md)).
  There is no advertising.
- **Shared nothing where it matters.** Each application gets its own PostgreSQL
  cluster and its own cache, so an upgrade or a fault in one cannot lock or
  break another. Object storage is shared, with a separate bucket and key per
  application, either in-house (Garage) or at an external S3 provider
  ([ADR 0053](docs/adr/0053-object-storage-is-in-house-or-external.md)).
- **Small enough for one machine.** A single node keeps cost and operating
  effort within reach of a small community. The price is no high availability:
  SmallWorlds relies on being rebuilt quickly from Git and backups instead.
- **Applications are choices.** Each member application is optional, and where
  good alternatives exist the community picks one (Immich or Gallery, Collabora
  or Euro-Office). Mail is opt-in
  ([ADR 0049](docs/adr/0049-mail-is-opt-in-and-notification-is-not-mail.md)).

## 3. Build on proven components

SmallWorlds writes as little software of its own as it can. Hard problems go
to established open-source projects: K3s for Kubernetes, Argo CD for GitOps,
Keycloak for identity, Traefik and cert-manager for the edge, Headscale for the
private networks, CloudNativePG for databases (continuous archiving and
point-in-time recovery), Garage for object storage, Velero for cluster state,
and Prometheus, Grafana and Loki for monitoring. The member applications are
upstream projects too, configured to sign in through Keycloak and back up into
the platform.

Its own code fills the gaps between them and stays small and free of
dependencies where it can: the setup wizard, the Update Desk, the join page and
Invitation Desk, the Operator Board and the pod archive.

## 4. How updates reach a community

Keeping software up to date is the main cost of running a platform, and the
main risk. SmallWorlds splits it into three release rings
([ADR 0060](docs/adr/0060-updates-move-through-three-release-rings.md)):

1. **Ring 0**, a canary cluster with every application and example data, follows
   the base repository's `main` branch. Renovate proposes updates; Ring 0 merges
   them one at a time, verifies each (backups, sync, end-to-end tests, a quiet
   period) and publishes the verdict on a public board. When it gets stuck, an
   agent that may act on Ring 0 only fixes forward through pull requests
   ([ADR 0064](docs/adr/0064-a-stuck-ring-0-is-handed-to-an-agent-that-acts-on-ring-0.md)).
2. **Ring 1**, the project's own community, adopts what Ring 0 verified with the
   Update Desk, step by step
   ([ADR 0067](docs/adr/0067-operators-follow-ring-0s-path-from-a-local-update-desk.md)).
3. **Ring 2**, every other community, does the same when its Operator chooses,
   or follows release tags.

A community therefore never receives an update that no cluster has run before,
and never one its Operator did not choose.

## 5. Data and recovery

A community's data must survive its machine. Databases archive continuously to
S3; Velero dumps the cluster's resources and generated secrets daily; file
data is copied to a backup volume kept apart from the operational one
([ADR 0048](docs/adr/0048-backup-data-is-physically-separated-from-operational-data.md)).
An offsite copy is either built in (external S3) or one replication job away.
Members can additionally keep an append-only archive of their own data on a
device at home ([ADR 0047](docs/adr/0047-pod-archive-is-an-append-only-object-protocol.md)).
Restores are drilled, not assumed; [Storage and backup](doc/storage-and-backup.md)
records which ones have been proven.

## 6. Outlook

- **More of digital life:** the [Roadmap](Roadmap.md) lists the applications
  planned next, such as a wiki, project management and data analysis.
- **More communities:** installing and running a small world should become easy
  enough for an Operator without platform experience.
- **Linked small worlds:** once a single node is dependable, federation
  protocols (ActivityPub, Matrix) can connect separate small worlds into a
  wider network, without giving up any one community's control.
