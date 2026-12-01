[Handbook](README.md) › 2. Installation

# 2. Installation

How a community comes into existence: what the Operator is asked, what the two
setup scripts do with the answers, and what the node looks like when they are
done. The `local` target (LAN machines and rented servers) has its own chapter,
[chapter 3](local-deployment.md); this chapter covers what both targets share
and the `hetzner` target in full.

Decisions: ADR 0051 (setup wizard), 0053 (object storage), 0054 (Gallery),
0055 (rented server), 0056 (DNS by hand), 0057 (bootstrap pins), 0066 (Member
Network).

## 1. One install code path, two front ends

Two scripts do the whole install:

| Script | Does |
|---|---|
| `admin-tools/prepare-community-repo.sh` | Creates or updates the community's GitOps Overlay: one directory per component, the root `kustomization.yaml`, the generated patches, `renovate.json`. Commits and pushes it. |
| `smallworlds-init.sh` | Provisions or bootstraps the node, plants the cluster secrets, installs K3s and Argo CD, points Argo CD at the overlay and waits until every Application is Healthy. |

The **Setup Wizard** (`./smallworlds-setup`, `admin-tools/setup-wizard/`) is a
single-use local web page on `127.0.0.1` that collects the answers in five
panels (domain, email address, where the cluster runs, a Git token, the
applications), checks them against the real APIs, shows the plan and then runs
the two scripts. It never reimplements install logic: there is one install path,
and the terminal route stays fully supported.

Both scripts run headless with `SMALLWORLDS_NONINTERACTIVE=1` through the shared
`admin-tools/lib/ask.sh`:

- a value that is known (environment, cache) is taken;
- a missing required value exits **78** and prints `!!! missing:<VAR>`;
- progress is printed as `>>> step:<id>` markers;
- results (credentials, addresses, kubeconfig path, hosts line, steps left to
  the Operator such as a PTR record) are printed as `sw_result` markers;
- advice on failure is printed as `>>> guidance\t<heading>\t<detail>` markers,
  which the wizard renders as "What you can do now". A script that stops
  without advice falls back to per-stage advice in `runner.py`.

The wizard therefore never scrapes prose. Interactive use is unchanged, which
`admin-tools/test-noninteractive-install.sh` asserts over a pty. An install that
failed, stopped or finished can be started again from the same page (**Install
again**, **Change my answers**); both scripts are idempotent and pick up where
they got to.

Answers are cached between runs: `smallworlds-init.sh` in
`.smallworlds-cache.env` in the checkout, `prepare-community-repo.sh` in
`~/.config/smallworlds/community-setup.conf`. The wizard's
`runner.write_installer_cache()` carries every cached value forward, including
those it never asks for (such as the node size).

## 2. What an install needs and decides

**Before starting**, the Operator has:

- **A registered domain.** Neither the wizard nor the scripts register one. With
  DNS managed through Hetzner, its nameservers point at Hetzner DNS
  (`helium.ns.hetzner.de`, `oxygen.ns.hetzner.com`, `hydrogen.ns.hetzner.com`);
  the zone and its records are then created for free through the API. A LAN-only
  cluster with self-signed certificates needs no registered domain at all.
- **A Hetzner API token** with read and write access, for the `hetzner` target
  and for managed DNS. Everything else in the Hetzner project (DNS zone, SSH key,
  Primary IP) is created for you.
- **A Git account and a token.** The wizard creates the private overlay
  repository through the GitHub API; the terminal route uses `gh` or takes an
  empty repository's HTTPS URL (SSH URLs are not supported). Argo CD gets a
  read-only token for it.
- For the `local` target, a machine that meets [chapter 3](local-deployment.md)'s
  requirements; for an external S3 provider, a bucket key.

The overlay pins the newest release by default. On the terminal route, check
that the version you give `prepare-community-repo.sh` is the newest: a fresh
node's bootstrap and an older base can disagree, which shows up as every
certificate pending rather than as a clear error.

**The choices:**

