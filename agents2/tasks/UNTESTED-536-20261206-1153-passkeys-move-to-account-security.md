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
