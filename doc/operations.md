[Handbook](README.md) › 13. Day-2 operations

# 13. Day-2 operations

What an Operator does with a running community: get in, roll out a change,
rebuild, keep certificates and the node in order, and recognise the failures
that have happened before. Members are [chapter 8](tenant-join.md); restores are
[chapter 9](storage-and-backup.md), §7; updates are
[chapter 12](updates-and-releases.md).

## 1. Access

| What | Where |
|---|---|
| kubeconfig | `~/.smallworlds/kubeconfigs/<label>.yaml` (`production`, `dev`, `local`, `local-<ext>`, `staging`); the default `~/.kube/config` is not written by anything here |
| Argo CD | `deploy.<domain>`, user `admin`, password `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' \| base64 -d` |
| Grafana | `monitoring.<domain>`, Secret `monitoring/grafana-admin-creds` |
| Keycloak administration | `identity.<domain>/admin/`, `master` realm, user `operator` (password `operator-password` in `keycloak/keycloak-admin-creds`, TOTP at first sign-in); `admin` is the automation account |
| Invitation Desk | `join.<domain>/desk`, signed in as `operator` |
| Operator Board | `ops.<domain>` |
| SSH, `kubectl` after the ports are closed | `admin.<domain>`, the node's tailnet address |

Every operator interface answers only on the Private Network (or from the node's
LAN). An Operator Device needs to be enrolled in it, with Tailscale 1.104 or
later: the Private Network's own DNS then sends the operator hostnames to the
Private Gateway while that network is active (`docs/adr/0071`; `setup-vpn.sh`
prints the steps, [chapter 5](networking.md), §6). `403` from an operator page
means the request did not come through the gateway: another network is active,
or an old `/etc/hosts` line names a wrong address.

**Closing and reopening the admin ports.** Once SSH and `kubectl` work over the
tailnet:

```bash
# rented server with the host firewall
ssh root@admin.<domain> smallworlds-firewall close
ssh root@admin.<domain> smallworlds-firewall status
# as a sudo user, sudo must keep where the session came from:
ssh <user>@admin.<domain> sudo --preserve-env=SSH_CONNECTION smallworlds-firewall close

# Hetzner: in infrastructure/terraform, with the variables of the last run
terraform apply -var public_admin_ports=false
```

`close` refuses unless the calling session arrived over the tailnet; `--force`
skips the check. After a lockout, `smallworlds-firewall open` from the provider's
web console reverses it. Re-running the installer keeps whichever state was
chosen.

## 2. Rolling out a change

Every change to a community is a commit in its overlay. How it then reaches the
cluster:

| Target | The root Application follows | After a push |
|---|---|---|
| `hetzner` | the overlay's branch | Argo CD picks it up within its polling interval |
| `local`, rented server | **one exact overlay commit** | nothing happens until the root pin is moved |

