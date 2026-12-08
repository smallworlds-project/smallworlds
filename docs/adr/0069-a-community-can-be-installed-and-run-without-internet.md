---
status: accepted
---

# A community can be installed and run without internet

An Operator can install a Cluster Node on a network with no internet access and
keep it working there for every member on that network. Three admin tools do
it, two while the internet is still there and one after:

1. **The Offline Bundle** (`admin-tools/make-offline-bundle.py`, online): every
   file any SmallWorlds install downloads, for **every** Platform Service and
   Community Application the base supports, for one architecture: linux/amd64
   or linux/arm64.
2. **The data export** (online): the community's Recovery Points, in the form
   the restore procedures of `doc/storage-and-backup.md` §7 already read.
3. **The offline install** (offline): K3s, Argo CD and the community from the
   bundle, then the data from the export.

The offline cluster runs Argo CD exactly as every other cluster does. What
changes is only where Argo CD, K3s and the applications get their files from:
**no git hosting, chart repository or image registry is run**, on the node or
anywhere else. This revives the roadmap of `docs/adr/superseded/0028`, in a
different shape: the bundle is something an Operator makes from a checkout,
not an artifact attached to each release.

## Why

A family or a small group on one LAN should not lose its photos, files and
calls when the internet connection goes, and should be able to set the system
up again without one. Today an install needs the internet at every step:

- the bootstrap downloads K3s and Argo CD on the node (`docs/adr/0057`);
- Argo CD reads the GitOps Overlay and the base from GitHub, and kustomize
  fetches remote bases and Helm charts each time it renders;
- images come from six registries;
- two applications download while running: Nextcloud installs `user_oidc` and
  the office connector from its app store, and Immich (or Gallery) fetches its
  machine-learning models from Hugging Face on first use;
- certificates come from Let's Encrypt through Hetzner DNS, and a self-signed
  issuer is no substitute: it breaks single sign-on and passkeys
  (`doc/local-deployment.md`, "TLS").

## How it works

### What the bundle holds

- The base repository as a `git bundle`, at the commit the Operator chose.
- Every Helm chart, both those named by `helmCharts` in a kustomization and
  those named by an Application, with the place each one is used.
- The K3s binary, its air-gap image archive and installer, and the Argo CD
  manifest, checked against the Bootstrap Pins. They are byte for byte what an
  online install verifies, and the offline install checks them again.
- One archive per container image (below).
- Nextcloud's app-store apps for the bundled Nextcloud version, and the
  machine-learning models. Offline they are put on the node and reach the
  Pods from there: Nextcloud's apps through an init container that copies
  each missing one into its apps directory, the models as Gallery's model
  cache.

It holds **all** applications rather than those one GitOps Overlay selects, so
which applications a community runs, and under which domain, is decided at
install time, offline. Measured at `0f818c2`: 13 charts and 67 images, 10.5 GB
of images and about 11–12 GB in all. Euro-Office alone is 2.5 GB.

It holds no Cluster Secrets and no Recovery Points.

### No servers

**Charts.** Kustomize renders from a chart it finds beside the kustomization
(`charts/<name>-<version>/<name>`) without touching the network. Rendered that
way in a network namespace with no interface, Nextcloud and Keycloak came out
byte for byte the same as online. The offline install puts every chart in that
place and turns each Application that names a chart repository into one that
reads the same chart from a path. Argo CD therefore renders exactly as it does
online, with the cluster's API versions, sync waves and hooks.

Rendering everything in advance was considered and rejected. It would fix the
domain and the choice of applications when the bundle is made, it would need
the cluster's API versions before the cluster exists (charts emit some
resources only when an API is present), and it would deploy something
different from what Ring 0 verifies.

**Git: the Offline Repository.** The offline install writes one repository on
the node. It holds the GitOps Overlay, written by the same generators the
online route uses (`prepare-community-repo.sh`), with every remote reference
rewritten to a path in the same repository, and the base tree with the charts
beside it. A single pod, which K3s starts from its own manifests directory
before Argo CD exists, serves it to Argo CD. It runs `git daemon` (`git://`)
in Argo CD's own image. Plain HTTP would not do: Argo CD resolves revisions
with go-git, which reads only the smart protocols.

**Images.** Each image is an OCI archive holding the image's index or manifest
list byte for byte, with only the instance for the bundle's architecture
present. The digest a manifest pins therefore stays valid. The offline install
imports each archive with `ctr images import --platform linux/<arch>`, adds the
digest reference and
pins the image so the kubelet never collects it. It does not use K3s's own
import directory (next section), not even for K3s's own images. An admission
policy makes every container's pull policy `IfNotPresent`, because `Always`
asks the registry at every start, and offline that fails even though the
image is present.

