# Passkeys / WebAuthn (platform fingerprint / Face ID)

**Status:** Implemented MVP - GitHub [#517](https://github.com/satisfecho/pos/issues/517).

Keyless signup/login via **WebAuthn passkeys** (Touch ID, Face ID, Windows Hello). Not related to reservation `client_fingerprint` fields.

Password email/JWT auth remains supported. Deferred social OAuth notes: [0022-oauth-social-login-notes.md](0022-oauth-social-login-notes.md).

## Product behaviour

- **Owner register** (`/register`): optional **Continue with passkey** (no password). Email verification still required; after verify the user asserts the passkey once to continue onboarding.
- **Login** (`/login`): **Sign in with passkey** when the browser supports WebAuthn and the account has a registered credential.
- **Login without a passkey yet (#537):** If the user clicks **Sign in with passkey** and the account has **no** credential, the UI does not loop on a dead WebAuthn error. It asks for **password** (Flow A). After a successful password (or OTP) login, staff/owner users see a **Set up a passkey?** step that reuses the same authenticated `/webauthn/register/*` ceremony as Account security → Add passkey. **Not now** skips into the app; cancel/`NotAllowedError` stays logged in. Soft prompt (Flow B): after a normal password login with an empty credential list, the app **enters as usual** and the staff shell shows a dismissible banner (`data-testid="passkey-setup-soft-banner"`) once per session (`pos_passkey_setup_offer` / `pos_passkey_setup_skipped`). CTA opens **Account security** (`/account/security`). Couriers and provider portal users are not offered this staff setup.
- **Account security** (`/account/security`, #536): list / add / remove passkeys (per user, not per restaurant). Settings → Security keeps a short link to that page. Cannot remove the last passkey on a passkey-only account (set a password first via reset).
- Passkey login **skips TOTP** (the authenticator already provides phishing-resistant MFA). Password login still requires OTP when enabled.

## Backend

- Table `user_webauthn_credential` (migration `20261205234500_user_webauthn_credential.sql`).
- Routes under `/webauthn/*` (`back/app/webauthn_routes.py`): config, signup/login/register ceremonies, credential CRUD.
- Owner passkey signup shares virgin-deploy bootstrap with password `/register` via `owner_signup.get_virgin_bootstrap_tenant` (COUNT queries; no full-table User/Tenant loads - #553).
- Successful passkey login records `login_event` / `last_login_at` / tenant activity via shared **`login_events.record_login_success`** (same helper as password `/token`; activity payload includes `method=webauthn`).
- Dependency: `webauthn` (py_webauthn) in `back/requirements.txt`.
- Passkey-only users store an unusable password hash (`security.make_unusable_password()`).
- Challenges live in Redis (memory fallback), TTL via `WEBAUTHN_CHALLENGE_TTL_SECONDS`.

### Config (`config.env`)

| Variable | Default | Notes |
|----------|---------|--------|
| `WEBAUTHN_ENABLED` | `true` | Kill switch |
| `WEBAUTHN_RP_ID` | empty | Fixed RP ID (e.g. `satisfecho.de`). Empty = Origin hostname |
| `WEBAUTHN_RP_NAME` | `Satisfecho` | Display name in OS prompt |
| `WEBAUTHN_ORIGINS` | empty | Allowed Origins; empty = `CORS_ORIGINS` |
| `RATE_LIMIT_WEBAUTHN_PER_15MIN` | `20` | Ceremony rate limit (higher in DEV) |

Production should set `WEBAUTHN_RP_ID` and an explicit `WEBAUTHN_ORIGINS` / `CORS_ORIGINS` allowlist.

Ceremonies require the browser **Origin** to match that allowlist. On amvara3, open the app via the HTTPS `pos-dev…sslip.io` host (not only `http://127.0.0.1:14202`) so Origin matches `CORS_ORIGINS`.

Local Docker (HAProxy on host port 80 and/or 4202): include **`http://localhost`** and **`http://127.0.0.1`** (no port) in `CORS_ORIGINS` / `WEBAUTHN_ORIGINS` when you open `http://localhost/...`. Also include `:4202` / `:4200` if you use those URLs. `localhost` and `127.0.0.1` are different RP IDs - pick one host and stick to it.

## Frontend

- Native `navigator.credentials.create` / `get` helpers: `front/src/app/auth/webauthn.util.ts` (no extra npm package).
- Buttons on login/register; manage UI on **Account security** (`/account/security`). Settings → Security links there.

## Testing

- API unit tests: `back/tests/test_webauthn_auth.py` (options shape, challenge store, config endpoint, Origin checks).
- Full create/assert ceremonies need a real platform authenticator or a browser virtual authenticator (Chrome DevTools / Puppeteer). Headless CI may skip the UI ceremony; document manual checks on a laptop with Touch ID / Windows Hello / Android passkey.
- Smoke: `GET /webauthn/config` returns `{ enabled, rp_name }`; login page shows passkey button when supported.
- Manual (#537 / #536): On a WebAuthn-capable browser, use an account with password but **no** passkey. Click **Sign in with passkey** → expect guidance to use password (no hanging OS prompt). After password login, expect **Set up a passkey?** (`data-testid="login-passkey-setup"`). Register succeeds → credential appears under Account security and **Sign in with passkey** works on next visit. **Not now** enters the app. After a normal password login with no passkeys (Flow B), staff home loads immediately and a soft banner (`passkey-setup-soft-banner`) appears once per session; its CTA opens `/account/security`.

## Browser / OS matrix (manual)

| Platform | Typical authenticators | Notes |
|----------|------------------------|-------|
| macOS Safari / Chrome | Touch ID | HTTPS or localhost |
| iOS Safari | Face ID / Touch ID / passkey | Secure context required |
| Windows Chrome / Edge | Windows Hello | |
| Android Chrome | Screen lock / fingerprint | |
| Firefox | Platform / security key | Version-dependent |
| Headless CI | Usually none | Prefer API/unit tests; skip full UI ceremony |

Wrong Origin or unknown credential must fail closed.
