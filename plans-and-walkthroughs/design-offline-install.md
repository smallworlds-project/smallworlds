# Design: the offline install (offline route, tool 3 of 3)

Status: **built** as `admin-tools/offline_install.py` (`smallworlds-offline-install`) and the two USB sticks, 2026-12-03 (decisions in §7). Decision context: `docs/adr/0069`.
Inputs: the Offline Bundle (tool 1, `admin-tools/make-offline-bundle.py`) and,
optionally, a data export (tool 2, `design-offline-data-export.md`). Output: a
community on a Cluster Node without internet access that its members use as
before, at the same domain, and that keeps working.

## 1. Principles

- **One install path.** The offline install drives the existing pieces
  (`bootstrap-local-node.sh`, `prepare-community-repo.sh`, the overlay
  generators) with a bundle as their source, as the Setup Wizard drives them
  with answers. It does not become a third copy of the bootstrap contract
  that the cloud-init template and the local bootstrap already share.
- **Argo CD deploys everything**, from the Offline Repository, as on every
  other cluster (ADR 0069). The tool only prepares what Argo CD reads and
  restores data where Argo CD cannot.
- **Resumable stages with markers** (`>>> step:<id>`, `sw_result`,
  `sw_guidance`, `admin-tools/lib/ask.sh`), like the other installers, so the
  Setup Wizard can drive it later.

## 2. Where it runs

On the Cluster Node itself, as root, with the bundle and the export on a disk
attached to it: `sudo ./smallworlds-offline-install --bundle <dir> [--export <dir>]`.
The online route installs over SSH from the Operator's computer. Offline that
buys nothing: the files are on the node anyway, and 12 GB of images and the
community's data need not cross the network twice. `bootstrap-local-node.sh`
already supports the target `localhost`.

## 3. Stages

### 3.1 Preflight

Refuses before changing anything when:

- `SHA256SUMS` of the bundle or the export does not verify;
- the export's base commit differs from the bundle's (`offline-base`), or a
  PostgreSQL major differs (databases are restored logically, but only into
  the major they came from);
- operating-system tools are missing (`git`, `python3`, `tar`, `zstd`,
  `nftables`, `k3s-selinux` where SELinux enforces). The bundle does not carry
  OS packages;
- there is no second disk for `BACKUP_DIR`. In-house Garage is the only object
  storage offline, and the bootstrap already refuses a co-located backup disk;
- there is too little free space for images (~10 GB once imported, about
  twice that unpacked) plus the export.

It also fixes or reports:

- **No default route**: K3s refuses to start without one, even with nothing
  to route to. The tool adds a placeholder route to the LAN interface.
- **Time**: it reports whether the node synchronises with a time source on the
  LAN. All in-cluster parties share the node's clock, so tokens between
  applications are unaffected. Members' devices should be within minutes of
  it.

### 3.2 The Cluster CA

A root CA (ten years) and an issuing CA (two years), made with `openssl` on
first run. **The root key stays on the node**, readable by root only
(`/var/lib/smallworlds-offline/ca/`), so renewing the issuing CA needs nothing
from the Operator (decision §7). The issuing CA goes into cert-manager as the
Secret behind a CA `ClusterIssuer` named `letsencrypt-prod`. The self-signed
mode already uses that name, so no Ingress changes. Certificates are valid for
a year and renew themselves: renewal needs no network.

**The root is name-constrained to the community's domain** (X.509
`nameConstraints`, permitted DNS subtree `<domain>`). Members install it on
their own devices, so a leaked key could otherwise forge a certificate for any
website they visit. With the constraint, the worst a compromised node can do
is impersonate the community's own names, which it serves anyway. Current
browsers and operating systems honour name constraints on installed roots.
The drill checks the ones members use.

### 3.3 The Offline Repository

Written on the node as a bare repository (`/var/lib/smallworlds-offline/repo.git`):

