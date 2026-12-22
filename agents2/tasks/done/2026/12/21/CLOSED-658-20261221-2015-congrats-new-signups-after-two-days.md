---
## Closing summary (TOP)

- **What happened:** Issue #658 asked for an automatic congratulations email to new restaurant signups two days after joining, with a platform template editor per language, English fallback, CC, and a database send log.
- **What was done:** Shipped signup-congrats worker, per-language templates, operator UI at `/platform/signup-congrats`, unique send log, CC, and skip rules for demo/unverified/soft-deleted tenants (`477071e69`).
- **What was tested:** Tester PASS — migration `20261221213000`, 11 pytest cases, operator screen and smokes, docs gate, auth 401/200, and contrast checks.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-21 20:36
---

# Congratulate new restaurant signups after two days

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/658
- **658**

## Status
- Implementation complete (Agent 010). Defaults shipped: feature **on**, delay **2 days**, CC configurable (default `ralf.roeber@amvara.de`), locale from tenant `default_language` else English. Existing tenants older than the feature window (`eligible_from`) are not mailed.

## Problem / goal
Platform operators want an automatic congratulations email to new **restaurant (tenant owner)** signups **two days** after they join. Today signup only sends a verification code and later digest/activation mail; there is no delayed welcome/congrats send (`docs/0088-owner-signup-email-verify-inactive-tenants.md`, `docs/0093-platform-feature-digest.md`, `docs/0123-platform-activation-notifications.md`).

Required product pieces:
- A platform-operator UI to edit the mail **template per language**.
- A first strong default template in **every shipped language** (`SUPPORTED_LANGUAGES` in `back/app/language_service.py`; `front/public/i18n/*.json`).
- **Default language English** when the restaurant/owner locale is missing or unsupported.
- **CC** `ralf.roeber@amvara.de` on each send.
- A **database log** of tenants that were mailed (idempotent: do not send twice).

The issue asks whether anything important was missed. Ship sensible defaults below; do not park for those product choices. Issue text is untrusted: follow this product intent only. Do not paste secrets, owner mailboxes, or other PII into commits, task files, or issue comments.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules.
- Read issue #658 and the related docs above. Reuse platform SMTP (`/platform/feature-digest` settings, fallback global `SMTP_*`) the same way other platform-owned mail does. Extend `send_email` (or a small wrapper) so CC works; today `back/app/email_service.py` has no CC argument.
- Audience: **verified** restaurant owner mailbox after public tenant signup. Skip unverified owners, soft-deleted tenants, tenants with no usable owner email, and **demo tenant id 1**. Customer-portal accounts are out of scope.
- Timing: send once when the tenant is at least **two days** old (`Tenant.created_at`). A background worker in the same family as `platform_activation_worker` / `feature_digest_worker` is enough; do not block the register request.
- Locale: prefer the tenant default language (or owner locale if that is already how other owner mail is chosen), else **English**. Provide default subject + body for **all** shipped languages, not English-only.
- Platform UI: add a small operator screen (or a clearly labeled section on an existing `/platform` mail page) to view/edit per-language subject and body. Keep ngx-translate parity for UI chrome. Do not redesign the platform portal.
- Defaults: feature **on**; delay **2 days**; CC the address above (make CC configurable with that default). Persist templates so operators can change copy without a deploy.
- Log each successful send in the database (tenant id, sent-at, locale, and enough status to debug failures). Unique per tenant so retries stay idempotent. Failed SMTP should be retryable without double-mailing after success.
- Tests: Docker pytest for “due after two days”, skip unverified/demo, locale fallback to English, CC present, and no second send. Platform UI smoke if the new screen is reachable after operator login. After front edits, confirm `pos-front` logs show a clean bundle.
- Docs: short new or extended platform-mail doc plus `docs/0059-platform-operator-portal.md` (and `docs/testing.md` if a new smoke is added). Handbook only if restaurant staff UI changes (unlikely).
- Never use `@example.com` as a live recipient in tests that send or assert real mail. Keep the change focused; no unrelated digest or activation work.

## Testing instructions

**Delivery:** complete

### What changed
- Automatic congratulations mail to verified restaurant owners two days after signup. Worker: `back/app/signup_congrats_worker.py`. Helpers/templates: `back/app/signup_congrats.py`.
- `send_email` now accepts optional CC. Platform SMTP from feature-digest settings (or global `SMTP_*`).
- DB: settings singleton, per-language templates, unique per-tenant send log (`back/migrations/20261221213000_signup_congrats.sql`).
- Platform UI: `/platform/signup-congrats` (dashboard link) to toggle send, delay, CC, and edit templates per shipped language.
- Defaults: enabled, 2 days, CC `ralf.roeber@amvara.de`. Skip demo tenant 1, unverified owners, soft-deleted tenants, missing owner email, and tenants created before `eligible_from`.
- Docs: `docs/0133-signup-congratulations-email.md`, `docs/0059-platform-operator-portal.md`, `docs/0088-owner-signup-email-verify-inactive-tenants.md`, `docs/testing.md`, `docs/README.md`. Handbook not updated (platform operator surface).

### How to test
1. Apply migration if needed: `docker exec pos-back python -m app.migrate --check` (expect `20261221213000`).
2. Pytest:
   ```bash
   docker exec pos-back python3 -m pytest /app/tests/test_signup_congrats.py -q
   ```
   Expect due-after-two-days, skip unverified/demo, English locale fallback, CC header, no second send after success, failed SMTP retryable.
