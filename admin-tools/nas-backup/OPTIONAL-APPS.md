# Ring 1 recovery decisions and optional applications

## What can be rebuilt

**Join.** Keep invitation state disposable, as specified by [ADR 0058](../../docs/adr/0058-members-are-invited-through-a-join-page.md). Losing the database invalidates outstanding registration and recovery codes and removes the invitation history, notes and links to accounts. Existing accounts and credentials live in Keycloak. Reconcile partially completed registrations against Keycloak before reissuing codes. Starting with an empty database avoids reviving a redeemed or revoked code from an older snapshot.

**Operator Headscale.** Prioritize a verified recovery route that works with the VPN unavailable, including host console access, credentials, DNS and bootstrap instructions. A database loss can require rebuilding the controller, registering the private gateway again, enrolling operator devices and reviewing routes, IP references and access grants. Back up the SQLite database and matching Noise key together if avoiding that rebuild is important. Keep them encrypted and separate from the member controller. Restore the matching configuration from Git and review revocations since the backup before admitting devices. An encrypted controller backup alone cannot solve a lockout.

**Member Headscale.** If re-enrolling a small group is acceptable, defer the backup. Otherwise capture the same pair for this controller before broader rollout. Rebuild the member gateway and enroll affected devices again after a loss. Access to private apps can be disrupted even when all application data is intact. Keep an independent operator path to the cluster.

**Bulwark.** If enabled, inspect the admin PVC, including the admin and admin-state mounts. Preserve non-reproducible state with an application-consistent export or a quiesced volume copy plus its configuration and required secrets. Test restoring admin permissions and access. There is no S3 source for this PVC in the current profile.

**Other workloads.** Recover stateless workloads from the pinned release and configuration. Store office documents with Nextcloud. If monitoring history is required, define a retention budget and application-supported snapshots for Prometheus, Loki and Alertmanager before enabling archival. A member-owned pod archive needs its own recovery policy and remains excluded from the operator pull. Re-inventory all PVCs, databases, secrets and buckets whenever enabling a new app.

## Forgejo

The automatic profile reads the live Forgejo object bucket, the repository mirror in the backup bucket under `pv-backup/data/`, and the Barman archive under `postgres-backups-forgejo/forgejo-database/`. Bucket names here omit the Ring 1 prefix. The repository mirror is scheduled at 00:45 UTC and the database base backup at 02:00 UTC. The NAS pull is scheduled at 05:00 NAS local time after enrollment. Allow for job duration and time-zone changes.

1. Before accepting important pushes, create a private test repository with a branch, tag, issue, release attachment and LFS file. Confirm the PVC job actually copied the repository, hooks and required keys. Check where package, Actions and other enabled storage features write. Include any additional persistent stores. Preserve configuration, encryption secrets, OAuth client credentials and SSH host keys independently.
2. Establish a consistent first point by pausing mutations including background writers, completing a fresh repository mirror and capturing the matching object inventory and database target. Confirm archived WAL covers that target. Use that procedure for coordinated points or implement a tested snapshot equivalent. Separate nightly jobs can disagree after a push, deletion or garbage collection.
3. In an isolated environment restore the database to the chosen time, the repository tree with permissions and links, the complete object set and the matching configuration. Disable outbound hooks, mail and runners. Check repository refs, run `git fsck --full`, clone over SSH and HTTPS, fetch LFS, verify attachment hashes, inspect issues and confirm private-repository access is denied to another user. Test a push only in the isolated copy.

## Stalwart

The automatic profile copies `postgres-backups-stalwart/stalwart-database/`. The deployed design uses a PostgreSQL store for mail and blobs. Preserve the whole cluster, including `stalwart_v1` and the older `app` database during upgrades. When migrating from v0.16, capture the `stalwart-migrate-state` PVC separately before relying on rollback. It is outside this profile.

1. Preserve the matching server version, configuration, account integration, DKIM signing material, TLS recovery procedure and DNS records. Keep DNS credentials in separately protected recovery material. Check the live storage configuration for any additional blob or queue store. Record mailbox counts and hashes for test messages and attachments.
2. The database schedule creates a daily base backup at 02:00 UTC and archives WAL. The hourly NAS task discovers the application and copies already archived WAL. An hour is a polling interval. The actual loss window includes archive lag, failed transfers and waiting on the NAS lock. Monitor the newest **recoverable transaction**, including WAL continuity, and investigate missed pulls.
3. Restore the full database in isolation. Keep external delivery, inbound mail and DNS updates disabled. Check folders, read flags, message bodies, attachment hashes, aliases and account boundaries through IMAP or JMAP. Test delivery only to a local sink. Review the restored outbound queue for duplicate deliveries before reconnecting a real server.

## Automatic discovery on the NAS

The daily application pull at 05:00 NAS local time checks both services. The hourly timer at minute 20 also checks Stalwart. The checks use the NAS's existing S3 read access and require no Kubernetes credentials. Only the exact production paths for Forgejo and Stalwart are eligible. The NAS cannot observe an installation before its first storage evidence. A matching archive left behind after uninstall can still be detected.

- **Absent** means no dedicated buckets and no data in the shared PostgreSQL prefix for that app. The probe records `discovery=absent` in the local report. No vault is created.
- **Incomplete** means some expected inputs are missing. The run fails, reports the error and retries on schedule. A new Forgejo live bucket may be empty until users upload files. Its repository mirror must have content. Loss of previously populated live storage raises an error.
- **Ready** requires one database archive layout, a matching nonempty uncompressed data.tar and backup.info with status DONE, and the referenced start and end WAL objects. Both dedicated PostgreSQL buckets and the older shared postgres-backups bucket are supported. Two populated layouts require operator review. These checks do not prove intermediate WAL continuity, freshness or a coordinated application recovery point.
- **Enrolled** means the first encrypted pull and catalog publication succeeded. The NAS adds an enrollment marker under ~/.local/state/ring1-backup and automatically includes the app in weekly samples and monthly full checks. The next pull reports `discovery=updated`. An interrupted initial pull can leave an empty catalog. The next run retries without overwriting existing history. Treat a missing vault or a previously configured app that disappears as a failure.

For a new NAS installation enable the timers after deploying the code and units with the [operator guide](README.md).

```sh
systemctl --user enable --now ring1-apps@{pull,hourly,sample,full}.timer
systemctl --user list-timers "ring1-apps*" --all
journalctl --user -u "ring1-apps@*" -n 40 --no-pager -o cat
tail -n 20 ~/.local/state/ring1-backup/runs.jsonl
```

To run the same discovery and initial backup immediately after installation, use the following on the NAS. Substitute stalwart as appropriate. These commands can start a transfer.

```sh
cd ~/.local/share/ring1-backup
venv/bin/python -B backup.py discover --app forgejo
```

Existing manual selections in the private enabled-apps file continue to use explicit pulls against initialized vaults. Removing a name returns that app to automatic discovery. Never remove catalogs or markers to silence failures. Plan a deliberate change to the allowlist when retiring an application.

Check the first two scheduled runs and repeat isolated recovery at least quarterly and after storage changes. Failed and missing runs alert through healthchecks.io (see [Alerts](README.md#alerts)). Inspect failed units and the NAS journal for the cause. Budget for repeated database base backups, repository repacks and retained versions. There is no automatic expiration. Review growth monthly and retain complete base and WAL chains when designing any future pruning.
