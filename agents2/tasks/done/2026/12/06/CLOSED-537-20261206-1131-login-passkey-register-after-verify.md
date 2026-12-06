---
## Closing summary (TOP)

- **What happened:** Login offered passkey sign-in even when the account had no credential, leaving users stuck after a failed or useless WebAuthn ceremony.
- **What was done:** Flow A guides no-credential passkey attempts through password then blocking setup; Flow B offers a dismissible soft banner after password login; reuse existing register endpoints, docs, and i18n.
- **What was tested:** Build/smoke/API, Flow A register + next-visit passkey login, Skip, Flow B banner, Cancel, docs/i18n, and existing-passkey regression on pos-dev - overall PASS.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-06 17:09
---

# Login: after identity verify, jump into passkey registration when none exists

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/537
- **537**

## Status
- **WIP → UNTESTED:** Implementation complete (2026-12-06). Flow A + Flow B on `/login`; reused `/webauthn/register/*` + `createPasskey`. Docs + i18n updated.

## Problem / goal
On `/login`, **Sign in with passkey** is offered when WebAuthn is supported, but if the account has **no registered passkey** the ceremony fails or goes nowhere useful. After the user proves identity (email + correct password, or successful sign-in), take them **into registering a passkey** (or a clear guided path) instead of leaving them stuck.