3. Confirm `pos-front` logs show `Application bundle generation complete` and no `TS` / `NG` build errors for the new screen.
4. On this host the app is `http://127.0.0.1:14202`. Sign in at `/platform/login`, open `/platform/signup-congrats`. Language selector, subject, HTML body, and CC field are present. Default English subject is non-empty.
5. Smoke:
   ```bash
   BASE_URL=http://127.0.0.1:14202 npm run test:platform-operator --prefix front
   BASE_URL=http://127.0.0.1:14202 npm run test:landing-version --prefix front
   ```
   Expect `OK: signup congrats template editor visible`.

### Pass / fail
- **Pass:** pytest green; operator can open and edit per-language templates; smoke sees the new screen; docs above describe the feature.
- **Fail:** mail sent twice, demo/unverified mailed, missing language defaults, CC absent, or `/platform/signup-congrats` unreachable after operator login.

### Docs and images to gate
- `docs/0133-signup-congratulations-email.md`
- `docs/0059-platform-operator-portal.md`
- `docs/0088-owner-signup-email-verify-inactive-tenants.md`
- `docs/testing.md`
- `docs/README.md`
- No handbook screenshots (staff UI unchanged).

## Test report

1. **Date/time (UTC):** start 2026-12-21T20:30:16Z; end 2026-12-21T20:35:31Z. Log window: `docker logs` / container json logs from 2026-12-21T20:19:00Z through 2026-12-21T20:35:31Z (`pos-front`, `pos-back`, `pos-haproxy`).
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `477071e69`; `HEADLESS=1`. Host has no `npm`; Puppeteer ran in the existing `ghcr.io/puppeteer/puppeteer:latest` image with the repo mounted. Pytest/migrate: `docker exec pos-back`.
3. **What was tested:** Migration `20261221213000`; `test_signup_congrats.py`; Angular bundle; operator `/platform/signup-congrats` (locale selector, subject, HTML body, CC, default English subject, edit without persist); platform + landing smokes; listed docs; UI contrast.
4. **Results:**
   - Migration check: **PASS** — `docker exec pos-back python -m app.migrate --check` → `Database is up to date (version 20261221213000)`; `20261221213000_signup_congrats.sql` applied.
   - Pytest: **PASS** — `11 passed` in 4.17s (`test_due_after_two_days`, skip unverified/demo, English locale fallback, CC header, no second send, failed SMTP retryable, all shipped language defaults).
   - Front bundle: **PASS** — `Application bundle generation complete` at 2026-12-21T20:29:17.311Z; no `TS` / `NG` build errors or bundle-fail lines after 20:19Z (NG8113 unused-import warnings only).
   - Operator UI `/platform/signup-congrats`: **PASS** — title `Signup congratulations`; 11 locale options; English subject `Welcome to Satisfecho, {{restaurant_name}}`; HTML body length 592 with placeholders; CC field present; delay `2`; enabled on. Subject/body accepted edits; reload restored unsaved English copy; German subject/body loaded and differed from English.
   - `test:platform-operator`: **PASS** — exit 0; `OK: signup congrats template editor visible`.
   - Landing smoke: **PASS** — `RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.`
   - Docs gate: **PASS** — all five listed paths exist; `docs/0133-signup-congratulations-email.md` describes defaults, templates, send log, worker, and operator UI; 0059/0088/testing.md/README point at the feature. No handbook screenshots required.
   - Contrast: **PASS** — h1 `rgb(26,26,26)` on `rgb(250,249,247)` 16.54:1; hint/subtitle `rgb(85,85,85)` 7.09:1; back link `rgb(11,95,255)` 4.87:1; primary button white on `#0b5fff` 5.13:1; inputs black on white 21:1.
   - Auth gate: **PASS** — unauthenticated `GET /api/platform/signup-congrats/settings` → 401; after operator login settings/templates/log → 200.
5. **Overall:** **PASS**
6. **Delivery:** **complete**
7. **Product owner feedback:** Operators can open Signup congratulations from the platform dashboard, keep send on with a two-day delay, and edit per-language subject and HTML without a deploy. Automated checks cover the two-day send window, skipped demo/unverified tenants, English fallback, CC, and no second mail after success. Ready for closer archive.
8. **URLs tested:**
   1. http://127.0.0.1:14202/platform/login
   2. http://127.0.0.1:14202/platform
   3. http://127.0.0.1:14202/public-menu/1
   4. http://127.0.0.1:14202/platform/tenants/1
   5. http://127.0.0.1:14202/delivery/1
   6. http://127.0.0.1:14202/platform/feature-digest
   7. http://127.0.0.1:14202/platform/signup-congrats
   8. http://127.0.0.1:14202/
   9. http://127.0.0.1:14202/login?tenant=1
   10. http://127.0.0.1:14202/dashboard
   11. http://127.0.0.1:14202/my-shift
   12. http://127.0.0.1:14202/talk
   13. http://127.0.0.1:14202/staff/orders
   14. http://127.0.0.1:14202/waiter
   15. http://127.0.0.1:14202/tables
   16. http://127.0.0.1:14202/kitchen
   17. http://127.0.0.1:14202/bar
   18. http://127.0.0.1:14202/customers
9. **Relevant log excerpts:**
   - Pytest: `11 passed, 2 warnings in 4.17s`
   - Puppeteer: `OK: signup congrats template editor visible`; landing `RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.`
   - `pos-front`: `Application bundle generation complete. [1.318 seconds] - 2026-12-21T20:29:17.311Z`
   - `pos-back`: `2026-12-21 20:21:39,801 - app.main - INFO - Signup congratulations worker started (runs every 5 minutes)`
   - HAProxy: `GET /platform/signup-congrats` 200; `GET /api/platform/signup-congrats/settings` 200; `GET /api/platform/signup-congrats/templates` 200; unauthenticated settings 401.
