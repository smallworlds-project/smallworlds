---
status: accepted
---

# The base lives in the smallworlds-project organisation

Since 2026-12-07 the base repository is
`https://github.com/smallworlds-project/smallworlds`. Until then it was
`https://github.com/stephan271/smallworlds`, a personal account. The repository
was transferred, not copied: issues, pull requests, tags, Actions secrets and
variables, the self-hosted runner and the Pages site came along.

Everything the base writes names the new address: the Argo CD Applications
in `apps/` and the root app, the installer's overlay, the Update Desk, the
release script, the offline tools, the setup wizard and Terraform's defaults.
Everything that reads an overlay, a rendered Application or a cluster also
recognises the old address.

## Why

- **The project outlives one person's account.** An organisation can have a
  second owner. A personal account cannot be handed on, and if it is renamed or
  closed every install loses its base.
- **One public identity.** The project gets its own profile, contact address
  (`contact@smallworlds.network`) and member list, separate from the
  maintainer's own repositories.
- **Permissions per repository.** The Steward's GitHub App, Renovate and future
  maintainers are granted access in the organisation, one repository at a time.

## Consequences

- **`stephan271/smallworlds` must never be created again.** GitHub redirects
  the old address (git, `raw.githubusercontent.com`, the REST API) only while no
  repository has that name. Every release tag up to the move names the old
  address in its Applications, tags are immutable, and existing overlays,
  running clusters and offline bundles carry it. A new repository under that
  name would silently replace the base for all of them.
- **Both addresses, for good.** `admin-tools/lib/base_repo.py` holds `SLUG`
  (written) and `SLUGS` (recognised). In-cluster services cannot import it and
  keep their own former list: `FORMER_REPOS` (Canary Follower) and
  `FORMER_BASE_REPO_URLS` (Operator Board). A pattern that recognises the base
  never names a single owner (`doc/development.md` §2).
- **Overlays move on their next update.** An Update Desk step rewrites every
  base ref with the current address. `bump-overlay-release.sh` moves only the
  refs and leaves the address as it is, which works through the redirect.
  Renovate's rules in an overlay written before
  the move match the old address only, so the old overlays need their
  `renovate.json` regenerated or edited by hand.
- **What the transfer did not carry.** The Pages site moved to
  `https://smallworlds-project.github.io/smallworlds/` without a redirect. The
  branch ruleset's bypass list came over empty and had to be set again. A
  fine-grained token acts for one owner only, so tokens that reach both the
  base and a personal overlay must be replaced. The REST API answers writes to
  the old path with `307`, which Python's `urllib` does not follow for
  `POST`/`PUT`. Writers therefore use the new address, not the redirect.