1. **The base**: `git clone` from `git/smallworlds.bundle`, at `offline-base`,
   into `base/`.
2. **The overlay**: `prepare-community-repo.sh` runs non-interactively with
   in-house Garage, the domain and the applications from the export's manifest
   (or answers, without an export), and the bundle's commit as version. It
   needs the network only for `gh repo create`, `git ls-remote` and
   `git push`, which an offline mode skips.
3. **A new generator, `generate_offline_patches.py`**, the same kind as the
   storage and Member Network generators (marker blocks, `--check`):
   - rewrites every reference to GitHub into a path in the same repository
     (`https://github.com/stephan271/smallworlds.git/<p>?ref=<c>` becomes
     `base/<p>`, and the same for `raw.githubusercontent.com` files);
   - patches every Application to read the Offline Repository: base paths get
     the `base/` prefix, and Applications that name a chart repository read the
     chart from `charts/<chart>-<version>/<chart>` with their Helm values kept;
   - places the charts, remote files and embedded schemas as tool 1's render
     check does. That code moves from `make-offline-bundle.py` into
     `admin-tools/lib/offline.py`, so both tools use it;
   - adds the Cluster CA trust (§3.6), the Headscale relay patch (§3.7) and,
     with an export, the restore gates (§3.5).
4. A commit, pushed into the bare repository; the root Application names it by
   SHA, as today.

**Built** (2026-12-02): `admin-tools/generate_offline_repository.py`, stdlib
only. `prepare-community-repo.sh` is driven through its stored answers, because
non-interactive it takes each question's default, and its defaults come from
there (`lib/ask.sh`). The Applications' sources come from the bundle's
`applications.json`, written online by tool 1. From the full bundle with Ring
1's selection (Nextcloud, Gallery, Jitsi, Euro-Office), 9 Applications read
their overlay directory and 17 the git server, and the root plus all 20
deployed Applications rendered with no network.

The VM drill corrected it twice. **The commit left the tenants' charts out**:
the base's `.gitignore` lists `charts/` (kustomize's download cache online),
so `git add` skipped every chart placed under `base/`. The working tree
rendered, but Argo CD reads the commit, and Keycloak and Velero tried to
pull. The generator now commits with `--force`, and `--check` renders a fresh
clone of the commit. **Headscale stops without Tailscale's relay map**, which
it fetches at start. The generator's offline edits (`OFFLINE_EDITS`, each one
must match exactly) switch both Headscales to their embedded relay.

### 3.4 Bootstrap

`bootstrap-local-node.sh` gains a bundle source: `SMALLWORLDS_BUNDLE=<dir>`
takes the K3s binary, air-gap archive, installer and Argo CD manifest from the
bundle instead of downloading them. It verifies them against the same pins,
and the installer runs with `INSTALL_K3S_SKIP_DOWNLOAD=true`. The bootstrap
contract is unchanged otherwise. A fourth issuer mode, `cluster-ca`, joins
DNS-01, HTTP-01 and self-signed, and there is no DDNS. Two steps are new,
between K3s and Argo CD:

- **Images**: each archive from `images.tsv` is imported with
  `ctr images import --platform linux/<arch>` (the bundle's `architecture`,
  amd64 or arm64), named by its digest and pinned
  (ADR 0069), so Argo CD's first sync finds every image. Roughly five minutes.
- **The git server**: a manifest in K3s's own manifests directory starts one
  pod that serves the bare repository from a host path, before Argo CD exists.
  The root Application points at its in-cluster address. **It runs `git daemon`
  in Argo CD's own image** (which carries git; the bundle needs nothing new),
  serving `git://`. Proven 2026-12-02 with Argo CD v3.5.4 from the bundle: an
  Application at a SHA and one at `HEAD` both synced and went Healthy. Plain
  HTTP would not do: Argo CD resolves revisions with go-git, which speaks only
  smart HTTP.

