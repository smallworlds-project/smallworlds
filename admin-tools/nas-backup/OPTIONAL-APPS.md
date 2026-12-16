# Ring 1 recovery decisions and optional applications

## What can be rebuilt

**Join.** Keep invitation state disposable, as specified by [ADR 0058](../../docs/adr/0058-members-are-invited-through-a-join-page.md). Losing the database invalidates outstanding registration and recovery codes and removes the invitation history, notes and links to accounts. Existing accounts and credentials live in Keycloak. Reconcile partially completed registrations against Keycloak before reissuing codes. Starting with an empty database avoids reviving a redeemed or revoked code from an older snapshot.

**Operator Headscale.** Prioritize a verified recovery route that works with the VPN unavailable, including host console access, credentials, DNS and bootstrap instructions. A database loss can require rebuilding the controller, registering the private gateway again, enrolling operator devices and reviewing routes, IP references and access grants. Back up the SQLite database and matching Noise key together if avoiding that rebuild is important. Keep them encrypted and separate from the member controller. Restore the matching configuration from Git and review revocations since the backup before admitting devices. An encrypted controller backup alone cannot solve a lockout.

**Member Headscale.** If re-enrolling a small group is acceptable, defer the backup. Otherwise capture the same pair for this controller before broader rollout. Rebuild the member gateway and enroll affected devices again after a loss. Access to private apps can be disrupted even when all application data is intact. Keep an independent operator path to the cluster.

**Bulwark.** If enabled, inspect the admin PVC, including the admin and admin-state mounts. Preserve non-reproducible state with an application-consistent export or a quiesced volume copy plus its configuration and required secrets. Test restoring admin permissions and access. There is no S3 source for this PVC in the current profile.

**Other workloads.** Recover stateless workloads from the pinned release and configuration. Store office documents with Nextcloud. If monitoring history is required, define a retention budget and application-supported snapshots for Prometheus, Loki and Alertmanager before enabling archival. A member-owned pod archive needs its own recovery policy and remains excluded from the operator pull. Re-inventory all PVCs, databases, secrets and buckets whenever enabling a new app.

## Forgejo

The dormant profile reads the live Forgejo object bucket, the repository mirror in the backup bucket under `pv-backup/data/`, and the Barman archive under `postgres-backups-forgejo/forgejo-database/`. Bucket names here omit the Ring 1 prefix. The repository mirror is scheduled at 00:45 UTC and the database base backup at 02:00 UTC. The NAS pull is scheduled at 05:00 NAS local time after enrollment. Allow for job duration and time-zone changes.

1. Before accepting important pushes, create a private test repository with a branch, tag, issue, release attachment and LFS file. Confirm the PVC job actually copied the repository, hooks and required keys. Check where package, Actions and other enabled storage features write. Include any additional persistent stores. Preserve configuration, encryption secrets, OAuth client credentials and SSH host keys independently.
2. Establish a consistent first point by pausing mutations including background writers, completing a fresh repository mirror and capturing the matching object inventory and database target. Confirm archived WAL covers that target. Use that procedure for coordinated points or implement a tested snapshot equivalent. Separate nightly jobs can disagree after a push, deletion or garbage collection.
3. In an isolated environment restore the database to the chosen time, the repository tree with permissions and links, the complete object set and the matching configuration. Disable outbound hooks, mail and runners. Check repository refs, run `git fsck --full`, clone over SSH and HTTPS, fetch LFS, verify attachment hashes, inspect issues and confirm private-repository access is denied to another user. Test a push only in the isolated copy.

## Stalwart

The dormant profile copies `postgres-backups-stalwart/stalwart-database/`. The deployed design uses a PostgreSQL store for mail and blobs. Preserve the whole cluster, including `stalwart_v1` and the older `app` database during upgrades. When migrating from v0.16, capture the `stalwart-migrate-state` PVC separately before relying on rollback. It is outside this profile.

1. Preserve the matching server version, configuration, account integration, DKIM signing material, TLS recovery procedure and DNS records. Keep DNS credentials in separately protected recovery material. Check the live storage configuration for any additional blob or queue store. Record mailbox counts and hashes for test messages and attachments.
2. The database schedule creates a daily base backup at 02:00 UTC and archives WAL. Enable the optional hourly pull after enrollment. It copies already archived WAL. An hour is a polling interval. The actual loss window includes archive lag, failed transfers and waiting on the NAS lock. Monitor the newest **recoverable transaction**, including WAL continuity, and investigate missed pulls.
3. Restore the full database in isolation. Keep external delivery, inbound mail and DNS updates disabled. Check folders, read flags, message bodies, attachment hashes, aliases and account boundaries through IMAP or JMAP. Test delivery only to a local sink. Review the restored outbound queue for duplicate deliveries before reconnecting a real server.

## Activation after deployment

No optional application is selected by default. The profiles use the current external storage generator's dedicated PostgreSQL buckets. Older Ring 1 deployments can use a shared bucket. Verify the actual ObjectStore destination, server name, database major, live bucket and backup paths first. Adapt the allowlist and tests before activation if they differ. Do not select a canary bucket. Populate each required source with a test fixture. Current profiles expect uncompressed data.tar and backup.info from the same directory plus archived WAL. Presence checks alone cannot prove completions, WAL continuity or a matching recovery time.

On the NAS, choose one application at a time. Use `init` only for a new vault. Check the plan against space and bandwidth before the first pull. The vault is append-only. Budget for repeated database base backups, repository repacks and retained versions. There is no automatic expiration. Review growth monthly and retain complete base and WAL chains when designing any future pruning.

```sh
cd ~/.local/share/ring1-backup
app=forgejo  # or stalwart
venv/bin/python -B backup.py init --app "$app"
venv/bin/python -B backup.py plan --app "$app"
venv/bin/python -B backup.py pull --app "$app"
venv/bin/python -B backup.py full --app "$app"
venv/bin/python -B recover.py --app "$app"
```

After verification and the isolated drill, add the selected name on its own line in `~/.config/ring1-backup/enabled-apps`, owned by the NAS backup user with mode 0600. Preserve any existing selection. The daily, weekly sample and monthly full timers then include that app. For Stalwart also run `systemctl --user enable --now ring1-apps@hourly.timer` to poll at minute 20 each hour. Removing a name stops future scheduled copies without deleting any archives. Check the journal and runs.jsonl after the first two scheduled runs and after upgrades. Repeat isolated recovery at least quarterly and after storage changes.
