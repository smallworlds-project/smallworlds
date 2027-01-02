[Handbook](README.md) › 7. Identity: Keycloak

# 7. Identity: Keycloak

Keycloak (`tenants/keycloak`, namespace `keycloak`, `identity.<domain>`, wave 0)
is the single sign-on for every application. Members live in the `smallworlds`
realm and sign in with passkeys only; Keycloak's own administrators live in the
`master` realm and are reachable only from the Private Network. The realm is
declared in Git (`smallworlds-realm.json`) and applied by a hook.

Decisions: ADR 0049 (no mail needed for accounts), 0058 and 0059 (invitations
and the Keycloak extension). How members get their accounts is
[chapter 8](tenant-join.md).

## 1. Database and backups

Keycloak has its own CloudNativePG cluster, `keycloak-db` (two instances), which
it reaches at `keycloak-db-rw`. Its backups go to a bucket of their own,
`postgres-backups-keycloak`, with a dedicated key from Keycloak's own variant of
the Garage init job ([chapter 4](gitops.md), §5). That job also forms the Garage
layout if nobody has yet, because Keycloak's storage is needed in wave 0, before
any member application's init job runs.

## 2. Mail

Keycloak can send mail through Stalwart (`KC_SMTP_*` in `values.yaml`; the
password is substituted into the realm at import from `keycloak-stalwart-secret`,
which is optional). In the default configuration it has nothing to send: the
realm is passwordless (§5), invitations travel out of band (chapter 8), and
`verifyEmail` is set only in the `self-registration` mode. Without a mail server
this block is inert. See [Mail](mail.md) and ADR 0049.

## 3. Realm configuration (`realm-config-job.yaml`)

A Sync hook (wave 1, after the Keycloak pods) that logs in with `kcadm.sh` as
`admin` and:

- **creates** the `smallworlds` realm from `smallworlds-realm.json`, with
  environment values substituted by `sed` (`${env.IDENTITY_HOST}` for the passkey
  RP ID, the SMTP password). Creation tolerates "realm may already exist" and
  never re-imports an existing realm, so a change to the JSON reaches only new
  clusters unless the job's update steps apply it too;
- **re-applies on every sync** what must stay true on existing clusters: the
  supported languages (German and English, default English), the onboarding mode
  (invitation or `self-registration`), brute-force detection in `master` (§6),
  and the client scope `kc-admin-api` for the service accounts (§8);
- creates the `bulk-invite` service account (`manage-users`, `view-users`,
  `query-users`, `view-realm`) used by `admin-tools/bulk-invite.py`, and the `operator` person in `master` (§6).

join's own, narrower service account (`manage-users`, `view-users`,
`query-users`) and the Desk's client are created by
`tenants/join/join-keycloak-setup-job.yaml`.

**Onboarding mode.** Registration is by invitation only (`ONBOARDING_MODE:
invitation`). An overlay that wants self-registration (which then needs mail, for
`verifyEmail`) sets the variable by name in its `keycloak/kustomization.yaml`:

```yaml
patches:
  - target:
      kind: Job
      name: keycloak-realm-config
    patch: |-
      apiVersion: batch/v1
      kind: Job
      metadata:
        name: keycloak-realm-config
      spec:
        template:
          spec:
            containers:
              - name: kcadm
                env:
                  - name: ONBOARDING_MODE
                    value: self-registration
```

A JSON patch by position (`/env/1/value`), as the README once suggested, now
overwrites a different variable: the env list has grown.

A member's `locale` attribute, which join sets from the language chosen on the
join page, decides the language of Keycloak's pages; every sign-in page offers a
selector.

## 4. Root redirect (`keycloak-redirect.yaml`)

`identity.<domain>/` would show Keycloak's welcome page. A Traefik `RedirectRegex`
middleware sends it to the member's account console
(`/realms/smallworlds/account/`) instead.

## 5. Passkey authentication (`smallworlds-realm.json`)

**No member has a password.** The bound browser flow (`"browserFlow": "browser"`)
offers the usernameless passkey first and, as *Try Another Way*, a username-first
subflow with passkey or recovery code:

```
forms                                  ALTERNATIVE
  webauthn-authenticator-passwordless    ALTERNATIVE   usernameless, resident key
  passkey-or-password                    ALTERNATIVE
    auth-username-form                     REQUIRED    identify the user first
    must-authenticate                      REQUIRED
      webauthn-authenticator-passwordless    ALTERNATIVE
      recovery-auth-code-form                ALTERNATIVE
```

