---
status: accepted
---

# Operator hostnames resolve through the Private Network's own DNS

The operator hostnames (`ops`, `deploy`, `monitoring`, `identity` and `join`
under `<ext>.<domain>`) resolve to the Private Gateway through the Private
Network's Headscale, as `extra_records`. Before, every Operator Device carried a
line in `/etc/hosts` that `admin-tools/setup-vpn.sh` printed.

The Private Gateway's enroll Job puts the gateway's address and the hostnames on
Headscale's pod template as annotations. Headscale's `dns-records` init
container turns them into the records file, as the member Headscale does for
member applications (ADR 0066). The hostnames are derived from
`HEADSCALE_SERVER_URL` (`https://vpn<ext>.<domain>`), which every overlay
already sets, so no overlay needs a new patch.

## Why

- **One name, two answers, chosen by the active network.** `identity.<domain>`
  is both the members' sign-in and, under `/admin` and `/realms/master`, an
  operator interface. A hosts line can give it only one address. An Operator
  who is also a member and switched the Tailscale app to the Member Network
  had every sign-in and sign-out hang on the Private Gateway's address,
  unreachable from there, until they switched back or commented the line out
  (reported 2026-12-19). With the records in Headscale, the names follow the
  active network: the Private Network sends them to the gateway, and any other
  network leaves them to public DNS, where sign-in works and the operator paths
  answer `403`.
- **One step fewer for every Operator.** Nothing to add to `/etc/hosts` after
  enrolling a device, and nothing to edit when an operator interface is added
  (ADR 0068 needed an operator step for `ops.<domain>`) or the gateway's
  address changes.
- **Proven mechanism.** ADR 0066 verified that Headscale's `extra_records`
  answer while `override_local_dns` is `false`, and that the client routes
  exactly those names to its resolver (Tailscale 1.104 or later).

## Consequences

- Operator Devices need Tailscale 1.104 or later, and must accept the
  network's DNS (the default; not `--accept-dns=false`).
- An existing hosts line wins over the DNS. Operators delete it once their
  community has this change (an operator step). Until then nothing changes for
  them.
- The node itself is enrolled in the Private Network and has no use for the
  records. Without `systemd-resolved`, accepting them can hand its whole
  `resolv.conf` to Tailscale, and with it what CoreDNS forwards to. So
  `setup-vpn.sh` enrolls it with `--accept-dns=false`, and an existing node is
  set the same way by hand (an operator step, before the update).
- A new operator interface needs its name in the Job's `OPERATOR_NAMES`.
  `tenants/headscale/tests/test-dns-records.sh` compares the list with the
  Ingresses that name the `operators` entrypoint.
- Changing the address or the names restarts Headscale once. A restart can
  strand the Private Gateway for a short while; its liveness probe (ADR 0066,
  Verification) restarts it.

## Verification

Tests: `tenants/headscale/tests/test-dns-records.sh` runs the Job's and the init
container's scripts against a stubbed cluster.

Proven on Ring 0 (2026-12-19, `9f95cc7`, `ring0/verified` green), from a Linux
laptop with Tailscale 1.104.7 under `systemd-resolved`:

- The enroll Job put both annotations on Headscale's template (gateway
  `100.64.0.1`, the five `canary` names), the `dns-records` init container wrote
  them, and the Private Gateway kept running through Headscale's restart.
- With the Private Network active, all five names resolved over `tailscale0` to
  the gateway with `/etc/hosts` skipped. With the hosts line removed, Argo CD's
  sign-in opened in the browser, and so did the Invitation Desk's.
- With the Member Network active, the names resolved to the public address:
  the operator paths answered `403`, and a member invited on the Desk for the
  test opened Files, signed out and signed in again, which hung before.
