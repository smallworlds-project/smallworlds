[Handbook](README.md) › 6. Exposure and hardening

# 6. Exposure and hardening

What protects a cluster that is deliberately on the public internet, and what
is deliberately not attempted. The mechanics underneath (entrypoints, gateways,
certificates, DNS) are in [chapter 5](networking.md); authentication and the
administrators' path are in [chapter 7](tenant-keycloak.md), §5–§6.

Decisions: ADR 0012 (Private Gateway), 0038 (operator interfaces are private),
0066 (Member Network and the entrypoint split).

> **How far this is proven.** §1 runs on Ring 0 and Ring 1 and is checked on
> Ring 0 on every commit: e2e spec 11 tries every entrypoint, spec 12 the Guest
> Paths. §2 and §4 are in the manifests and running everywhere, but nothing
> exercises them on purpose: a rate limit or a NetworkPolicy that is wrong shows
> up as a member's failed upload or a database that cannot be reached, so
> suspect them first when one of those appears after a change here. §6 is what
> is not done.

## 1. The exposure decision

Whether member applications are reachable from the public internet is the
Operator's choice at install (`docs/adr/0066`, `MEMBER_NETWORK`):

- **Member Network off** (the default): member applications stay public. Share
  links have to reach non-members, who are arbitrary addresses on the internet,
  and members open the apps from phones and work laptops without installing
  anything (`doc/mail.md` §1).
- **Member Network on**: the full applications answer only on the `members`
  entrypoint, which members' devices reach through a tailnet of their own, and
  the public entrypoint keeps only what guests need: each application's Guest
  Paths for share links, Jitsi, the `smallworlds` realm and the join page. The
  share-link argument does not rule this out, because guests use a small, known
  set of paths per application (recorded on Ring 0, checked there on every
  commit by e2e spec 12). The price is that every member installs the
  Tailscale app; `doc/member-network-guide.md` is what they follow.

Operator interfaces are the opposite: nobody outside the operator ever needs
them. They are separated by **Traefik entrypoint** (`docs/adr/0066`), and each
comes as a pair of routers:

- **On the `operators` entrypoint**, the way in from the Private Network. The
  LoadBalancer does not expose that entrypoint; only the ClusterIP Service
  `traefik-internal` carries it, and the **Private Gateway** — a tailscale pod in
  the `headscale` namespace with a tailnet address of its own, enrolled by a
  PostSync Job — forwards its `:443` there. The Private Network's Headscale
  answers the operator hostnames with the gateway's address (`extra_records`,
  `docs/adr/0071`), so they reach it only while that network is the device's
  active one.
  These routers carry no allow-list: the entrypoint is the restriction.
- **On the public entrypoint**, with an `ipAllowList` admitting the node's LAN
  only — private ranges *minus* the pod and service networks (`10.42.0.0/15`),
  and no tailnet range. This is how the operator of a home-network cluster with
  no tailnet still reaches them.

Routers that name no entrypoint (most member applications) attach to
`operators` as well, so an operator whose `identity.<domain>` resolves to the
gateway can still sign in and use the applications. An operator-only router must name
`operators` alone, and its public partner must name `websecure` — otherwise both
land on `operators` for the same rule. Where an operator path shares a host
with a public route (`identity/admin`, `join/desk`), the public partner also
keeps the path from falling through to the public route.

A third entrypoint, **`members`** (`traefik-internal:9444`), is where the Member
Gateway carries members' devices when an install has the Member Network on
(`tenants/member-network`, ADR 0066). It exists in both modes and nothing reaches
it from outside unless that gateway exists. Routers that name no entrypoint
attach to it, which is what members are meant to get. Operator-only routers do
not, so Argo CD, Grafana and the Desk answer `404` there. `identity/admin` and
`identity/realms/master` would fall through to the realm's public route, so
their LAN-only router names `websecure,members`. The gateway forwards from a pod
address, which that allow-list never admits, so those paths answer `403` there.
Ring 0 checks all three entrypoints on every commit (spec 11). Pods reach
`members` too: the CoreDNS override sends the member applications' hostnames to
`traefik-members` (`10.43.0.44:443`), so Euro-Office and Ring 0's checks see the
full applications whether or not the Member Network is on.

Members' devices join a Headscale of their own (`tenants/member-network`,
`network.<domain>`), never the Operator's: in Headscale a missing or broken
policy lets everyone reach everything, and separate instances cannot make that
mistake. Its policy lets a member's device reach the Member Gateway's `:443`,
`:465` and `:993` and nothing else, not even another member's device. Devices
enroll by signing in with the member's passkey, and leave when the member's
Keycloak account is deleted (`member-reconciler`, every five minutes; a
disabled account keeps its devices).

