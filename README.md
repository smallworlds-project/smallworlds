
# SmallWorlds

> **Massive Transformative Purpose:** [Sovereignty now: every community in control of its digital world.](strategy-paper.md#massive-transformative-purpose)

SmallWorlds lets a small community (a family, a club, a village) run its own
digital world: files, photos, video calls, Git and mail, with one sign-in by
passkey, on a single Linux machine the community controls. The machine runs a
single-node Kubernetes cluster, and Argo CD keeps everything on it in the state
declared in Git.

> [!WARNING]
> **Prototype — not production-ready.** SmallWorlds is still in an early prototyping state. It is intended for experimentation and evaluation only, and is **not yet suitable for production environments**. Expect breaking changes, incomplete hardening, and no stability or upgrade guarantees. Use at your own risk.

<p align="center">
  <img src="screenshots/screen_dashboard.png" alt="SmallWorlds dashboard showing running applications and infrastructure" width="800"><br>
  <em>The SmallWorlds dashboard — auto-discovered applications and infrastructure at a glance.</em>
</p>

## See it first

- [Overview video](https://www.youtube.com/watch?v=SlmCuCO0QyM) (4:38): what a
  community gets, where it runs and how it stays safe.
- *Operating a SmallWorlds cluster*, four short episodes for the person who runs
  one, on the [SmallWorlds YouTube channel](https://www.youtube.com/@SmallWorlds-j3q).
- The [SmallWorlds Lightning Talk](https://rawcdn.githack.com/smallworlds-project/smallworlds/ddfb5de/lightning_talk.html).
- The [Ring 0 board](https://smallworlds-project.github.io/smallworlds/): every
  update, tried on a canary cluster before any community is offered it.

## What a community gets

How these parts fit together is in [Architecture](doc/architecture.md#3-components).

### Platform (installed on every cluster)

| Name | Source URL | License | Role |
| :--- | :--- | :--- | :--- |
| **Terraform** | [terraform.io](https://www.terraform.io/) | BUSL-1.1 ¹ | Creates the VM, volumes, firewall and DNS on Hetzner. Runs on the Operator's machine only. |
| **K3s** | [k3s.io](https://k3s.io/) | Apache-2.0 | Single-node Kubernetes. |
| **Argo CD** | [argoproj.github.io/cd](https://argoproj.github.io/cd/) | Apache-2.0 | Keeps the cluster in the state declared in the community's private overlay repository. |
| **Traefik** | [traefik.io](https://traefik.io/) | MIT | Ingress, with separate entrypoints for the public, the Operator and members. |
| **cert-manager** | [cert-manager.io](https://cert-manager.io/) | Apache-2.0 | Let's Encrypt certificates. |
| **Keycloak** | [keycloak.org](https://www.keycloak.org/) | Apache-2.0 | Single sign-on; members sign in with passkeys only. |
| **Headscale** | [github.com/juanfont/headscale](https://github.com/juanfont/headscale) | BSD-3-Clause | The Operator's private network, and optionally a second one for members' devices. |
| **CloudNativePG** | [cloudnative-pg.io](https://cloudnative-pg.io/) | Apache-2.0 | PostgreSQL, one cluster per application, continuously backed up. |
| **Garage** | [garagehq.deuxfleurs.fr](https://garagehq.deuxfleurs.fr/) | AGPL-3.0 | S3 object storage; not deployed when an external S3 provider is chosen. |
| **Velero** | [velero.io](https://velero.io/) | Apache-2.0 | Daily backup of the cluster's resources and generated secrets. |
| **Prometheus, Grafana, Loki, Alloy** | [prometheus.io](https://prometheus.io/), [grafana.com](https://grafana.com/) | Apache-2.0, AGPL-3.0 | Metrics, alerts, dashboards and logs. |
| **Homepage** | [gethomepage.dev](https://gethomepage.dev/) | GPL-3.0 | The members' dashboard, configured automatically. |
| **join, Operator Board, Pod Gateway** | this repository | MIT | Member invitations, the Operator's status page, and optional append-only archives on members' own devices. |

### Applications (each optional)

| Name | Source URL | License | Role |
| :--- | :--- | :--- | :--- |
| **Nextcloud** | [nextcloud.com](https://nextcloud.com/) | AGPL-3.0 | Files and collaboration. |
| **Collabora Online** | [collaboraonline.com](https://collaboraonline.com/) | MPL-2.0 ² | Office editor for Nextcloud, strong on OpenDocument. |
| **Euro-Office** | [euro-office.com](https://www.euro-office.com/) | AGPL-3.0 ³ | The other Office editor for Nextcloud; never both. |
| **Immich** | [immich.app](https://immich.app/) | AGPL-3.0 | Photo and video backup, or its fork [Gallery](https://github.com/open-noodle/gallery) (AGPL-3.0), which keeps the photos in S3. |
| **Forgejo** | [forgejo.org](https://forgejo.org/) | GPL-3.0-or-later | Git hosting and software collaboration. |
| **Jitsi Meet** | [jitsi.org](https://jitsi.org/) | Apache-2.0 | Video calls. |
| **Excalidraw** | [excalidraw.com](https://excalidraw.com/) | MIT | Collaborative whiteboard. |
| **Stalwart** | [stalw.art](https://stalw.art/) | AGPL-3.0 + SELv1 ⁴ | Mail server; opt-in, nothing else needs it ([Mail](doc/mail.md)). |
| **Bulwark** | [github.com/bulwarkmail/webmail](https://github.com/bulwarkmail/webmail) | AGPL-3.0 | Webmail for Stalwart. |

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

A setup wizard opens in your browser, checks every answer before anything is
created, shows what it will do, installs, and hands you the credentials. You
bring a domain of your own and one of:

- a **Hetzner Cloud** account: the VM and its DNS are created for you;
- a **server rented elsewhere** (Contabo, OVH, …): start-to-finish guide for
  [a Contabo VPS with Datalix S3](doc/install-contabo-datalix.md);
- a **machine in your LAN**, optionally reachable from the internet;
- **no internet at all**: an install from a prepared USB bundle
  ([Without internet](doc/local-deployment.md#without-internet)).

Every choice the install asks for is explained in
[Installation](doc/installation.md) and
[Local machines and rented servers](doc/local-deployment.md).

**The install is not the last step.** A fresh cluster has no members, and on an
internet-facing machine SSH and the Kubernetes API are still open. Join the node
and your own computer to the cluster's private network, close those ports, then
invite the members, in that order
([Installation, §9](doc/installation.md#9-after-the-install)).

## Running and updating

Nothing changes a community unless its Operator decides so. Upstream updates are
first verified on Ring 0, a canary cluster with example data; a community then
takes what Ring 0 verified with the Update Desk (`./smallworlds-update`) or by
release tag ([Updates and releases](doc/updates-and-releases.md)). Day-to-day work
and known failures: [Day-2 operations](doc/operations.md); backups and restores:
[Storage and backup](doc/storage-and-backup.md).

## Documentation

| Document | For |
| :--- | :--- |
| [Technical Handbook](doc/README.md) | How SmallWorlds is built, installed, run, updated and developed: the reference behind this page |
| [The Member Network: a guide for members](doc/member-network-guide.md) | Members connecting their devices |
| [Strategy paper](strategy-paper.md) | Why SmallWorlds exists and the principles it follows |
| [Roadmap](Roadmap.md) | Applications and infrastructure planned next |
| [`CONTEXT.md`](CONTEXT.md) | The project's vocabulary (Operator, Ring 0, Member Invitation, …) |
| [`docs/adr/`](docs/adr/) | Decision records: why things are the way they are |

## Contributing

Start with [Developing SmallWorlds](doc/development.md): repository layout, the
rules every change keeps, how to add an application, and the tests.

## License

SmallWorlds' own code is under the [MIT License](LICENSE). The components it
deploys keep their own licenses, listed above.
