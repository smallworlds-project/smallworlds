# NAS pull: an encrypted offsite copy on your own hardware

For a community on external object storage ([ADR 0053](../../docs/adr/0053-object-storage-is-in-house-or-external.md)), the live data and its Recovery Points sit with the same provider. The NAS pull keeps a second copy outside that account. A NAS you own reads the community's buckets every day and keeps an encrypted, versioned copy on its own ZFS dataset. It runs under systemd user timers on the NAS, outside the cluster, and opens no port. The decision is [ADR 0072](../../docs/adr/0072-an-operators-nas-pulls-encrypted-copies-of-external-object-storage.md); the handbook describes it in [chapter 9, §10](../../doc/storage-and-backup.md).

This guide installs it from scratch. Commands marked *workstation* run in a checkout of this repository; commands marked *NAS* run as the NAS user that will own the copy.

## Before you start

- **The community uses external object storage.** In Garage mode the backup-replicator is the offsite leg; this tool does not apply.
- **Applications.** Every installation pulls Keycloak and Velero. Nextcloud, Forgejo and Stalwart are found and enrolled by themselves once their data exists, and skipped while it does not. Gallery is pulled by its own timers, which you leave off if the community has no Gallery. Database archives are found in either bucket layout: each tenant's own `<prefix>-postgres-backups-<app>`, or the shared `<prefix>-postgres-backups` of older installations. Not supported yet: Immich keeping photos on a volume instead of in S3.
- **A NAS** running Linux with systemd, ZFS, Python 3.11 or later and rclone (tested with 1.71 and 1.73; it must support `rclone serve http` on a Unix socket). You need root once, to create the dataset and enable lingering. Everything else runs as an ordinary user.
- **SSH from your workstation to that user**, with a key and a known host key: the installer runs with `BatchMode` and `StrictHostKeyChecking`.
- **On your workstation:** this repository, the community's GitOps Overlay, and kubectl access to the cluster (over the Private Network), which the installer uses once to read the storage credential.
- **Space** for the whole library, every database archive generation, and growth. Nothing is pruned, ever.
- **A healthchecks.io project**, the one the cluster heartbeat already uses ([chapter 11](../../doc/alerting.md), §4).

## 1. Prepare the NAS

*NAS, as root.* Create the dataset with a quota given in bytes, give it to the backup user, and let that user's timers run without a login session:

```sh
zfs create -o quota=900000000000 tank/community-backup
chown backup-user: /tank/community-backup
chmod 700 /tank/community-backup
loginctl enable-linger backup-user
```

*NAS, as the backup user.* The program directory and its Python environment:

```sh
mkdir -p ~/.local/share/nas-backup
python3 -m venv ~/.local/share/nas-backup/venv
~/.local/share/nas-backup/venv/bin/pip install boto3
```

