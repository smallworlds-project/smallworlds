# Ring 1 encrypted NAS pull

This installation uses the existing encrypted Gallery seed on nas-server. It uses no ZFS snapshots. Data flows directly from Datalix to the NAS. Only the installer requires the workstation and Operator Network. The NAS user manager has lingering enabled.

| Local time on NAS | Unit instance | Work |
|---|---|---|
| Daily 04:00 | pull | List live Gallery plus the current and previous Gallery PostgreSQL prefixes. Verify each new copy. |
| Sunday 14:00 | sample | Read a random 1% of all catalogued versions locally. |
| First day of month 08:00 | full | Read all catalogued versions locally. |

All operations serialize using one local file lock. A missed persistent timer runs when the user manager resumes. The NAS must have the pool mounted and sufficient space. Checks use a private Unix socket for rclone's local decrypted view. There is no network listener. The monthly and weekly jobs do not load S3 credentials or query S3.

The second timer family runs Nextcloud, Keycloak, Velero and enrolled optional apps in sequence at 05:00 daily, Sunday 15:00 and the first day of the month at 09:00 respectively. The daily pull also checks for Forgejo and Stalwart. A separate hourly timer checks Stalwart at minute 20. These times use the NAS timezone. Each app has a separate catalog. A failed app run returns a failed service result after trying the remaining apps. One global lock serializes storage access. Operations can queue behind a long verification. Inspect both timer families.

## Ring 1 coverage

See [recovery decisions and optional applications](OPTIONAL-APPS.md) for Headscale, Join, Bulwark and automatic discovery and recovery of Forgejo and Stalwart.

| Service | NAS input | Restore dependency |
|---|---|---|
| Gallery | Live object bucket and both database archive generations | Current PostgreSQL 18, original object keys, matching server image |
| Nextcloud | Live Nextcloud object bucket, PVC config, custom apps, themes, root and data, plus the Nextcloud prefix in the shared PostgreSQL bucket | Matching PostgreSQL 16, configuration, file objects, app image and identity integration |
| Keycloak | Dedicated keycloak-db archive with WAL | Matching database image, realm configuration, signing material and client secrets |
| Velero | Cluster backup archives under backups/ | Trusted rebuild environment, compatible CRDs, deployment manifests, distinct application data restores |

The NAS pulls Gallery media and Nextcloud file objects directly from their operational buckets. The optional Forgejo profile also reads its live object bucket. The Ring 1 overlay suspends only the Nextcloud file mirror. Keep the PVC configuration job and PostgreSQL backups enabled. Both still use Datalix. Never delete the entire Nextcloud backup bucket.

### Nextcloud file recovery

New manifests use the live bucket name followed by the original object key. Preserve every key when restoring into an empty isolated bucket. Restore the matching database and configuration before starting Nextcloud. Filenames, owners and folder structure depend on PostgreSQL. Verify the recovery with WebDAV and access checks. A daily pull captures changes visible at the time of the scan. Separate file and database schedules cannot guarantee a common point during concurrent writes.

During the transition, the first direct pull re-reads live files and moves the previous catalog entries for `nextcloud-backup/current/` and `nextcloud-backup/versions/` into NAS history. The report's `removed` count includes those retired names. Earlier manifests retain their original paths. Use the earlier manifest ID with `recover.py --app nextcloud` to retrieve a file under those names. No source deletion occurs. To resume the old mirror, revert its Ring 1 suspension and check the next run. The NAS continues to read the live bucket independently.

The duplicated REPLACE_ME_IN_PATCH prefix, the reproducible html application tree and Nextcloud operational logs are excluded. The latter are excluded only in the PVC data directory. Retain the verified offline application images. The current Ring 1 deployment uses the shared postgres-backups bucket for both Gallery and Nextcloud. Empty tenant-specific buckets are not recovery sources.

Velero covers Kubernetes resources outside kube-system and can include sensitive Secrets. It does not supply these SQLite volumes or replace any file or database backup. In a disaster, first recover the NAS key and independent operator access, then rebuild the cluster from the pinned release, restore selected configuration, identity and network services, then application databases and matching objects. Start with writes and outgoing integrations disabled. Verify user access and content before reopening services.

### Remaining local state

Two separate Headscale PVCs in headscale and member-network each hold db.sqlite with WAL plus noise_private.key. Preserve each identity with its own database. Join stores disposable invitations in /data/invitations.db. Reissue invitations after a loss. The NAS has no direct route to these volumes. The sqlite_snapshot.py helper is for a read-only mount at /source, with private temporary storage in /dev/shm. It uses SQLite online backup, checks integrity, and emits a sensitive archive on stdout. Run only through a protected stream, never the main pod logging channel. A fixture verifies that committed WAL transactions are included and uncommitted changes are absent. This helper alone does not schedule or protect the live volumes. Require a verified independent recovery route to the NAS before relying on VPN-dependent automation.

