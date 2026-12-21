---
status: proposed
---

# An Operator's NAS pulls encrypted copies of external object storage

A community on external object storage (ADR 0053) may run the NAS pull
(`admin-tools/nas-backup/`). A machine the Operator owns, usually a NAS at
home, reads the community's buckets over S3 every day and keeps an encrypted,
versioned copy on its own disk. It runs under systemd user timers outside the
cluster, and Argo CD does not manage it. Its site settings are a file in the
GitOps Overlay. The cluster's own backup chain is unchanged and remains the
default; the NAS pull is optional, per community.

It pulls:

- Gallery's originals, thumbnails and encoded videos, and Nextcloud's files,
  **directly from their operational buckets**;
- the database Recovery Points as CNPG writes them, Barman base backups and WAL,
  for Gallery and Keycloak, and for Nextcloud, Forgejo and Stalwart once it
  finds them, from each tenant's own bucket or the shared one older
  installations use;
- Nextcloud's `pv-backup` copy of its configuration, Forgejo's repository
  mirror, and Velero's archives.

A community that runs it may suspend the bucket-to-backup-bucket copies of the
files it pulls directly: `bases/backup-job` for Gallery (ADR 0054) and for
Nextcloud. Ring 1 has done so in its GitOps Overlay. Where that happens, this
departs from ADRs 0052, 0053 and 0054; see Consequences.

## Why

- **External mode has no offsite leg.** With one provider key, the Recovery
  Points sit at the same provider as the live data. They survive losing the
  node, not losing the account (ADR 0053), and external mode removes the
  backup-replicator. Ring 1 has run like that since 2026-10-11.
- **The provider's allowance cannot hold a second copy.** Ring 1 measured
  704 GB at its provider on 2026-12-15 against a 1 TB allowance. 344 GB of that
  was the Gallery backup copy, duplicating the live library. After the planned
  photo import, both copies together would need about 1.26 TB. A copy on the NAS
  costs no bytes at the provider.
- **Pull, not push.** The NAS starts every transfer over outbound HTTPS with a
  read credential. Nothing in the cluster can write to the copy or delete it,
  and the home network opens no port. A stolen cluster or provider credential
  does not reach it. The backup-replicator works the other way round: it holds
  a write credential for its destination.
- **History, not a mirror.** A changed or removed object keeps its earlier
  version, and dated manifests record every state. A mass deletion or a
  corruption at the source is not carried over, which is what
  `doc/storage-and-backup.md` §3 asks of an offsite leg.
- **Encrypted and checked on the NAS.** The copy is encrypted with rclone crypt
  under a key the provider never sees. Every new copy is decrypted and compared
  with its SHA-256 before it is published. A 1 % sample every week and the whole
  copy every month are read back from the NAS alone, without the provider.

Rejected:

- **The backup-replicator writing to the NAS.** It would need a listener the
  cluster can reach, and a write credential to the copy inside the cluster.
- **A second provider.** It costs twice and is still an account the Operator
  must keep safe, so it does not remove the account risk.
- **Keeping the provider-side copies as well.** They exceed the allowance
  (above).

## Consequences

- **Departures from earlier decisions, only where a community runs the NAS pull
  and suspends the copies.**
  - ADR 0052: the all-user Recovery Point for Gallery originals is the NAS copy,
    not a backup bucket at the provider.
  - ADR 0053: external storage has a second hop again, but outside the
    platform, on the Operator's hardware.
  - ADR 0054: Gallery's `bases/backup-job` copy is suspended.

  Everywhere else all three ADRs hold unchanged, and the base keeps every
  copy job.
- **The databases stay at the provider first.** CNPG keeps writing base backups
  and WAL there with seven-day retention. The NAS copies them and keeps every
  generation. A database Recovery Point on the NAS is only as recent as the
  last pull: daily, or hourly for Stalwart.
- **No common point for files and databases.** Files are read when the pull
  runs, and databases are archived on their own schedules. A restore is
  consistent only for data that was not written in between. A coordinated point
  needs a pause, a snapshot, or a design not yet made.
- **Not on the Operator Board.** Each timer reports to its own healthchecks.io
  check, the service the cluster heartbeat already uses (ADR 0049,
  `doc/alerting.md`). A failed run, and a NAS that stops running, both alert.
  Without the checks configured, failures alert nobody.
- **The NAS holds secrets.** The encryption key and a provider credential live
  on the NAS account. Whoever controls that account can read the copy and can
  forge manifests. The key needs an offline copy away from the NAS. Ring 1's
  credential allows more than the List and Get the pull needs; a scoped one is
  preferred where the provider offers it.
- **Capacity is the Operator's.** Nothing is pruned. History and database
  chains grow until the Operator reviews them. A pull stops for review beyond
  its removal, replacement and size limits, and when it would leave less free
  space than its reserves. Those limits and reserves are site settings.
- **Not everything is covered.** The two Headscale databases need a separate
  SQLite capture. Join's invitations are disposable (ADR 0058). Prometheus, Loki
  and Alertmanager history are not kept.
- **Photos must be in S3.** The pull reads Gallery's bucket; Immich keeping
  photos on a volume is not covered. Ring 1's one-time import of an older
  encrypted copy (`backup.py baseline`) stays available but is not needed by a
  community starting empty.

## Verification

Tests: `python3 -B -m unittest` in `admin-tools/nas-backup/` (encrypted
fixtures, verification, discovery of Nextcloud, Forgejo and Stalwart, both
database archive layouts, the direct Nextcloud pull, site settings, the
heartbeat).

Restore Drills on Ring 1, 2026-12-16, into an isolated VM with no route out:

- **Gallery.** The database was restored from the Barman archive and the WAL the
  NAS had pulled: 30,849 assets, three accounts. 24 albums with 2,623 entries
  were restored from the NAS and served by Gallery with matching SHA-1 values,
  and access between accounts was refused. This was a sample, not the whole
  library.
- **Nextcloud.** The database and all 424 objects were restored. 64 files were
  fetched over WebDAV with matching SHA-256 values. This read the old backup
  copy, before the pull switched to the live bucket.
- **Keycloak and Velero.** A single object each was restored; no application
  restore.

Open before this is accepted:

- two consecutive scheduled Recovery Points, and the first scheduled run of the
  direct Nextcloud pull;
- a failed run reaching the Operator through healthchecks.io;
- recovering the encryption key from its offline copy;
- a restore of the whole Gallery library, or a decision that the sample is
  enough.
