[Handbook](README.md) › 12. Updates and releases

# 12. Updates and releases

How a new upstream version gets from its project into a community: Renovate
proposes it, Ring 0 merges, verifies and if necessary takes it back, and each
community's Operator adopts what Ring 0 verified, step by step with the Update
Desk or by release tag. No real community changes without its Operator.

Decisions: ADR 0027 (pinned, compatible releases), 0057 (a release is a tag),
0060 (release rings), 0064 (the Ring 0 Steward), 0065 and 0067 (adopting Ring 0's
verified state; the local Update Desk). Designs:
`plans-and-walkthroughs/design-update-strategy.md` and
`design-per-app-updates.md`. Deep detail lives next to the code: the
[Canary Follower README](../infrastructure/kubernetes/tenants/canary-follower/README.md),
the [Steward README](../admin-tools/canary/steward/README.md) and the
[Update Desk README](../admin-tools/update-desk/README.md).

## 1. Release rings

| Ring | Instance | Data | Follows | Adopted by |
|---|---|---|---|---|
| **0** | the Canary Cluster (`.canary.smallworlds.network`, a rented VPS) | example data, never re-seeded | `main`, automatically | nobody: it is automatic |
| **1** | smallworlds.network | real members | Ring 0's verified commits, usually within days | its Operator, with the Update Desk |
| **2** | every other community | real members | Ring 0's verified commits or release tags, when its Operator chooses | its Operator, with the Update Desk or a Renovate PR in its overlay |

**Ring 0 tests upgrades, not installs.** Ephemeral staging builds a fresh cluster
each time, so it cannot see a migration that breaks existing data, which is how
an update actually hurts a community. Ring 0 runs every supported application at
once, on the same install route as the communities it protects (the Setup
Wizard, `local` target with the host firewall, external S3), keeps its data
across every update, and where two choices exclude each other runs Ring 1's side
(Gallery, Euro-Office). It also keeps both Garage instances and the offsite
replicator running beside its external provider so their updates are verified
too. It runs on its own machine, because cluster-wide components (cert-manager,
CNPG, Traefik, Argo CD) make a canary on a production host a production update.

**Rings 1 and 2 never adopt or roll back automatically.** Adoption is a commit in
the overlay: the audit trail and the rollback point. Most applications migrate
their database forward on start, so an automatic image rollback on a real
community could turn a failed update into lost data. Only Ring 0, which holds no
member data, reverts by itself.

## 2. What runs where

![Where the automatic update process runs](images/auto-updates.svg)

