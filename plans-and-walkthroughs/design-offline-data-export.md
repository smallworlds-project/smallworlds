# Design: the data export (offline route, tool 2 of 3)

Status: **built** as `admin-tools/export-community-data.py`, 2026-12-02 (decisions in §8; §10 for what building it changed). Decision context: `docs/adr/0069`.
Tool 1 (the Offline Bundle) carries the software; this tool carries the
community: everything its members would miss on the offline cluster. Tool 3,
the offline install, ingests both. This document fixes what the export holds
and in which form, so that tool 3 can be designed against it.

## 1. What members would miss

| Kept | Where it lives today | Ring 1 (smallworlds.network) |
|---|---|---|
| Accounts, passkeys, groups | Keycloak's database | yes |
| Files, shares, calendars, contacts | Nextcloud's database **and** its bucket (objects are `urn:oid:<id>`, useless without the database), `config.php` on the html volume | yes |
| Photos, albums, faces, people | Gallery's database **and** its bucket (`immich`) | yes |
| Member devices on the Member Network | the member Headscale's volume (`db.sqlite`, server key) | yes |
| Operator devices on the Private Network | the operator Headscale's volume | yes |
| Pending invitations | `join`'s volume | yes |
| Git repositories, LFS | Forgejo's volume, bucket and database | no |
| Mail | Stalwart's database (blobs included) | no |
| Webmail settings | Bulwark's volume | no |

Not exported, on purpose: monitoring history (Prometheus, Loki), caches and
Redis, Gallery's model cache (the bundle carries the models), the history of
Recovery Points, Velero's backups, certificates (the offline cluster gets a
Cluster CA), Garage's own keys (the offline Garage makes new ones). Jitsi,
Excalidraw, Euro-Office and the dashboard keep no state.

## 2. Read the live cluster, not the Recovery Points

The export talks to the running cluster with the Operator's kubeconfig, like
the Update Desk, rather than copying `postgres-backups` and the backup buckets.

- **One path for both storage modes.** Ring 1 keeps its Recovery Points at an
  external provider, an in-house community on `garage-backup`. The live
  cluster offers the same interfaces either way: `kubectl exec` into a
  database, a bucket named with its endpoint and key in `garage-secret`.
- **A fresh, consistent state** rather than last night's: databases and
  buckets taken in the same quiet period (§4), not up to a day apart.
- **The Recovery Points stay what they are**, the disaster path of
  `doc/storage-and-backup.md` §7. A move is not a disaster, and the export
  does not depend on the backup chain being healthy.

## 3. What is exported, found by discovery

The export finds data by asking the cluster, not from a list of
applications, so a new application is covered without changing the tool.
An explicit list names what is left out, each entry with its reason.

| Kind | Found by | Exported as |
|---|---|---|
| Databases | every CNPG `Cluster` | `pg_dump -Fc` of each database, plus `pg_dumpall --globals-only`, run in the primary through `kubectl exec`; the PostgreSQL major and image go into the manifest |
| Buckets | each tenant's `garage-secret` (bucket, endpoint, region, key) | `rclone sync` to the export, read directly from an external provider, or from in-house Garage through a port-forward |
| Volumes | every PVC except CNPG's, Garage's, monitoring's and the left-out list | a `tar` stream from a helper pod that mounts the claim read-only, through `kubectl exec` |
| Secrets | an allow-list (below) | one YAML file, encrypted with `age` and a passphrase |
| Manifest | — | `manifest.json`: domain, base and overlay commits, Applications, images, PostgreSQL majors, sizes, checksums, the quiet period |

**Secrets travel only where restored data needs them:**

- `keycloak/keycloak-admin-creds`: the master admin's password lives in
  Keycloak's database.
- each tenant's `keycloak-secret`: the OIDC client secret lives in Keycloak's
  database too. `bases/keycloak-client-job` reads it from Keycloak when a
  tenant has none, so either way the restored database and the tenant must
  agree.
- each CNPG `<cluster>-app`: Nextcloud's `config.php` on the restored volume
  carries the database password (the restore drill restores these Secrets for
  that reason).

Everything else is generated fresh by the offline cluster.

## 4. Consistency: a bulk pass, then a short quiet period

A bucket and its database must come from the same moment, or Nextcloud lists
files whose objects are missing. The export therefore runs in two passes:

1. **Bulk, while members keep working:** `rclone sync` of every bucket and the
   volumes. This is most of the bytes and most of the time.
2. **Quiet period:** automatic sync paused for the affected Applications,
   Nextcloud in maintenance mode, writers scaled to zero (Gallery, Keycloak,
   Forgejo, Stalwart, Headscale, `join`), as `admin-tools/restore-drill.sh`
   does. Then the incremental second sync, the database dumps and the secrets.
