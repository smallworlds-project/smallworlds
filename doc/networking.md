[Handbook](README.md) › 5. Networking

# 5. Networking

How traffic reaches the cluster: Traefik and its three entrypoints, certificates,
public and in-cluster name resolution, the Operator's Private Network and the
optional Member Network. *Who* may reach *what* is [chapter 6](hardening.md);
this chapter is the mechanics underneath.

Decisions: ADR 0012 (Private Gateway), 0038 (operator interfaces are private),
0055 (host firewall), 0056 (DNS by hand), 0066 (Member Network and the
entrypoint split).

## 1. Traefik

Traefik is installed from its Helm chart by `apps/traefik.yaml` (wave `-10`,
namespace `traefik-system`); K3s's bundled Traefik is disabled at install. It
serves Kubernetes `Ingress` objects and Traefik `Middleware` CRs.

| Entrypoint | Port | Reached through | Carries |
|---|---|---|---|
| `web` | 80 | the public LoadBalancer Service | redirects to `websecure`; HTTP-01 challenges |
| `websecure` | 443 | the public LoadBalancer Service | everything public |
| `operators` | 9443 | ClusterIP `traefik-internal` only | operator interfaces; reached from outside only through the Private Gateway |
| `members` | 9444 | ClusterIP `traefik-internal`, and `traefik-members` (`10.43.0.44:443`) | member applications for members' devices and for pods |

- **`externalTrafficPolicy: Local`** on the public Service keeps the visitor's
  real address. Without it every visitor looks like `10.42.x`, and an allow-list
  that admits private ranges admits the internet. This went unnoticed until
  2026-10-11. After any change to this Service, check from outside that
  `deploy.<domain>` answers `403`.
- **`readTimeout: 30m`** on every entrypoint, so large uploads (Nextcloud,
  Immich) are not cut off after a minute.
- **Routers that name no entrypoint** attach to all of them. Operator-only
  routers name `operators` alone; their public partners name `websecure`
  ([chapter 6](hardening.md), §1, has the rules for router pairs).
- `traefik-members` has a fixed cluster IP because the CoreDNS override (§4)
  must name an address, not a Service.

Shared middlewares: `edge-ratelimit` and `edge-headers` from
`bases/edge-protection` (per tenant, [chapter 6](hardening.md), §2), and the
LAN-only `ipAllowList` that operator interfaces' public partners carry
(`apps/monitoring-private-middleware.yaml` for Grafana, per tenant elsewhere).

## 2. Certificates

cert-manager (`apps/cert-manager.yaml`, wave `-10`) issues every certificate
from one `ClusterIssuer`, always named `letsencrypt-prod`, which the bootstrap
creates in one of three shapes:

| Shape | When | Solver |
|---|---|---|
| ACME, DNS-01 | DNS managed through Hetzner (every `hetzner` install, managed `local`) | `cert-manager-webhook-hetzner` (wave `-9`) writes a TXT record. Needs no inbound connectivity, so a LAN-only cluster gets publicly trusted certificates too |
| ACME, HTTP-01 | DNS kept by hand (ADR 0056) | Traefik answers the challenge on port 80 |
| Self-signed | a cluster meant to be thrown away | — |

Because the name never changes, every Ingress carries the same
`cert-manager.io/cluster-issuer: letsencrypt-prod` annotation and `tls` block in
all three cases. Only one Ingress per host carries the annotation; a second
annotated Ingress for the same host would race the first for its Secret
(the second Ingress of a router pair, and both of Keycloak's admin Ingresses,
name the TLS Secret without the annotation).

That Ingress also carries `cert-manager.io/private-key-algorithm: ECDSA`, so
every certificate has a P-256 key; without it cert-manager makes RSA 2048.
Let's Encrypt signs ECDSA keys from its ECDSA intermediates, whose default
chain still ends at ISRG Root X1, as the RSA chain does. The ACME account key
stays RSA; no client ever sees it. A change of the annotation makes
cert-manager issue a new certificate at once, and the old one is served until
the new one is stored. `admin-tools/test-certificate-keys.py` keeps every
annotated Ingress, and the Grafana values `generate_domain_patches.py` writes
into overlays, on ECDSA.

Self-signed certificates break single sign-on outright: every application
validates Keycloak's certificate without an override, and browsers refuse
WebAuthn on a page with a certificate error. [Chapter 3](local-deployment.md)
describes converting a self-signed cluster to Let's Encrypt.

## 3. Hostnames

