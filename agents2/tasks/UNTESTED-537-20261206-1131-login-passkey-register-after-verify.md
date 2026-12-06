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
