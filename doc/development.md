[Handbook](README.md) › 14. Developing SmallWorlds

# 14. Developing SmallWorlds

How the repository is organised, the rules a change has to keep, how to add an
application, and how changes are tested before and after they merge.

**`main` moves by itself.** Ring 0's merge queue merges Renovate's updates one at
a time ([chapter 12](updates-and-releases.md)). Pull before you start, work on a
branch, and expect `main` to have moved when you open the pull request.

## 1. Repository layout

```
smallworlds-setup, smallworlds-init.sh, smallworlds-update   entry points
infrastructure/
  terraform/            Hetzner VM, volumes, firewall, DNS (production, dev)
  terraform-staging/    the ephemeral VM of test-pr-locally.sh
  cloud-init/           the K3s + Argo CD bootstrap template both roots share
  local/                the same bootstrap for any Linux machine, over SSH
  bootstrap-pins.env    K3s and Argo CD versions, URLs and SHA-256s
  golden-image/         a pre-baked snapshot that speeds up staging
  keycloak-spi/         the Keycloak extension (link endpoint, join's token, theme)
  kubernetes/
    kustomization.yaml  the base root
    apps/               one Argo CD Application per component, and raw alert rules
    bases/              shared Kustomize components (init jobs, policies)
    tenants/<name>/     per-component manifests
    update-units.yaml, operator-steps.yaml, upgrade-stops.yaml   Update Desk data
admin-tools/            installer helpers, generators, Update Desk, Setup Wizard,
                        canary tooling, restore tools, and the tests
e2e-tests/              Playwright suite run against a live cluster
ring0-board/            the public Ring 0 board (GitHub Pages)
doc/                    this handbook
docs/adr/               decision records;  docs/agents/  agent conventions
plans-and-walkthroughs/ designs and walkthroughs
.scratch/               the local issue tracker (docs/agents/issue-tracker.md)
```

The sources of the explainer videos live in a repository of their own,
[explainer-video](https://github.com/smallworlds-project/explainer-video).

## 2. Rules every change keeps

**Contracts**

- **OIDC credentials** come from `keycloak-secret` (`clientId`, `client-secret`),
  written by `bases/keycloak-client-job`. Never a per-tenant secret name
  (`.agents/AGENTS.md`).
- **S3 coordinates** (endpoint, region, bucket, key) come from the `garage-secret*`
  Secrets, never a hard-coded Garage address. A consumer that cannot read a Secret
  gets a patch in `generate_storage_patches.py` and a case in
  `test-object-storage.py` ([chapter 4](gitops.md), §5).
- **Secret values never go into Git** (ADR 0010). The installer plants them.
- **The password Secret of a CNPG managed role** carries the label
  `cnpg.io/reload: "true"`. Without it CNPG does not notice a Secret that appears
  after the cluster was reconciled, and the role is never created.
- **The base repository's address** is in `admin-tools/lib/base_repo.py`
  (moved to `smallworlds-project` on 2026-12-07, ADR 0070): `SLUG`
  for URLs a tool writes, and `SLUGS` for every address the base has had. A tool
  that reads an overlay, a rendered Application or a cluster recognises all of
  `SLUGS`. Release tags are immutable, so old addresses stay in use. Never
  write a single owner into a pattern that recognises the base. The services
  that run in the cluster cannot import it and keep their own list:
  `FORMER_REPOS` (Canary Follower) and `FORMER_BASE_REPO_URLS` (Operator Board).

- **The repository stays small.** For every application in an overlay, Kustomize
  downloads the whole repository, not just that application's directory. Shrink a
  screenshot before adding it, and keep recordings and video sources elsewhere.
  `test-repository-size.py` holds the limits.

**Things that must change together**

| When you change | Also change |
|---|---|
| the cloud-init template | `bootstrap-local-node.sh`, and the other way round |
| a port in `hcloud_firewall` | `FIREWALL_TCP_PORTS`/`FIREWALL_UDP_PORTS` in `smallworlds-init.sh` (the host firewall) |
| an application's subdomain | the four maps ([chapter 5](networking.md), §5); a core subdomain also both CoreDNS lists and the hosts snippet |
| an operator interface | a router pair (`operators` alone; `websecure` with the LAN allow-list), a host patch per Ingress in `generate_domain_patches.py` ([chapter 6](hardening.md), §1), and a new hostname in `OPERATOR_NAMES` in `tenants/headscale/private-gateway-enroll-job.yaml` (`docs/adr/0071`) |
| anything that writes a DNS record | an answer for DNS kept by hand: print the record |
| something the Operator must do by hand on update | an entry in `operator-steps.yaml`, in the same PR |
| `tenants/immich` | render `tenants/gallery` too: Gallery is Immich plus patches (ADR 0054) |
| a Keycloak upgrade | the two copied theme files, then `live-keycloak.sh` |
| a user-visible behaviour | the chapter of this handbook that describes it |

**Versions**

- Pin every image to a version or digest, never `latest`. Init jobs use
  `alpine/k8s:<version>`. A digest is the index's (`skopeo inspect --raw`
  of the tag), never one platform's manifest: an arm64 Offline Bundle cannot
  take an amd64-only pin ([chapter 3](local-deployment.md), "Without internet").