Prometheus history, Loki logs and Alertmanager silences are not included. Retain separate exports if required for audit or incident history. Redis, model caches, Jitsi and Euro-Office are rebuilt. Documents belong to Nextcloud. Keep the offline release bundle, GitOps configuration, decryption key, credential recovery material, DNS and operator access outside this failure domain. No canary or member pod archive is enrolled. Recheck deployments, PVCs, databases and buckets whenever an app is enabled. For Forgejo cover repos, attachments, LFS and PostgreSQL. For Stalwart verify both message bodies and metadata. Add Bulwark state if enabled. None of those three workloads were present on Ring 1 at inventory time.

## Site settings

Everything that differs between installations is in one JSON file, kept in the community's private overlay (Ring 1: `nas-backup/site.json` in its overlay). The commands below use `$SITE` for that file and `$NAS` for its `deploy.nas_host`. [site.example.json](site.example.json) shows every field:

| Field | Meaning |
|---|---|
| `endpoint` | The S3 endpoint the cluster's object storage uses, `https://host[:port]` |
| `bucket_prefix` | The cluster's `bucketPrefix` from `default/smallworlds-object-storage`, without the trailing `-`. Empty for none |
| `dataset`, `root` | The ZFS dataset holding the vaults and its mount point. Its pool is the part before the first `/` |
| `quota_bytes` | The dataset quota. Every run checks that it is still exactly this |
| `limits` | Optional. Overrides any of the review limits and reserves in `siteconfig.py`: `max_media_removals` (500), `max_media_replacements` (1000), `max_pull_bytes` (75 GB), `pool_reserve_bytes` (500 GB), `quota_reserve_bytes` (20 GB), `read_bytes_per_second` (8 MiB/s) |
| `deploy` | Workstation only, never installed on the NAS: `nas_host` (the SSH destination), `kubeconfig` (read by `storage` to fetch the credential) and `seed_key` (the recovery key that `key` installs) |

`deploy.py --site "$SITE" site` installs the file without its `deploy` block as `~/.config/ring1-backup/site.json`. It is not secret, but nobody else may be able to write it, because it decides what is read and where it is written. `storage` refuses a cluster whose endpoint or bucket prefix differs from the file. Every run validates the file and fails if it is missing, so a broken file shows up as a failed run, and the heartbeat still reports it.

## Inspect from the workstation

```sh
ssh "$NAS" 'systemctl --user list-timers "ring1*" --all --no-pager
journalctl --user -u ring1-baseline -u "ring1-backup@*" -u "ring1-apps@*" --no-pager -n 20 -o cat
tail -n 10 ~/.local/state/ring1-backup/runs.jsonl
zfs list -o name,used,avail,quota'
```

The transient baseline job reads the existing 125,402 seed objects, authenticates them through rclone crypt and computes SHA-256 and content tags. A baseline manifest is a local reference, not proof of the original source. On the first pull, matching sizes and single-part MD5 or 5 MiB multipart tags allow reuse. For a different multipart layout, a conditional HEAD obtains the first part length. Reuse requires the NAS SHA-256 to match the seed and the recomputed multipart tag to match S3. Unmatched objects are downloaded using conditional reads in chunks up to 4 MiB. A broken body is retried up to four times at the same offset before the run fails. A listing is compared by size, timestamp and ETag on subsequent pulls. The first run may take hours. The service state can show "activating" while waiting on another scan. Check the per-run JSON record for completion.

## Object history and verification

- The seed keeps its original paths. A new or changed file goes into the encrypted view under `versions/<UTC timestamp>/<bucket>/<key>`. The client uses S3 ListObjectsV2 and GetObject with If-Match, accepts only the selected app’s allowlisted source prefixes, and throttles payloads to approximately 8 MiB/s total.
- Each download is hashed during streaming. After closing the encrypted file the service decrypts it and compares SHA-256 before publishing. Failed runs leave the previous manifest intact and can leave unreferenced revisions consuming space.
- Each dated encrypted manifest contains a full current map and historical references. HMAC protects the compressed JSON with a key derived from the encryption secret. It detects corruption, but a person controlling the NAS account can also access the key. There is no independent signing authority or immutable storage.
- An absent source key is retired in the new manifest. No automatic pruning or cloud writes occur. Review disk usage regularly. Database generations accumulate. Review large changes before raising limits. A pull stops for more than 500 media removals, 1,000 media replacements, 75 GB of downloads or insufficient estimated headroom. It allows for 500 GB of remaining shared space and 20 GB inside the quota. These are preflight estimates, not reservations.
- These files alone do not prove database replay or consistency with the Gallery library. Validate WAL continuity, restore PostgreSQL to a matching time and test Gallery in isolation before retiring the Datalix media copy. Existing seed objects lack original S3 headers. Newly copied revisions include selected content headers and user metadata.

## Operator commands on nas-server

```sh
cd ~/.local/share/ring1-backup
venv/bin/python -B backup.py plan
systemctl --user start --no-block ring1-backup@pull.service
systemctl --user start --no-block ring1-backup@sample.service
systemctl --user start --no-block ring1-backup@full.service
```