**Built** (2026-12-02): `SMALLWORLDS_BUNDLE`, `OFFLINE_REPOSITORY` and
`CLUSTER_CA_DIR` in `bootstrap-local-node.sh`, and `smallworlds-offline-install`
(`admin-tools/offline_install.py`), which runs preflight, Cluster CA, repository,
Cluster Secrets, bootstrap, verify and handover. Building it, and the VM drill, changed six
things:

- **K3s's own images go through `ctr` too.** From K3s's airgap archive in
  `agent/images`, K3s logged "Imported" for Traefik while one of its five
  layers was missing, the same failure as Collabora's. `ctr` reads the
  `.tar.zst` directly. After the import, `ctr images check` must report every
  image complete. A run that is repeated skips only complete images, so it
  repairs a damaged one.
- **No container may ask a registry.** Argo CD's manifest sets
  `imagePullPolicy: Always` eight times, and Kubernetes defaults a `latest`
  tag to `Always`, even with a digest after it. Kubelet then asks the
  registry at every start and fails although the image is there. A
  `MutatingAdmissionPolicy` (GA in Kubernetes 1.36) sets `IfNotPresent` on
  every container and init container of every Pod. Argo CD compares
  workloads, not Pods, so it sees no drift.
- **The pinned files arrive through the same check.** In bundle mode the
  installer and the Argo CD manifest are read from `file://` URLs by the same
  `fetch_verified`. K3s and its airgap archive are checked against the
  release's `sha256sum-<arch>.txt`, as the K3s installer does online; both
  lines must be in it, since `sha256sum -c` checks only the lines it is given.
- **No default route.** `ip route get` fails, and under `pipefail` that ended
  the bootstrap silently before its fallback. The drill found it.
- **Every community name must resolve in the cluster.** The CoreDNS override
  lists the application names. Online, `deploy`, `ops`, `vpn` and `network`
  come from public DNS. Offline nothing answered, and the Private Gateway
  could not reach Headscale. A bundle install lists them too, at the node.
- **An image named only in a Secret.** The barman-cloud plugin injects a
  sidecar into every CNPG pod, and names its image only in a Secret, in
  base64. The bundle left it out, and Keycloak's database could not start.
  `make-offline-bundle.py` now reads `*IMAGE*` keys of ConfigMaps and Secrets.

The tool and the bootstrap script come from the checkout the tool runs from;
the base and overlay come from the bundle. The preflight requires both to pin
the same K3s and Argo CD.

### 3.5 Restoring the export: gates instead of ordering scripts

Data must be in place before an application first starts: Nextcloud installs
itself into an empty database, Gallery asks for a new admin, and a tenant's
OIDC client job reads its secret from Keycloak.

**Each data-bearing workload gets a gate**: a volume from a ConfigMap
`restore-complete` that does not exist yet. Kubernetes keeps such a pod in
`ContainerCreating` until the ConfigMap appears. Argo CD applies everything
else meanwhile, including the CNPG clusters and Garage buckets the restore
needs, and waits for the gated application's health. The tool restores and
then creates the ConfigMap, and the pod starts on restored data. The gate
needs no code and no RBAC, and survives a restart of the tool.

Keycloak (wave 0) is gated too, so its restore comes first by itself: tenants'
client jobs wait for a ready Keycloak, and the wave-1 applications wait for
Keycloak's health. Per application:

| Step | How |
|---|---|
| Secrets | `keycloak-admin-creds` and each tenant's `keycloak-secret`, decrypted with the export's passphrase, applied as soon as their namespace exists. A tenant's client job then only reconciles redirect URIs against the restored Keycloak |
| Database | once its CNPG cluster is healthy: `pg_restore` into the primary through `kubectl exec`, globals first |
| Buckets | an `rclone` pod (image from the bundle) mounting the export by host path, writing to the tenant's bucket with the key from its `garage-secret` |
| Volumes | a helper pod mounting the claim and the export, unpacking the tar. Nextcloud's html volume is then set to 33:33, with no "other" rights on `data` (`doc/storage-and-backup.md` §7.3) |
| Fix-ups | Nextcloud: `config.php` gets the new database password and host (the CNPG Secret is new), then maintenance off and `occ maintenance:data-fingerprint`. Gallery: none known. Headscale: none (key and devices are on the volume) |
| Release | `kubectl create configmap restore-complete` in the namespace |