- K3s and Argo CD come only from `bootstrap-pins.env`; never fetch
  `https://get.k3s.io` or a branch URL in a bootstrap path.
- Never add `targetRevision: <tag>` on `main`; the release does it
  ([chapter 4](gitops.md), §3).
- Never turn on Renovate's `automerge`.

**Protected paths.** `e2e-tests/`, `admin-tools/canary/`,
`tenants/canary-follower/`, `renovate.json` and `.github/` decide what Ring 0
accepts. A change there is what Ring 0 runs on its next commit, so a broken test
stops the merge queue, and a Steward PR touching them waits for the owner.

## 3. Services without an image build

`join`, `pod-gateway`, `canary-follower` and `operator-board` share one pattern:
**Python 3.14 standard library only, no third-party packages, no Dockerfile.** The
source is mounted from a ConfigMap (`configMapGenerator`) into a stock
`python:3.14-slim` image and run as `python -u /app/main.py`, with
`PYTHONPATH=/app` set explicitly (ConfigMap volumes link through a timestamped
`..data` directory, which breaks default imports). Editing a module is editing
the file; Kustomize regenerates the ConfigMap with a new hash and the pod rolls.
ConfigMap keys are flat, so **every source and static file is listed in
`configMapGenerator`**, and each service has a test that checks it.

The Setup Wizard and the Update Desk follow the same constraint on the
Operator's machine: standard library, plain HTML/CSS/JS, no bundler, a
single-use page on `127.0.0.1` behind a token.

No AI agent runs inside any cluster. The Ring 0 Steward runs beside Ring 0's K3s
in a GitHub Actions workflow and acts on Ring 0 only (ADR 0063, 0064).

## 4. Adding an application

| Step | Where |
|---|---|
| Tenant directory with pinned images, an Ingress with `cert-manager.io/cluster-issuer: letsencrypt-prod`, `cert-manager.io/private-key-algorithm: ECDSA` and a `tls` block | `tenants/<name>/` |
| Homepage annotations (`gethomepage.dev/enabled: "true"`, group, icon) for something members open; `"false"` for a backend reached through another application or a client | the Ingress |
| `edge-protection` middlewares on public routers | `bases/edge-protection` |
| If it faces the internet: egress limited to what it needs, with its case in `test-app-egress.py` | `bases/app-egress` |
| OIDC: `bases/keycloak-client-job` with `REDIRECT_URIS`, reading `keycloak-secret` | the tenant's kustomization |
| Object storage: `bases/garage-init-job` and `setup-rbac` | same |
| What those jobs may reach outside the tenant: its namespace in the bindings for `setup-oidc-sa` and `setup-storage-sa` | `namespaces.yaml`; `admin-tools/test-setup-rbac.py` names a missing one |
| A CNPG cluster: barman `ObjectStore`, `ScheduledBackup`, `enablePodMonitor`, `bases/db-network-policy`, and `bases/pre-update-backup` with both `replacements` | same; [chapter 9](storage-and-backup.md) |
| File data not in S3: `bases/pv-backup-job` | same |
| The Application, with a wave chosen by what it depends on | `apps/<name>.yaml` |
| Selectable at install | `OPTIONAL_APPS` in `prepare-community-repo.sh`, the wizard's catalogue |
| Its subdomain in the four maps | [chapter 5](networking.md), §5 |
| Its Update Unit | `update-units.yaml` |
| An e2e spec, shallow and full-OIDC | `e2e-tests/tests/` |
| Ring 0: add it to Ring 0's overlay, so its updates are verified | Ring 0's overlay |
| The README's application table, and a note on its pitfalls | `README.md`, `doc/tenant-<name>.md` |

## 5. Tests

**Before a pull request**, on your machine. None of these needs a cluster:

| Area | Test |
|---|---|
| Installer | `test-noninteractive-install.sh`, `test-hetzner-placement.sh`, `test-bootstrap-pins.sh`, `test-local-bootstrap-preflight.sh`, `test-gitops-bootstrap-ordering.sh`, `test-offline-bundle.py`, `test-export-community-data.py`, `test-offline-repository.py`, `test-offline-install.py`, `test-offline-restore.py`, `test-offline-stick.sh` |
| Setup Wizard | `test-setup-wizard.sh` (the browser half needs `npm ci` in `e2e-tests/`) |
| Overlay generators | `test-generate-domain-patches.py`, `test-object-storage.py`, `test-member-network-patches.py` |
| Network limits | `test-app-egress.py`; `bases/app-egress/tests/live.sh` (K3s in Docker) after changing the rules |
| External storage keys | `test-rotate-storage-key.py` |
| Platform services | `test-join.sh`, `test-operator-board.sh`, `test-pod-gateway.py`, `tenants/canary-follower/tests/`, `tenants/member-network/tests/` |
| Updates and releases | `test-update-desk.sh`, `test-bump-version.sh`, `test-bump-overlay-release.sh`, `test-release-notes.py`, `test-renovate-groups.py`, `test-pre-update-backup.sh` |
| Mail | `test-stalwart-dns-push.py` |
| Repository size | `test-repository-size.py` |
| Backups | `nas-backup/`: `python3 -B -m unittest` in that directory (needs `rclone` and `boto3`; tested with rclone 1.71 and 1.73, and in CI with the NAS's Python 3.11) |

All under `admin-tools/` unless a path is given.

**Validating manifests:**

```bash
bash -n <script.sh>
kubectl kustomize --enable-helm infrastructure/kubernetes/tenants/<name>
terraform validate                                     # in infrastructure/terraform or terraform-staging
python3 -c 'import json;json.load(open("renovate.json"))'
```

A render is not validation. A new kind of manifest is dry-run against Ring 0
(`kubectl apply --dry-run=server -f -`) before the pull request.

**On a real cluster before merging:** `./admin-tools/test-pr-locally.sh <branch>`
provisions a throwaway Hetzner VM (`infrastructure/terraform-staging/`), decides
from the diff whether to deploy every application or only the affected ones,
points the manifests at the branch, deploys, waits for every Application to be
Healthy, patches `/etc/hosts` and runs the e2e suite. It restores the checkout and
destroys the VM on exit (`KEEP_VM=1` keeps it). Needs `HCLOUD_TOKEN`.
Staging builds a fresh cluster and cannot see a migration; that is Ring 0's job.

**After merging:** Ring 0 verifies every commit of `main` with the full suite
([chapter 12](updates-and-releases.md), §3).

## 6. The e2e suite (`e2e-tests/`)

Playwright and TypeScript, run against a live cluster. It provisions test users
the way real members are onboarded (an action-token link, a virtual passkey) and
exercises each application.

```bash
cd e2e-tests && npm ci && npx playwright install chromium
./run-smoke-tests.sh <domain> [keycloak-admin-password]   # reads the password via kubectl if omitted
npx playwright test tests/02-nextcloud.spec.ts            # one spec
npx playwright show-report reports/html
```

| Depth | How | Verifies |
|---|---|---|
| Shallow (default) | `./run-smoke-tests.sh <domain>` | each application redirects into Keycloak's authorize endpoint: client configuration, secrets, issuer, DNS. Sign-in round trips are reported `skipped`, which is expected |
| Full OIDC | `FULL_OIDC=1 ./run-smoke-tests.sh <domain>` | complete sign-ins and the applications' authenticated pages. Needs certificates the applications trust, so not ephemeral staging |

Other variables: `DOMAIN`, `KC_ADMIN_PASS`, `HEADED=1`, `SLOWMO=<ms>`,
`SKIP_PROVISION=1` (reuse the `sw-test-*` users), `KUBECONFIG`. Specs are numbered
by area: 01 Keycloak, 02 Nextcloud, 03 Bulwark, 04 Immich, 05 Forgejo,
06 Excalidraw, 07 Jitsi, 09 pod archive, 10 join, 11 operator entrypoint,
12 Guest Paths, 13 Operator Board; `auth.setup.ts` provisions the shared sign-in
state. The suite needs Keycloak's admin API, which is private, so
`run-smoke-tests.sh` reaches it through a `kubectl port-forward`.

## 7. Where decisions and work are recorded

- **Decisions** go into `docs/adr/` as a new record; a superseded one moves to
  `docs/adr/superseded/` and keeps its words.
- **Words** are defined in `CONTEXT.md`.
- **Issues and plans** live as Markdown under `.scratch/`
  (`docs/agents/issue-tracker.md`, triage labels in `docs/agents/triage-labels.md`).
- **This handbook** describes what is built. A change that alters behaviour
  updates its chapter in the same pull request; designs that are not built stay
  in `plans-and-walkthroughs/`.
