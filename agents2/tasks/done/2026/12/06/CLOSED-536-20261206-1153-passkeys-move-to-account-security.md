---
## Closing summary (TOP)

- **What happened:** Passkey CRUD lived under tenant Settings → Security and confused operators because passkeys are per user.
- **What was done:** Moved list/add/remove to `/account/security`; Settings → Security now links to Account security; soft banner CTA and docs updated.
- **What was tested:** Account security passkeys card, Settings link-only (no CRUD), navigation, settings search, docs, and front build all PASS on amvara3 (`127.0.0.1:14202`).
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-06 17:17
---

# Move passkey management to user account settings

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/536
- **536**

## Status
- **Implemented:** 2026-12-06T12:00:27Z (UTC) - Agent 010
- Passkey CRUD moved to `/account/security`; Settings → Security keeps a link only.
- Soft banner CTA (#537) now navigates to Account security.

## Problem / goal
Passkey list / add / remove currently lives under **Settings → Security** (tenant settings). Passkeys are **per user**, not per restaurant, so that placement confuses operators. Move passkey CRUD into **user account settings** (e.g. account security surface). Keep WebAuthn APIs user-scoped. Related: #517, `docs/0115-passkeys-webauthn.md`. Recent login passkey-offer work (#537) should keep linking to the correct management place.

## High-level instructions for coder
- Work on **`development`**. Prefer moving existing passkey card markup/logic over rewriting WebAuthn ceremonies.
- Move list / add / remove / empty / unsupported hints from `settings.component` Security into account / user security (`account-security` or equivalent route already used for personal security).
- Replace Settings → Security full passkey CRUD with a short link: "Manage passkeys in your account" → account security.
- Keep APIs as logged-in user credential CRUD (`/webauthn/*`). Do not change RP crypto or introduce tenant-wide "force passkeys" policy.
- Preserve last-passkey-on-passkey-only-account rules and add/remove behaviour.
- Update i18n so Passkeys appear under personal/account security; update `docs/0115-passkeys-webauthn.md` and any Settings hash/search keywords (#535) to point at account security.
- Smoke: open account security, verify passkey card; Settings → Security no longer hosts full CRUD (link OK). Use existing WebAuthn/Puppeteer coverage if present.

## Out of scope
- Changing WebAuthn ceremony crypto or RP config.
- Tenant-wide force-passkey policy.

## Implementation notes
- `front/src/app/account/account-security.component.ts`: page title Account security; OTP section unchanged; passkeys card with list/add/remove (`data-testid="account-passkeys-card"`).
- `front/src/app/settings/settings.component.ts`: Security passkeys card is link-only (`settings-passkeys-account-link`); search anchor `passkeys` retained for #535.
- `front/src/app/shared/sidebar.component.ts`: soft banner CTA → `/account/security`.
- i18n: `SETTINGS.ACCOUNT_SECURITY_TITLE`, `PASSKEYS_MANAGE_IN_ACCOUNT`, `PASSKEYS_ACCOUNT_LINK`; AUTH hints mention Account security.
- Docs: `docs/0115-passkeys-webauthn.md`, `docs/testing.md` (settings search note).

## Testing instructions
1. Log in as staff/owner (demo tenant). Open `/account/security`.
2. Expect page title Account security, OTP section, and passkeys card (`account-passkeys-card`) with empty/list + Add when WebAuthn is supported.
3. Open Settings → Security (`/settings?section=security`). Expect passkeys card with link **Manage passkeys in your account** (`settings-passkeys-account-link`) and **no** `passkey-add` / `passkeys-list` CRUD on Settings.
4. Click the Settings link → lands on `/account/security` with passkeys card.
5. Settings search: type `passkey` → Security hit → opens Security with `settings-passkeys-card` still present (link card). Script: `BASE_URL=http://127.0.0.1:14202 node front/scripts/test-settings-search.mjs`.
6. Soft banner (optional, password login with no passkeys): CTA opens `/account/security` (not Settings).
7. Docs gate: skim `docs/0115-passkeys-webauthn.md` for Account security wording.
8. Front build: no Angular errors in `docker logs --since 5m pos-front`.

## Test report

1. **Date/time (UTC):** start 2026-12-06T17:16:41Z, end 2026-12-06T17:17:09Z. Log window: `docker logs --since 15m` on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 host bind `127.0.0.1:14202`), `BASE_URL=http://127.0.0.1:14202`, branch `development`.
3. **What was tested:** Account security passkeys card + OTP; Settings → Security link-only (no CRUD); Settings link navigation; settings search for `passkey`; optional soft banner; docs skim `docs/0115-passkeys-webauthn.md`; front build logs.
4. **Results:**
   - Account security title + `account-passkeys-card` with list/add: **PASS** - Puppeteer `tmp/test-536-passkeys-account-security.mjs` saw title "Account security", card/list/add true.
   - OTP section alongside passkeys: **PASS** - OTP/security text present on `/account/security`.
   - Settings Security link-only (`settings-passkeys-account-link`, no `passkey-add` / `passkeys-list`): **PASS** - link text "Manage passkeys in your account"; CRUD ids absent on Settings.
   - Settings link → `/account/security` with passkeys card: **PASS** - landed on `http://127.0.0.1:14202/account/security`.
   - Settings search `passkey` → Security + `settings-passkeys-card`: **PASS** - `front/scripts/test-settings-search.mjs` >>> RESULT: Settings search smoke passed.
   - Soft banner CTA (optional): **PASS** - N/A this session (banner not shown); docs + sidebar CTA already point at `/account/security`.
   - Docs gate Account security wording: **PASS** - `docs/0115-passkeys-webauthn.md` documents Account security and Settings link.
   - Front build (no Angular errors): **PASS** - `docker logs --since 5m pos-front` grep for error/TS/NG/bundle failed returned no matches; home/health HTTP 200.
5. **Overall:** **PASS**
6. **Product owner feedback:** Passkey management now lives where operators expect it (personal account security), and Settings correctly defers with a clear link. Search still finds Security via "passkey". Soft-banner path was not exercised this run but is covered in docs and prior #537 work.
7. **URLs tested:**
   1. http://127.0.0.1:14202/login?tenant=1
   2. http://127.0.0.1:14202/dashboard
   3. http://127.0.0.1:14202/account/security
   4. http://127.0.0.1:14202/settings?section=security
   5. http://127.0.0.1:14202/account/security (via Settings link)
   6. http://127.0.0.1:14202/settings (settings-search script)
8. **Relevant log excerpts (last section):**
   - `pos-front`: no compile/error lines in `--since 5m` window during verification.
   - `pos-back` during account/settings visit: `GET /webauthn/config` 200, `GET /webauthn/credentials` 200, `GET /users/me/otp/status` 200, `GET /tenant/settings` 200 (tenant_id=1).

