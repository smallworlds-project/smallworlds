
# SmallWorlds

> **Massive Transformative Purpose:** [Sovereignty now: every community in control of its digital world.](strategy-paper.md#massive-transformative-purpose)

Watch the [overview video](https://www.youtube.com/watch?v=SlmCuCO0QyM) (4:38) or the [SmallWorlds Lightning Talk](https://rawcdn.githack.com/smallworlds-project/smallworlds/ddfb5de/lightning_talk.html).
For Operators, the four-part video series *Operating a SmallWorlds cluster* is on the
[SmallWorlds YouTube channel](https://www.youtube.com/@SmallWorlds-j3q).

<p align="center">
  <img src="screenshots/screen_dashboard.png" alt="SmallWorlds dashboard showing running applications and infrastructure" width="800"><br>
  <em>The SmallWorlds dashboard — auto-discovered applications and infrastructure at a glance.</em>
</p>

> [!WARNING]
> **Prototype — not production-ready.** SmallWorlds is still in an early prototyping state. It is intended for experimentation and evaluation only, and is **not yet suitable for production environments**. Expect breaking changes, incomplete hardening, and no stability or upgrade guarantees. Use at your own risk.

SmallWorlds is a self-hosted "sovereign cloud" for a small community. One Linux
machine (a Hetzner Cloud VM, a server rented anywhere else, or a machine in your
own LAN) runs a single-node Kubernetes cluster, and Argo CD keeps everything on
it in the state declared in Git: single sign-on with passkeys, storage and
backups, databases, monitoring, a private network for the Operator, and the
community's applications.

**Documentation:** the [Technical Handbook](doc/README.md) describes how all of
it is built, installed, run, updated and developed. This page is the short
version.

## What a community gets

### Platform (installed on every cluster)

| Name | Source URL | License | Role in this Project |
| :--- | :--- | :--- | :--- |
| **Terraform** | [terraform.io](https://www.terraform.io/) | BUSL-1.1 ¹ | Provisions the VM, volumes, firewall and DNS on the `hetzner` target. Runs on the Operator's machine only. |
| **K3s** | [k3s.io](https://k3s.io/) | Apache-2.0 | The single-node Kubernetes distribution the cluster runs on. |
| **Argo CD** | [argoproj.github.io/cd](https://argoproj.github.io/cd/) | Apache-2.0 | GitOps controller that keeps the cluster in the state declared in the community's overlay repository (`deploy.<domain>`, private). |
| **Traefik** | [traefik.io](https://traefik.io/) | MIT | Ingress and reverse proxy, with separate entrypoints for the public, the Operator and members. |
| **Cert-Manager** | [cert-manager.io](https://cert-manager.io/) | Apache-2.0 | Let's Encrypt certificates. |
| **Keycloak** | [keycloak.org](https://www.keycloak.org/) | Apache-2.0 | Single sign-on; members sign in with passkeys only (`identity.<domain>`). |
| **Headscale** | [github.com/juanfont/headscale](https://github.com/juanfont/headscale) | BSD-3-Clause | The Operator's private network (`vpn.<domain>`), and optionally a second one for members' devices. |
| **CloudNativePG** | [cloudnative-pg.io](https://cloudnative-pg.io/) | Apache-2.0 | PostgreSQL, one cluster per application, continuously backed up. |
| **Garage** | [garagehq.deuxfleurs.fr](https://garagehq.deuxfleurs.fr/) | AGPL-3.0 | S3-compatible object storage. Not deployed when an external S3 provider is chosen at install time. |
| **Velero** | [velero.io](https://velero.io/) | Apache-2.0 | Daily backup of the cluster's resources and generated secrets. |
| **Prometheus, Grafana, Loki** | [prometheus.io](https://prometheus.io/), [grafana.com](https://grafana.com/) | Apache-2.0, AGPL-3.0 | Metrics, alerts, dashboards and logs (`monitoring.<domain>`, private). |
| **Homepage** | [gethomepage.dev](https://gethomepage.dev/) | GPL-3.0 | The members' dashboard at `dashboard.<domain>`, configured automatically. |
| **join, Operator Board, Pod Gateway** | this repository | MIT | Member invitations (`join.<domain>`), the Operator's read-only status page (`ops.<domain>`), and optional append-only personal archives on members' own devices (`pod.<domain>`). |

### Applications (each optional)

| Name | Source URL | License | Role in this Project |
| :--- | :--- | :--- | :--- |
| **Nextcloud** | [nextcloud.com](https://nextcloud.com/) | AGPL-3.0 | File synchronization and collaboration. |
| **Collabora Online** | [collaboraonline.com](https://collaboraonline.com/) | MPL-2.0 ² | Online editor with strong OpenDocument support. One of two mutually exclusive Nextcloud Office choices. |
| **Euro-Office** | [euro-office.com](https://www.euro-office.com/) | AGPL-3.0 ³ | European collaborative editor for Office and OpenDocument formats; the other Office choice. |
| **Immich** | [immich.app](https://immich.app/) | AGPL-3.0 (Gallery: AGPL-3.0) | Photo and video backup. Photos can run [Gallery](https://github.com/open-noodle/gallery) instead, a fork that keeps the photos in S3. |
| **Forgejo** | [forgejo.org](https://forgejo.org/) | GPL-3.0-or-later | Git repository management and software collaboration. |
| **Jitsi Meet** | [jitsi.org](https://jitsi.org/) | Apache-2.0 | Video conferencing. |
| **Excalidraw** | [excalidraw.com](https://excalidraw.com/) | MIT | Collaborative whiteboard. |
| **Stalwart** | [stalw.art](https://stalw.art/) | AGPL-3.0 + SELv1 ⁴ | Mail server with Keycloak as its directory. Mail is opt-in: nothing else in the cluster needs it ([`doc/mail.md`](doc/mail.md)). |
| **Bulwark** | [github.com/bulwarkmail/webmail](https://github.com/bulwarkmail/webmail) | AGPL-3.0 | Webmail for Stalwart; select Stalwart too. |

License notes:

1. Terraform moved from MPL-2.0 to the Business Source License in 2023 and is no longer open source. It runs on the Operator's machine only and is never deployed. [OpenTofu](https://opentofu.org/) (MPL-2.0) is its open-source fork.
2. The image deployed is CODE, the Collabora Online Development Edition. Collabora recommends its supported edition for production; this is advice, not a license term.
3. Euro-Office is a fork of ONLYOFFICE. It dropped ONLYOFFICE's added AGPL §7 term requiring the ONLYOFFICE logo, and ONLYOFFICE disputes that. The claim concerns distributors of the code, not communities that self-host it.
4. Stalwart's binary includes enterprise features under the proprietary Stalwart Enterprise License (SELv1). They stay off without a paid key, so a community runs the AGPL-3.0 Community Edition.

## Installing

```bash
git clone https://github.com/smallworlds-project/smallworlds.git
cd smallworlds
./smallworlds-setup
```

A browser opens on `127.0.0.1`. Five panels ask for your domain, your email
address, where the cluster should run, a Git access token and which applications
your community gets. The wizard creates your private settings repository, checks
every answer against the real APIs before anything is created, shows exactly what
it will do, then installs and hands you the credentials. If the install stops,
the page says what to do; fix that and press **Install again**.

Where the cluster can run:

- **A Hetzner Cloud VM**, created for you, with public DNS through Hetzner DNS.
- **A server you rent elsewhere** (Contabo, OVH, …), with a firewall set up on the
  machine. There is a start-to-finish guide for one combination:
  [Contabo VPS with Datalix S3](doc/install-contabo-datalix.md).
- **A machine in your LAN**, reachable only at home or, with a real public IPv4
  address and router port forwards, from the internet as well.

You register the domain yourself; SmallWorlds never does. Everything else the
install decides (storage at home or at an S3 provider, Immich or Gallery, the
Office editor, a Member Network for members' devices, when updates are offered)
is explained in [Installation](doc/installation.md) and
[Local machines and rented servers](doc/local-deployment.md). The wizard is a
front end for two scripts, `admin-tools/prepare-community-repo.sh` and
`smallworlds-init.sh`, which can be run directly, also headless.

**The install is not the last step.** A fresh cluster has no members, and on an
internet-facing machine SSH and the Kubernetes API are still open. Join the
node and your own computer to the cluster's private network, close those ports,
then invite the members on the Invitation Desk, in that order
([Installation, §9](doc/installation.md#9-after-the-install)).

## Running and updating

Nothing changes a community unless its Operator decides so. Upstream updates are
first merged into this repository and verified on Ring 0, a canary cluster with
example data; a community then takes what Ring 0 verified, step by step with the
Update Desk (`./smallworlds-update`) or by release tag
([Updates and releases](doc/updates-and-releases.md)). Day-to-day work, rebuilds
and known failures are in [Day-2 operations](doc/operations.md); backups and
restores in [Storage and backup](doc/storage-and-backup.md).

## Contributing

Start with [Developing SmallWorlds](doc/development.md): repository layout, the
rules every change keeps, how to add an application, and the tests. Decisions are
recorded in [`docs/adr/`](docs/adr/), the project's vocabulary in
[`CONTEXT.md`](CONTEXT.md).
