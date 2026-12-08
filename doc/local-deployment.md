[Handbook](README.md) › 3. Local machines and rented servers

# 3. Local machines and rented servers

SmallWorlds can run on an existing Linux machine instead of a Hetzner Cloud VM:
a laptop, mini-PC or home server in your LAN, the same machine made reachable
from the internet, or a server rented from any provider. The installer
(`smallworlds-init.sh`) asks for the deployment target as its first question;
choosing `local` swaps the Terraform/cloud-init provisioning for
`infrastructure/local/bootstrap-local-node.sh`, which performs the same K3s and
Argo CD bootstrap directly on the machine over SSH
([chapter 2](installation.md), §5, describes that shared contract).

Everything above the provisioning layer is identical: the same root
Application, the same sync waves, the same overlay. A change that works on
Hetzner works locally and vice versa.

Decisions: ADR 0003 (all deployment modes are first-class), 0032 (LAN-only does
not promise remote administration), 0055 (a rented server is the `local` target
with its own firewall), 0056 (DNS can be kept by hand).

## Requirements

- A systemd-based Linux distribution (Ubuntu, Debian, Fedora, openSUSE, ...).
  On SELinux-enforcing systems (Fedora/RHEL) the k3s installer pulls in
  `k3s-selinux` automatically.
- 16 GB RAM minimum for the full app suite; 32 GB recommended.
- 100 GB+ free disk space for the data directory (Garage S3, Immich library,
  databases).
- **A second physical disk for `BACKUP_DIR`** — unless object storage is
  external (`docs/adr/0053`), in which case backups go to the S3 provider, no
  backup directory is asked for and one disk is enough. Otherwise every
  Recovery Point lives there
  (`docs/adr/0048`), and the bootstrap refuses to continue when `DATA_DIR` and
  `BACKUP_DIR` resolve to the same block device — a co-located backup disk is
  indistinguishable from a correctly separated one until the day it is needed.
  Either mount the second disk at `/var/lib/smallworlds-backup`, or point
  `BACKUP_DIR` at a directory on it (the installer asks for both paths).
- Git on the machine running the installer, and an overlay repository that
  already has its first commit: the node is pinned to one exact overlay
  revision, which the installer resolves with `git ls-remote` before touching
  anything.
- No firewall of the machine's own that cuts the pod network off. If an
  nftables or iptables input chain drops by default and admits nothing from
  `cni0`/`flannel.1` (or `10.42.0.0/16`), the bootstrap names the chain and
  stops before installing anything: pods reach the Kubernetes API on the
  machine's own address, so otherwise the node reports Ready while nothing in
  the cluster starts. Add `iifname { "cni0", "flannel.1" } accept` to that chain
  and to the file that loads it at boot. `SW_SKIP_FIREWALL_CHECK=1` skips the
  check. This is separate from `HOST_FIREWALL`, which only adds the bootstrap's
  own table and cannot open what another table drops.
- `curl`, `sha256sum` and outbound HTTPS on the machine itself. The bootstrap
  downloads the K3s installer and the Argo CD manifest named in
  `infrastructure/bootstrap-pins.env` and stops, with nothing installed, if
  either does not match its pinned checksum (`docs/adr/0057`).
- SSH access from the machine running the installer, with root login or a
  sudo-capable user (`ssh -t` is used, so an interactive sudo password prompt
  works). Use the literal target `localhost` to install on the machine you are
  running the installer on.
- No k3s already installed — the bootstrap refuses to adopt an existing
  cluster. Remove one first with
  `sudo infrastructure/local/bootstrap-local-node.sh --uninstall`.
