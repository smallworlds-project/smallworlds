[Handbook](README.md) › 8. Member invitations: join

# 8. Member invitations: join

`join` is how people become members. The Operator issues a **Member Invitation**
on the **Invitation Desk**. The member opens it on the **join page**, chooses a
username, and is sent into Keycloak to register a passkey and take down recovery
codes. It is a Platform Service, deployed on every cluster by `apps/join.yaml`
in sync wave 1, at `join.<domain>`. The Keycloak side (realm, passkeys, the
extension that carries join's token) is [chapter 7](tenant-keycloak.md).

Decisions: ADR 0058 (invitations through a join page), 0059 (join's own token
and login theme). Design and rationale:
`plans-and-walkthroughs/design-member-invitations.md`.

## The two halves

| | Join page | Invitation Desk |
| :--- | :--- | :--- |
| Path | `/` | `/desk` |
| Who | the invited member | the Operator |
| Reachable from | the internet | the Private Network only (`join-desk-ingress.yaml`) |
| Port | 8080 (`http`) | 8081 (`desk`), never named by the public Ingress |
| Sign-in | the invitation code | master-realm `operator` (password + TOTP), role `admin` |

Both halves are served by one pod: Python standard library, source from the
`join-src` ConfigMap, pages from `join-static`, running in a stock
`python:3.14-slim` image, as the Canary Follower and `pod-gateway` do. Invitations live in SQLite on the
`join-data` claim, which is deliberately not backed up. Losing it loses open
invitations, never a member.

## What the member sees

Five screens, two of them Keycloak's, all in the language the member chose. The
two Keycloak pages use the `smallworlds` login theme and the action token
handler from `infrastructure/keycloak-spi/action-token-generator`
(`docs/adr/0059`). The screenshots were taken by `tests/live-keycloak.sh`
against a local Keycloak; the recovery codes are from that throwaway instance.

1. **Welcome**, on the join page: what is about to happen, and a hint if the
   device has no built-in passkey.

   <img src="../docs/join-flow-de-1-welcome.png" alt="The join page's welcome" width="320">

2. **About you**: username (checked live), name and email address.

   <img src="../docs/join-flow-de-2-form.png" alt="The join page's form" width="320">

3. **Passkey**, in Keycloak: names the account and says what the device will
   ask. One button, then the device's own dialog. Nothing else is asked.

   <img src="../docs/join-flow-de-3-passkey.png" alt="Keycloak's passkey page in the smallworlds theme" width="320">
   <img src="../docs/join-flow-en-3-passkey-dark.png" alt="The same page in English and dark mode" width="320">

   **Windows without Windows Hello.** Firefox on Windows leaves passkeys to
   Windows itself. Without a Windows PIN, fingerprint or face sign-in, Windows
   offers only a USB security key. Windows 10 never offers the phone by QR
   code; Windows 11 does since its 2023 updates. A member on Windows 10 with
   Firefox hit this (2026-12-19). Both the welcome page and this page then tell
   the member to set up a Windows PIN first, or to open the invitation on the
   phone. Both test `isUserVerifyingPlatformAuthenticatorAvailable()` and a
   Windows user agent; Windows 11 also reports `Windows NT 10.0`, so the advice
   reaches every Windows without Windows Hello. On Windows 10 a passkey on the
   phone cannot sign in on the computer, or the other way round. A member who
   uses both needs a second passkey: **New passkey for a member** with "remove
   the old passkeys" unticked adds one.

4. **Recovery codes**, in Keycloak: twelve numbered codes to print, download
   or copy. **Done** unlocks once the member ticks that the codes are stored.

   <img src="../docs/join-flow-de-4-codes.png" alt="Keycloak's recovery codes page in the smallworlds theme" width="320">

5. **Done**, back on the join page. The member is already signed in, so the
   dashboard and every application open without another passkey prompt.

   <img src="../docs/join-flow-de-5-done.png" alt="The join page's done page" width="320">

   With the Member Network on (`docs/adr/0066`), the applications open only on
   devices that have joined it, so the done page adds the device steps before
   the dashboard button: install the Tailscale app, point it at
   `https://network.<domain>` before signing in, sign in with the passkey. The
   steps for the device in hand are opened (Android, iPhone and iPad, or a
   computer, which gets the `tailscale login --login-server=…` command and
   Headscale's own `/apple` and `/windows` guides). It learns the address from
   `MEMBER_NETWORK_URL` in `join-config`, which
   `admin-tools/generate_member_network_patches.py` sets; empty means off.
   `join-config` is generated from `join-config.properties`, so a changed value
   restarts join: it reads its settings only at start.
   Above the steps, an "Already using Tailscale?" note tells a member whose app
   already holds an account (on tailscale.com or a work server) not to tap that
   account's **Connect**, which joins their own network, and to add a second
   account instead. The app keeps both, and only one is active at a time. A
   member hit this on a real phone (2026-12-19).
   No Tailscale account is needed: a member's devices sign in to the community's
   own Headscale with the passkey.
   The Invitation Desk learns the same setting from `/desk/api/me`
   (`memberNetwork`), and its message and printed card then announce the
   Tailscale step and about ten minutes instead of three, so the member is not
   surprised by it on the done page.
   On Android (Tailscale 1.104) "Use an alternate server" is reachable only
   after "Connect" and the VPN permission, through Settings, the account row
   and the menu; found with a real phone on Ring 0 (2026-11-20). The iPhone
   labels come from Tailscale's documentation (2026-09) and have not been
   tried; check them when a member reports a menu that is not there.

   <img src="../docs/join-flow-de-5-done-member-network.png" alt="The done page with the Member Network on, as an Android phone sees it" width="320">

Every later sign-in uses the same theme:

<img src="../docs/join-signin-de.png" alt="The sign-in page in the smallworlds theme" width="640">

Before `docs/adr/0059` the same invitation took four Keycloak pages, among them
a confirmation page, a pop-up asking for the passkey's name, and a final
"account updated" page (`docs/passkey-screenshot-1.png` to `-5.png`).

## Everyday use

**Inviting.** Open `https://join.<domain>/desk` from a device on the tailnet. It
needs the Private Network to be the device's active one: its DNS sends
`join.<domain>` to the Private Gateway (`docs/adr/0071`).
- Enter a name, choose the language, and create the invitation.
- Hand it over: copy the message (or share it), show the QR code, or print a
  card.
- For a group, use **Several** and paste one name per line; then **Print all
  cards**, four to an A4 sheet.

**The code is shown once.** Only its hash is stored. If it is lost, use
**New code** in the list; the old code stops working at once.

**States.**

| State | Meaning |
| :--- | :--- |
| Open | not opened yet |
| Started | an account exists, but has no passkey yet; opening the invitation again carries on with it |
| Done | Keycloak holds a passkey for the account |
| Expired | the validity passed (default 14 days, at most 30) |
| Withdrawn | revoked by the Operator |

**A member locked out** (device and recovery codes both lost):
1. Find them under **New passkey for a member**.
2. Keep "remove the old passkeys" checked unless you are sure the device is
   destroyed. That also ends all their sessions.
3. Send the recovery invitation like any other.

**A member leaves.** The Desk has no step for this: delete the account in
Keycloak's admin console (`smallworlds` realm, Users). With the Member Network
on, their devices leave it within five minutes (`member-reconciler`, ADR 0066).
Disabling the account instead keeps their devices on the network; the
applications still ask them to sign in, which then fails.

**From a shell** — for scripting, or when the Desk is unreachable:

```bash
kubectl -n join exec deploy/join -- python /app/manage.py create --locale de --label "Anna"
kubectl -n join exec deploy/join -- python /app/manage.py list
kubectl -n join exec deploy/join -- python /app/manage.py revoke 7
```

`list` shows each state as last recorded. A passkey registered since then is
noticed the next time the invitation is opened or the Desk lists it.

`admin-tools/bulk-invite.py` still works and is independent of `join`.

## Keycloak wiring

The Keycloak side has two parts: the clients below, and the provider jar
`tenants/keycloak/action-token-generator.jar`, built from
`infrastructure/keycloak-spi/action-token-generator` by its `build.sh`. The jar
carries the link endpoint, join's token type `smallworlds-join` with its
handler, and the `smallworlds` login theme. `build.sh` also writes the jar's
checksum into `tenants/keycloak/values.yaml`; Keycloak loads providers only at
start-up, and the changed annotation is what restarts it.


| Client | Realm | Created by | Used for |
| :--- | :--- | :--- | :--- |
| `join` | smallworlds | `bases/keycloak-client-job` (secret `keycloak-secret`) | service account (`manage-users`, `view-users`, `query-users`) plus the client scope `kc-admin-api`, without which Keycloak 26.8.2+ answers every admin call 401 (`doc/tenant-keycloak.md`); redirect `https://join.<domain>/*` |
| `join-desk` | master | `join-keycloak-setup-job.yaml` | the Desk's sign-in (public, PKCE); redirect `/desk/callback`, sign-out `/desk/signed-out` |

- `join` talks to Keycloak over `keycloak-keycloakx-http.keycloak`, never
  through Traefik.
- Every link it mints must begin with the public issuer
  (`PUBLIC_IDENTITY_URL`) and is refused otherwise.
- Links carry `kc_locale`, and the account carries a `locale` attribute, so
  Keycloak's passkey pages are in the member's language. This needs the realm
  to support `de` and `en`; `realm-config-job` sets that.

**Token:** `join` asks for `tokenType: smallworlds-join`. Its handler skips
Keycloak's confirmation page and ends with a sign-in and a redirect to
`/done/<lang>` instead of an "account updated" page. The token is single-use.
An older jar ignores the field and mints Keycloak's own execute-actions token,
which still works, with the extra pages.

**Required actions:** `webauthn-register-passwordless`, then
`CONFIGURE_RECOVERY_AUTHN_CODES`. There is no `UPDATE_PROFILE`: the join page
collects username, first and last name and email itself, because the realm's
user profile requires them.

## Security notes

- **The code travels in the URL fragment** (`join.<domain>/#XXXXX-XXXXX`). It
  never reaches Traefik's access log or Loki.
- **The public API never accepts an account ID.** It acts only on the account
  the invitation records.
- **Failed code lookups are limited** to 20 per source address per hour.
- **The Desk is protected twice:**
  - the allow-list
  - the `admin`-role sign-in, because the allow-list also admits the node's LAN
    and cluster addresses
- **`join-networkpolicy.yaml`** admits Traefik only, and lets the pod reach only
  cluster DNS and Keycloak.
- **An account is deleted by the Desk only** if its own invitation created it
  and it holds no passkey.

After a first deployment, check from outside the tailnet:

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://join.<domain>/desk/   # 403
curl -s -o /dev/null -w '%{http_code}\n' https://join.<domain>/        # 200
```

## Rolling out a change to an existing cluster

join's setup job (`join-keycloak-setup`) and Keycloak's `realm-config` are Sync
hooks. A change to either runs only on a **full sync** of its Application, after
a hard refresh if the overlay follows the base's `HEAD` through a fixed overlay
commit; self-heal alone never runs them ([chapter 4](gitops.md), §6).

## When something is wrong

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| Join page says "The service cannot be reached" | Keycloak down, or the NetworkPolicy blocks it | `kubectl -n join logs deploy/join` |
| The link opens Keycloak with "invalid link" | Issuer or redirect mismatch | Check `PUBLIC_IDENTITY_URL` and `JOIN_URL` in `join-config`, and the `join` client's redirect URIs |
| Desk: "This account may not issue invitations" | Signed in with a master account without `admin` | Sign in as `operator` |
| Desk answers `403` from your computer | The Private Network is not the active one, or an old `/etc/hosts` line for `join.<domain>` | As for `deploy.<domain>` |
| `join-keycloak-setup` keeps failing | The `join` client does not exist yet | It waits for `keycloak-client-init`; check that job's log |

## Tests

`admin-tools/test-join.sh` runs four suites; none touches a cluster:
- server tests for both listeners, against `tests/fake_keycloak.py`
- a browser walk of the join page
- a browser walk of the Desk, on a routed `https://` origin

`tests/live-keycloak.sh` walks whole invitations against a real Keycloak in
Docker. It uses the version from `values.yaml`, this repository's realm and
the jar, and a virtual passkey. Run it after changing the extension or the
theme, and on every Keycloak upgrade.