With the Member Network on, mail's public surface shrinks to port 25, where
other servers deliver. Stalwart's Component (`components/member-network/
stalwart`) takes submission (465) and IMAP (993) off the LoadBalancer Service,
so the node does not publish them at all, and the Member Gateway forwards its
own `:465` and `:993` to the cluster-only `stalwart-mail-members`. The installer
also leaves 465 and 993 out of both firewalls in member mode (Terraform
`member_network`, the host allow-list), so they are closed twice.

Member mode opens one port instead: UDP 41642, a `hostPort` of the Member
Gateway, where members' devices reach it directly rather than through
Tailscale's public DERP relays. Before, 1512 of 1517 contacts on Ring 1 went
through a relay at 2–3 Mbit/s, and every member's traffic, with its timing and
volume, passed through Tailscale's infrastructure (2026-11-23). The port
speaks only WireGuard and Tailscale's disco protocol, and answers nothing to a
packet without a key the member Headscale has handed out. A `hostPort`, not
`hostNetwork`: the gateway keeps its own network namespace, so what it
forwards still comes from a pod address, and it cannot reach the node's
loopback services.

**The allow-list only means something because Traefik sees the visitor's real
address.** Its Service sets `externalTrafficPolicy: Local` for that reason
(`apps/traefik.yaml`). With the default, kube-proxy rewrites the source of
everything arriving from outside to a cluster address, Traefik sees every
visitor as `10.42.x`, and the allow-list — which admits private ranges — lets
the whole internet in. That is how it was found on 2026-10-11: Argo CD, Grafana
and the Keycloak admin console all answered from a public address until the
Service was changed, and `403` afterwards. The per-source rate limit of §2 was
one limit shared by everybody for the same reason.

Two consequences to keep in mind:

- **Check it from outside after any change to Traefik's Service**, from a
  machine that is on neither the tailnet nor the node's LAN:
  `curl -s -o /dev/null -w '%{http_code}' https://deploy.<domain>/` must print
  `403`. Requests from the node itself still pass, as loopback and cluster
  sources do by design.
- **Cluster sources are refused.** Anything that reaches Traefik by another
  address of the node arrives through the service load balancer's own pod and so
  carries a cluster source. The old allow-list admitted all of `10.0.0.0/8`, and
  so let in any tailnet device through the node's tailnet address (observed on
  2026-10-11: `200` through the tailnet address, `403` through the public one),
  any pod, and would have let in a second public address. The public routers'
  list now leaves out `10.42.0.0/15`, so all three get `403`; the Private
  Gateway is the one way in from the tailnet. Ring 0 checks both halves on every
  commit (`e2e-tests/tests/11-operator-entrypoint.spec.ts`).
- **The `operators` entrypoint is closed to other pods.** The NetworkPolicy
  `traefik-operators-ingress` (`apps/traefik.yaml`) admits port 9443 from the
  Private Gateway alone, and from the `canary-follower` namespace, whose checks
  try every entrypoint on Ring 0. `members` (9444) stays open to every pod that
  calls a member application by hostname.