Without an export the gates are left out, and the community starts empty.

**Built** (2026-12-03): `admin-tools/offline_restore.py`, run by the installer
with `--export`, or later with `--restore-only`. Two changes from the plan:

- **A declared volume holds nothing; a mounted one does.** The drill disproved
  the assumption: a Pod naming a missing ConfigMap in `volumes` but mounting it
  nowhere starts at once. The gate is therefore not a patch in the Offline
  Repository but a `MutatingAdmissionPolicy` (`smallworlds-restore-gate`,
  `failurePolicy: Fail`), written to K3s's manifests before K3s starts, that
  adds the volume **and mounts it** (`/run/smallworlds/restore-complete`) into
  every container and init container of Pods a ReplicaSet or StatefulSet owns
  in the restored namespaces. CNPG's instance Pods, Jobs and the restore's own
  Pods are not touched. When every namespace is released the policy is
  deleted; the ConfigMaps stay, harmless.
- **Fix-ups**: only Nextcloud's `config.php` password (the host is the same
  Service name). The 33:33 ownership comes with the tar (`--numeric-owner`).
  `occ maintenance:data-fingerprint` is not run: the restored community is new
  to every client anyway.

`pg_restore` runs as the superuser with `--clean --if-exists`, keeping the
dump's owners: the roles are the same, and Gallery's vector extensions need a
superuser. `roles.sql` runs first with errors allowed (the roles CNPG made
exist). Keycloak's administrator passwords live in its database, so the
installer takes them from the export before the bootstrap writes the Cluster
Secrets. Progress per namespace is kept in
`/var/lib/smallworlds-offline/restore/<ns>.json`; a rerun continues, an
export with another `SHA256SUMS` starts over.

CronJobs are not gated (their Pods belong to Jobs, like Garage's and CNPG's
init Jobs, which must run). Nextcloud's runs every five minutes, so each
round suspends the CronJobs of a namespace not yet released, stops their
running Jobs, and resumes at the release only those it suspended. Argo CD
leaves `suspend` alone (checked: the Application stays Synced), because no
manifest sets it.

`--restore-only` restores into a running community: the gate is applied, the
namespaces' workload Pods are deleted until none runs ungated, and after the
restore every other application with a `keycloak-secret` in the export gets
it back and is restarted (the restored Keycloak holds the exported client
secrets). An application the exported community did not run has no client in
the restored Keycloak; the tool names it, and deleting its `keycloak-secret`
and syncing it registers it again.

### 3.6 Trusting the Cluster CA inside the cluster

Nine applications call Keycloak by its public name from inside the cluster
(Bulwark, Forgejo, Gallery, Jitsi's OIDC adapter, `join`, the Member Network
reconciler, Nextcloud, Stalwart, Grafana). OIDC discovery fails on an
untrusted certificate. `generate_offline_patches.py` renders the overlay and
patches **every container of every workload**:

- the CA certificate from a ConfigMap, mounted over
  `/etc/ssl/certs/ca-certificates.crt` (the system bundle on Debian and
  Alpine; offline no other CA is reachable anyway);
- `SSL_CERT_FILE` (Go, OpenSSL, Python), `NODE_EXTRA_CA_CERTS` (Node),
  `REQUESTS_CA_BUNDLE` and `CURL_CA_BUNDLE` pointing at it.

Known exceptions, each to be proven by the drill: Nextcloud's HTTP client uses
its own bundle (`occ security:certificates:import`), and Stalwart is Rust and
may compile its roots in.