### Certificates, names and time

- **Certificates come from a Cluster CA.** cert-manager issues them from a CA
  issuer published under the name `letsencrypt-prod`, as the self-signed issuer
  already is, so no Ingress changes. The root key stays on the node, readable by
  root only, so the issuing CA renews without the Operator; unlike
  `docs/adr/superseded/0034`, which kept it off the cluster. To bound what a
  leaked key can do, the root is name-constrained to the community's domain:
  it cannot vouch for any other website. The root is installed once on each
  member's device and in the trust store of every application that calls
  another over HTTPS. Single sign-on depends on that: OIDC discovery fails on
  an untrusted certificate. Certificates are long-lived, so nothing waits on a
  renewal. Every Pod is given the root by an admission policy that mounts it
  from the node (one node, so a host directory reaches every namespace; K3s
  1.36 does not serve ClusterTrustBundle), at the system bundle's path and
  through the variables Go, OpenSSL, Python, Node and Deno read. Nextcloud's
  HTTP client keeps its own bundle and imports the root in its OIDC job.
- **Names**: the LAN-only route as it is today: the `coredns-custom` override in
  the cluster and the hosts line (or the router's DNS) on devices.
- **Time**: the network must provide it (the router, or the node itself as an
  NTP server). Sign-in tokens and certificates depend on clocks that agree.
- **Object storage** is the in-house Garage (`docs/adr/0053`); an external
  provider is out of reach.

## What a test showed

K3s v1.36.5+k3s1 in a privileged container on a network without a route out,
2026-12-02. An image that was not imported failed to pull, so the test really
was offline.

- **The archives work for every reference form the manifests use:** tag and
  digest, the short Docker Hub name, digest only, a Docker v2 manifest list,
  and a pinned single manifest.
- **skopeo cannot store a Docker v2 manifest list in an OCI layout without
  changing its digest.** The bundle writes the list's bytes itself.
  Collabora's image is such a list.
- **K3s's import directory (`agent/images`) is not safe for these images.** It
  logged "Imported" for Collabora but left out its 499 MB layer, and the
  container could not start. This reproduced on a clean node. It also imports
  everything in the directory again on every start, and it removes the pin of
  an image whose archive is gone. `ctr import` kept the layer; with the digest
  reference and the pin added, all images ran before and after a restart, and
  every pin held. Later the same happened to one of Traefik's layers from
  K3s's own airgap archive.
- **Import runs at about 40 MB/s**, roughly five minutes for the whole bundle.
- **K3s refuses to start without a default route**, even with nothing to
  route to. A node on a network without a gateway needs a placeholder route.

## Consequences

- **An offline cluster leaves the Release Rings.** It does not see Ring 0's
  verdicts and receives no updates, security fixes included, until an Operator
  makes a new bundle somewhere with internet and brings it over. The offline
  install has to grow an update path for that, with the pre-update backup.
- **Some manifests change.** Nextcloud's OIDC job enables apps it finds in
  place instead of installing them from the app store. Immich and Gallery read
  models placed beside them. Anything else that downloads at runtime is found
  by running the e2e suite against an offline cluster, which becomes the proof
  that the route works, as a Restore Drill is for backups. Candidates already
  known: Headscale's default DERP map is fetched from Tailscale, and push and
  heartbeat alerts (`docs/adr/0049`) cannot be delivered.
- **The bundle is not secret but the Offline Repository is.** It contains the
  GitOps Overlay, as the overlay's private repository does today.
- **One archive per image duplicates shared layers**, about 0.7 GB at
  `0f818c2`, in exchange for archives that can be fetched, checked and
  imported one at a time.
- **One architecture per bundle.** amd64 at first; arm64 since 2026-12-08
  (`--arch arm64`: an Apple Silicon Mac's Linux VM, a Raspberry Pi 5), a
  second set of archives and a second K3s download. The bundle names its
  architecture, and the install refuses a machine of another. Every image
  must be pinned by its index digest, not by one platform's manifest.
- **`docs/adr/0057` still holds.** The pins name the bytes; they are now also
  carried.
- **The registry-based bundle of the first draft is replaced.** It needed a
  registry on the network and `registries.yaml` mirrors, and it took only the
  applications one overlay selects.