`auth-password-form` is gone from `must-authenticate`: a password beside a
passkey is a phishable single factor. With `resetPasswordAllowed: false` there is
no reset mail either, which is why accounts need no mail at all. Two residues are
harmless: the orphaned `password-fallback` flow, bound to nothing, and the
`direct grant` flow, which validates passwords only for an account that has one;
members never do.

> **Flows are a tree: every subflow has exactly one parent.** Pointing `forms` at
> `passkey-or-password` while an unbound flow still referenced it gave that
> subflow two parents, and Keycloak **rejected the whole realm import**. Keycloak
> itself came up healthy, but without a `smallworlds` realm every tenant's client
> job failed, no tenant synced, and every application answered `404`. Before
> re-pointing any `flowAlias`, check that nothing else references the target.

**Recovery codes** are the mail-free and Operator-free way back into an account.
Members take twelve down during onboarding, after the passkey: join and
`bulk-invite.py` request `CONFIGURE_RECOVERY_AUTHN_CODES` (Keycloak orders
required actions by realm priority, passkey 60, codes 110). Taking them down is
exercised on Ring 0 on every commit; **signing in with one has not been
tested**, and `recovery-auth-code-form` is documented by Keycloak as a second
factor that here acts as the only one. After signing in with a code, a member
should register a new passkey; nothing enforces that.

The passwordless WebAuthn policy (the `webAuthnPolicyPasswordless*` keys; the
`webAuthnPolicy*` keys govern a two-factor authenticator no flow uses):

| Setting | Value | Consequence |
|---|---|---|
| `RequireResidentKey` | `Yes` | discoverable credentials, so no username first. Hardware keys hold a limited number (a YubiKey 5 about 25) |
| `UserVerificationRequirement` | `required` | biometrics or PIN at every sign-in |
| `AuthenticatorAttachment` | not specified | platform authenticators and security keys alike |
| `AttestationConveyancePreference` | `none`, no AAGUID list | **any** authenticator, password managers included; an allow-list would silently lock out members using Bitwarden, Proton Pass or 1Password |

**Where members' credentials live.** A passkey registered on a phone is synced by
default (iCloud Keychain, Google Password Manager), end-to-end encrypted, to the
member's other devices in that ecosystem: free and automatic, and a dependency on
a US provider. The alternatives are device-bound keys or a third-party manager,
which needs Android 14+ or iOS 17+ to act as a credential provider.

**Passkeys are bound to the RP ID, which is the identity hostname.**
`webAuthnPolicyPasswordlessRpId` is `${env.IDENTITY_HOST}`, substituted at import.
Renaming or moving the identity host invalidates every passkey in the community,
and recovery is re-inviting every member: treat the identity hostname as
permanent once the first member has enrolled. Dev and production passkeys are
separate by construction.

**Recommend two passkeys per member** (phone plus laptop or security key). That
survives a lost device, a locked platform account and an ecosystem change, and it
keeps the Operator out of account recovery. A member locked out anyway gets
**New passkey for a member** on the Invitation Desk ([chapter 8](tenant-join.md)).

## 6. How administrators sign in (`keycloak-admin-ingress.yaml`)

The `master` realm keeps Keycloak's stock browser flow (username, password, and
TOTP once enrolled). It holds two accounts, both with the realm role `admin`:

| Account | Who | Authenticates | Second factor |
|---|---|---|---|
| `admin` | automation and break glass | password grant, from every tenant's client job and from `realm-config-job` | none: a pending required action makes Keycloak refuse the password grant ("Account is not fully set up"), which would break every tenant's OIDC wiring on the next sync |
| `operator` | the person | browser | TOTP, enrolled at first sign-in (`CONFIGURE_TOTP`) |

Both passwords are in `keycloak-admin-creds` (`operator-password` for the
person), so **the cluster's true root credential is the kubeconfig**. The
`operator` account is created once, guarded by an existence check: re-adding
`CONFIGURE_TOTP` on every sync would force re-enrolment each time. There is
deliberately no interactive administrator in `smallworlds`, so a broken passkey
flow can never lock out the people who would repair it. The Invitation Desk signs
people in against `master` for the same reason.

**Brute-force detection** is on in both realms: `smallworlds` sets it at import;
`master` is created with it off, so `realm-config-job` turns it on
(`failureFactor: 30`, temporary lockout only; a permanent lockout of `admin`
would be a self-inflicted outage).