**Built** (2026-12-02), differently: not patches in the Offline Repository but
a `MutatingAdmissionPolicy` the bootstrap writes beside the pull policy
(`cluster_trust_policy`), mounting `/var/lib/smallworlds-offline/trust` from
the node. It reaches every Pod, including those CNPG, the Prometheus operator
and Helm hooks create, needs no rendering on the node, and leaves what Argo CD
compares untouched. A ConfigMap would have had to be copied into every
namespace, and ClusterTrustBundle is not served by K3s 1.36. `DENO_CERT` was
added for Jitsi's OIDC adapter, which is Deno and keeps its own store.

The VM drill, from the Pods themselves against `identity.familie.test`:
Nextcloud's HTTP client failed (cURL error 60) until its OIDC job imported the
root, then 200; Gallery (Node), Jitsi's adapter (Deno), Python, curl,
Euro-Office calling Nextcloud and Go (helm) 200, while the same Go request
from `kube-system`, which the policy leaves out, failed with "unknown
authority". CNPG accepted mutated instance Pods (clusters healthy, no restart
loop). `join` is not among the callers: it reaches Keycloak in the cluster
over HTTP, and its NetworkPolicy rightly refuses the public name. Stalwart and
Bulwark are not in Ring 1's selection and remain unproven.

The drill also showed that Nextcloud cannot install `user_oidc` and the office
connector offline (`occ app:install` asks the app store), and that nothing
yet put the bundle's `extras/` (those apps, Gallery's models) into the
cluster. Sign-in to Nextcloud needs both; §3.9 does it.

### 3.7 What else changes offline

- **Member Network: off.** It keeps member applications off the public
  internet; an offline cluster has no public internet. On the LAN, members
  reach the applications directly. The exported member Headscale is then
  restored only if the Member Network is switched on later.
- **The operator Headscale** stays (it is part of the base). Its relay map URL
  (`controlplane.tailscale.com`) is replaced by its embedded relay. Operators
  on the LAN use the LAN-only routers (`docs/adr/0066`).
- **No offsite leg, no push alerts**: `backup-replicator` has no destination,
  and ntfy/healthchecks.io are unreachable. The Recovery Points on
  `garage-backup` work as before; the Operator Board shows alerts.

### 3.8 Verify and hand over

Every Application healthy. From inside a pod, OIDC discovery against Keycloak
over the Cluster CA succeeds. With an export, each restored application
answers for a restored user. The handover (`sw_result`) gives:

- the hosts line, or the record for the router's DNS;
- the root certificate (`smallworlds-root-ca.crt`), with how to trust it on
  Linux, macOS, Windows, iOS and Android;
- where the root key lives (on the node, root-only) and that the root is
  limited to the community's domain;
- the Keycloak admin.

### 3.9 What applications download while running

**Built** (2026-12-03). Two applications fetch software at run time: Nextcloud
its app-store apps (`user_oidc`, the office connector) and Gallery its
machine-learning models. The bundle carries both in `extras/`.

- **The installer** unpacks each app listed in `extras/nextcloud-apps/apps.tsv`
  into `/var/lib/smallworlds-offline/extras/nextcloud-apps/<app>/` and copies
  `extras/ml-cache` beside it, before the bootstrap, because the Pods mount
  both as host directories that must exist. Replaced whole when the bundle
  changed, skipped when it did not; readable by all, writable by root only.
- **The generator** adds a block to the base's `tenants/nextcloud` and
  `tenants/immich` kustomizations (the latter so Gallery and Immich both get
  it): Nextcloud gains an init container, in the bundle's Nextcloud image, that
  copies each app missing from `custom_apps` and gives it to `www-data`, so a
  restored `custom_apps` keeps its own; Gallery's model cache, an `emptyDir`
  online, becomes the models' directory. The ML service writes optimized
  models next to the ones it loads, so it stays writable.