3. **Resume:** the same in reverse. The quiet period is printed beforehand and
   recorded in the manifest.

`--no-quiesce` makes a trial export without interruption, marked
*inconsistent* in the manifest. Tool 3 refuses to restore such an export
without being told to.

## 5. Format

```text
smallworlds-export-<domain>-<date>/
├── manifest.json
├── databases/<namespace>-<cluster>/{<database>.dump, globals.sql}
├── buckets/<namespace>-<bucket>/…        objects as rclone wrote them
├── volumes/<namespace>-<claim>.tar
├── secrets.yaml.age
└── SHA256SUMS
```

Running it again into the same directory syncs only what changed, so a large
community can pre-copy over several days and finish with one short quiet
period.

## 6. What tool 3 must honour

These follow from the data and constrain the offline install:

- **The same domain.** A passkey is bound to the domain it was registered for
  (the WebAuthn relying party), and Nextcloud and Gallery store absolute URLs.
  Same domain: members sign in as before, once their devices trust the Cluster
  CA. A new domain would mean every member registers a new passkey.
- **The same PostgreSQL majors, application versions not older than the
  source.** Simplest: make the bundle from the commit the export recorded
  (`make-offline-bundle.py --ref <base commit from the manifest>`).
- **Order.** Keycloak's database and admin secret before any tenant's client
  job runs. Each tenant's data and secrets in place before its application
  first starts: an application that starts empty initialises a new instance
  (Nextcloud installs itself; Gallery asks for an admin).
- **Nextcloud:** html volume owned by 33:33, `data` without "other" rights,
  then maintenance mode off (`doc/storage-and-backup.md` §7.3).
- **Member Network:** the restored Headscale keeps devices registered, but its
  default relay map comes from Tailscale; offline it needs its own (ADR 0069).

## 7. Size, time, security

- `--plan` measures first (bucket sizes, volume sizes, database sizes), checks
  free space at `--out` and prints the expected quiet period. Ring 1's sizes are
  not known yet.
- The export is the whole community, so it is as sensitive as the cluster
  itself. Secrets are encrypted with `age`. The rest is plain, because
  encrypting hundreds of gigabytes of photos takes long and makes a resumable
  sync impossible. The tool warns when `--out` is not on an encrypted device
  (`lsblk` finds no `crypt` above it).

## 8. Decisions (Operator, 2026-12-02)

1. **Databases are exported logically** (`pg_dump`), not as barman base
   backups with WAL. Physical copies would use the drilled disaster path, but
   they tie the export to barman's layout, `serverName`s and an object store.
   Logical dumps are small, inspectable and independent of the storage mode.
   The cost: this restore is not drilled yet, so tool 3's drill must prove it,
   including Gallery's VectorChord indexes and Keycloak.
2. **A short quiet period is acceptable**, with members told beforehand
   (§4). `--no-quiesce` remains for trial exports.
3. **Only the secrets are encrypted** (`age`, passphrase), and the tool warns
   when the export is not on an encrypted device.
4. **The offline network keeps the domain**, so passkeys and stored links keep
   working.

## 9. To prove before relying on it

- Whether CNPG adopts a `<cluster>-app` Secret that exists before the cluster
  is created, or replaces it.
- Whether the restored Keycloak keeps every member's passkey usable behind
  the Cluster CA (the relying party is the domain, not the certificate, so it
  should).
- A full round trip on a disposable cluster: export, offline install, sign in
  as a member, see files and photos.

## 10. What building it changed

- **The networks the Operator uses keep running.** The Private Gateway lives in
  `headscale`, so stopping that namespace's writers would cut the tool's own
  `kubectl` off in the middle of the quiet period. Both Headscales and every
  gateway stay up, and their volumes are copied live (the manifest marks them
  `taken_live`).
- **Roles are dumped without passwords** (`pg_dumpall --globals-only
  --no-role-passwords`), so no hash leaves the cluster unencrypted.
- **A killed run is recoverable**: the quiet period's state is on disk before
  anything stops, a new export refuses to start while it is there, and
  `--resume-apps` undoes it and removes leftover helper pods. Proven with
  `kill -9` on a K3s v1.36.5 test cluster with CNPG 1.30: the dump restored all
  5000 rows, the volume kept owner 33, a bucket behind an in-cluster endpoint
  mirrored through a port-forward (including a deletion on re-run), and the
  secrets decrypted to exactly the three expected.
- **Not yet run against Ring 1.** Its sizes, and the length of its quiet
  period, are the next thing `--plan` tells.