| Choice | Options | Default | Where it lands |
|---|---|---|---|
| Target | `hetzner`, `local` (LAN, exposed LAN, rented server) | — | how the node is built |
| Domain and environment | `<domain>`, plus an extension such as `.dev` for a second cluster in the same zone | production | every hostname; generated domain patches |
| Applications | any of the optional applications | — | overlay directories, Applications, DNS records |
| Office editor | Collabora, Euro-Office, none | — | `office.<domain>`; selecting either selects Nextcloud |
| Photos | Immich (photos on the node's disk), Gallery (photos in S3) | Immich | the one resource line in the overlay's `immich/` directory |
| Object storage | in-house Garage (needs a second disk), external S3 provider | Garage | storage patches; `default/smallworlds-object-storage` |
| Member Network | off, on | off | `apps/member-network.yaml` and the member patches |
| Follow Policy | on the day, after two weeks, fixes now and the rest after two weeks, never | two weeks | the overlay's `renovate.json` rule `smallworlds:follow-policy` |
| Host firewall | off, on (machine directly on the internet) | off | nftables table on the node (`local` only) |
| DNS (exposed `local`) | managed through Hetzner DNS, one wildcard record kept by hand | managed | issuer solver, DDNS job |
| Alert delivery | an ntfy topic and a healthchecks.io ping URL | none | Secret `monitoring/smallworlds-notify` |

Some combinations are refused before anything is created: the Member Network
needs a server reachable from the internet, Gallery rather than Immich, and
Euro-Office or no Office editor (the Guest Paths of plain Immich and of
Collabora have not been recorded, [chapter 6](hardening.md)). DNS by hand is
not available for a LAN-only machine, which cannot answer an HTTP challenge.

The wizard's checks are the reason to use it: whether the registrar delegates
the domain to Hetzner DNS, whether each token works, whether the S3 provider
accepts the key, whether data and backup directories are on different physical
disks. Each of those otherwise fails minutes into an install.

## 3. The overlay that `prepare-community-repo.sh` writes

```
<overlay>/
  kustomization.yaml        root: the base root at ?ref=<version>, the selected
                            apps' Application manifests, and one patch per
                            Application routing it to this repository
  dashboard/  keycloak/  join/  headscale/  operator-board/
  <each selected application>/
      kustomization.yaml    the base tenant at ?ref=<version>, plus generated
                            patches (domain, storage, Member Network, Office)
  renovate.json             Follow Policy: PRs that bump the base tag
```

Each component's Application is patched to read `<overlay>/<component>/` from
the overlay repository instead of the base, which is what lets the overlay
patch it. Generated patches are fenced by marker comments and rewritten on
every run; the Operator's own patches below them are left alone. The generators
are:

| Generator | Writes |
|---|---|
| `generate_domain_patches.py` | every Ingress host, issuer URL, redirect URI and environment variable that names the domain |
| `generate_storage_patches.py` | the external-provider coordinates for consumers that cannot read a Secret (barman `ObjectStore`, Velero, Nextcloud) and removes the Garage Applications |
| `generate_member_network_patches.py` | the `members`-entrypoint routers, Guest Paths and join's `MEMBER_NETWORK_URL` |
| `reconcile_office_selection.py` | the Office Application and Nextcloud's connector |
| `lib/route_revision.py` | resets `targetRevision` of routed Applications to the overlay's own `HEAD` |

Re-running the script (or the wizard) is how any of these choices is changed
later. Each generator has a test (`test-generate-domain-patches.py`,
`test-object-storage.py`, `test-member-network-patches.py`).

## 4. What `smallworlds-init.sh` does

| Step (`>>> step:`) | `hetzner` | `local` |
|---|---|---|
| `dns-zone` | ensures the Hetzner DNS zone exists | with DNS by hand: checks the wildcard record points at the machine |
| `ssh-key` | registers the admin SSH key with Hetzner | — |
| `primary-ip` | finds or creates the Primary IP (§6) | — |
| `terraform-apply` | VM, volumes, firewall, DNS records, PTR | — |
| `node-ready` | waits for cloud-init to finish (§7) | — |
| `secrets` | copies the cluster secrets onto the node and reads them back | (part of the bootstrap) |
| `bootstrap` | — | runs `bootstrap-local-node.sh` on the machine over SSH |
| `kubeconfig` | waits for K3s and fetches the kubeconfig | fetches the kubeconfig |
| `argocd-converge` | watches every Application until Healthy, re-kicking failed syncs | same |

**Cluster secrets** are generated on the Operator's machine and written to the
node as a K3s auto-apply manifest
(`/var/lib/rancher/k3s/server/manifests/smallworlds-secrets.yaml`), never to
Git (ADR 0010): `keycloak-admin-creds` (the `admin` automation account and the
`operator` person), `grafana-admin-creds`, `repo-git-creds` (Argo CD's read
token for the overlay), `smallworlds-notify`, `smallworlds-object-storage` (with
an external provider), `garage-auth-secret`, `stalwart-dns-secrets`.

**The kubeconfig** is written to `~/.smallworlds/kubeconfigs/<label>.yaml`:
`production` or `dev` on Hetzner, `local` or `local-<ext>` on the local target
(`kubeconfig_path()` in `admin-tools/lib/cluster-env.sh`).

**The convergence watch** (`argocd-converge`) re-triggers an Application whose
sync ended `Failed` or `Error`, bounded at 40 minutes, and copies the
Application's own `syncOptions` into the operation; see
[chapter 4](gitops.md#6-argo-cd-behaviour-worth-knowing). Argo CD's password
wait is deliberately non-fatal: by then the cluster is up, so a slow Argo CD
gets an instruction rather than a failure.

## 5. The bootstrap contract

The cloud-init template (`infrastructure/cloud-init/k3s-node.yaml.tpl`, shared
by `infrastructure/terraform` and `infrastructure/terraform-staging`) and the
local bootstrap (`infrastructure/local/bootstrap-local-node.sh`) implement the
same contract. A change to one usually needs the same change in the other.

- **Pinned inputs** (ADR 0057). `infrastructure/bootstrap-pins.env` names the
  K3s version, the K3s install script and the Argo CD manifest, each with an
  immutable URL and a SHA-256. Every path verifies the downloads on the node and
  stops with nothing installed on a mismatch. The file is plain `KEY=value`
  because Terraform parses it with a regex; change version, URL and digest
  together. Never fetch `https://get.k3s.io` or a branch URL in a bootstrap
  path: a moving address under a fixed digest stopped every install from
  `v1.2.43` when upstream edited the script. `admin-tools/test-bootstrap-pins.sh`
  rejects one; `--online` re-checks the digests against upstream.
- **K3s** is installed with `--disable traefik` (Traefik comes from Argo CD).
  Its kube-router policy controller stays on, so NetworkPolicies are enforced.
- **Data layout.** Operational data under `/mnt/smallworlds-data`, Recovery
  Points under `/mnt/smallworlds-backup` (in-house storage only), K3s's data
  directory linked onto the data volume, and etcd on the machine's own disk at
  `/var/lib/smallworlds-etcd` ([chapter 9](storage-and-backup.md#1-physical-storage-foundation)).
- **The issuer** `letsencrypt-prod`: ACME with the Hetzner DNS-01 webhook, or
  HTTP-01 with DNS by hand, or a self-signed issuer under the same name for a
  throwaway cluster. Every Ingress names the issuer the same way in all three.
- **`coredns-custom`**: pods resolve the community's hostnames to the node (and
  member application hostnames to `traefik-members`), so OIDC calls from one pod
  to Keycloak never leave the node ([chapter 5](networking.md#5-dns)).
- **Argo CD** is applied from the pinned manifest, `server.insecure` is set in
  `argocd-cmd-params-cm` (not `argocd-cm`, which Argo CD ignores for this flag)
  so Traefik can serve the UI, and the root Application is written last.
- **The root Application** names the overlay repository. On `local` it names one
  exact overlay commit, resolved with `git ls-remote` before anything is
  touched; on Hetzner it follows the overlay's branch.

A pin change reaches new and rebuilt nodes only. Never lower the K3s pin below
what running clusters have.

## 6. The Hetzner target

**Placement.** The location is not a constant. `ensure_primary_ip()` asks the
Hetzner API which of `nbg1`, `fsn1` and `hel1` (all in the EU) can supply the
server type, creates the Primary IP `smallworlds-ip<env-slug>` there and passes
the location to Terraform as `var.location`. The scan runs once: a Primary IP is
datacenter-bound and is the community's public address, so once it exists it
*is* the answer. A location that has since sold out fails the placement check
before anything is created, rather than moving the cluster. Terraform re-checks
the same thing in a `precondition` on the server. An existing Primary IP created
by hand in the Console is adopted, not duplicated.

Two traps, both hit for real:

- The capacity scan is three-valued (`SW_CAPACITY_STATUS`: `ok`, `no-type`,
  `unknown`). Only a definite, answered "nowhere" blocks. A misspelled type and a
  failed lookup are reported as themselves.
- The Primary IP's location must be read through `location_of()`. Hetzner
  reports `location` on the Primary IP itself; the nested `datacenter` object is
  the older form and is not always sent.

**Server size.** `resolve_server_type()` takes, in order: `HETZNER_SERVER_TYPE`
in this run's environment, the size the running node actually is, the cached
value, `cx43`. An existing node wins because changing `server_type` is a resize,
and re-running the installer is not a request for one. `HETZNER_LOCATIONS="fsn1
nbg1"` restricts the scan.

**DNS records follow the application selection.** `var.apps` carries the
selection; `main.tf` creates A records for `local.core_subdomains` (`identity`,
`dashboard`, `monitoring`, `deploy`, `vpn`, `join`, `ops`), one per selected
application, `network` with the Member Network, and the apex on production
only. The PTR points at `mail.<domain>` only when Stalwart is selected. A
`terraform apply` without `var.apps` keeps every optional application's record.

**Volumes.** A 200 GB data volume and a 100 GB backup volume, both
`prevent_destroy`, mounted by their exact `/dev/disk/by-id/` paths
(`automount` off, because with two volumes "the first unmounted disk" is
ambiguous). Both survive a node rebuild; the Primary IP is not managed by
Terraform and survives too.

**Firewall.** An `hcloud_firewall` opens 80, 443, 22, 6443, 25 and
10000/udp; 465 and 993 unless the Member Network is on (members then reach them
through the Member Gateway); and 41642/udp with the Member Network. The host firewall of the `local`
target mirrors these rules; a port opened in one must be opened in the other.
`public_admin_ports = false` closes 22 and 6443 once the Private Network works
([chapter 13](operations.md#1-access)).

## 7. Waiting for a node

Port 22 answering does not mean the node is ready. `sshd` binds early in boot,
while cloud-init's `runcmd` still has to replace
`/var/lib/rancher/k3s/server` with a link onto the data volume, which deletes
anything written there before. That is how the cluster secrets were once
silently lost: copied too early, unchecked, the local copy removed, the stage
marked done. So:

- `wait_for_cloud_init()` is the real gate; the secrets are copied only after it
  and read back with `test -s` before the stage is marked done.
- Every wait goes through `sw_wait_for <seconds> <what> <command…>`: bounded,
  with a heartbeat, and `report_node_stuck()` for the advice. An unbounded silent
  loop is indistinguishable from a hang.
- Overrides: `SW_SSH_TIMEOUT`, `SW_CLOUD_INIT_TIMEOUT`, `SW_K3S_TIMEOUT`,
  `SW_ARGOCD_TIMEOUT`, `SW_WAIT_REPORT_SECONDS`, `SW_CONVERGE_ATTEMPTS`,
  `SW_CONVERGE_INTERVAL`.

`admin-tools/test-hetzner-placement.sh` covers a fresh project, a pinned Primary
IP, no capacity anywhere, the cloud-init race, a failed secrets copy and each
wait running out, against a stubbed Hetzner API, ssh, scp and Terraform.

## 8. Rebuilding a Hetzner node

cloud-init runs on first boot only, and the server has `ignore_changes =
[user_data]`, so a change to the bootstrap reaches an existing node by one route:

```bash
SMALLWORLDS_REPLACE_NODE=1 ./smallworlds-init.sh
```

It passes `-replace=hcloud_server.smallworlds_pilot_node` to the apply (only
when the resource is in state; `-replace` on a missing resource aborts the whole
apply). Terraform detaches the volumes, deletes the server, creates the new one
and re-attaches them. Doing this in the Console fails, because Hetzner refuses
to delete a server with volumes attached. The volumes and the Primary IP
survive; etcd, on the server's own disk, does not, so the new node starts with
an empty cluster and Argo CD recreates everything from the overlay. Use this,
not `admin-tools/destroy-cluster.sh`, which takes the volumes with it.

## 9. After the install

A fresh cluster has no member accounts, and on a machine facing the internet SSH
and the Kubernetes API are still open. The order of what follows matters:

1. Save the passwords the installer showed. `admin` and `operator` are
   Keycloak's own administrators; they cannot sign in to any application.
2. Join the node to the Private Network: `admin-tools/setup-vpn.sh`.
3. Join the Operator's own computer and check that SSH, `kubectl` and the
   operator interfaces work over it.
4. Close SSH and the Kubernetes API to the internet, only after step 3.
5. Invite the members on the Invitation Desk, which is an operator page and
   therefore needs step 3.
6. Check from outside that the operator interfaces answer `403`.

A LAN-only machine behind a router skips steps 2–4 and 6. The commands for every
step, for a rented server, are in
[the Contabo guide](install-contabo-datalix.md), steps 7–14; on Hetzner only
the command that closes the ports differs, and `setup-vpn.sh` prints it.
[Chapter 5](networking.md#6-the-private-network) explains what each step sets up.

## 10. Tests

| Test | Covers |
|---|---|
| `admin-tools/test-setup-wizard.sh` | the wizard's server, defaults and plan; then its five panels in a real browser (needs `npm ci` in `e2e-tests/`) |
| `admin-tools/test-noninteractive-install.sh` | both scripts with no tty, exit 78, unchanged interactive mode over a pty |
| `admin-tools/test-hetzner-placement.sh` | placement, waits and the secrets copy (§6, §7) |
| `admin-tools/test-bootstrap-pins.sh` | the pins file and that every path uses it |
| `admin-tools/test-local-bootstrap-preflight.sh` | the local bootstrap's firewall check |
| `admin-tools/test-gitops-bootstrap-ordering.sh` | the sync waves the bootstrap depends on, and that both bootstrap paths wait for cert-manager's CRDs before applying the issuer |