- **firewalld must be disabled** (or configured per the
  [k3s requirements](https://docs.k3s.io/installation/requirements)) — k3s pod
  and service traffic is silently dropped otherwise. The bootstrap warns but
  does not change your firewall. With ufw, allow 80/tcp, 443/tcp, 6443/tcp and
  10000/udp (Jitsi).

## What differs from a Hetzner deployment

A local deployment makes **two independent choices** in the wizard, which used
to be one:

- **Certificates** — Let's Encrypt (the default) or self-signed. Issuance uses a
  DNS-01 challenge, a TXT record written into Hetzner DNS, so it needs no
  inbound connectivity and no public A record: a LAN-only cluster gets publicly
  trusted certificates. It needs a domain on Hetzner DNS and an API token.
- **Exposure** — LAN-only (the default) or internet-exposed, which adds public A
  records maintained by an in-cluster DDNS job. See "Internet exposure" below.

Self-signed is a throwaway-cluster option, not a LAN default, because it does
not merely warn: see "TLS" below.

| Concern | Hetzner | Local (LAN-only) | Local (internet-exposed) |
|---|---|---|---|
| Provisioning | Terraform (VM, firewall, volume, DNS) | `bootstrap-local-node.sh` over SSH | same |
| Public DNS | Hetzner DNS zone + A records (Terraform) | none — you provide LAN name resolution | Hetzner DNS zone + A records, maintained by an in-cluster DDNS CronJob |
| TLS | Let's Encrypt (DNS-01, Hetzner webhook) | Let's Encrypt (DNS-01) by default; self-signed `ClusterIssuer` if chosen | Let's Encrypt (DNS-01) |
| Persistent data | Hetzner network volume at `/mnt/smallworlds-data` | local directory (default `/var/lib/smallworlds-data`), symlinked to `/mnt/smallworlds-data` | same |
| Kubeconfig label | `production` / `dev` | `local` / `local-<ext>` (`~/.smallworlds/kubeconfigs/local.yaml`) | same |
| Mail (Stalwart) | fully functional (public IP, PTR, port 25) | deploys, but external delivery does not work behind NAT; no DNS automation | mail DNS records automated, but delivery from home connections is unreliable (see below) |
| Golden image | optional fast-boot snapshot | n/a | n/a |

The manifests are (nearly) untouched by the target choice:
`persistent-storage.yaml` hard-codes `hostPath: /mnt/smallworlds-data/...`,
which the bootstrap satisfies via a symlink to the chosen data directory, and
its PersistentVolumes' `kubernetes.io/hostname` node affinity lists both
possible node names (`cc-pilot-node-01` and `smallworlds-local-node`, since
`098aa6e` — with only the Hetzner name, Immich could never schedule locally).
The self-signed issuer is published under the name `letsencrypt-prod`, so the
`cluster-issuer` annotations on all Ingresses work unchanged (the same trick
the staging pipeline uses).

## A rented server (VPS) — `docs/adr/0055`

A VPS from any provider that gives you a Linux machine, a public address and
SSH is installed through this same target. In the wizard it is the choice
"A server you rent elsewhere"; in the terminal it is `local`, answering yes to
internet exposure and yes to the host firewall.

**You do, by hand:**

1. Order the server with Debian or Ubuntu and your SSH key. Check that
   `nft` is installed (`apt install nftables`); the bootstrap stops without it.
2. Sort out DNS, one of two ways (`docs/adr/0056`):
   - **By hand, no Hetzner account:** create one wildcard A record,
     `*.<domain>`, pointing at the server, at whatever DNS provider you use.
     Certificates are then proven over HTTP. The installer checks the record
     before it touches the machine.
   - **Managed:** point the domain's nameservers at Hetzner DNS and create an
     API token there. The installer then creates every record, including mail
     records. No Hetzner server is involved.
3. If you selected mail: set the reverse DNS (PTR) of the server's address to
   `mail.<domain>` in the provider's panel.
4. For external object storage (`docs/adr/0053`): rent the storage and create a
   key.

**The installer does:** k3s and Argo CD, Let's Encrypt certificates, every
application and the firewall — and, with managed DNS, the records (the same
in-cluster job as for a home connection; on a fixed address it simply never
changes them).

With DNS by hand, two things stay yours: the mail records if you selected
Stalwart (they are not created; see `doc/mail.md`), and the `admin.<domain>`
record that `setup-vpn.sh` asks for, which must be explicit because the
wildcard would otherwise answer for it. The choice is not available for a
LAN-only machine, which cannot answer the HTTP proof.

**The firewall.** `HOST_FIREWALL` makes the bootstrap write
`/etc/smallworlds/firewall.nft` and a `smallworlds-firewall.service` that loads
it at boot. Inbound traffic on the public interface is dropped except SSH (on
whatever port your `sshd` uses, plus 22), 80, 443, 6443, and 25/465/993 with
Stalwart (only 25 with the Member Network on, docs/adr/0066), 10000/udp with
Jitsi, and 41642/udp with the Member Network (members' devices reach the
Member Gateway there directly). It filters before NAT, so NodePorts are
closed too. Before closing your first SSH session after the install, open a
second one to confirm you can still get in. `--uninstall` removes it.

**After the install, the order of the remaining steps matters** — join the
server to the tailnet, join your own computer, verify access, close the ports,
and only then invite members, because the Invitation Desk is an operator page
and needs the tailnet once those are private. `doc/install-contabo-datalix.md`
steps 7 to 14 walk through all of it, with the commands; they apply to any
rented server, not only that provider's.

**Closing SSH and the Kubernetes API.** Both stay open to the internet after
an install, because nothing else reaches the machine yet. Once the node and
your own device are on the tailnet (`admin-tools/setup-vpn.sh`, which handles a
rented server too and offers to install the Tailscale client on it):

```bash
ssh root@admin.<domain> smallworlds-firewall close    # over the tailnet
ssh root@admin.<domain> smallworlds-firewall status
```

`setup-vpn.sh` reaches the server with the login the installer used, so a user
with passwordless sudo works as well as root, and it prints these commands for
that login. For a sudo user the close command is
`ssh <user>@admin.<domain> sudo --preserve-env=SSH_CONNECTION smallworlds-firewall close`:
sudo otherwise hides where the session came from, and the tool refuses.

`close` refuses unless the machine is on the tailnet *and* the session calling
it arrived over the tailnet — that session is the proof the way in survives.
`--force` skips the check. Tailnet traffic arrives on its own interface and is
never filtered, so SSH and `kubectl` (with the kubeconfig naming
`admin.<domain>`) keep working. `smallworlds-firewall open` reverses it; after
a lockout, run that from the provider's web console. Re-running the installer
keeps whichever state you chose.

**Disks.** With external object storage one disk is enough. If Photos runs
Immich (not Gallery, `docs/adr/0054`), `LIBRARY_DIR` can put the photo library
alone on a second, larger disk; the bootstrap links it into the data directory
and refuses to touch a library that already exists there.

Rebuilding the node is a reinstall in the provider's panel followed by a
re-run of the installer — there is no `SMALLWORLDS_REPLACE_NODE` here.

## LAN name resolution (LAN-only mode)

In LAN-only mode nothing manages DNS. Two layers are involved:

1. **In-cluster**: handled automatically. The bootstrap writes the
   `coredns-custom` ConfigMap so pods resolve the app hostnames to the node's
   LAN IP (required for OIDC token exchanges against Keycloak).
2. **Your devices**: the installer prints — and saves to
   `~/.smallworlds/hosts-local.txt` — a ready-made hosts line mapping every
   app hostname to the server's LAN IP. Add it to your router's local DNS, a
   Pi-hole, or the `/etc/hosts` of each device.

Because resolution is purely local, the domain does not need to be registered
with any registrar — but using a domain you own avoids clashes with public DNS
if a device leaves the LAN.

Note: the laptop's LAN IP is baked into the kubeconfig, the CoreDNS override
and your hosts entries — give the machine a static IP / DHCP reservation in
your router.

## TLS (LAN-only mode)

The wizard defaults to Let's Encrypt even here, and that default matters:
**self-signed certificates break single sign-on outright.** Every app validates
Keycloak's certificate against its own trust store with no override and no
insecure switch, so OIDC discovery fails and no app can complete a login —
Immich reports only `Error in OAuth discovery: TypeError: fetch failed`, which
names neither TLS nor Keycloak. Nextcloud and Jitsi hit the same wall, and
members cannot even register a passkey: browsers refuse WebAuthn on a page
with a certificate error, so no invitation can be completed. Devices that pin a
certificate (the pod archive, `doc/pod-archive.md`) must additionally be
re-pinned at every renewal, on every member's hardware.

DNS-01 removes the reason to accept any of that: the challenge is a TXT record
in Hetzner DNS, so a cluster with no public address and no port forwards still
gets publicly trusted certificates. Choose self-signed only for a cluster you
intend to throw away, and expect to exercise nothing that depends on SSO.

With real certificates, `FULL_OIDC=1` e2e runs work against a LAN cluster too —
the limitation is ephemeral staging's, not the LAN target's.

Converting an already-installed self-signed cluster to Let's Encrypt later is
straightforward, and does **not** require internet exposure — the two are
independent. Verified on a LAN cluster on 2026-08-17:

1. **Give cert-manager the DNS credential.** A self-signed install writes the
   `hetzner` secret in `cert-manager` with an *empty* token, so this is the step
   that is easy to miss — the issuer then goes Ready and every certificate sits
   pending with nothing saying why:

   ```bash
   kubectl create secret generic hetzner -n cert-manager \
     --from-literal=token='<hetzner-api-token>' --dry-run=client -o yaml \
     | kubectl apply -f -
   ```

2. **Patch the ClusterIssuer in place.** A merge patch that nulls `selfSigned`
   while adding `acme` is accepted — the "may not specify more than one issuer
   type" rejection only happens if both are present at once, so a single patch
   doing both is fine and no delete/re-create is needed:

   ```bash
   kubectl patch clusterissuer letsencrypt-prod --type merge -p '{"spec":{
     "selfSigned": null,
     "acme": {"server": "https://acme-v02.api.letsencrypt.org/directory",
              "email": "<admin-email>",
              "privateKeySecretRef": {"name": "letsencrypt-prod"},
              "solvers": [{"dns01": {"webhook": {
                 "groupName": "acme.hetzner.com", "solverName": "hetzner",
                 "config": {"tokenSecretKeyRef": {"name": "hetzner", "key": "token"}}}}}]}}}'
   ```

   Only if you also want the apps reachable from outside: deploy the DDNS pieces
   (the `ddns` namespace + `hetzner-dns-token` secret, and the `ddns.yaml`
   manifest the bootstrap generates when `MANAGE_DNS=true`).
3. Delete the TLS secrets **after** the issuer swap — the issuer keeps its name,
   so cert-manager will not re-issue existing self-signed certificates on its
   own. Filter on the issuer: a blanket sweep of `kubectl get certificate -A`
   also deletes `cert-manager-webhook-hetzner-ca` — the CA of the very webhook
   solving the challenges — and the `cnpg-system` barman mTLS pair.

   ```bash
   kubectl get certificate -A -o \
     jsonpath='{range .items[?(@.spec.issuerRef.name=="letsencrypt-prod")]}{.metadata.namespace}{" "}{.spec.secretName}{"\n"}{end}' \
     | while read -r ns sec; do kubectl delete secret -n "$ns" "$sec"; done
   ```

   Do one first as a canary and confirm `issuer=C=US, O=Let's Encrypt` before
   deleting the rest; each certificate is its own DNS-01 round trip.
4. `kubectl -n stalwart rollout restart deploy/stalwart-mail` **after** the
   new certificates are issued: Stalwart caches its OIDC discovery against
   Keycloak, and a cache poisoned by the self-signed era makes it 401 every
   bearer token (webmail login fails) until restarted.
5. If Stalwart is deployed: populate the mail-DNS token and re-push the mail
   records. An install that does no DNS at all blanks `HCLOUD_TOKEN` in the
   `stalwart-dns-secrets` secret, so the Stalwart init job silently skipped
   pushing the mail domain's MX/SPF/DKIM/DMARC records. Copy the token from
   the `hetzner` secret created in step 1 and re-sync the stalwart app so the
   init job (a sync hook) runs again:

   ```bash
   kubectl -n stalwart patch secret stalwart-dns-secrets --type=json -p="[
     {\"op\":\"replace\",\"path\":\"/data/HCLOUD_TOKEN\",
      \"value\":\"$(kubectl -n cert-manager get secret hetzner -o jsonpath='{.data.token}')\"}]"
   kubectl -n argocd patch application stalwart --type merge \
     -p '{"operation":{"sync":{"prune":false}}}'
   ```

   Verify with `dig MX <mail-domain>` (and `TXT`/`_dmarc`/`_domainkey`
   lookups) once the `stalwart-init` job completes.

## Internet exposure

Answering **yes** to the wizard's "Expose the apps on the internet?" question
turns the LAN deployment into a publicly reachable one. Prerequisites:

- **A real public IPv4, not CGNAT.** Check: the WAN IP in your router's status
  page must equal what `curl -4 ifconfig.me` reports. Behind CGNAT inbound
  connections are impossible and this mode cannot work (a VPS relay would be
  needed instead).
- **A registered domain** with its nameservers pointed at Hetzner DNS
  (`helium.ns.hetzner.de`, `oxygen.ns.hetzner.com`, `hydrogen.ns.hetzner.com`)
  — same as a Hetzner deployment.
- **A Hetzner API token**, used exclusively for DNS record management (no VM
  is created; the DNS zone is free).
- **Router port forwards** to the server: `80/tcp`, `443/tcp` (HTTP/HTTPS) and
  `10000/udp` (Jitsi media). Nothing else — keep 6443 and SSH LAN-only.
  With the Member Network on, members' devices reach the Member Gateway
  through a Tailscale relay here, more slowly: the gateway announces the
  node's own address, which behind a router is a LAN address, so forwarding
  `41642/udp` does not help.

What the installer then does differently:

1. Ensures the DNS zone exists in Hetzner DNS (same code path as the Hetzner
   target).
2. (Certificates are not part of this choice — `ACME_EMAIL` is set by the
   certificate question instead, and DNS-01 issues them whether or not the
   cluster is exposed.)
3. Deploys a **DDNS CronJob** (namespace `ddns`, written by the bootstrap as a
   k3s auto-apply manifest, token via the `hetzner-dns-token` secret): every
   5 minutes it compares the zone's A records against the connection's current
   public IP and upserts them at TTL 300. The records are the apex, the names
   every cluster has (`identity`, `dashboard`, `monitoring`, `deploy`, `vpn`)
   and one per application you selected — the same set Terraform creates on
   the `hetzner` target, and no others. This both creates the records on
   first run and keeps them correct when your home IP changes. Check it with
   `kubectl -n ddns get jobs` / `kubectl -n ddns logs -l job-name=<name>`.

   The job never deletes a record. If you remove an application later, or
   installed before 2026-10-11 (when the job still kept a record for every
   application there is), delete the leftover A records by hand — after
   running the installer again, or the old job puts them back within five
   minutes.

Expected timeline after install: DNS records appear on the CronJob's first
run (≤5 min), Let's Encrypt certificates a few minutes after that; expect
browser certificate warnings until issuance completes.

Caveats:

- **Hairpin NAT**: some routers cannot reach their own public IP from inside
  the LAN. If apps work from mobile data but not from home Wi-Fi, add the
  hosts line from `~/.smallworlds/hosts-local.txt` to your router DNS /
  Pi-hole / device `/etc/hosts` (LAN clients then talk to the laptop
  directly).
- **Mail**: Stalwart's DNS automation now runs (MX/SPF/DKIM/DMARC), but real
  mail delivery from a residential connection remains unreliable — ISPs block
  outbound port 25, the home IP has no PTR record and sits on blocklists.
  Use an outbound SMTP relay, or keep mail on a cloud deployment.
- **Security**: the same internet-facing surface as a Hetzner deployment
  (Traefik + the apps behind Keycloak), so keep the pinned overlay up to date.
  Only forward the three ports listed above; the k8s API and SSH must stay
  LAN-only.

## Lifecycle

```bash
# Install / reinstall (from the machine running the installer)
./smallworlds-init.sh                # choose target "local"

# Uninstall k3s but keep all user data (on the server)
sudo bash infrastructure/local/bootstrap-local-node.sh --uninstall

# Full wipe including user data
sudo bash infrastructure/local/bootstrap-local-node.sh --uninstall --purge-data
```

A "rebuild preserving data" is therefore: `--uninstall`, then re-run the
installer — cluster state (`<data-dir>/k3s`) and app data survive in the data
directory. The Hetzner-specific admin tools (`destroy-cluster.sh`,
`prepare-fresh-rebuild.sh`, `build-golden-image.sh`, `test-pr-locally.sh`) do
not apply to local deployments.

### Rolling out an overlay change

The root Application on a `local` machine names one exact overlay commit, so a
push to the overlay (or a merged Renovate PR) deploys nothing until the root pin
is moved. [Chapter 13](operations.md), §2, has the commands.

## Smoke tests

The shallow e2e suite works against a local deployment once the machine
running the tests has the hosts entries in place:

```bash
cd e2e-tests
DOMAIN=<your-domain> npx playwright test   # shallow (OIDC redirect) checks
```

## Without internet

A community can be installed and kept running on a network with no internet
access (`docs/adr/0069`). Three tools do it: the **Offline Bundle** and the data
export are made while online, the offline install runs without and restores
the export, at install time or later. Two USB sticks carry them to a machine
that has never been online (below).

`admin-tools/make-offline-bundle.py` stores every file an install downloads,
for every Application of one base commit and one architecture (`--arch`:
`amd64`, the default, or `arm64`; photos are Gallery, the office suite is
Euro-Office): the base as a `git bundle`, K3s and the Argo CD
manifest checked against the Bootstrap Pins, every Helm chart and every file a
kustomization names by URL, each with where it is used, one archive per image,
Nextcloud's app-store apps and Gallery's models.

```bash
./admin-tools/make-offline-bundle.py --out <usb disk>/smallworlds-offline --ref <verified commit or tag>
./admin-tools/make-offline-bundle.py --list-only            # what it would take
./admin-tools/make-offline-bundle.py --out <dir> --ref <commit> --arch arm64   # for an arm64 machine
```

About 12 GB. Running it again into the same directory fetches only what is
missing. Before it finishes, it renders every Application from the bundle
alone in a network namespace without network, and fails if one still needs the
internet. It copies no Cluster Secrets and no Recovery Points.

No git hosting, chart repository or registry is needed offline:

- **Charts** sit beside each kustomization (`charts/<name>-<version>/<name>`),
  where kustomize finds them without pulling, so Argo CD renders exactly as it
  does online.
- **Git**: the offline install writes one Offline Repository on the node (the
  GitOps Overlay with its remote references rewritten to paths, beside the base
  tree), served to Argo CD by one pod K3s starts itself.
- **Images**: each archive keeps the image's index or manifest list byte for
  byte with only the image for the bundle's architecture inside, so pinned
  digests stay valid. The offline install imports them with
  `ctr images import --platform linux/<arch>`,
  tags the digest reference, pins them, and requires `ctr images check` to call
  every one complete. **Do not use K3s's `agent/images` directory**: it logged
  success for Collabora's image while dropping its 499 MB layer, and did the
  same to a Traefik layer in K3s's own airgap archive. It also imports
  everything again on every start, and unpins an image whose archive is gone.
  A `MutatingAdmissionPolicy` makes every container `IfNotPresent`, because a
  pull policy of `Always` (Argo CD's own, or the default for a `latest` tag)
  asks the registry at every start.
- **Models**: Gallery's ML image fetched them itself while the bundle was made
  (Hugging Face, and RapidOCR's addresses for text recognition); with them in
  its `/cache`, it starts with no network.
- **What applications download while running** (`extras/`): the offline
  install unpacks Nextcloud's apps and copies Gallery's models to
  `/var/lib/smallworlds-offline/extras` before K3s starts. The Offline
  Repository gives Nextcloud an init container that copies each missing app
  into `custom_apps` (its OIDC job's `app:install` then says "already
  installed" and `app:enable` takes over), and turns Gallery's model cache,
  an `emptyDir` online, into the directory with the models.

**Architectures.** A bundle holds one: its `architecture` file says `amd64` or
`arm64` (a bundle without it is amd64), and one directory never holds both, so
an arm64 bundle needs its own `--out`. The installer and the bootstrap refuse
a machine of another architecture before anything is installed. Gallery's
models are fetched by the bundling machine's own ML image whatever `--arch`
is: the cache keeps the model files only, which are the same everywhere. An
image pinned by one platform's manifest instead of its index has no arm64
instance and stops an arm64 bundle (Stalwart's was, until 2026-12-08); pin the
index digest. arm64 is not drilled yet (`design-offline-install.md` §6).

Pitfalls found on the way: K3s refuses to start without a default route, even
with nothing to route to; and a stale registry login in `~/.docker/config.json`
turns public pulls into "denied", so the tool pulls without stored logins.

`admin-tools/export-community-data.py` takes the community's data from the
running cluster (design: `plans-and-walkthroughs/design-offline-data-export.md`):

```bash
./admin-tools/export-community-data.py --kubeconfig <file> --out <disk>/export --plan   # sizes, free space
./admin-tools/export-community-data.py --kubeconfig <file> --out <disk>/export
```

It finds the data by asking the cluster: every CNPG database (`pg_dump`, roles
without passwords), every application bucket named by a `garage-secret`
(Recovery Points left out; the in-house Garage through a port-forward), every
application volume (a read-only helper pod streams a tar), and the few Secrets
restored data needs, encrypted with `age`. The buckets are copied first while
members work. Then a **quiet period** pauses automatic sync, suspends CronJobs
and stops the writers, while the buckets are synced again and the databases,
volumes and secrets are taken. The Private Gateway and both Headscales keep
running, because the Operator may be reaching the cluster through them. If
the tool dies in the quiet period, `--resume-apps` starts everything again
from the state it saved in the export directory. It warns when the export is
not on an encrypted disk, and prints the base commit to make the bundle from.

`smallworlds-offline-install` installs the community on the node itself, as
root, with the bundle on a disk attached to it (design:
`plans-and-walkthroughs/design-offline-install.md`):

```bash
git clone -b offline-base /media/bundle/git/smallworlds.bundle smallworlds
sudo smallworlds/smallworlds-offline-install --bundle /media/bundle --domain example.org \
    --apps nextcloud,immich,jitsi,euro-office --backup-dir /mnt/disk2/smallworlds-backup
```

It checks the bundle's `SHA256SUMS` and makes the **Cluster CA**: a root valid
for ten years that may only vouch for names under the domain (X.509 name
constraints, no IP addresses), and an issuing CA valid for two years. The root
key stays on the node, in `/var/lib/smallworlds-offline/ca`, readable by root
only. It writes the Offline Repository and generates the Cluster Secrets once,
in `secrets.env` beside it. Then it runs `bootstrap-local-node.sh` in bundle
mode, waits until every Application is Synced and Healthy, and prints the hosts
line, where the credentials are and the root certificate members install
(`smallworlds-ca.crt`). Every step can be run again: finished steps are kept
or skipped. A machine without a default route gets a placeholder one, because
K3s will not start without it. The Member Network is off offline.

**Names on the LAN.** Phones have no hosts file to edit, so the node answers
for the community's names itself: `smallworlds-lan-dns`, a systemd service
running the machine's own `dnsmasq` (NetworkManager and libvirt depend on it,
so most desktops have it; the bundle carries no OS packages). It listens on
the node's address only, port 53, beside systemd-resolved, libvirt's and a
hotspot's dnsmasq. It names exactly the hosts line's names, not the whole
domain, and passes every other question on to the machine's own resolver, so
a device using it still has the internet whenever the machine does. The
installer asks it once for `identity.<domain>` before it says so;
`/etc/smallworlds/lan-dns.conf` is rewritten on every run (a new address
included). Devices get the node's address as their DNS server, from the
router's DHCP (a FRITZ!Box calls it "Local DNS server") or in each device's
Wi-Fi settings; Android's Private DNS must be off or automatic. Without
`dnsmasq` the install goes on and says so; `--no-lan-dns` removes the service
where the router's DNS names the community instead. A firewalld or ufw in
front lets the node's own check through (loopback) but not phones: the
installer says which ports to open.

**Members' devices and invitations.** Before a member opens an invitation,
their device must be on the LAN, find the names (above, or the hosts line),
and trust `smallworlds-ca.crt`: browsers refuse a passkey on a page with a
certificate error. iOS needs the installed profile switched on under
Settings → General → About → Certificate Trust Settings; on Android a
user-installed CA reaches browsers, not necessarily the Nextcloud and Gallery
apps (`design-offline-install.md` §4). The Invitation Desk needs no tailnet offline: its
LAN router (`join-desk-ingress.yaml`) admits the private ranges, so the
Operator opens `https://join.<domain>/desk` on the node or another LAN
device and signs in as `operator` (`credentials.txt`). An invitation goes
over as a QR code or printed card; the member should create the passkey on
the device itself (or a security key), because a passkey made with a phone
for another device goes through a relay on the internet. Members restored
from an export keep their accounts and passkeys and need no invitation.

**Pods trust the Cluster CA.** Applications call each other by their public
names (OIDC discovery and token exchange, Euro-Office's callbacks to
Nextcloud), and no image trusts the Cluster CA. The bootstrap writes
`/var/lib/smallworlds-offline/trust` (the root, and the node's system bundle
with the root appended) before K3s starts, and a second
`MutatingAdmissionPolicy` mounts it into every container of every Pod outside
`kube-system`: over `/etc/ssl/certs/ca-certificates.crt`, and named by
`SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`
and `DENO_CERT`. Go, Python, Node, Deno, curl and PHP's curl verify with it.
Nextcloud's own HTTP client reads only its own bundle, so its OIDC job imports
the root (`occ security:certificates:import`) when the file is mounted. Java
(Keycloak) is not covered and calls no other application. Stalwart, built in
Rust, is not proven yet.

**Restoring an export.** `--export <dir>` restores it during the install;
`--restore-only --export <dir>` restores it into a community this machine
already runs, without the bundle (the install keeps what it needs in
`/var/lib/smallworlds-offline/install.json` and `tools/age`). The export must
be of the same domain, and taken with a quiet period unless
`--accept-inconsistent`. `age` decrypts the secrets (a passphrase, or
`--age-identity`). Keycloak is restored first, so members keep their accounts
and passkeys; the Keycloak administrator passwords become the exported ones
(also in `secrets.env` and K3s's `smallworlds-secrets.yaml`).

A third `MutatingAdmissionPolicy`, the **restore gate**
(`offline_restore.py`), holds the restored applications: every Pod a
ReplicaSet or StatefulSet owns in those namespaces mounts the ConfigMap
`restore-complete`, which does not exist yet, so it waits in
`ContainerCreating`. A volume that is declared but not mounted does not hold
a Pod; it must be mounted. CNPG's instance Pods, Jobs and the helper Pods run.
Per namespace, the restore then puts back the OIDC client secret, each
database (`pg_restore --clean --if-exists` as the superuser, keeping owners,
because extensions need one), each bucket (an `rclone` Pod), each volume (a
helper Pod unpacks the tar with numeric owners; Nextcloud's `config.php` gets
the new database password), and finally creates `restore-complete`. When every
namespace is released, the gate is removed. In `--restore-only`, the running
Pods are deleted first and come back gated, applications without data in the
export get the exported client secret and are restarted, and one the export's
Keycloak has no client for is named, with how to register it again. The gate
leaves Jobs alone (Garage's and CNPG's init Jobs must run), so the restore
suspends the held namespaces' CronJobs until their release; Argo CD leaves
`suspend` alone, because no manifest sets it. Progress
is kept in `/var/lib/smallworlds-offline/restore/`; a rerun continues, and
another export starts over.

**USB sticks.** For a machine (a laptop will do) that should get the
community from a stick by one command:

```bash
./admin-tools/make-offline-stick.sh /run/media/$USER/STICK --ref <verified commit> \
    --domain example.org --apps nextcloud,immich,jitsi,euro-office [--arch arm64]
./admin-tools/make-data-stick.sh /run/media/$USER/DATA --kubeconfig <file>     # later, or the same stick
```

On the machine: `sudo bash <stick>/install-smallworlds`, then
`sudo bash <data stick>/restore-smallworlds`. The software stick holds the
bundle (about 11 GB: a 16 GB stick, 32 GB to leave room for the next one) on
exFAT, ext4, btrfs or xfs. Before it says "ready", the script reads every file
back from the stick, past the page cache, rewrites once what comes back
different, and refuses a stick that still does: a 16 GB card reader once
returned one wrong byte in a 490 MB image, on two machines, while the copy had
reported nothing. Its launcher clones the installer from the bundle's
own git bundle into `/var/lib/smallworlds-offline/tool`, so stick and tool
always match. Without `--backup-dir` it passes `--backup-on-same-disk`, which
lets the bootstrap put the Recovery Points on the data's disk
(`ALLOW_SHARED_BACKUP_DISK=1`, refused otherwise). It then adds the hosts
line to the machine's `/etc/hosts` and the Cluster CA to its system trust.
A stick is for one architecture (`--arch`, default amd64; an arm64 bundle
is made in `~/smallworlds-offline-arm64`). The data stick is not: an export
restores on either. **On a Mac**, the machine is a Linux VM (UTM, VMware
Fusion): arm64 on Apple Silicon, amd64 on an Intel Mac. It needs bridged
networking (with NAT only the Mac reaches the community), a fixed address
(a DHCP reservation for the VM), 16 GB of memory, and the stick passed
through to the VM after ejecting it in Finder; an SD card goes through a
USB card reader, since the built-in slot is often not a USB device. The Mac
stays awake (`caffeinate -s`), and trusts `smallworlds-ca.crt` in the System
keychain like any other device.
The data stick must have a Linux filesystem, because Nextcloud's object names
contain `:`. It must be LUKS-encrypted unless `--allow-unencrypted`, since it
holds everybody's files in the clear. `make-data-stick.sh` measures first and
stops if the export does not fit. The machine needs Python 3.11, git, curl,
openssl and iproute from its own installation, and dnsmasq for the names on
the LAN; the sticks carry no OS packages.

Drilled on a VM with no route out (2026-12-03): `install-smallworlds` from
the stick with no options, 23 minutes to 21 Applications Synced and Healthy;
then `restore-smallworlds` with a 1.2 GB export, 7 minutes. A seeded member
then signed in to Gallery with her passkey, and every file, photo, album,
share, calendar entry and contact read back unchanged. The node used about
10 GB of memory and 38 GB of disk.