An installation that still uses the earlier `ring1-*` names is upgraded differently: see [Upgrading from the ring1-* names](#upgrading-from-the-ring1--names) instead.

## 2. Write the site file

Everything that differs between installations is in one JSON file, kept in the community's GitOps Overlay as `nas-backup/site.json`. Copy [site.example.json](site.example.json) and fill it in. The commands below use `$SITE` for that file and `$NAS` for its `deploy.nas_host`.

| Field | Meaning |
|---|---|
| `endpoint` | The S3 endpoint the cluster's object storage uses, `https://host[:port]` |
| `bucket_prefix` | The cluster's `bucketPrefix`, without the trailing `-`. Empty for none |
| `dataset`, `root` | The ZFS dataset from step 1 and its mount point. The pool is the part before the first `/` |
| `quota_bytes` | The dataset quota from step 1. Every run checks that it is still exactly this |
| `limits` | Optional overrides, see below |
| `deploy` | Used on the workstation only, never installed: `nas_host` (the SSH destination), `kubeconfig` (to read the storage credential) and `seed_key` (the encryption key file from step 3) |

The endpoint and prefix are in the cluster's object storage record:

```sh
kubectl get secret -n default smallworlds-object-storage -o jsonpath='{.data.endpoint}' | base64 -d; echo
kubectl get secret -n default smallworlds-object-storage -o jsonpath='{.data.bucketPrefix}' | base64 -d; echo
```

**Limits.** A pull refuses to run, and fails, when it would cross one of these. The defaults suit a large NAS; check them against yours.

| Limit | Default | Stops a pull that |
|---|---|---|
| `max_pull_bytes` | 75 GB | would download more than this |
| `max_media_removals` | 500 | finds more photos or files gone at the source |
| `max_media_replacements` | 1000 | finds more photos or files replaced at the source |
| `pool_reserve_bytes` | 500 GB | would leave less than this free in the whole pool |
| `quota_reserve_bytes` | 20 GB | would leave less than this free inside the quota |
| `read_bytes_per_second` | 8 MiB/s | (not a stop: the download rate, shared by all workers) |

`pool_reserve_bytes` protects whatever else lives on the pool. On a NAS with less free space than the default, set it to what the pool really needs to keep, or every pull stops for lack of headroom. The first pull of a library larger than `max_pull_bytes` needs that limit raised for the first run (step 6).

## 3. Create the encryption key

*Workstation.* The copy is encrypted with rclone crypt under a 64-character hex key that only you and the NAS hold. Without it the copy cannot be read, by anyone.

```sh
umask 077
mkdir -p ~/.local/state/nas-backup
python3 -c 'import secrets; print(secrets.token_hex(32))' > ~/.local/state/nas-backup/recovery.key
```

Point `deploy.seed_key` at that file, and **store a copy away from the NAS and from this workstation** (a password manager, or on paper in a safe place). Losing the NAS and the key together loses the backup.

## 4. Install

*Workstation.* Install the site settings, the program, the units, the key and the storage credential:

```sh
python3 -B admin-tools/nas-backup/deploy.py --site "$SITE" site code timers key storage
ssh "$NAS" systemctl --user daemon-reload
```

`storage` reads the provider credential from the cluster's `default/smallworlds-object-storage` and refuses a cluster whose endpoint or bucket prefix differs from the site file. Secrets travel over SSH on stdin, never as arguments. `key`, `storage` and `heartbeat` refuse to replace a different value already on the NAS: check the file there, remove it deliberately if it is wrong, and run the step again. Nothing is enabled yet.

## 5. Alerts

Every run ends with `heartbeat.py`, which reports the result to one healthchecks.io check per timer. A failed, killed or timed-out run pings the check's `/fail` URL. A NAS that is off, asleep or offline sends nothing, and healthchecks.io alerts when the check is late. The ping carries only systemd's result codes. The Operator Board does not see the NAS; these checks are the only alerts.

In the healthchecks.io project, create these checks with **Cron** schedules in the NAS's timezone. Each slug must match exactly: a ping to a check that does not exist is lost. Leave out the three `nas-gallery-*` checks if the community has no Gallery.

| Check slug | Cron | Grace |
|---|---|---|
| `nas-gallery-pull` | `0 4 * * *` | 12 hours |
| `nas-gallery-sample` | `0 14 * * 0` | 1 day |
| `nas-gallery-full` | `0 8 1 * *` | 2 days |
| `nas-apps-pull` | `0 5 * * *` | 12 hours |
| `nas-apps-hourly` | `20 * * * *` | 12 hours |
| `nas-apps-sample` | `0 15 * * 0` | 1 day |
| `nas-apps-full` | `0 9 1 * *` | 2 days |

A run can wait for the shared lock behind a long verification, so the grace periods cover waiting as well as working. After the first monthly check, compare them with the longest durations in `runs.jsonl`. The hourly grace is a compromise: shorter raises false alerts while a full check holds the lock.

*Workstation.* Install the ping URL:

```sh
python3 -B admin-tools/nas-backup/deploy.py --site "$SITE" heartbeat
```

At the prompt, enter `https://hc-ping.com/<ping-key>`: the **project's** ping key from its settings, with no check slug and no trailing `/`. Each unit adds its own slug. Without this file the units still run and write "No heartbeat configured" to the journal, and their failures alert nobody.

## 6. Initialise and make the first copies

*NAS.* Initialise each application's vault once. The first `init` also creates the vault directory on the dataset; until then every pull and discovery refuses to run.

```sh
cd ~/.local/share/nas-backup
venv/bin/python -B backup.py init --app keycloak
venv/bin/python -B backup.py init --app velero
venv/bin/python -B backup.py init --app gallery      # only with Gallery
venv/bin/python -B backup.py init --app nextcloud    # only with Nextcloud
```

An initialised vault is empty: it is not a backup yet. Never initialise a vault again once it holds data; `init` refuses. Nextcloud, Forgejo and Stalwart would also get their vaults from discovery on the first application pull; initialising Nextcloud's yourself lets you `plan` its first, large pull.

See what the first pulls will download, then start them:

```sh
venv/bin/python -B backup.py plan                    # Gallery
venv/bin/python -B backup.py plan --app nextcloud    # only with Nextcloud
systemctl --user start --no-block nas-gallery@pull.service
systemctl --user start --no-block nas-apps@pull.service
```

The first Gallery pull reads the whole library. At the default rate of 8 MiB/s that is about 30 GB an hour, so a few hundred GB takes most of a day. If `plan` shows more than `max_pull_bytes`, raise it in the site file, install it with `deploy.py --site "$SITE" site`, and set it back after the first pull. Follow progress in `~/.local/state/nas-backup/runs.jsonl` and the journal; the unit shows "activating" for as long as it works or waits for the lock.

## 7. Enable the timers

*NAS*, once the first pulls have succeeded:

```sh
systemctl --user enable --now nas-gallery@{pull,sample,full}.timer             # only with Gallery
systemctl --user enable --now nas-apps@{pull,hourly,sample,full}.timer
systemctl --user list-timers "nas-*" --all
```

| NAS local time | Unit | Work |
|---|---|---|
| Daily 04:00 | `nas-gallery@pull` | Gallery: list the live bucket and its database archives, copy what changed |
| Daily 05:00 | `nas-apps@pull` | Keycloak, Velero and every enrolled application, one after another; looks for Nextcloud, Forgejo and Stalwart until it finds them |
| Hourly at :20 | `nas-apps@hourly` | Stalwart's database archive, or looks for Stalwart |
| Sunday 14:00 / 15:00 | `nas-gallery@sample`, `nas-apps@sample` | Read back a random 1 % of every stored version from the NAS alone |
| 1st of the month 08:00 / 09:00 | `nas-gallery@full`, `nas-apps@full` | Read back every stored version from the NAS alone |

One lock serialises all of them. A timer missed while the NAS was off runs when it comes back. The weekly and monthly checks neither load the storage credential nor contact the provider. When one application fails, `nas-apps@` still tries the others and then reports a failure.

Check the first two scheduled runs of each kind, and that their healthchecks.io checks turn green.

## What is copied

| Application | Read from | A restore also needs |
|---|---|---|
| Gallery | the live `<prefix>-immich` bucket; its database archive, and the one from before PostgreSQL 18 where Gallery was upgraded across it | the matching PostgreSQL and Gallery versions, every object key unchanged |
| Nextcloud, once found | the live `<prefix>-nextcloud` bucket; config, apps, themes, root and data from its `pv-backup` copy in `<prefix>-nextcloud-backup`; its database archive | the matching PostgreSQL and Nextcloud versions, its configuration and sign-in integration |
| Keycloak | `<prefix>-postgres-backups-keycloak` | the matching database and Keycloak versions, realm configuration, signing keys and client secrets |
| Velero | `<prefix>-velero-backups` | a cluster rebuilt from the pinned release; Velero holds Kubernetes resources, including Secrets, not application data |
| Forgejo, Stalwart, once found | their buckets and database archives | as described in [OPTIONAL-APPS.md](OPTIONAL-APPS.md) |

Every database archive is read from `<prefix>-postgres-backups-<app>`, or from the shared `<prefix>-postgres-backups` where an older installation keeps it. A pull refuses to run when both hold one. Discovery, and what makes an application count as found, is described in [OPTIONAL-APPS.md](OPTIONAL-APPS.md).

Nextcloud's log files in its data folder are skipped, and the rest of its `html` folder is the application itself, restored from its image. Because Gallery's and Nextcloud's files are read from their live buckets, their bucket-to-backup-bucket copies at the provider are redundant, and the community may suspend them in its GitOps Overlay (handbook §10). Keep Nextcloud's `pv-backup` job and every database backup running: the NAS reads those from the provider.

**Not covered.** The two Headscale databases (`headscale` and `member-network`) each hold a SQLite database and its Noise key, which keep devices enrolled; `sqlite_snapshot.py` can capture one from a read-only mount, but nothing schedules it and the NAS cannot reach those volumes. Join's invitations are disposable by design ([ADR 0058](../../docs/adr/0058-members-are-invited-through-a-join-page.md)): reissue them after a loss. Prometheus, Loki and Alertmanager history are not kept. Redis, caches, Jitsi and the office suite are rebuilt; documents belong to Nextcloud. Re-check this list whenever an application is added to the community. Keep the GitOps Overlay, the encryption key, credential recovery and operator access outside the NAS.

## How copies are kept and checked

- Every new or changed object is downloaded with a conditional read, so a file that changes mid-download is refused, and hashed while it streams. It is written encrypted under `versions/<UTC time>/<bucket>/<key>`, decrypted again and compared with its SHA-256 before a manifest names it. A broken download is retried up to four times at the same position before the run fails.
- After each successful pull a new dated manifest names every current object and every earlier version. Manifests are encrypted and carry an HMAC derived from the key, which detects corruption. Whoever controls the NAS account holds the key too, so the HMAC does not stop them; nothing on the NAS is immutable.
- An object that disappears at the source stays in history. Nothing is pruned and nothing is ever written to the provider. A failed run leaves the last manifest as it was, and may leave unreferenced files that use space.
- Database archives accumulate: CNPG keeps seven days at the provider, the NAS keeps every generation. Review disk use monthly; a future pruning must keep whole base-plus-WAL chains.
- Files and databases are read at different times. A restore is consistent only for data not written in between; the copy has no common point across them.

## Day to day

*Workstation*, read-only:

```sh
ssh "$NAS" 'systemctl --user list-timers "nas-*" --all --no-pager
journalctl --user -u "nas-gallery@*" -u "nas-apps@*" --no-pager -n 20 -o cat
tail -n 10 ~/.local/state/nas-backup/runs.jsonl
zfs list -o name,used,avail,quota'
```

*NAS*, by hand:

```sh
cd ~/.local/share/nas-backup
venv/bin/python -B backup.py plan [--app NAME]       # what a pull would do; reads listings only
venv/bin/python -B backup.py sample --app NAME       # read back 1 % now
systemctl --user start --no-block nas-apps@pull.service
```

**Updating the tool.** *Workstation:* `deploy.py --site "$SITE" code timers` (add `site` when the site file changed), then `daemon-reload` on the NAS. A run that cannot read its site file fails, and the heartbeat reports it.

**When a pull stops for review.** The run fails and says why: too many removals or replacements, too many bytes, or too little space. Look at the source before raising a limit: a mass deletion is exactly what the limits are there to catch, and earlier manifests still hold everything.

## Recovering

**One file.** *NAS.* List the manifests, list what one holds below a prefix, and restore one object to a new path outside the vault. For an earlier version of a file, use an earlier manifest; the checksum is verified and an existing file is never overwritten. Use the manifest ID without `.json.gz.mac`. Names and contents are private: choose a protected destination.

```sh
cd ~/.local/share/nas-backup
venv/bin/python -B recover.py --app nextcloud
venv/bin/python -B recover.py --app nextcloud --manifest "$ID" --prefix "$PREFIX"
venv/bin/python -B recover.py --app nextcloud --manifest "$ID" --object "$BUCKET_AND_KEY" --output "$DESTINATION"
```

`--app` defaults to `gallery`.

**A whole application.** No script does this yet. The order that has been drilled: first the encryption key and an independent way into the cluster; the database from its base backup and WAL, replayed to the chosen time; then the objects into an empty bucket with every key unchanged; then the application in isolation, with outgoing mail and integrations off. Check accounts, content and that one member cannot see another's data before reopening.

**Everything.** Rebuild the cluster from the pinned release and the GitOps Overlay ([chapter 9](../../doc/storage-and-backup.md), §7.5 and §7.6), restore identity and the network services, then each application as above.

## Security

- The NAS user owns `~/.config/nas-backup/recovery.key`, `source.json` (the provider credential) and `heartbeat`, all mode 0600, on the NAS's system disk. Whoever controls that account can read the whole copy.
- The credential the installer copies is the cluster's own, which can usually do more than the List and Get the pull needs. Where the provider offers it, create a read-only key for the community's buckets and install that instead.
- Rotate the key or the credential deliberately at both ends; the installer will not overwrite either.
- The NAS opens no port. The decrypted view used for checks is a private Unix socket in a temporary directory.

## Tests

`python3 -B -m unittest` in this directory, with rclone and boto3 installed, runs the suite against encrypted fixtures; CI runs it with the NAS's Python 3.11. On the NAS, `probe.py` reads one small real object per Gallery source and exercises encryption and verification in a temporary directory, without touching the vaults.

## Adopting an older encrypted copy

`backup.py baseline` adopts an encrypted Gallery copy that was made with the same key before this tool existed, instead of downloading the library again. Ring 1 started this way. It takes the copy's object and byte counts (`--expect-objects`, `--expect-bytes`) and refuses anything else before reading a byte. A community starting fresh does not need it.

## Upgrading from the ring1-* names

The first installations used `ring1-backup` for the three directories, `ring1-backup@` for Gallery's units and `ring1-apps@` for the others. The vaults keep their place under `root`; only the program, its settings and its state move.

1. In healthchecks.io, change each check's slug from `ring1-backup-…` to `nas-gallery-…` and from `ring1-apps-…` to `nas-apps-…`. A check keeps its history.
2. *Workstation*, with the new code:

   ```sh
   python3 -B admin-tools/nas-backup/deploy.py --site "$SITE" migrate code timers
   ssh "$NAS" systemctl --user daemon-reload
   ```

   `migrate` disables the old timers, stops (asking you to repeat it) while a run is still in progress, moves the directories, removes the old units and lists the timers that were enabled. Every other step refuses to run until it has. It also marks an existing Nextcloud vault as enrolled, since Nextcloud is now discovered.
3. *NAS:* enable the listed timers under their new names, as in step 7, and start `nas-apps@pull.service` once to see the first run go through.