| Host | Always | Serves |
|---|---|---|
| `identity` | yes | Keycloak (`/realms/smallworlds` public; `/admin`, `/realms/master` private) |
| `dashboard` | yes | the Member Dashboard |
| `join` | yes | the join page; `/desk` is the Invitation Desk (private) |
| `vpn` | yes | the Operator's Headscale |
| `deploy` | yes | Argo CD (private) |
| `monitoring` | yes | Grafana (private) |
| `ops` | yes | the Operator Board (private) |
| `network` | with the Member Network | the members' Headscale |
| `admin` | after `setup-vpn.sh` | the node's tailnet address, for SSH and `kubectl` |
| `files`, `photos`, `git`, `whiteboard`, `meet`, `office`, `mail`, `webmail`, `pod` | per selected application | the member applications and the pod gateway |
| apex | production only | — |

A `.dev` environment inserts its extension: `identity.dev.<domain>`.

## 4. In-cluster name resolution

Pods must reach the community's hostnames without leaving the node: an
application's server-side OIDC discovery calls `identity.<domain>`, and on a LAN
cluster public DNS does not know that name at all. Both bootstrap paths write a
`coredns-custom` ConfigMap (a K3s auto-apply manifest) with two host lists:

- `identity`, `meet`, `office`, `monitoring` and `join` resolve to the node's own
  address (Traefik's public entrypoint);
- `files`, `photos`, `git`, `whiteboard`, `dashboard`, `pod`, `mail` and
  `webmail` resolve to `traefik-members` (`10.43.0.44`), so pods see the full
  member applications whether or not the Member Network is on (Euro-Office
  fetching a document from Nextcloud, Ring 0's checks).

A new core subdomain goes into both lists, in both bootstrap paths.

## 5. DNS

Which records exist follows the selection. The subdomain of each optional
application is kept in **four places that must agree**:

1. `infrastructure/terraform/main.tf`, `local.app_subdomains` (the `hetzner` records),
2. `admin-tools/generate_domain_patches.py` (the Ingress hosts),
3. `admin-tools/setup-wizard/plan.py`, `_SUBDOMAIN_BY_APP` (what the plan shows),
4. `dns_subdomains()` in `smallworlds-init.sh` (the `local` target's DDNS job).

Core subdomains additionally appear in both CoreDNS host lists (§4) and in the
hosts line printed for LAN clients.

| Setup | Who writes the records |
|---|---|
| `hetzner` | Terraform, from `var.apps` and `var.member_network`; the PTR follows Stalwart |
| `local`, exposed, managed DNS | the DDNS CronJob in namespace `ddns`, every five minutes, TTL 300. It is a K3s addon manifest (`/var/lib/rancher/k3s/server/manifests/ddns.yaml`) written by the bootstrap, not an Argo CD Application, so names are added there (`RECORD_NAMES`) and a `kubectl edit` is undone on the next K3s restart. It never deletes a record |
| `local`, DNS by hand | the Operator: one wildcard `*.<domain>`, plus `admin.<domain>` explicitly (the wildcard would answer for it) |
| `local`, LAN-only | nobody: the installer prints a hosts line (`~/.smallworlds/hosts-local.txt`) for the router, a Pi-hole or each device |

Anything new that writes a DNS record must have an answer for DNS by hand: print
the record for the Operator, as `setup-vpn.sh` does for `admin.<domain>`.

## 6. The Private Network

The Operator's tailnet, coordinated by the cluster's own Headscale
(`tenants/headscale`, `vpn.<domain>`, wave 0). Devices run the standard
Tailscale client against it; no third party decides who is on the network. The
coordination endpoint is public, because devices enrol through it; everything
behind it is not.

| Member of the tailnet | Joins how | Used for |
|---|---|---|
| The node | `admin-tools/setup-vpn.sh`: creates the Headscale user `infra`, a one-hour single-use pre-auth key, runs `tailscale up --accept-dns=false` on the node (it needs none of the network's DNS records), and points `admin.<domain>` at the node's tailnet address | SSH and `kubectl` via `admin.<domain>` |
| The Private Gateway | a tailscale pod in namespace `headscale`, enrolled by a PostSync Job that writes a one-time key into its state Secret | forwards its tailnet address's `:443` to Traefik's `operators` entrypoint |
| Operator Devices | `tailscale login --login-server=https://vpn.<domain>`, then the node registers the shown id: `headscale auth register --auth-id <id> --user infra` (`setup-vpn.sh` prints the commands) | everything above |

The Private Gateway runs in userspace networking (no `NET_ADMIN`, no
`/dev/net/tun`, non-root) and does not terminate TLS: the TCP stream reaches
Traefik untouched, which answers with the hostname's own certificate. Its
tailnet address is in its state Secret (key `device_ips`).

The operator hostnames (`ops`, `deploy`, `monitoring`, `identity`, `join`)
resolve to that address through the Private Network's own DNS
(`docs/adr/0071`). The enroll Job puts the address and the names, derived from
`HEADSCALE_SERVER_URL`, on Headscale's pod template as annotations
(`smallworlds.network/private-gateway-ip`, `smallworlds.network/operator-hosts`).
Headscale's `dns-records` init container writes them as `extra_records`, as the
member Headscale does (§7). The Tailscale client (1.104 or later) sends exactly
those names to Headscale's resolver, and only while the Private Network is the
active one. On the Member Network or no tailnet, they resolve publicly: the
members' sign-in on `identity.<domain>` works, and the operator paths answer
`403`. An Operator Device needs no `/etc/hosts` line, and an old one wins over
the DNS, so it has to go. A new operator interface adds its name to
`OPERATOR_NAMES` in `private-gateway-enroll-job.yaml`;
`tenants/headscale/tests/test-dns-records.sh` checks the list against the
Ingresses on the `operators` entrypoint.

**What the network's policy allows** (`policy.hujson` in
`tenants/headscale/configmap.yaml`). Operator Devices reach everything. The node
and the Private Gateway carry the tag `tag:cluster`: they answer, and can open no
connection to an Operator Device or to each other. Without it, a taken-over pod
could reach an Operator's laptop through the node's tailnet address. The enroll
Job tags the gateway on every sync and `setup-vpn.sh` tags the node. A device
without the tag is unrestricted, so a missed tag locks nobody out. By hand:

```bash
kubectl -n headscale exec deploy/headscale -- headscale nodes list     # the node's ID
kubectl -n headscale exec deploy/headscale -- headscale nodes tag --identifier ID --tags tag:cluster
```

`tenants/headscale/tests/live-policy.sh` proves the policy with a real Headscale
and real Tailscale clients in Docker; run it after changing the policy or for a
new Headscale version.

**Closing the public admin ports.** After an install, SSH (22) and the
Kubernetes API (6443) are still open, because nothing else reaches the machine
yet. Once SSH and `kubectl` work over the tailnet:

| Target | How |
|---|---|
| Rented server (host firewall) | `smallworlds-firewall close` on the node, over the tailnet. It refuses unless the calling session itself arrived over the tailnet; `open` reverses it |
| Hetzner | apply with `public_admin_ports = false` (drops 22 and 6443 from the `hcloud_firewall`) |
| LAN machine behind a router | nothing to close |

Tailnet traffic arrives on its own interface and is never filtered. The order
matters: tailnet first, then the ports, then member invitations (the Invitation
Desk is an operator page). Commands: [chapter 13](operations.md#1-access) and the
[Contabo guide](install-contabo-datalix.md), steps 9–12.

## 7. The Member Network

Optional, chosen at install (`MEMBER_NETWORK`, ADR 0066). With it on, the full
member applications answer only to members' devices, and the public entrypoint
keeps only what guests need ([chapter 6](hardening.md), §1).

`tenants/member-network` (namespace `member-network`, wave 1) holds:

| Piece | What it is |
|---|---|
| A second Headscale | at `network.<domain>`, separate from the Operator's: in Headscale a missing or broken policy lets everyone reach everything, and separate instances cannot make that mistake. Devices enrol by signing in with the member's passkey (OIDC client `member-network`, secret in `keycloak-secret`) |
| Its policy | a member's device may reach the Member Gateway's `:443`, `:465` and `:993` and nothing else, not even another member's device |
| The Member Gateway | a tailscale pod forwarding `:443` to Traefik's `members` entrypoint and `:465`/`:993` to the cluster-only `stalwart-mail-members`. It has a `hostPort` on UDP 41642 so devices reach it directly instead of through Tailscale's public relays (before, 1512 of 1517 contacts on Ring 1 went through a relay, 2026-11-23). A `hostPort`, not `hostNetwork`: what it forwards still comes from a pod address |
| The member reconciler | a CronJob every five minutes that removes the devices of members whose Keycloak account was deleted. A disabled account keeps its devices |

The overlay side is generated by `generate_member_network_patches.py`: the
`members`-entrypoint routers, each application's Guest Paths on the public
entrypoint, Stalwart taking 465 and 993 off its LoadBalancer, and join's
`MEMBER_NETWORK_URL`, from which the join page's last screen shows each new
member how to connect a device. Behind a home router the gateway announces a LAN
address, so devices fall back to a relay there; forwarding 41642 does not help.

Turning the Member Network on for a running community cuts members off until
they have enrolled a device; announce it first. Members follow
[the member guide](member-network-guide.md).
