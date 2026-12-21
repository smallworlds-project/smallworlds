# Discovered applications, and what the NAS pull leaves out

The [install guide](README.md) sets up the pull for every community. This page covers the applications a community may or may not run: how the NAS finds them, what it needs before it copies one, and what a restore of each involves. It ends with the services the pull does not copy and how to recover them instead.

Bucket names below leave out the community's `<prefix>-`. Times are UTC for jobs in the cluster and NAS local time for timers.

## Discovery

Nextcloud, Forgejo and Stalwart are **discovered**: the NAS copies one once its data exists, and skips it while it does not. A community therefore installs the same timers whichever of them it runs, and an application added later is picked up without touching the NAS. Keycloak and Velero run on every installation and are always copied; Gallery has its own timers.

The daily application pull (`ring1-apps@pull`, 05:00) looks for all three. The hourly timer (`ring1-apps@hourly`, minute 20) looks for Stalwart only, and copies its newly archived WAL. Discovery uses the NAS's existing read access to the provider and needs no Kubernetes credentials. Only the paths named in `OPTIONAL` in [backup.py](backup.py) are eligible.

Each discovery ends in one of four states, written to `runs.jsonl`:

- **Absent**: none of the application's buckets exists and its database archive holds nothing. The report says `discovery=absent`, no vault is created, and the run counts as a success.
- **Incomplete**: some inputs exist but not all. The run fails, the heartbeat reports it, and the next run tries again. Expect this for a day after installing an application, until its first backup jobs have run. The live buckets of Nextcloud and Forgejo may stay empty until members store something; their volume copies (`nextcloud-backup/pv-backup/html/config`, `forgejo-backup/pv-backup/data`) must have content.
- **Ready**: the database archive is in exactly one layout, its own `postgres-backups-<app>/<app>-database` or the shared `postgres-backups/<app>-database` of older installations; it holds an uncompressed `data.tar` beside a `backup.info` with status DONE; and the WAL segments that backup starts and ends with are present. Two populated layouts stop the run for the Operator to decide. These checks do not prove that every WAL segment in between is there, that the archive is fresh, or that files and database agree.
- **Enrolled**: the first encrypted pull and its manifest have succeeded. The NAS writes `<app>.enrolled` under `~/.local/state/ring1-backup`, includes the application in the weekly sample and monthly full checks, and reports `discovery=updated` from then on. An interrupted first pull leaves an empty manifest; the next run continues without losing history.

Once enrolled, an application that disappears from the provider is a failure, not an absence: the vault exists, so the run fails until the Operator looks. An archive left behind after an application was uninstalled is still found. Never delete vaults or markers to silence a failure; retire an application deliberately.

To discover and copy straight away instead of waiting for 05:00 (this may start a large transfer):

```sh
cd ~/.local/share/ring1-backup
venv/bin/python -B backup.py discover --app forgejo      # or nextcloud, stalwart
journalctl --user -u "ring1-apps@*" -n 40 --no-pager -o cat
tail -n 20 ~/.local/state/ring1-backup/runs.jsonl
```

An application listed in `~/.config/ring1-backup/enabled-apps` (one name per line, mode 0600) is pulled instead of discovered, and its vault must have been initialised with `backup.py init --app NAME`. Removing the name returns it to discovery.

The first pull of a large Nextcloud can exceed `max_pull_bytes` and stop for review. Initialise its vault and run `backup.py plan --app nextcloud` first, as in the install guide, and raise the limit for that one run if needed.

## Nextcloud

The pull reads the live `nextcloud` bucket, which holds every member file as `urn:oid:<n>` objects; `config`, `custom_apps`, `themes`, `root` and `data` from the `pv-backup` copy in `nextcloud-backup` (without `nextcloud.log` and `flow.log`); and the database archive. The objects mean nothing without the database, which maps them to members, paths and shares.

1. Keep the `pv-backup` job and the database backups running in the cluster: the NAS reads both from the provider. The bucket-to-bucket copy of member files (`nextcloud-backup/current`, `versions`) is redundant with the NAS pull and may be suspended in the GitOps Overlay.
2. A restore needs the matching Nextcloud and PostgreSQL versions, `config.php` with its `instanceid`, `passwordsalt` and `secret`, the OIDC client, and every object key unchanged.
3. In isolation, restore the database to the chosen time, the objects into an empty bucket and the configuration, with mail and federation off. Run `occ maintenance:mode --off` only after `occ files:scan --all` finds nothing missing. Check that files open, that shares still point at the right people and that one member cannot see another's files.

## Forgejo