**The administration console is private.** The chart's Ingress publishes the
whole host, because members need `/realms/smallworlds`. `keycloak-admin-ingress.yaml`
adds a router pair for `/admin` and `/realms/master`: one on the `operators`
entrypoint (reached through the Private Gateway), one on `websecure,members` with
the LAN-only allow-list, so that neither path falls through to the realm's public
route ([chapter 6](hardening.md), §1). Each carries an explicit `router.priority`
so it outranks the chart's `/` route by declaration. Things that follow:

- `admin-tools/bulk-invite.py` and the e2e suite's user provisioning call
  `/admin/realms/…`, so they need the Private Network, the node's LAN or a
  `kubectl port-forward`. In-cluster callers address the Service directly and are
  unaffected.
- Both Ingresses need a host patch per environment in
  `generate_domain_patches.py`, which targets Ingresses by name. A missed one
  keeps the base domain, never matches, and the restriction silently does not
  apply.
- They name `keycloak-tls` without a `cluster-issuer` annotation; the chart's
  Ingress owns that certificate.

## 7. The Keycloak extension (`infrastructure/keycloak-spi/action-token-generator`)

One provider jar, `tenants/keycloak/action-token-generator.jar`, carries:

- the **link endpoint** under `/realms/…` that mints action-token links (join, the
  e2e suite and `bulk-invite.py` use it; it needs an admin bearer token);
- **join's own token type** `smallworlds-join` and its handler, which skips
  Keycloak's confirmation page and ends with a sign-in and a redirect back to the
  join page (ADR 0059);
- the **`smallworlds` login theme**, a `keycloak.v2` child in the join page's
  look with du-form German, used for every sign-in.

Rebuild only with its `build.sh`: it installs the jar and bumps the
`smallworlds/keycloak-extension-sha256` pod annotation, without which Keycloak
keeps the old jar (providers load only at start). Prove a change with
`tenants/join/tests/live-keycloak.sh` (a real Keycloak in Docker with a virtual
passkey). The theme copies two Keycloak files (`webauthn-register.ftl`,
`resources/js/webauthnRegister.js`); diff them against the originals on every
Keycloak upgrade.

## 8. Pitfalls

- **Keycloak 26.8.2 and the `kc-admin-api` scope.** From 26.8.2 every admin call
  needs a token carrying the built-in client scope `kc-admin-api`. The upgrade
  assigns it to `admin-cli` and `security-admin-console` only, so every other
  service account gets `401` whatever roles it has (Ring 0 rejected the update
  on 2026-11-14; join's page and Desk stopped too). `realm-config-job` and
  `join-keycloak-setup-job` assign it to `bulk-invite` and `join` on every sync,
  per client and never as a realm default, which would hand the admin audience
  to every member application's token. **A new client that calls `/admin/realms/…`
  with its own token needs the same assignment.**
- **Hostname and proxy (Keycloak 26).** `KC_PROXY` is gone: the chart runs with
  `proxy.enabled: false`, `KC_PROXY_HEADERS=xforwarded`, `KC_HTTP_ENABLED=true`
  and `KC_HOSTNAME` as a full URL in `extraEnv`, where the domain generator can
  patch it, **by name** ([chapter 4](gitops.md), §6). A wrong hostname makes
  Keycloak advertise the wrong issuer, and every application's sign-in fails with
  an issuer mismatch.
- **The admin variable** is `KEYCLOAK_ADMIN`, which the image honours, not
  `KC_BOOTSTRAP_ADMIN_USERNAME`.
- **Images move together.** The Keycloak image in `values.yaml` and the one
  `realm-config-job` runs are bumped in the same change.
- **Setup jobs are hooks with existence guards.** A plain Job goes `OutOfSync`
  forever once its spec changes; a hook without a guard rotates keys on every
  sync.

## 9. What Keycloak records

Sign-ins, failed sign-ins and every administrative change go to the pod's log, and
from there to Loki, which keeps them for 30 days ([chapter 11](alerting.md)). Each
line names the account, the client and the address. In Grafana:

```
{namespace="keycloak"} |= "org.keycloak.events" |~ "LOGIN_ERROR|operationType"
```

The realm's `eventsEnabled` and `adminEventsEnabled` are `false` on purpose. They
do not switch this log off: they only decide whether Keycloak also keeps a copy in
its own database, where whoever takes over the realm could delete it.