| Part | Runs on | Does | Credentials |
|---|---|---|---|
| **Renovate** | GitHub App (Mend's servers) | one PR per upstream release, at least three days after it was published; labels minor, patch and digest updates of what Ring 0 runs, and the weekly lock file refresh, `ring0-queue`, and majors `ring0-major` (`renovate.json`). It never merges | the App's installation on the base repository |
| **Canary Follower** | Ring 0, namespace `canary-follower` | reads `main` every 5 minutes; verifies each new commit; posts `ring0/verified`; merges one queued PR per green commit; reverts; opens incidents; publishes `ring0.json` | a fine-grained token on the base repository and on Ring 0's overlay; Ring 0 only |
| **Checks Jobs** | Ring 0, cut from suspended CronJobs | the e2e suite with full OIDC sign-ins, `seed.py check` (the example members' data read back), storage checks | the Secret `canary-checks` |
| **Ring 0 Steward** | Ring 0's server, **beside** K3s: a GitHub Actions runner as the Linux user `steward`, running Claude Code | diagnoses an incident, acts on Ring 0, opens fix PRs, prepares majors | ServiceAccount `ring0-steward` (no Secrets, no exec, no Jobs; an admission policy limits it to refreshing and syncing Applications); its own GitHub App; a Claude token in the overlay's secrets |
| **Incidents** | issues in Ring 0's private overlay | the evidence (Ring 0's logs, so never in the public repository) and the incident's state | — |
| **Ring 0 board** | GitHub Pages, <https://smallworlds-project.github.io/smallworlds/> | draws `ring0.json` from the branch `ring-state`; public, read-only | — |
| **Alerts** | Ring 0's Alertmanager → ntfy | `CanaryCommitFailed` (warning), `Ring0NeedsPerson` | `monitoring/smallworlds-notify` |
| **Update Desk** | the Operator's own computer, only while in use | takes a community along Ring 0's verified path (§5) | the Operator's git, kubeconfig and a read-only GitHub token |

Nothing else runs continuously. To watch Ring 0, use the board, the
`ring0/verified` statuses on `main`, the incidents and ntfy.

## 3. One update on Ring 0, start to finish

1. **Proposal.** Renovate opens a PR for an upstream release, at least three days
   after publication, so a withdrawn release never arrives. Renovate's own
   `automerge` stays off (`admin-tools/test-renovate-groups.py` fails otherwise):
   it would land several updates between two verifications.
2. **Merge.** While `main`'s head is verified and nothing else is in flight, the
   follower squash-merges the oldest `ring0-queue` PR that passed its checks. One
   update per commit, so each verdict is about one update. `main` therefore moves
   without a person: pull before working.
3. **Verify.** For the new head the follower
   - backs up every CNPG cluster of a tenant whose database the update may
     migrate (immich, gallery, nextcloud, forgejo, stalwart, keycloak);
   - hard-refreshes and fully syncs every Application and waits until all are
     Synced and Healthy;
   - waits until the node's load settles;
   - smoke-tests every Ingress host from inside the cluster;
   - runs the checks Jobs (fetched at *that* commit, so a change to `e2e-tests/`
     or `admin-tools/canary/` is judged by itself; a broken test stops the queue);
   - waits through 5 quiet minutes without a critical alert;
   - confirms every database's WAL archiving.

   A full cycle takes 20–25 minutes, about 40 updates a day.
4. **Verdict.** `ring0/verified` on the commit: `success`, `failure` (rejected) or
   `error` (could not be judged; retried in an hour, at most three times).
5. **Rejected.** The PR is labelled `ring0-rejected-<fingerprint>` and never
   merged again (a newer upstream release is tried). Then:
   - a plain update is **reverted** at once, by a revert PR the follower merges;
   - an update that touches a migrating tenant is **not** reverted: the way back
     is the pre-update backup, and it becomes an incident;
   - a person's commit gets a revert PR that is not merged, and an incident.
6. **Incident.** An issue in the private overlay, with the evidence. Its kind
   decides whether Ring 0 pauses:

   | Kind | When | Ring 0 |
   |---|---|---|
   | S1 | `main`'s head was rejected and not reverted | pauses |
   | S2 | an error outlasted its retries | pauses |
   | S3 | queued updates, nothing merged for a day | pauses |
   | S4 | a queued PR red or unmergeable for 12 hours | keeps going |
   | R | an update was rejected and reverted | keeps going |
   | M | the oldest major, offered while Ring 0 is idle | keeps going |

7. **Steward.** The follower labels the issue `steward-requested`, and the
   workflow starts on Ring 0's runner. The Steward reads the evidence and the
   cluster, then either acts on Ring 0 (a sync, a deleted pod) or opens a PR
   labelled `steward` with the line `Ring0-Incident: #N`, and answers with a
   comment `<!-- steward-done result=… -->`.
8. **Fix.** With `STEWARD_ARMED` the Steward adds `ring0-queue` to its own PR. The
   follower merges it even though `main` is red (only that PR), and Ring 0
   verifies it like any update. A verified fix closes the incident by itself.
9. **Person.** After three failed attempts, or at once when data is missing after
   a migration or the next step is not the Steward's, the issue is labelled
   `ring0-needs-person` and `Ring0NeedsPerson` reaches ntfy.

**Majors** take the same path from step 6: the follower offers the oldest as an
M incident, the Steward prepares it in a PR of its own (the update plus what
makes it work, from the upstream upgrade notes), and the queue merges that PR.
Majors in `.github/` stay plain PRs for a person, because the Steward may not
change workflows.

### Where a person still decides

- **Protected paths.** A Steward PR touching `e2e-tests/`, `admin-tools/`,
  `tenants/canary-follower/` and its Application, `bases/`, `namespaces.yaml`, the
  node bootstrap, `renovate.json` or `.github/` waits for the owner's approval,
  armed or not. The follower enforces this itself (`PROTECTED_PATHS`), so the
  Steward cannot loosen what judges it.
- **Rights and reach.** So does a Steward PR whose manifests change RBAC, a
  ServiceAccount, a Secret, a NetworkPolicy, privileges or host access, or bring
  another image or source: merging deploys it.
- **Restores** with data missing, and anything the Steward hands over.
- **Merging into `main` by hand.** The ruleset "main: admins only" requires admin
  rights; the follower's merges pass it with its token.

### Switches

| Switch | Where | Effect |
|---|---|---|
| `MERGE_QUEUE`, `AUTO_REVERT` | `tenants/canary-follower/config.yaml` | the follower merges; the follower reverts |
| `INCIDENTS` | same | incidents are opened at all |
| `STEWARD`, `STEWARD_MAJORS` | same | incidents, and majors, go to the Steward (otherwise straight to a person) |
| `STEWARD_ATTEMPTS`, `STEWARD_RUNS_PER_DAY` | same | 3 attempts, 6 runs a day |
| `QUIET_SECONDS` | same | the quiet period, 300 |
| `STEWARD_ARMED` | repository variable on Ring 0's overlay | `true`: the Steward queues its own PRs; otherwise a person adds `ring0-queue` after reading them |
| `STEWARD_MODEL` | same place | optional, the model the Steward runs |

A change in `config.yaml` reaches Ring 0 through `main`, like any commit.

### How far it is proven

| Date | What happened |
|---|---|
| 2026-11-12 | The merge queue merges Renovate's PRs by itself. |
| 2026-11-15 | The Steward runs live, propose-only; its first diagnosis (Keycloak 26.8.2's `kc-admin-api` scope) matched the fix already made by hand. The first major (Forgejo's Redis 8) is prepared and verified. |
| 2026-11-15 | Drill 1: a broken Excalidraw Service port. The Steward diagnosed it correctly but handed it to a person instead of opening its own revert; the prompt was fixed. |
| 2026-11-16 | Drill 2: Bulwark's automatic sign-in switched off. Ring 0 rejected it after 19 minutes; the Steward opened its own revert two minutes later, which the queue merged and Ring 0 verified, and the incident closed itself. `STEWARD_ARMED=true` since. |

## 4. Ring State

With `RING_STATE: "true"` the follower publishes `ring0.json` to the base
repository's branch `ring-state`: what Ring 0 is doing now, each Application's
health, sync state, chart version and images, `main`'s last 25 commits with
their verdicts, and the open PRs. Never merge that branch and never edit it by
hand. The public Ring 0 board (`ring0-board/`, GitHub Pages) and the Operator
Board's Updates tile read it.

## 5. Taking an update to a community: the Update Desk

```bash
cd <base checkout> && git pull
./smallworlds-update --overlay <overlay checkout> --kubeconfig ~/.smallworlds/kubeconfigs/<label>.yaml
```

A local page (same loopback-and-token pattern as the Setup Wizard) that shows
every commit of `main` Ring 0 has verified since the one the community runs, and
takes the community there along **Ring 0's own path**: every step ends on a
`main` commit with `ring0/verified` success, so the community only ever passes
through states Ring 0 ran. It stores no state; where an update stands is read
from the overlay checkout and the cluster each time.

Each action is its own button, and each shows the command it ran:

1. **Plan:** version changes, databases that migrate (with *Back up now*), steps
   to do by hand, how to undo.
2. **Write the overlay change:** rewrites every base ref and adds the generated
   `smallworlds:base-pin` block that pins base Applications saying `HEAD`; renders
   the overlay and refuses if any would still read something else. A base ref
   under any of the base's addresses is recognised, and is written with the
   current one (`admin-tools/lib/base_repo.py`).
3. **Commit** with `Base-Pin:` / `Base-Pin-From:` trailers, **Push**, **Move the
   root pin**, then it **follows the rollout** until every Application is Synced
   and Healthy. **Undo** reverts to `Base-Pin-From`, refused when the step
   migrated a database (then it is a restore, [chapter 9](storage-and-backup.md),
   "Rolling an update back").

**A change of your own** (a patch or value edited in the overlay checkout) goes
the same way without a terminal: the Desk lists it under *Changes of your own*,
commits the files the Operator ticks with their message once the kustomizations
they are in render, and then offers **Push** and **Move the root pin**. It has no
Undo; reverting it is another change. **Bring in origin/main** fast-forwards a
checkout that is behind; the Desk never merges or rebases.

It needs the base checkout the community was installed from, the overlay
checkout with push access, `kubectl` access (once the admin ports are closed,
over the Private Network) and any GitHub token for reading Ring 0's older
verdicts (`gh auth login` or `GH_TOKEN`). An overlay that follows `HEAD` (Ring
0's) has no path: the Desk only rolls out its own changes, and taking steps needs
the overlay pinned to the commit it runs first; an overlay on a release tag starts its
path at that tag and names commits afterwards, at which point its Renovate
Follow Policy goes quiet. Nothing announces waiting steps yet; the Operator
Board lists the Desk under *Updates* with this command.

Three data files beside the manifests feed it (no cluster applies them):

| File | Holds | Rule |
|---|---|---|
| `infrastructure/kubernetes/update-units.yaml` | which tenants and Applications form one Update Unit; everything not listed is Platform | a new tenant that belongs to an application goes into its unit |
| `infrastructure/kubernetes/operator-steps.yaml` | manual steps, keyed by first-parent commit | **a change that needs the Operator adds its entry in the same PR** |
| `infrastructure/kubernetes/upgrade-stops.yaml` | versions an update must not skip, such as each Nextcloud major | — |

Tests: `admin-tools/test-update-desk.sh` (a base repository built in a temporary
directory, a fake `kubectl`).

## 6. Release tags

A release is a Git tag; there is nothing to build, sign or attach (ADR 0057).
Communities that prefer releases to steps adopt tags.

**Adopting a tag by hand:** move every pinned reference in the overlay and
commit; `admin-tools/bump-overlay-release.sh <overlay> <from-tag> <to-tag>` does
it, including `overlay-config.yaml` and the migrations a release needs
(applications that joined the always-installed set, new patches). Nothing is
committed; review with `git diff`. Then move the root pin. Rollback is reverting
that commit, unless the release migrated a database.

**The Follow Policy.** The overlay's `renovate.json` (rule
`smallworlds:follow-policy`, written by the setup) has the Renovate GitHub App
open one PR that bumps the base tag when the policy says it is due: on the day,
after two weeks (default), fixes now and the rest after two weeks, or never. A
major release always comes as its own PR. Renovate never merges it; the merge is
the Operator's decision. To enable it, install the Renovate App on the overlay
repository only.

Avoid `?ref=HEAD` in an overlay: Argo CD re-pulls a floating ref
non-deterministically, and nobody can tell what is running.

## 7. Cutting a release

**1. Review the bootstrap pins.** Most releases leave
`infrastructure/bootstrap-pins.env` alone; confirm it still matches upstream:

```bash
admin-tools/test-bootstrap-pins.sh --online
```

To move K3s or Argo CD, change version, URL and digest together, computing the
digest from the official source (`curl -fsSL "<url>" | sha256sum`). Pin the K3s
installer by commit (`https://raw.githubusercontent.com/k3s-io/k3s/<commit>/install.sh`),
never `https://get.k3s.io`. When Argo CD moves, update its image in
`infrastructure/golden-image/images.txt` too.

**2. Tag.**

```bash
./admin-tools/bump-version.sh patch              # fixes only
./admin-tools/bump-version.sh minor              # a feature update or a migration
./admin-tools/bump-version.sh major              # every Operator must act
./admin-tools/bump-version.sh minor --security   # carries a security fix: no 72-hour wait
```

The kind is what an Operator reads from the number, so choose it by what the
release asks of them. The release is cut from the newest commit of `main` that
has been `ring0/verified` for at least 72 hours (a full backup cycle, every
nightly job twice; `admin-tools/lib/ring0_gate.py`), which need not be `main`'s
head; with `--security`, from the newest verified one. If none qualifies, nothing
is tagged and the script says why for each recent commit. In a real emergency,
`SMALLWORLDS_RELEASE_GATE=off SMALLWORLDS_RELEASE_GATE_REASON="<why>"` cuts from
`main`'s head and writes the reason into the tag. The tag sits on a commit beside
`main` in which the base's Applications say `targetRevision: <tag>`
([chapter 4](gitops.md), §3).

**3. Write the release notes.**

```bash
./admin-tools/release-notes.py v1.2.45 v1.2.46 > notes.md   # previous tag, new tag
gh release create v1.2.46 --title "SmallWorlds v1.2.46" --notes-file notes.md
```

The draft fills in what the repository knows: the kind, the Ring 0 verdict, every
image and chart that moved per application, the commits behind them, platform and
bootstrap-pin changes, and which variants Ring 0 soaked. A person adds, per
application, what changes for members, whether the database migrates, how to roll
back, and opt-in features. Renovate copies the notes into the PR it opens in
every overlay: they are what an Operator reads before merging.

**4. Nothing else.** Publishing deploys nothing; communities adopt the tag when
they choose (§6).

## 8. Tests

| Test | Covers |
|---|---|
| `tenants/canary-follower/tests/` | the follower: verification, merge queue, incidents, Ring State |
| `admin-tools/test-update-desk.sh` | the Update Desk |
| `admin-tools/test-bump-version.sh` | the release gate and the release commit |
| `admin-tools/test-bump-overlay-release.sh` | moving an overlay between tags |
| `admin-tools/test-release-notes.py` | the release-notes draft |
| `admin-tools/test-renovate-groups.py` | Renovate's grouping and labels; no `automerge` |
| `admin-tools/test-pre-update-backup.sh` | the pre-update backup hook |
