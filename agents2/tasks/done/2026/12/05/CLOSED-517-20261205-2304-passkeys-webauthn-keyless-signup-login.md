---
## Closing summary (TOP)

- **What happened:** Passkeys / WebAuthn MVP for owner signup and login was implemented and verified on development.
- **What was done:** Schema and `/webauthn/*` ceremony APIs with Origin/RP checks and rate limits; login/register and Settings passkey UI with i18n; docs `docs/0115-passkeys-webauthn.md` and CHANGELOG.
- **What was tested:** Tester overall PASS - 9 pytest cases, config/Origin allowlist curls, front build clean, landing smoke, UI entry points, Settings passkeys card, Chrome virtual authenticator create ceremony; full mailbox-backed e2e login assertion left to real-device smoke per Headless/CI note.
- **Why closed:** All automated and virtual-authenticator pass/fail criteria met; MVP ready for real-device smoke on configured Origins.
- **Closed at (UTC):** 2026-12-06 01:45
---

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
- **CLOSED** - tester overall **PASS** (2026-12-06 UTC).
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

## Test report

1. **Date/time (UTC):** start 2026-12-06T01:42:21Z; end 2026-12-06T01:44:26Z. Log window: pos-back / pos-front ~01:42-01:44Z.
2. **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml` on amvara3; `BASE_URL=http://127.0.0.1:14202`; HTTPS Origin host `https://pos-dev.157.90.66.148.sslip.io`; branch `development`.
3. **What was tested:** Automated pytest + config/Origin curl checks; front build cleanliness; landing smoke; login/register passkey UI; Settings → Security passkeys card; Chrome CDP virtual authenticator `credentials.create` after signup/options; docs `docs/0115-passkeys-webauthn.md` accuracy. Full end-to-end signup verify + login assertion with email verify was not completed in headless (no mailbox); covered by API tests + virtual create + UI presence per Headless/CI note.
4. **Results:**
   - pytest `tests/test_webauthn_auth.py`: **PASS** - 9 passed in ~2s.
   - `GET /api/webauthn/config`: **PASS** - `{"enabled":true,"rp_name":"Satisfecho"}`.
   - login/options matching Origin (`https://pos-dev.157.90.66.148.sslip.io`): **PASS** - HTTP 200 + `challenge_id` / `publicKey`.
   - login/options wrong Origin (`https://evil.example`): **PASS** - HTTP 400 `webauthn_origin_invalid`.
   - Front compile (pos-front last 25m): **PASS** - no `Application bundle generation failed` / TS errors.
   - Landing smoke `test-landing-version.mjs`: **PASS** - landing version OK; password demo login + sidebar OK.
   - Login UI passkey button (`data-testid=login-passkey`) + password field: **PASS** on http://127.0.0.1:14202/login and HTTPS host.
   - Register UI passkey button after Get started (step 1): **PASS** - `register-passkey` + password fields present.
   - Settings → Security passkeys card after password login: **PASS** - `settings-passkeys-card` + `passkey-add`; `GET /webauthn/credentials` 200 for demo user.
   - Last-passkey guard (code + unit unusable-password): **PASS** - `delete_credential` returns `webauthn_last_credential` when password unusable; `test_unusable_never_verifies` green.
   - Virtual authenticator create ceremony (CDP on HTTPS host): **PASS** - signup/options 200; `navigator.credentials.create` returned `public-key` credential.
   - Docs `docs/0115-passkeys-webauthn.md`: **PASS** - routes, config, UI, browser matrix, fail-closed Origin notes match implementation.
5. **Overall:** **PASS**
6. **Product owner feedback:** Passkeys MVP is ready for real-device smoke (Touch ID / Face ID / Windows Hello) on an Origin listed in CORS/WEBAUTHN_ORIGINS. Automated and virtual-authenticator checks show Origin allowlisting, UI entry points, Settings management surface, and ceremony option plumbing work. Production still needs explicit `WEBAUTHN_RP_ID` / Origins for the live host before relying on satisfecho.de ceremonies.
7. **URLs tested:**
   1. http://127.0.0.1:14202/
   2. http://127.0.0.1:14202/login
   3. http://127.0.0.1:14202/login?tenant=1
   4. http://127.0.0.1:14202/register (and /en/register step 1)
   5. http://127.0.0.1:14202/dashboard
   6. http://127.0.0.1:14202/settings?section=security#security
   7. https://pos-dev.157.90.66.148.sslip.io/login
   8. http://127.0.0.1:14202/api/webauthn/config
   9. http://127.0.0.1:14202/api/webauthn/login/options (POST)
8. **Relevant log excerpts:**
   ```
   GET /webauthn/config HTTP/1.1" 200 OK
   POST /webauthn/login/options ... 200 OK   (allowed Origin)
   POST /webauthn/login/options ... 400 Bad Request  (webauthn_origin_invalid)
   GET /webauthn/credentials ... tenant_id=1 user=ralf@roeber.de 200 OK
   POST /webauthn/signup/options ... 200 OK
   FRONT_ERR_COUNT:0 (pos-front, no TS/bundle failures in window)
   pytest: 9 passed
   ```