Moving the root pin (the commit must already be on the overlay's remote):

```bash
cd <overlay> && git pull && commit="$(git rev-parse HEAD)"
kubectl -n argocd patch application smallworlds-root --type merge \
  -p "{\"spec\":{\"source\":{\"targetRevision\":\"$commit\"}}}"
kubectl -n argocd get application smallworlds-root \
  -o jsonpath='{.status.sync.revision} {.status.sync.status} {.status.health.status}{"\n"}'
```

Moving back is the same command with the previous commit. The root is not
managed by Argo CD itself, so the patch persists.

The Update Desk (`./smallworlds-update`) does all of this from a page: a change
made in the overlay checkout appears under *Changes of your own*, where it is
rendered, committed, pushed and rolled out, one button each
([chapter 12](updates-and-releases.md), §5).

Two Argo CD behaviours decide whether a change actually arrives
([chapter 4](gitops.md), §6):

```bash
# A base change behind a fixed overlay revision needs a hard refresh:
kubectl -n argocd annotate application <name> argocd.argoproj.io/refresh=hard --overwrite
# A changed Sync hook runs only on a full sync:
kubectl -n argocd patch application <name> --type merge -p '{"operation":{"sync":{}}}'
```

A sync operation patched in this way does not inherit the Application's
`syncOptions`; for the root, copy them in (`SkipDryRunOnMissingResource=true`).
The Update Desk does all of this by itself.

## 3. Rebuilding and certificates

**Hetzner, keeping the data.** `SMALLWORLDS_REPLACE_NODE=1 ./smallworlds-init.sh`
replaces the server through Terraform; volumes and the Primary IP survive, etcd
does not, and Argo CD recreates the cluster from the overlay
([chapter 2](installation.md), §8). Runtime-generated Secrets that Git does not
hold (Garage keys, database passwords) are recreated with new values; restore
them from Velero where the data depends on them ([chapter 9](storage-and-backup.md), §7.2).

**Hetzner, from scratch but keeping the certificates.** Let's Encrypt limits how
often a name can be re-issued, so a clean rebuild saves the certificates first:

```bash
./admin-tools/prepare-fresh-rebuild.sh      # saves certificates, wipes the data volume
SMALLWORLDS_REPLACE_NODE=1 ./smallworlds-init.sh
./admin-tools/restore-certs-from-laptop.sh  # waits for the API, applies the saved certificates
```

Certificates are kept in `~/.smallworlds/cert-backups/<env>/`;
`./admin-tools/backup-certs-to-laptop.sh` takes a copy at any time. For a `.dev`
cluster prefix each command with `ENV_EXT=".dev"`.
`./admin-tools/destroy-cluster.sh` removes everything, volumes included.

**Local and rented machines.** On the machine:

```bash
sudo bash infrastructure/local/bootstrap-local-node.sh --uninstall              # K3s goes, data stays
sudo bash infrastructure/local/bootstrap-local-node.sh --uninstall --purge-data # everything goes
```

A rebuild that keeps the data is `--uninstall`, then the installer again. A
rented server can also be reinstalled from the provider's panel and installed
again; there is no `SMALLWORLDS_REPLACE_NODE` there.

**Certificates that stay pending.** Usually the DNS credential:
`kubectl -n cert-manager get secret hetzner` must hold a token, and the domain's
nameservers must be Hetzner's. With DNS by hand, the wildcard record must point at
the machine and port 80 must be open. `kubectl get certificate,challenge -A`
shows which stage waits.

## 4. The node

- **Security updates** install by themselves (`unattended-upgrades`, security
  origins only, no automatic reboot) on Hetzner nodes; a `local` machine keeps
  whatever policy its owner set.
- **Kernels are changes, not patches.** A new kernel once stopped every
  PostgreSQL from starting (AppArmor, 2026-11-05). Hold the kernel packages,
  reboot deliberately at a quiet hour, check within ten minutes, and keep the old
  kernel to fall back to. The checklist is [chapter 6](hardening.md), §5.
- **Disk.** `apps/node-disk-alerts.yaml` warns early. What grows: Prometheus,
  Loki, the databases' WAL, the Immich library, Garage. Growing a Hetzner volume
  is online ([chapter 9](storage-and-backup.md), §6).

## 5. Known failures

| Symptom | Cause | Where to look |
|---|---|---|
| Every application answers `404`; Keycloak is healthy | the `smallworlds` realm was not imported (a flow with two parents rejects the whole import), so no tenant's client job succeeded | `realm-config` hook log; [chapter 7](tenant-keycloak.md), §5 |
| Every service account gets `401` from Keycloak | a client lacks the `kc-admin-api` scope (Keycloak 26.8.2+) | [chapter 7](tenant-keycloak.md), §8 |
| Applications' sign-in fails with an issuer mismatch | `KC_HOSTNAME` not patched for this domain | [chapter 7](tenant-keycloak.md), §8 |
| `deploy.<domain>` answers from the internet | Traefik's Service lost `externalTrafficPolicy: Local` | [chapter 5](networking.md), §1 |
| An Application is `OutOfSync` forever | a plain Job whose spec changed, or a chart that renders differently from what it applied | [chapter 4](gitops.md), §6 |
| A changed hook never ran | self-heal never runs hooks | §2 above |
| An update stops in PreSync, old version still running | the pre-update backup failed or timed out | the hook's log; [chapter 4](gitops.md), §5 |
| PostgreSQL pods crash-loop after a reboot | a kernel that breaks container signals under AppArmor | [chapter 6](hardening.md), §5 |
| The control plane restarts every few minutes, pods in `Unknown` | etcd on a slow (rotating) disk | [chapter 9](storage-and-backup.md), "Why etcd is not on the data volume" |
| Nothing alerts although things are red | `monitoring/smallworlds-notify` missing or a URL wrong | [chapter 11](alerting.md), §7 |
| Certificates pending with nothing saying why | empty `hetzner` token or nameservers not delegated | §3 above |
| Nextcloud's `status.php` answers 503 after a restore | file ownership not restored | [chapter 9](storage-and-backup.md), §7.3 |

## 6. A quick health check

```bash
export KUBECONFIG=~/.smallworlds/kubeconfigs/<label>.yaml
kubectl -n argocd get applications                        # every one Synced and Healthy?
kubectl get pods -A | grep -vE 'Running|Completed'        # anything stuck?
kubectl get cluster -A                                    # databases healthy?
kubectl get backups -A --sort-by=.metadata.creationTimestamp | tail
kubectl get certificate -A | grep -v True                 # certificates not ready
```

The Operator Board shows the same at a glance and links into each tool
([chapter 11](alerting.md), §8).

## 7. Admin tools

The scripts in `admin-tools/` an Operator runs, by task. Their tests are listed in
[chapter 14](development.md), §5.

| Task | Tool |
|---|---|
| Install, change install choices | `../smallworlds-setup`, `prepare-community-repo.sh`, `../smallworlds-init.sh` |
| Private Network | `setup-vpn.sh` (node, `admin.<domain>`, instructions for the Operator's computer) |
| Members | the Invitation Desk; `bulk-invite.py` for the terminal route (CSV in, one-time passkey links out, optionally QR codes; needs the Private Network) |
| Updates | `../smallworlds-update` (the Update Desk), `bump-overlay-release.sh` (move an overlay between tags) |
| Releases (project only) | `bump-version.sh`, `release-notes.py` |
| Rebuilds and certificates | `prepare-fresh-rebuild.sh`, `backup-certs-to-laptop.sh`, `restore-certs-from-laptop.sh`, `destroy-cluster.sh` |
| Restores | `restore-drill.sh` (destructive drill on a disposable Hetzner cluster), `restore-immich-originals.py` (from the pod archive), `nas-backup/recover.py` (one file from the NAS pull's copy) |
| Offsite copy, external storage | `nas-backup/` (an Operator's NAS pulls encrypted, versioned copies; `deploy.py --site` installs it; [chapter 9](storage-and-backup.md), §10) |
| S3 keys at an external provider | `rotate-storage-key.py` (§8) |
| Without internet | `make-offline-bundle.py` (everything an install downloads), `export-community-data.py` (the community's data, from the running cluster); [chapter 3](local-deployment.md), "Without internet" |
| Pod archive | `pod-enroll-device.sh`, and `pod-device/` for the member's home device |
| Overlay generators (run by the setup) | `generate_domain_patches.py`, `generate_storage_patches.py`, `generate_member_network_patches.py`, `reconcile_office_selection.py` |
| Staging | `test-pr-locally.sh`, `build-golden-image.sh` (a pre-baked Hetzner snapshot that speeds up staging) |
| Ring 0 only | `canary/` (example data, the Steward's runner) |

`watchdog/` (an external mail-based watchdog) and `lab/` (a backup-drill cluster
without Argo CD) predate the current tooling: the healthchecks.io heartbeat
([chapter 11](alerting.md), §4) replaces the first, and the second documents the
2026-08 drills.

## 8. New S3 keys at an external provider

For a cluster with external object storage: to replace a key that leaked or is
too powerful, or to go from one key to two ([chapter 9](storage-and-backup.md),
§11). `admin-tools/rotate-storage-key.py` does it from the Operator's computer;
it needs the Private Network, and root or passwordless `sudo` on the node.

The key's source is a file on the node,
`/var/lib/rancher/k3s/server/manifests/smallworlds-secrets.yaml`. K3s applies it
on every start, so editing the Secret `default/smallworlds-object-storage` with
`kubectl` lasts only until the next restart. From there the setup jobs copy the
key into the tenants' Secrets, on a full Argo CD sync only.

1. Create the new keys at the provider. Leave the old one active.
2. Look at what would change:

   ```bash
   ./admin-tools/rotate-storage-key.py --kubeconfig FILE --ssh root@NODE plan
   ```

3. Switch. The script asks for the keys, tries each on every bucket, and changes
   nothing if one cannot do its job or reaches the other side's buckets. Then it
   replaces the node's file, syncs the Applications and restarts what reads the
   key, which interrupts the applications for a moment.

   ```bash
   ./admin-tools/rotate-storage-key.py --kubeconfig FILE --ssh root@NODE --separate-backup switch
   ```

   Without `--separate-backup` one key serves both sides. `--cache` names the
   cluster's `.smallworlds-cache.env`, if you keep one, and updates it too.
4. `verify` makes a real backup of every database, one with Velero, and runs the
   file backups.
5. Delete the old key at the provider, then run `verify` **again**. Only the
   second run proves that nothing still used the old key. Open a photo and a
   file as well.

**With two keys**, set `STORED_S3_BACKUP_ENDPOINT` and `STORED_S3_BACKUP_REGION`
in `~/.config/smallworlds/community-setup.conf` to the provider's endpoint and
region before the installer runs against this cluster again. Left empty, it drops
the backup key ([chapter 9](storage-and-backup.md), §11).

**A NAS** that pulls copies has a key of its own and is not touched:
[its README](../admin-tools/nas-backup/README.md), step 4. A cluster whose
backups go to a second provider is not covered by the script.