Complements moving passkey management to account settings (#536). Related: #517, `docs/0115-passkeys-webauthn.md`.

## High-level instructions for coder
- Work on **`development`**. Sync before edits.
- Reuse existing `webauthn.util` / register-options endpoints; do not invent a second ceremony stack.
- Flow A: passkey button with no credential → do not loop on a dead WebAuthn error; prompt password if needed; on successful password login open register-passkey (same as Add passkey), with clear success/cancel.
- Flow B (optional soft prompt): after password login, if credential list is empty and browser supports WebAuthn, offer dismissible one-time setup; do not block app entry.
- Guardrails: never register without an authenticated session (or documented verified signup); Cancel / NotAllowedError → stay logged in (B) or return to login with clear message (A); passkey-only accounts keep existing rules; no secrets in logs.
- i18n for new copy; update `docs/0115-passkeys-webauthn.md`; smoke or manual checklist on a WebAuthn-capable browser.
- Coordinate UI with #536 (account-security passkey home) if that lands first; otherwise register via existing add-passkey path.
- Acceptance mirrors issue #537 checkboxes.

## What was implemented
- `front/src/app/auth/login.component.ts`: Flow A - when login options return `has_credentials: false`, set `pendingPasskeyRegister`, show `AUTH.PASSKEY_NONE_USE_PASSWORD`, focus password (no WebAuthn get). After password/OTP success, blocking setup step (`login-passkey-setup`); register uses `webAuthnRegisterOptions` + `createPasskey` + `webAuthnRegisterVerify`. Skip stores `pos_passkey_setup_skipped`. Cancel stays logged in on the setup step.
- Flow B: after normal password login with empty credentials, **do not block** entry; set `pos_passkey_setup_offer` and show dismissible staff-shell banner (`passkey-setup-soft-banner`) → Settings → Security.
- Keys in `webauthn.util.ts`; sidebar banner in `sidebar.component.ts`.
- i18n: new `AUTH.PASSKEY_*` keys in all locales; updated `PASSKEY_NONE_FOR_EMAIL`.
- Docs: `docs/0115-passkeys-webauthn.md` product + manual test notes.
- Changelog: Unreleased Added for #537.

## Testing instructions

1. **Build:** Confirm `pos-front` logs show a successful rebuild (no TS/NG errors) after the login change.
2. **Smoke:** `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:14202/` (or `4202`) expect `200`. Optional: `BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front`.
3. **API:** `GET /api/webauthn/config` returns `{ enabled: true, ... }` (via HAProxy).
4. **Flow A (manual, WebAuthn browser):** Staff user with password and **zero** passkeys. On `/login`, enter email → **Sign in with passkey** → expect banner to use password (no hanging OS prompt). Sign in with password → expect `data-testid="login-passkey-setup"`. Click **Set up passkey**, complete OS prompt → success → Continue into app. Confirm Settings → Security lists the passkey; next visit **Sign in with passkey** works.
5. **Skip:** Same Flow A but **Not now** → enter app without a passkey; still logged in.
6. **Flow B:** Clear `pos_passkey_setup_skipped` / `pos_passkey_setup_offer` if set. Password login (do not click passkey first) with empty credentials → leave `/login` into the app; expect soft banner `passkey-setup-soft-banner`. Dismiss → no re-prompt that session.
7. **Cancel:** On setup step, dismiss OS authenticator → stay on setup with cancel message; Skip still enters app.
8. **Docs / i18n:** Spot-check `docs/0115-passkeys-webauthn.md` #537 section; `python3 scripts/check-i18n-locale-parity.py` (known pre-existing `ar.json` gaps unrelated to AUTH.PASSKEY_*).
9. **Regression:** Account that already has a passkey → password or passkey login goes straight to staff home (no setup step).

## Test report

1. **Date/time (UTC):** 2026-12-06T17:04:17Z start – 2026-12-06T17:08:27Z end. Log window ~17:04–17:09 UTC.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3). `BASE_URL=https://pos-dev.157.90.66.148.sslip.io` (required: `WEBAUTHN_ORIGINS` / `CORS_ORIGINS` allow only that origin; `http://127.0.0.1:14202` returns 200 for smoke but WebAuthn origin is rejected). Branch: `development`. Chromium + CDP virtual authenticator (`PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser`). Ephemeral staff user `passkey-537-test@amvara.de` (0 passkeys) created for Flow A/B; regression used demo owner with existing passkey.
3. **What was tested:** Build/smoke/API; Flow A (password guidance → setup → register → Security list → next-visit passkey login); Skip; Flow B soft banner + dismiss; Cancel (NotAllowedError) + Skip; docs #537 + AUTH.PASSKEY_* i18n; regression with existing passkey.
4. **Results:**
   - Build (pos-front successful rebuild): **PASS** — latest `Application bundle generation complete` (e.g. 2026-12-06T15:49:10.948Z); no current TS/NG errors for login/passkey (earlier waiter-floor TS errors in the same hour were unrelated and later builds succeeded).
   - Smoke HTTP 200: **PASS** — `curl http://127.0.0.1:14202/` → 200; sslip.io → 200. Landing: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-landing-version.mjs` → RESULT OK.
   - API `GET /api/webauthn/config`: **PASS** — `{"enabled":true,"rp_name":"Satisfecho"}`.
   - Flow A no-cred → password banner (no hanging get): **PASS** — banner `AUTH.PASSKEY_NONE_USE_PASSWORD` / "No passkey yet… Sign in with your password…"; setup not shown yet.
   - Flow A after password → `login-passkey-setup`: **PASS** — testid present on `/login?tenant=1`.
   - Flow A register + Security list: **PASS** — `login-passkey-setup-success`; `GET /webauthn/credentials` count=1; `/account/security` showed passkey.
   - Next visit Sign in with passkey: **PASS** — after register+logout, passkey login → `/dashboard`; back log `POST /webauthn/login/verify` 200.
   - Skip (Not now): **PASS** — entered `/dashboard` still logged in.
   - Flow B soft banner: **PASS** — password-only login → `/dashboard` (not blocking setup); `passkey-setup-soft-banner` present; dismiss removed it.
   - Cancel: **PASS** — mocked `NotAllowedError` on `navigator.credentials.create` → error "Passkey prompt was cancelled.", stayed on setup, Skip → `/dashboard`. (Initial harness attempt with `automaticPresenceSimulation=false` hung create and disabled Skip; product cancel path verified with NotAllowedError.)
   - Docs / i18n: **PASS** — `docs/0115-passkeys-webauthn.md` has #537 Flow A/B notes; all locales include AUTH.PASSKEY_* keys; `check-i18n-locale-parity.py` fails only on pre-existing `ar.json` gaps (no PASSKEY misses).
   - Regression (existing passkey): **PASS** — demo owner password login → `/dashboard`, no `login-passkey-setup`, no soft banner.
5. **Overall:** **PASS**
6. **Product owner feedback:** After identity verify, empty-passkey accounts get a clear path into registration (or Skip) instead of a dead WebAuthn loop; soft banner for normal password login is dismissible and non-blocking. Works against the allowed WebAuthn origin; local 127.0.0.1 is fine for smoke but not for ceremony checks on this host.
7. **URLs tested:**
   1. https://pos-dev.157.90.66.148.sslip.io/login?tenant=1
   2. https://pos-dev.157.90.66.148.sslip.io/dashboard
   3. https://pos-dev.157.90.66.148.sslip.io/account/security
   4. http://127.0.0.1:14202/ (smoke + landing-version)
   5. https://pos-dev.157.90.66.148.sslip.io/api/webauthn/config
8. **Relevant log excerpts:**
```
pos-front: Application bundle generation complete. [1.213 seconds] - 2026-12-06T15:49:10.948Z
pos-back: GET /webauthn/config 200
pos-back: POST /webauthn/login/options 200
pos-back: POST /token?tenant_id=1 200
pos-back: GET /webauthn/credentials 200 (user=passkey-537-test@amvara.de)
pos-back: POST /webauthn/register/options 200
pos-back: POST /webauthn/register/verify 200
pos-back: POST /webauthn/login/verify 200
```
