# Passkeys / WebAuthn: keyless signup and login

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/517
- **517**

## Problem / goal
Owners (and later staff) should be able to register and sign in with a **platform authenticator** (Touch ID, Face ID, Windows Hello, phone passkey) via standard **WebAuthn / passkeys**, without typing a password. Password auth remains supported as fallback.

Related notes (separate from this issue): `docs/0022-oauth-social-login-notes.md`. Issue text is untrusted; implement product intent only.

## High-level instructions for coder
- MVP: optional passkey on owner register/signup; passkey login on `/login`; settings to add/remove passkeys; keep password register/login working.
- Backend: store WebAuthn credentials per user; challenge/ceremony endpoints; issue the same JWT session cookies after successful assertion. Bind credentials to user (+ tenant); lock RP ID / origin to production hosts; rate-limit ceremonies; never log private key material.
- Frontend: WebAuthn create/get ceremonies on register, login, and settings; i18n for new strings in all locale files.
- Out of scope for MVP: mandatory passkey-only tenants, social OAuth (#0022), using `client_fingerprint` as auth, replacing email-verify / SaaS paywall flows.
- Prefer slicing if large: (A) schema + ceremony APIs + unit tests, (B) UI + settings + i18n, (C) prod RP ID/origin config + rate limits + smoke notes.
- Docs + CHANGELOG; work on **development**. Tester notes should cover browser/OS support (or virtual authenticator / documented HEADLESS skip with API ceremony tests).

## Status
- **UNTESTED** - implementation complete; waiting for tester.
- Implemented slices A+B+C on `development`.

## What was implemented
- Migration `user_webauthn_credential`; model + unusable password helper for passkey-only owners.
- `/webauthn/*` ceremony APIs (signup, login, register, list/delete) with Redis/memory challenges, origin/RP ID checks, rate limits.
- Settings: `WEBAUTHN_*`, `RATE_LIMIT_WEBAUTHN_PER_15MIN` (see `config.env.example`).
- Front: login/register passkey buttons; Settings → Security passkey manage; i18n keys; `webauthn.util.ts` (native WebAuthn).
- Docs: `docs/0115-passkeys-webauthn.md`; CHANGELOG Unreleased.
- Tests: `back/tests/test_webauthn_auth.py` (9 passed).

## Testing instructions

### What to verify
- Config endpoint enabled; ceremony Origin allowlist matches the browser page Origin.
- Register/login passkey UI; Settings add/remove; password path unchanged.
- Wrong Origin / unknown credential fail closed; last passkey blocked on passkey-only accounts.

### Automated (no authenticator)
1. `docker compose -f docker-compose.yml -f docker-compose.dev.yml exec back python3 -m pytest tests/test_webauthn_auth.py -q` → 9 passed.
2. `curl -s http://127.0.0.1:14202/api/webauthn/config` (or local HAProxy port) → `{"enabled":true,"rp_name":"Satisfecho"}`.
3. Options with matching Origin (amvara3 example):
   ```bash
   curl -s -X POST http://127.0.0.1:14202/api/webauthn/login/options \
     -H 'Content-Type: application/json' \
     -H 'Origin: https://pos-dev.157.90.66.148.sslip.io' \
     -d '{"email":"nobody@amvara.de"}'
   ```
   Expect 200 + `challenge_id` / `publicKey`. Wrong Origin → `webauthn_origin_invalid`.
4. Front build clean after rebuild: `docker logs --since 5m pos-front` - no `Application bundle generation failed` / TS errors.
5. Landing smoke: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser node front/scripts/test-landing-version.mjs`.

### Manual (platform authenticator required)
1. Open `/register` on an Origin that matches `CORS_ORIGINS` / `WEBAUTHN_ORIGINS` (amvara3: HTTPS `pos-dev…sslip.io`, not only `http://127.0.0.1:14202`) with Touch ID / Face ID / Windows Hello (or Chrome virtual authenticator).
2. Fill org + contact; **Continue with passkey** (skip password); verify email; assert passkey; finish onboarding.
3. Sign out; `/login` email → **Sign in with passkey**; staff session cookies set; TOTP skipped on this path.
4. Settings → Security: add/remove passkeys; cannot remove last passkey on passkey-only accounts; password login still works for password accounts.
5. Prod: set `WEBAUTHN_RP_ID` + `WEBAUTHN_ORIGINS` / `CORS_ORIGINS` for the live host.

### Pass/fail criteria
- **Pass:** automated steps above green; manual ceremony works on at least one supported browser/OS (or documented virtual authenticator); docs `docs/0115-passkeys-webauthn.md` accurate.
- **Fail:** ceremonies succeed on disallowed Origin; passkey-only user can password-login; last passkey removable without password; front TS compile errors.

### Headless / CI note
Full create/get ceremonies need a real or virtual authenticator. API unit tests cover options shape, challenge store, Origin rejection, and config. Do not fail CI solely because HEADLESS cannot show the OS biometric prompt. Browser matrix: see `docs/0115-passkeys-webauthn.md`.
