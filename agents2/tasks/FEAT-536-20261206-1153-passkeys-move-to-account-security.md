# Move passkey management to user account settings

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/536
- **536**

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