| | Member Network off | Member Network on |
|---|---|---|
| **Public** | Nextcloud, Immich or Gallery, Collabora or Euro-Office, Forgejo, Excalidraw, Bulwark, Stalwart (25, 465, 993, JMAP), dashboard, Jitsi, pod-gateway, Headscale, `identity/realms/smallworlds`, `join` | Nextcloud's and Gallery's Guest Paths, the Office editor (`office.<domain>`), Jitsi, Stalwart port 25, both Headscales, `identity/realms/smallworlds`, `join` |
| **`members` entrypoint** (members' devices, and pods) | the same applications as in public; nobody outside the cluster reaches it | Nextcloud, Gallery, Forgejo, Excalidraw, Bulwark, Stalwart (JMAP; 465 and 993 through the Member Gateway), dashboard, pod-gateway |
| **Restricted** (`operators` entrypoint, plus the node's LAN) | ArgoCD, Grafana, `identity/admin`, `identity/realms/master`, `join/desk` (the Invitation Desk), `ops` (the Operator Board) | the same |

Plain Immich cannot be put on the Member Network: its Guest Paths have not
been recorded, so the installer refuses it in member mode. Nextcloud's were
recorded with Euro-Office as the editor; Collabora's paths inside Nextcloud
(`/apps/richdocuments/…`) were not, so the installer refuses Collabora in member
mode too (Euro-Office or no editor).

The Invitation Desk is the one restricted interface that shares a host with a
public one. It is served on a port of its own that the public Ingress never
routes to, so a dropped private router fails closed (a `404` from the join
page) rather than falling through. It also requires a master-realm sign-in with
the `admin` role, because the allow-list admits the node's LAN and cluster
addresses too (`doc/tenant-join.md`).

The accepted cost is a larger attack surface, paid for by the layers below and
by keeping versions current (Renovate PRs, reviewed and tested before a tag).

## 2. Edge protections (`bases/edge-protection`)

Every public application ingress carries two Traefik middlewares:

- **`edge-ratelimit`** — 100 requests/second per source IP, burst 200. Generous
  because a photo grid or file list issues a burst of asset requests and a whole
  household can share one address. This stops scanners and crude floods; it is
  *not* the control for credential stuffing.
- **`edge-headers`** — `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: strict-origin-when-cross-origin`, and HSTS for 180 days.

Consumed per tenant rather than set as a default on the `websecure` entrypoint.
One entrypoint argument would be far less YAML, but Traefik drops a router whose
middleware is missing, so an unsynced or deleted CR would take down every route
at once instead of one application visibly.

Two omissions are deliberate. **`frameDeny` is absent** because Nextcloud embeds
Collabora in an iframe, which is exactly how a non-member opens a shared
document. **HSTS carries neither `includeSubDomains` nor `preload`**, because
both commit every present and future subdomain of the operator's zone to HTTPS
and preload is effectively irreversible.

**Jitsi has a larger burst** (1000). Joining a meeting asks for about 50 files
within a second, and a household or an office joins at the same moment behind one
address. The meeting itself is one WebSocket, and its media is UDP that never
passes Traefik.

**pod-gateway is excluded.** It serves bulk appends from members' home devices,
where 100 requests a second could throttle a legitimate sync. It needs measuring
against real traffic before it gets a limiter.

## 3. Authentication

- The `smallworlds` realm is **passwordless** — passkey or recovery code, no
  password form reachable from the bound flow (`doc/tenant-keycloak.md` §5). A
  stolen password is not a threat that exists here.
- **Brute-force detection is on in both realms.** The `smallworlds` realm sets it
  at import; `master` is created by Keycloak with it off, so `realm-config-job`
  turns it on (`failureFactor: 30`, temporary lockout only — permanent lockout on
  the account every OIDC registration job authenticates with would be a
  self-inflicted outage).
- The master realm's human administrator (`operator`) is separate from the
  automation account (`admin`) and enrols TOTP at first login.

## 4. Containment (`bases/db-network-policy`)

The pod network was flat: any compromised workload could open a socket to every
PostgreSQL instance in every other tenant — Keycloak's user table, Immich's
asset index, Nextcloud's file metadata — regardless of which application had the
vulnerability.

Each database now accepts ingress only from its own namespace, the `cnpg-system`
operator, and `monitoring` (every `cnpg-cluster.yaml` sets
`enablePodMonitor: true`, so a blanket deny would silently take database metrics
with it). Keycloak's database additionally accepts the `stalwart` namespace,
which is the one legitimate cross-namespace database dependency in the cluster —
`mail-provisioner` reads Keycloak's database directly to discover new users, as
a database role that can read three columns of one table: user name, realm, and
whether the account is enabled.

`join` is the exception that goes further (`tenants/join/join-networkpolicy.yaml`):
it holds a service account that can create members and mint their links, and
its public half faces the internet, so its pod admits only Traefik and reaches
only cluster DNS and Keycloak.

A few more pods admit only who needs them: the Redis instances, Loki,
Stalwart's management port, both Headscales, the pod gateway, the Operator
Board, and Traefik's `operators` port (§1).

**What member applications may reach (`bases/app-egress`).** Nextcloud, both office
editors, Immich or Gallery, and Jitsi face the internet and run a lot of
third-party code. Their pods may connect to:

- cluster DNS, and everything in their own namespace;
- Traefik's `websecure` and `members` entrypoints, which is where the other
  applications' public names lead inside the cluster, never `operators`;
- in-house Garage;
- public addresses on ports 80, 443, 465, 587 and 993. Jitsi's video bridge also
  sends UDP to any address outside the cluster.

Everything else is refused: other tenants, Prometheus, Argo CD, the Kubernetes API,
the node, devices on the same local network, tailnets, and a cloud's metadata
service. The policy selects the applications alone. Setup jobs and databases need
the Kubernetes API and stay as they were. `admin-tools/test-app-egress.py` checks
the selection in the rendered tenants; `bases/app-egress/tests/live.sh` proves the
rules in a real K3s in Docker.

What an Operator may notice: an external storage in Nextcloud on the home network
(SMB, SFTP), a mail server on another port, or an S3 provider whose name leads to a
private address no longer connects. An S3 endpoint given as a private address, or
with an unusual port, is let through by `generate_storage_patches.py`. For anything
else, the overlay adds a rule to the tenant's `kustomization.yaml`:

```yaml
patches:
  - target:
      kind: NetworkPolicy
      name: app-egress
    patch: |-
      - op: add
        path: /spec/egress/-
        value:
          to: [{ipBlock: {cidr: 192.168.1.5/32}}]
          ports: [{port: 445, protocol: TCP}]
```

Everywhere else the pod network is still flat: what Forgejo, Stalwart, Bulwark,
Excalidraw, the dashboard, Keycloak and the platform's own pods may open is not
limited. With a policy per pod the blast radius is one service, the symptom is unambiguous, and deleting the policy
restores the previous behaviour.

k3s runs its kube-router policy controller — the install line passes only
`--disable traefik` — so these are enforced, not decorative.

Kubernetes rights are contained the same way. The init jobs of a tenant run as
three ServiceAccounts, so a job that only generates a password cannot reach the
Keycloak admin credential or the object storage (`doc/gitops.md` §5), and the
dashboard, a public page, may list Ingresses and pods and nothing else.

## 5. Node

`unattended-upgrades` is installed and configured for **security origins only**,
with `Automatic-Reboot "false"`. This is a single-node cluster: an unattended
reboot takes every service down without warning.

The consequence is that **kernel and libc updates need a manual reboot**.
`NodeRestartPending` (`apps/update-alerts.yaml`) tells the Operator once a restart
has been due for three days; `/run/reboot-required.pkgs` on the node names the
packages. It works on every Debian or Ubuntu node, also one this project did not
set up. A machine that holds its kernel packages reports nothing for them.

The local deployment target does not get this: `bootstrap-local-node.sh` installs
no packages, and imposing an update policy on a machine the operator already owns
and uses for other things is not this project's decision to make. Check what the
machine already has — `grep -r Automatic-Reboot /etc/apt/apt.conf.d/` — before
trusting it.

### A new kernel is a change, not a patch

On 2026-11-05 a VPS rebooted itself into Ubuntu kernel 7.0.0-42, under which
AppArmor refuses signals between processes in a container
(`cri-containerd.apparmor.d//&unconfined`). A running Postgres survives that, but
one that has to start never finishes — `could not signal for checkpoint:
Permission denied` — so the Gallery database stayed down for four days and every
CNPG replica crash-looped. 7.0.0-38 had none of it.

So treat a kernel like an application release: install it deliberately, reboot,
and check before trusting it.

1. On a node that should only change kernels on purpose, hold the meta packages
   and the running kernel:
   `sudo apt-mark hold linux-virtual linux-image-virtual linux-headers-virtual linux-headers-generic linux-image-$(uname -r) linux-modules-$(uname -r)`
   (on a `-generic` install, `linux-generic linux-image-generic` instead of the
   `-virtual` names).
2. To move: `apt-mark unhold` the meta packages, `apt-get install` them, reboot
   at a quiet hour.
3. After the reboot, within ten minutes:
   - `uname -r` shows the new kernel;
   - `sudo dmesg | grep 'apparmor="DENIED"' | grep -c 'comm="postgres"'` is `0`;
   - `kubectl get pods -A -l cnpg.io/podRole=instance` shows every instance `2/2`;
   - no push alert arrived (`doc/alerting.md`).
4. If any check fails, boot the previous kernel: set `GRUB_DEFAULT="Advanced
   options for Ubuntu>Ubuntu, with Linux <old>-generic"` in `/etc/default/grub`,
   `sudo update-grub`, reboot. Keep the old kernel installed until the new one
   has run for a week.

## 6. Not done

- **A rate limit for pod-gateway** (§2).
- **CrowdSec or equivalent** — behavioural IP banning across all ingresses, which
  is the largest remaining lever against scanners and distributed brute force. It
  is a real new component (agent, local API, Traefik bouncer) with its own
  operational weight and false-positive risk.
- **Pod security contexts** — `runAsNonRoot`, dropped capabilities,
  `readOnlyRootFilesystem`. Most pods have them. Missing or partial: Immich,
  Nextcloud and the office editors, whose images start as root, and Velero.
  Applying them is per-chart and some applications break. (Trivy-operator used to report these; it was removed on 2026-11-09 —
  `trivy config` against the rendered manifests gives the same list on demand.)
  Where they are applied, check what the image writes as root: Headscale's
  image ships `/var/run` read-only to root (`0555`), so with every capability
  dropped it needs its socket directory `/var/run/headscale` as an `emptyDir`.
- **Egress limits for the remaining applications, and a default-deny** (§4).
- **A TLSOption** pinning minimum version and cipher suites. Traefik's defaults
  are already sane, so this is low value.
- **Application-level hardening** inside Nextcloud and Immich, each of which has
  its own security checklist.