The pull reads the live `forgejo` bucket, the repository copy in `forgejo-backup` under `pv-backup/data/`, and the database archive. The repository copy runs at 00:45 and the database base backup at 02:00; the NAS pull at 05:00 leaves time for both and for a change of timezone.

1. Before members push anything important, create a private test repository with a branch, a tag, an issue, a release attachment and an LFS file. Confirm the volume job really copied the repository, hooks and keys. Check where packages, Actions and any other enabled storage feature write, and cover each extra store. Keep the configuration, encryption secrets, OAuth client credentials and SSH host keys independently.
2. Repositories, objects and the database are copied at different times, and a push, deletion or garbage collection between them makes them disagree. For a coordinated point, pause writes including background jobs, run a fresh repository copy, then note the object listing and the database target, and confirm that archived WAL reaches that target. Do this by hand or replace it with a tested snapshot.
3. In isolation, restore the database to the chosen time, the repository tree with its permissions and links, all objects and the matching configuration, with outgoing hooks, mail and runners off. Check refs, run `git fsck --full`, clone over SSH and HTTPS, fetch LFS, compare attachment hashes, open issues and confirm another user cannot read a private repository. Push only to the isolated copy.

## Stalwart

The pull reads the database archive only: mail and blobs live in PostgreSQL. Keep the whole cluster, including `stalwart_v1` and the older `app` database across upgrades. When migrating from v0.16, copy the `stalwart-migrate-state` volume separately before relying on a rollback; it is outside the pull.

1. Keep the matching server version, configuration, account integration, DKIM keys, the TLS recovery steps and the DNS records. Keep DNS credentials with the other recovery material. Check the live storage configuration for any further blob or queue store. Note mailbox counts and the hashes of a few test messages and attachments.
2. The base backup runs daily at 02:00 and WAL is archived continuously. The hourly pull copies whatever WAL has been archived. An hour is the polling interval, not the loss window: archive lag, failed transfers and waiting for the NAS lock add to it. Watch the newest **recoverable transaction**, including WAL continuity, and look into missed pulls.
3. Restore the whole database in isolation, with outgoing delivery, inbound mail and DNS updates off. Check folders, read flags, bodies, attachment hashes, aliases and that accounts stay separate, over IMAP or JMAP. Deliver only to a local sink, and review the restored outgoing queue for duplicates before reconnecting a real server.

## Not copied by the pull

**Join.** Invitations are disposable ([ADR 0058](../../docs/adr/0058-members-are-invited-through-a-join-page.md)). Losing the database invalidates outstanding registration and recovery codes and loses the invitation history and notes; accounts and credentials live in Keycloak. Reconcile half-finished registrations against Keycloak before reissuing codes. Starting empty avoids reviving a redeemed or revoked code from an old copy.

**Operator Headscale.** First make sure there is a way into the cluster that works without the VPN: host console, credentials, DNS and the bootstrap steps. Losing its database means rebuilding the controller, registering the Private Gateway again, enrolling operator devices and reviewing routes, addresses and grants. To avoid that, back up the SQLite database and its Noise key together (`sqlite_snapshot.py` can capture one from a read-only mount), encrypted and apart from the member controller; restore the matching configuration from Git and review revocations since the copy before admitting devices. A controller backup cannot get you out of a lockout.

**Member Headscale.** If enrolling a small group again is acceptable, defer this backup; otherwise copy the same pair before inviting widely. After a loss, rebuild the member gateway and enroll the devices again. Members lose access to private applications until then even with all data intact, so keep an independent operator path to the cluster.

**Bulwark.** If enabled, look at its admin volume (the `admin` and `admin-state` mounts). Keep what cannot be recreated with an application export or a copy of the stopped volume, together with its configuration and secrets, and test restoring admin rights. There is no S3 source for it.

**Everything else.** Stateless workloads come back from the pinned release and the GitOps Overlay. Office documents belong in Nextcloud. Prometheus, Loki and Alertmanager history is not kept; if it is needed, decide on a retention budget and application snapshots first. A member's pod archive has its own recovery policy and stays out of the Operator's pull. Whenever the community adds an application, list its volumes, databases, secrets and buckets again and decide where each is covered.

## Keeping it working

Check the first two scheduled runs of a newly found application. Repeat an isolated restore at least quarterly and after any storage change. Failed and missing runs alert through healthchecks.io (install guide, step 5); the journal on the NAS says why. Nothing expires: budget for repeated base backups, repository repacks and kept versions, review growth monthly, and keep whole base-plus-WAL chains in any future pruning.