Run only the desired command. A plan uses S3 listings and writes a local report. `baseline` adopts an encrypted Gallery copy made before this tool, as Ring 1 did. It takes the copy's object and byte counts and refuses anything else (Ring 1: `backup.py baseline --expect-objects 125402 --expect-bytes 357186316910`). If it failed before publication, inspect the logs and run it once more after resolving the error. Never rebaseline damaged data to silence failures. A community without such a copy skips it and starts Gallery empty with `init` (below). Local reports are under `~/.local/state/ring1-backup/`.

Gallery, Nextcloud, Keycloak and Velero are initialized by hand, Forgejo and Stalwart automatically through discovery. Each hand-initialized vault is initialized exactly once with `venv/bin/python -B backup.py init --app NAME` before its first pull; the first `init` also creates the vault directory on the dataset, and discovery refuses to run before it exists. Gallery's first pull then reads the whole library, so check `plan` and the pull limits in the site settings first. An empty initialization record is not a backup. Never reinitialize an existing catalog. To check a configured vault or run all additional pulls use

```sh
venv/bin/python -B backup.py plan --app nextcloud
venv/bin/python -B backup.py sample --app keycloak
systemctl --user start --no-block ring1-apps@pull.service
```

## Alerts

Every unit run ends with `heartbeat.py`, which reports the systemd result to one healthchecks.io check per unit instance. A failed, killed or timed-out run pings the check's `/fail` URL. A NAS that is off, asleep or offline sends nothing, and healthchecks.io alerts when a check is late. The ping body carries only the systemd result codes. Use the Operator's existing healthchecks.io account and its notification channel, the same one as the cluster heartbeat in the [alerting chapter](../../doc/alerting.md).

Create these checks in the project with **Cron** schedules in the NAS timezone. Each slug must match exactly; a ping to a missing check is lost.

| Check slug | Cron | Grace |
|---|---|---|
| `ring1-backup-pull` | `0 4 * * *` | 12 hours |
| `ring1-backup-sample` | `0 14 * * 0` | 1 day |
| `ring1-backup-full` | `0 8 1 * *` | 2 days |
| `ring1-apps-pull` | `0 5 * * *` | 12 hours |
| `ring1-apps-hourly` | `20 * * * *` | 12 hours |
| `ring1-apps-sample` | `0 15 * * 0` | 1 day |
| `ring1-apps-full` | `0 9 1 * *` | 2 days |

A run can wait for the shared lock behind a long verification, so grace covers queueing as well as transfer time. Compare the grace periods with the longest durations in `runs.jsonl` after the first monthly check. The hourly Stalwart grace is a compromise: a shorter grace raises false alerts while a full check holds the lock.

Install the ping URL once from the workstation. It is typed at a prompt, travels on stdin, and is refused if a different URL is already installed:

```sh
python3 -B admin-tools/nas-backup/deploy.py --site "$SITE" code timers heartbeat
ssh "$NAS" systemctl --user daemon-reload
```

Enter `https://hc-ping.com/<ping-key>` using the project's ping key from its settings. Without `~/.config/ring1-backup/heartbeat` the units still run and log "No heartbeat configured" to the journal. Test the path with `systemctl --user start --no-block ring1-apps@hourly.service` and confirm that the check turns green.

## Recover a single file

On the NAS use the manifest ID without the .json.gz.mac suffix. Add --app nextcloud, --app keycloak or --app velero to each recover.py command for the corresponding vault. Gallery remains the default. Names and the restored plaintext are private. Choose a protected destination outside the vault. Restoration verifies the checksum and refuses an existing output.

```sh
cd ~/.local/share/ring1-backup
venv/bin/python -B recover.py
venv/bin/python -B recover.py --manifest "$ID" --prefix "$PREFIX"
venv/bin/python -B recover.py --manifest "$ID" --object "$BUCKET_AND_KEY" --output "$DESTINATION"
```

## Installation scope

The NAS service account owns mode-0600 files `~/.config/ring1-backup/recovery.key` and `source.json` on its system disk. The latter holds a production credential with potentially broader permissions than the program uses. Keep an offline recovery key separate from the NAS. Prefer a scoped List/Get credential when available. Rotate both ends deliberately. The installer refuses to overwrite a different credential.

The NAS needs Python 3.11, boto3 in a private venv, rclone, systemd user services and ZFS tools. From the workstation, `python3 -B admin-tools/nas-backup/deploy.py --site "$SITE" site code timers` installs the site settings, program files and units. Run `systemctl --user daemon-reload` on the NAS afterwards. The separate key and storage arguments provision the seed recovery key and storage credential over trusted SSH. Unit activation is separate from installation. Tests use disposable encrypted fixtures via `python3 -B -m unittest` in this directory. The opt-in probe.py reads one small real object per prefix and tests encryption and verification in temporary storage.