- **The base**: Nextcloud's OIDC job enables `user_oidc` after installing it.
  With the app already present, `app:install` says "already installed" (exit
  1, which the job ignores) and does not enable it; online the second
  `app:enable` says "already enabled" and exits 0.

The VM drill, from a Nextcloud with neither app, no imported root and no
provider: the init container added both apps, the job (this branch's) imported
the root, enabled both apps and set the provider, and Nextcloud's login
answered with a redirect to Keycloak's authorize endpoint, which it can only
build after fetching discovery over the Cluster CA. Gallery's ML service
answered a CLIP and a face request from the bundled models. Nextcloud's
integrity check passes for both apps.

An app updated by a new bundle is not copied over the one in `custom_apps`;
`--update` must replace it and run `occ upgrade` (§5).

Found on the way: the OIDC job runs without `set -e`, so a failing
`user_oidc:provider` leaves it Succeeded with no provider configured. The
bundle's job, which lacks the `app:enable`, did exactly that.

### 3.10 Two USB sticks

**Built** (2026-12-03) for a machine that has never been online, a laptop
included. `admin-tools/make-offline-stick.sh <mount> [--ref …] [--domain …
--apps …]` makes (or reuses) the bundle and copies it with two launchers
(`admin-tools/offline-stick/`) and a README. `sudo bash
<stick>/install-smallworlds` clones the installer from the bundle's own git
bundle into `/var/lib/smallworlds-offline/tool`, so stick and tool cannot
disagree. It runs the install with the stick's settings, adds the hosts line
to the machine's own `/etc/hosts`, and adds the Cluster CA to its system trust.
A laptop has one disk: without `--backup-dir` the launcher passes
`--backup-on-same-disk`, the bootstrap's explicit opt-in
(`ALLOW_SHARED_BACKUP_DISK=1`) to the two-disk rule, with a warning that the
Recovery Points then only guard against mistakes.

`admin-tools/make-data-stick.sh <mount> --kubeconfig …` runs the export
(`--plan` first, stopping if it does not fit) and puts `restore-smallworlds`
beside it, which runs the installed tool with `--restore-only`. The data stick
needs a Linux filesystem (Nextcloud's objects are named `urn:oid:<n>`, and
FAT/exFAT refuse `:`) and must be LUKS-encrypted unless the Operator says
`--allow-unencrypted`. The software stick takes exFAT: no file has such a
name, and the largest (Euro-Office) is 2.5 GB.

A real stick (a 16 GB "Flash Reader", FAT32, about 15 MB/s read) failed the
installer's checksum check: one byte in Grafana's 490 MB archive came back
wrong, on the laptop and again on the machine that wrote it. Three direct
reads of that block were right, so the cell was weak, not the copy.
Rewriting the file cured it. `make-offline-stick.sh` therefore reads
everything back with `O_DIRECT` before it calls the stick ready, rewrites
mismatches once, and refuses a stick that still returns different content.
The installer's own `SHA256SUMS` check stays: a stick can weaken after it was
written.

Size without user data: the bundle is 11 GB (images 9.2 GB, extras 0.8 GB,
bootstrap 0.26 GB, the rest small), so a 16 GB stick, or 32 GB to keep the
next bundle beside it. The machine needs Python 3.11, git, curl, openssl and
iproute from its own installation: the sticks carry no OS packages.

## 4. Members' devices

A device must trust the root certificate before anything works: browsers
refuse passkeys on a page with a certificate error. Desktop systems and iOS
apply an installed, trusted root to every app. **Android apps ignore
user-installed CAs unless the app opts in**: browsers work, but the Nextcloud
and Gallery apps must each be checked. This is the largest risk for members
who mostly use their phones.

Phones also cannot take a hosts line. The install therefore starts
`smallworlds-lan-dns` on the node: the machine's own dnsmasq, on the node's
address only, naming exactly the hosts line's names and forwarding the rest
(`--no-lan-dns` where the router's DNS does it). Devices are given the node
as their DNS server, by the router's DHCP or by hand. Not covered: a laptop
that is itself the Wi-Fi hotspot. NetworkManager's shared mode hands out
10.42.0.0/24, the pod network, and runs its own dnsmasq on that address.

## 5. Later: updating an offline community

A new bundle, made online, brought over. `--update` imports the new images,
writes the Offline Repository at the new commit, and lets Argo CD sync. The
pre-update backups (`bases/pre-update-backup`) work offline, because their
object store is the in-house `garage-backup`. Not part of the first version.

The drill shows what `--update` must handle. A sync operation that is still
retrying keeps the revision it started with, and Argo CD ignores newer commits
until it gives up. An operation stuck on a broken commit therefore keeps
reapplying it after the fix is published. `--update` must end such operations,
by setting `status.operationState.phase` to `Terminating`, and hard-refresh
the Applications, because a comparison error stays cached for the old commit.

## 6. Proven, assumed, unknown

| Status | What |
|---|---|
| **Proven** (2026-12-02) | K3s and pods run from sparse amd64 archives imported with `ctr`; Argo CD reads `git://` from an in-cluster `git daemon` (SHA and `HEAD`); every Application renders from the bundle without network; Gallery's models load without network; every Pod trusts the Cluster CA through one admission policy (Nextcloud through its own import); Nextcloud's apps and Gallery's models come from the bundle (Nextcloud's sign-in redirects to Keycloak, Gallery's ML answers); **the whole install on a VM with no route out** (Ring 1's selection: 21 Applications Synced and Healthy, CNPG, Garage, Keycloak and Headscale included; from a LAN device that trusts only the Cluster CA, every application answers with a verified certificate and Keycloak's OIDC discovery works) |
| **Proven** (2026-12-03) | **the two-stick route** on a VM with no route out: `install-smallworlds` with no options (one disk, `--backup-on-same-disk`), 23 minutes to 21 Applications Synced and Healthy; then `restore-smallworlds` of a 1.2 GB export (Keycloak, Gallery with its vector extensions, Nextcloud, join, Headscale) into the running community, 7 minutes. `seed.py check`: a passkey sign-in through the restored Keycloak lands on the same Gallery account; every photo's checksum, the largest original byte for byte, album and shared-space roles, every Nextcloud file, the share, the calendar entry and the contact read back unchanged. A mounted gate holds a Pod; a declared but unmounted one does not |
| **Unknown, drill decides** | Stalwart (Rust) and Bulwark trusting the root; Android apps; Forgejo and Stalwart data in an export (the drilled community ran neither) |
| **Assumed, not drilled** (2026-12-08) | **arm64** (`--arch arm64`): every image of the base publishes linux/arm64 and K3s publishes its arm64 files, but nothing has run on arm64 yet. Gallery's model cache is fetched by the bundling machine's own ML image and holds model files only (the graphs prepared for a CPU are removed), so it should load on arm64; Euro-Office and Jitsi's video bridge are the least used arm64 builds. A Raspberry Pi 5 kernel with 16K pages is not covered (`.scratch/offline-arm64/issues/01`) |

**The drill** is a disposable VM without a route out: bundle and export of a
seeded community, the offline install, then sign-in, files and photos checked
as a seeded member, e2e-style. It runs before the tool is called done.

## 7. Decisions (Operator, 2026-12-02)

1. **The Member Network is off offline.** Members on the LAN reach the
   applications directly; the exported member Headscale stays in the export.
2. **The tool runs on the node**, with bundle and export on a disk attached
   to it.
3. **The root key stays on the node**, root-only, so the issuing CA renews
   without the Operator. The root is name-constrained to the community's
   domain (§3.2), which keeps a leaked key from forging any other website.
