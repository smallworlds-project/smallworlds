# SmallWorlds Roadmap

What SmallWorlds offers today and what is planned next: applications, social
media, deployment targets and infrastructure. Why the project exists and the
principles it follows are in the [strategy paper](strategy-paper.md).

## Checklist semantics

- **✅ Initial implementation exists** means a first implementation exists in this repository. It is not a claim that the capability is production-ready, fully documented, or complete.
- **⬜ Planned — no initial implementation yet** means no initial implementation exists yet.

## Applications

### Available today

Each is optional; components and licenses are listed in the [README](README.md#what-a-community-gets).

| Need | Application |
| :--- | :--- |
| Files and collaboration | ✅ Nextcloud |
| Office documents | ✅ Collabora Online **or** Euro-Office, inside Nextcloud |
| Photos and videos | ✅ Immich **or** its fork Gallery, which keeps the photos in S3 |
| Git and software collaboration | ✅ Forgejo |
| Video calls | ✅ Jitsi Meet |
| Whiteboard | ✅ Excalidraw |
| Mail | ✅ Stalwart with the Bulwark webmail (opt-in) |
| Personal archive at home | ✅ Pod gateway: an append-only copy of a member's data on their own device |

### Data Analysis
- **⬜ Planned — no initial implementation yet.**
- **Target:** **JupyterHub**
  - *Details:* Multi-user server for Jupyter notebooks. This will allow users to spin up their own data analysis environments in Python, R, or Julia with persistent storage backends tied to the cluster.

### Publication Editing
- **⬜ Planned — no initial implementation yet.**
- **Target:** **ShareLaTeX / Overleaf Community Edition**
  - *Details:* Real-time collaborative LaTeX editor. Essential for academic and professional publication authoring. The open-source community edition provides a solid foundation for robust document compilation.

### Software Project Management
- **⬜ Open — Plane was removed on 2026-11-11 ([`docs/adr/0061`](docs/adr/0061-plane-is-removed-until-a-replacement-is-chosen.md)); a replacement is still to be chosen.** Until then, Forgejo's issues and project boards cover the basics.
- **Previous choice:** **Plane** (previously Taiga)
  - *Why it was chosen:* Plane is the modern default for self-hosted agile PM: full self-hosting with no user or feature limits in the Community Edition, a rapid development pace, and Scrum/Kanban boards, sprints, user stories, and issues — providing a more comprehensive planning interface than Forgejo's built-in issue tracking. We moved away from **Taiga** because Kaleidos, the company behind it, has wound down; its designated successor **Tenzu** shipped its first stable release in September 2025 but is still far from Taiga's feature parity. If deep waterfall/Gantt planning is ever needed, **OpenProject** is the heavier alternative.

### Wiki Documentation
- **⬜ Planned — no initial implementation yet.**
- **Recommendation:** **Outline** (or **Docmost**)
  - *Why:* **Outline** offers an ultra-modern, Notion-like collaborative editing experience and is actively maintained. It depends on PostgreSQL and Redis and requires an OIDC provider like Keycloak — which we already run — making it a natural fit for our stack. **Docmost** is a lighter, very actively developed alternative worth evaluating. We moved away from **Wiki.js**, our earlier pick, because its development has stalled: the v3 rewrite has had "no ETA" since a 2022 developer preview, v2 is in maintenance mode, and the main repository has seen little recent activity, while Outline, Docmost, and BookStack are all actively developed.

### Open Notebook
- **⬜ Planned — no initial implementation yet.**
- **Target:** **Open Notebook** ([github.com/lfnovo/open-notebook](https://github.com/lfnovo/open-notebook))
  - *Details:* An open-source, privacy-focused alternative to Google's Notebook LM. Allows users to organize notes and run local or API-based LLMs against their personal data without sending data to external, non-sovereign clouds.

---

## Social Media

Fact-checking and ethical alignment should be fundamental components of all social media applications within this ecosystem. Unsolicited advertisements must be entirely avoided; instead, users should have full control, actively opting in for advertisements that align with their interests.

Furthermore, all supported social media applications must deliberately avoid the "race to the bottom"—a phenomenon where platforms compete for user engagement at any cost, often sacrificing ethical standards, user well-being, and content quality. This destructive competition has led to the widespread implementation of manipulative features such as:

- Autoplay to keep users passively consuming content
- Infinite scrolling to eliminate natural stopping points
- Emotionally charged content designed to provoke outrage or addiction

To counteract these issues, social media apps in this project must reject these exploitative tactics and prioritize a healthier, more transparent, and user-centric digital experience. The goal is to create platforms that foster meaningful interactions, support informed discourse, and respect users' time and mental well-being.

### Messaging
- **⬜ Planned — no initial implementation yet.**
- **Recommendation:** **Matrix (Synapse server + Element client)**
  - *Details:* While Signal is secure, it relies on centralized servers and phone numbers. Matrix is a fully decentralized, federated standard. By hosting a Matrix homeserver, users truly own their data and conversations. It seamlessly integrates into a self-hosted ecosystem and serves as a privacy-respecting alternative to WhatsApp or Telegram.

### News Sharing and Microblogging
- **⬜ Planned — no initial implementation yet.**
- **Recommendation:** **Mastodon**
  - *Details:* The gold standard for self-hosted, federated microblogging (ActivityPub protocol). Mastodon strictly enforces chronological feeds with no algorithmic manipulation, no ads, and no addictive dark patterns, making it the perfect decentralized alternative to X/Twitter.

### Image Sharing
- **✅ Initial implementation exists:** **Gallery** (or Immich).
  - *Details:* Members share albums with each other, and a share link opens an album to people outside the community without an account ([`doc/tenant-immich.md`](doc/tenant-immich.md)). There is no feed, no ranking and no advertising: photos reach the people they are shared with. **Pixelfed** stays an option if a federated public timeline is ever wanted.

### Video Sharing
- **⬜ Planned — no initial implementation yet.**
- **Recommendation:** **PeerTube**
  - *Details:* A federated video streaming platform. It uses peer-to-peer networking (WebTorrent) to share the bandwidth load among viewers, meaning a small, self-hosted server can deliver video effectively without massive infrastructure costs. It replaces YouTube while avoiding autoplay and algorithmic rabbit holes.

---

## Deployment targets

- **✅ Hetzner Cloud:** the VM, volumes, firewall and DNS created by Terraform ([Installation](doc/installation.md)).
- **✅ A machine in the LAN:** a home server or other on-premises hardware, reachable at home only or also from the internet ([Local machines and rented servers](doc/local-deployment.md)).
- **✅ Other providers:** a server rented anywhere is the LAN target with its own host firewall ([ADR 0055](docs/adr/0055-a-rented-server-is-the-local-target-with-its-own-firewall.md)); DNS can be kept by hand ([ADR 0056](docs/adr/0056-dns-can-be-kept-by-hand.md)) and object storage can be an external S3 provider ([ADR 0053](docs/adr/0053-object-storage-is-in-house-or-external.md)). Provider-specific Terraform modules are not planned.
- **✅ Without internet:** install and run from a prepared USB bundle ([ADR 0069](docs/adr/0069-a-community-can-be-installed-and-run-without-internet.md)).

## Infrastructure

The earlier vision was a fully autonomous cluster, run by an AI agent inside it.
It was dropped: the in-cluster agents were removed in November 2026
([ADR 0063](docs/adr/0063-hermes-and-remediation-are-removed.md)), and the
direction now is automation the Operator stays in charge of. Nothing changes a
community unless its Operator decides so.

### Backups
- **✅ Initial implementation exists:** continuous PostgreSQL archiving, daily Velero backups, a backup volume kept apart from the operational one, offsite replication, and members' own archive devices at home (the pod gateway) ([Storage and backup](doc/storage-and-backup.md)).
- **⬜ Open:** the restore drills that have not been run yet, listed in Storage and backup.

### GitOps
- **✅ Initial implementation exists:** Argo CD and Kustomize; every component is declared in Git, and the bootstrap installs pinned, checksummed versions ([ADR 0057](docs/adr/0057-bootstrap-inputs-are-pins-in-the-repository.md)).

### Observability and alerting
- **✅ Initial implementation exists:** Prometheus, Alertmanager, Grafana, Loki and Alloy; alerts reach the Operator by push notification and a heartbeat ([ADR 0049](docs/adr/0049-mail-is-opt-in-and-notification-is-not-mail.md)); one read-only Operator Board ([ADR 0068](docs/adr/0068-one-read-only-operator-board-leads-to-every-operator-tool.md)).

### Verified updates
- **✅ Initial implementation exists:** Renovate proposes updates; Ring 0, a canary cluster, verifies every commit on `main` and merges the next update by itself ([ADR 0060](docs/adr/0060-updates-move-through-three-release-rings.md)). When Ring 0 is stuck, the Ring 0 Steward, an agent beside Ring 0 that acts only through pull requests, fixes forward ([ADR 0064](docs/adr/0064-a-stuck-ring-0-is-handed-to-an-agent-that-acts-on-ring-0.md)).
- **✅ Initial implementation exists:** communities adopt what Ring 0 verified with the local Update Desk ([ADR 0067](docs/adr/0067-operators-follow-ring-0s-path-from-a-local-update-desk.md)).
- **⬜ Planned:** adopting updates per application rather than all at once ([ADR 0065](docs/adr/0065-communities-adopt-ring-0s-verified-state-per-application.md), proposed).

### Mail without a mail server
- **⬜ Planned:** the target design of [ADR 0049](docs/adr/0049-mail-is-opt-in-and-notification-is-not-mail.md), described in [`doc/mail.md`](doc/mail.md), is largely not built.
