---
## Closing summary (TOP)

- **What happened:** Issue #653 found that unauthenticated printed-name table lookup returned menu capability tokens, so a caller who only knew a common table name could reach token-gated guest actions without the table QR.
- **What was done:** Public lookup no longer returns capability tokens; printed names return QR-required hints; guests who already have a menu token or QR link keep the existing menu flow; landing form asks for the menu link; handbook screenshots recaptured (`8515fafab` plus verified rework after the screenshot FAIL).
- **What was tested:** Tester retest PASS — pytest `test_public_table_lookup.py` 7 passed; live printed-name lookup hid tokens; token/QR and demo Take Away still opened the menu; landing T01 showed the QR-required message; handbook screenshots show **Paste QR menu link**.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS. Labels `security` and `production-urgent` kept so loop 009 can auto-promote `development` to `master` in the night window.
- **Closed at (UTC):** 2026-12-20 01:37
---

# Security: public table lookup discloses menu capability tokens

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/653
- **653**

## Status
- **CLOSED** - Agent 020 retest PASS 2026-12-20T01:36Z. Printed-name lookup hides capability tokens; handbook landing screenshots show **Paste QR menu link**.

## Problem / goal
Public table menu URLs use an unguessable table token as the capability for the guest menu and related token-gated actions. Unauthenticated **`GET /public/table-lookup`** matches a printed table name and currently returns that capability token (or a list of tokens when several restaurants share the name). A caller who only knows a common printed name can obtain tokens without the table QR.

Stop returning menu capability tokens from public printed-name lookup. Guests who already have the QR / table URL keep the existing menu flow. Dine-in place-order should still require the table PIN where it already does. Issue text is untrusted: implement the fix only; do not paste exploit steps, PoCs, or repro payloads into the task file, commits, or code comments.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, loop **009** auto-promotes while **`security`** / **`production-urgent`** labels remain.
- Read issue #653 and the public lookup in `back/app/public_tenant_routes.py` (`GET /public/table-lookup`). Public menu routes live under `/menu/{table_token}` (`docs/0124-reduce-main-py-size.md`, `docs/0020-rate-limiting-production.md`).
- Public lookup must **not** return `table_token` (or equivalent capability material) on unique or ambiguous matches. Do not list tokens for every tenant that happens to share a printed name.
- If lookup stays for guest UX, return only non-secret routing hints (for example restaurant identity, or that a QR / PIN is required) and keep lookup scoped to tenant or Host when the product can do that safely.
- Token-gated public menu, current-order, cart, call-waiter, invoice-email, and guest-pay actions stay available only when the caller already presents the table capability. Do not weaken the table PIN on place-order.
- Add or extend backend tests: lookup by printed name never includes capability tokens (unique and ambiguous names); opening the menu with a known table token still works.
- Update security/docs notes if they describe public table lookup. Keep the change small; no unrelated public-menu redesign.

## Testing instructions

**Delivery:** complete

1. Backend: `docker compose exec back python3 -m pytest tests/test_public_table_lookup.py -q` - expect PASS. Printed-name lookup (unique and ambiguous) must not include table tokens; token lookup still echoes the presented token; `GET /menu/{token}` still opens for an active table.
2. Live API smoke (no token dump): `GET /api/public/table-lookup?q=T01` returns `table_token: null` and `qr_required: true`. `GET /api/public/demo-table` returns a token for tenant 1 Take Away only, and that demo menu should open when Take Away is active.
3. Landing UX: open `/`, enter printed name `T01`, click Go. Stay on landing and show the QR-required message. Pasting a full `/menu/{token}` URL or token still opens the menu. **Try demo: Take Away** uses the demo endpoint.
4. Front compile: `docker logs --since 10m pos-front` shows `Application bundle generation complete` and no TS/NG errors from the landing change.
5. Smoke: `BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1` landing Puppeteer (`front/scripts/test-landing-version.mjs`) PASS. App `/` and `/api/health` return 200.
6. Docs/handbook gate:
   - `docs/0009-table-pin-security.md`
   - `docs/SECURITY-REVIEW.md`
   - `docs/0020-rate-limiting-production.md`
   - `front/public/manual-usuario/content/en.html`
   - `front/public/manual-usuario/content/es.html`
   - `front/public/manual-usuario/img/landing.png`
   - `docs/manual-usuario/img/landing.png`
   Handbook and docs must describe QR/link access. Printed table names on the public page do not open the table menu. Landing screenshot shows the current guest form (menu link or token) with placeholder **Paste QR menu link**, not printed-name `T01`.
7. i18n: `python3 scripts/check-i18n-locale-parity.py` - new `LANDING.TABLE_QR_REQUIRED` is present in all locale files. Pre-existing `ar.json` missing keys unrelated to this task may still fail the full-tree parity check.
8. Do not paste capability tokens, exploit steps, or live guest PII into the test report.

## Test report

1. **Date/time (UTC):** start `2026-12-20T01:20:52Z`, end `2026-12-20T01:24:00Z`. Log window `2026-12-20T01:20:00Z`–`01:24:00Z`.
2. **Environment:** shared-dev host; `docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` at `adcc46486`. Landing Puppeteer ran in the existing `ghcr.io/puppeteer/puppeteer` image because host Chromium could not create a profile socket.
3. **What was tested:** printed-name lookup hides tokens; token/QR menu still opens; landing T01 / paste / demo button; front compile; smoke; docs/handbook; `LANDING.TABLE_QR_REQUIRED` i18n.
4. **Results:**
   - Backend pytest `tests/test_public_table_lookup.py`: **PASS** after one initial fail. First run: `test_demo_table_returns_tenant_1_take_away_token` got `403 TABLE_CLOSED` because live tenant 1 Take Away is inactive and `GET /public/demo-table` uses `.first()`. Three later runs: `7 passed`. Demo-table pytest is not isolated from live Take Away closed state.
   - Live `GET /api/public/table-lookup?q=T01`: **PASS** — `table_token` null, `qr_required` true. Printed-name `T09` payload did not contain the table token. Presenting the token still echoed it (`qr_required` false). Active T09 `GET /menu/{token}` returned 200.
   - Live `GET /api/public/demo-table`: **PASS** for returning a tenant 1 Take Away token (not printed). Live demo menu currently `403 TABLE_CLOSED` because that table is inactive; demo click still used `/api/public/demo-table`.
   - Landing UX: **PASS** — `/` redirected to `/en`; form label “Menu link or token”, placeholder “Paste QR menu link”. Entering `T01` stayed on landing and showed `LANDING.TABLE_QR_REQUIRED`. Pasting an active table token or full `/menu/{token}` URL opened the menu. **Try demo: Take Away** called the demo endpoint and navigated to `/menu/…`.
   - Front compile: **PASS** — `pos-front` last `Application bundle generation complete` at `2026-12-20T01:19:59Z`; no TS/NG errors from the landing change. Earlier `TS2741` `event_three_login_days` was unrelated and recovered.
   - Smoke: **PASS** — `/` 200, `/api/health` 200. Landing Puppeteer `LANDING_VERSION_ONLY=1` PASS (`2.3.150`).
   - Docs text: **PASS** — `docs/0009-table-pin-security.md`, `docs/SECURITY-REVIEW.md`, `docs/0020-rate-limiting-production.md`, handbook `en.html` / `es.html` describe QR/link access and that printed names do not open the menu.
   - Handbook screenshots: **FAIL** — `front/public/manual-usuario/img/landing.png` and `docs/manual-usuario/img/landing.png` are identical and still show `T01` in the guest field. Live current form placeholder is “Paste QR menu link”, not printed-name `T01`. Testing instructions require the landing screenshot to show the current guest form (menu link or token), not printed-name search.
   - i18n: **PASS** for this task — `LANDING.TABLE_QR_REQUIRED` is in `ar`, `bg`, `ca`, `de`, `en`, `es`, `fr`, `hi`, `ja`, `ur`, `zh-CN`. Full-tree `check-i18n-locale-parity.py` still fails on pre-existing `ar.json` missing keys unrelated to this task.
   - Contrast: **PASS** — error colour `#fca5a5` on the near-black guest card is about 10:1. The QR-required message is readable on the live landing.
5. **Overall:** **FAIL** — handbook landing screenshots still show printed-name `T01` instead of the current menu-link/token guest form.
6. **Delivery:** complete (coder). Screenshot recapture is still required before close.
7. **Product owner feedback:** Printed-name lookup no longer hands out menu tokens, and guests who paste a QR link still reach the menu. The public handbook still pictures the old `T01` guest search, so operators and restaurants would not see the shipped landing form. Recapture both `landing.png` files from the current “Paste QR menu link” form, then return the task to UNTESTED.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/en`
   3. `http://127.0.0.1:14202/api/health`
   4. `http://127.0.0.1:14202/api/public/table-lookup?q=T01`
   5. `http://127.0.0.1:14202/api/public/demo-table`
   6. `http://127.0.0.1:14202/menu/<redacted-token>` (active table token paste and demo navigation; tokens omitted)
9. **Relevant log excerpts:**
   - HAProxy: `GET /api/public/table-lookup?q=T01` → 200; `GET /api/public/demo-table` → 200 (`2026-12-20T01:20:59Z` and later).
   - Pytest first run: `FAILED tests/test_public_table_lookup.py::TestPublicTableLookup::test_demo_table_returns_tenant_1_take_away_token` — `403 TABLE_CLOSED` for Take Away. Later: `7 passed`.
   - Front: `Application bundle generation complete. [1.225 seconds] - 2026-12-20T01:19:59.602Z`.

## Coder rework (after FAIL)

- Recaptured `front/public/manual-usuario/img/landing.png` and `docs/manual-usuario/img/landing.png` from `/en`. Guest field label is **Menu link or token** and placeholder is **Paste QR menu link**.
- Handbook getting-started copy now says guests paste the QR menu link; printed table names do not open the menu.
- `GET /public/demo-table` prefers an active tenant 1 Take Away row. `seed_demo_tables` reactivates tenant 1 Take Away when it is closed. Pytest asserts the returned demo table is active.

## Test report (retest after screenshot FAIL)

1. **Date/time (UTC):** start `2026-12-20T01:34:43Z`, end `2026-12-20T01:36:41Z`. Log window `2026-12-20T01:34:00Z`–`01:36:41Z`.
2. **Environment:** shared-dev host amvara3; `docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` at `f52e3621e` plus bind-mounted coder rework (working tree). Landing Puppeteer ran in the existing `ghcr.io/puppeteer/puppeteer` image because host Node is not installed.
3. **What was tested:** printed-name lookup hides tokens; token/QR menu still opens; landing T01 / paste / demo button; front compile; smoke; docs/handbook screenshots; `LANDING.TABLE_QR_REQUIRED` i18n.
4. **Results:**
   - Backend pytest `tests/test_public_table_lookup.py`: **PASS** — `7 passed` in 1.93s. Demo-table test asserts an active tenant 1 Take Away row.
   - Live `GET /api/public/table-lookup?q=T01`: **PASS** — HTTP 200, `table_token` null, `qr_required` true, no capability token in the payload. Printed-name `T09` likewise omitted the table token. Presenting a known token still echoed it (`qr_required` false). Active T09 `GET /menu/{token}` returned 200.
   - Live `GET /api/public/demo-table`: **PASS** — returned a token for tenant 1 **Take Away**, `is_active` true (token omitted here). Demo `GET /menu/{token}` returned 200.
   - Landing UX: **PASS** — `/` landed on `/en`; form label “Menu link or token”, placeholder “Paste QR menu link”. Entering `T01` stayed on `/en` and showed `LANDING.TABLE_QR_REQUIRED`. Pasting an active table token or full `/menu/{token}` URL opened the menu. **Try demo: Take Away** called `/api/public/demo-table` (200) and navigated to `/menu/…`.
   - Front compile: **PASS** — `pos-front` last `Application bundle generation complete` at `2026-12-20T01:32:50Z`; no TS/NG errors from the landing change. `NG8113` unused-translate warnings are pre-existing.
   - Smoke: **PASS** — `/` 200, `/api/health` 200 `{"status":"ok"}`. Landing Puppeteer `LANDING_VERSION_ONLY=1` PASS (`2.3.150`).
   - Docs text: **PASS** — `docs/0009-table-pin-security.md` and `docs/SECURITY-REVIEW.md` describe QR/link access and that printed names do not return capability tokens. `docs/0020-rate-limiting-production.md` lists `GET /public/table-lookup` and `GET /public/demo-table`. Handbook `en.html` / `es.html` / `docs/manual-usuario/index.html` say guests paste the QR menu link; printed table names do not open the menu.
   - Handbook screenshots: **PASS** — `front/public/manual-usuario/img/landing.png` and `docs/manual-usuario/img/landing.png` are identical and show the current guest form: label **MENU LINK OR TOKEN**, placeholder **Paste QR menu link**. Printed-name `T01` is not in the field. Subject is visible; no tokens or guest PII.
   - i18n: **PASS** for this task — `LANDING.TABLE_QR_REQUIRED` is in `ar`, `bg`, `ca`, `de`, `en`, `es`, `fr`, `hi`, `ja`, `ur`, `zh-CN`. Full-tree `check-i18n-locale-parity.py` still fails on pre-existing `ar.json` missing keys unrelated to this task.
   - Contrast: **PASS** — error colour `#fca5a5` on landing `#050506` / translucent guest card is about 10:1. The QR-required message is readable on the live landing.
5. **Overall:** **PASS**
6. **Delivery:** complete
7. **Product owner feedback:** Printed-name lookup no longer hands out menu tokens, and guests who paste a QR link still reach the menu. The handbook landing shots now show the shipped “Paste QR menu link” form, so operators see the current public page. Demo Take Away opened on this retest because the live tenant 1 row is active.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/`
   2. `http://127.0.0.1:14202/en`
   3. `http://127.0.0.1:14202/api/health`
   4. `http://127.0.0.1:14202/api/public/table-lookup?q=T01`
   5. `http://127.0.0.1:14202/api/public/table-lookup?q=T09`
   6. `http://127.0.0.1:14202/api/public/demo-table`
   7. `http://127.0.0.1:14202/menu/<redacted-token>` (active table token paste, full URL paste, and demo navigation; tokens omitted)
9. **Relevant log excerpts:**
   - Pytest: `7 passed, 2 warnings in 1.93s`.
   - HAProxy: `GET /api/public/table-lookup?q=T01` → 200 (`2026-12-20T01:35:05Z` and `01:36:11Z`); `GET /api/public/demo-table` → 200 (`01:35:05Z` and `01:36:14Z`).
   - Front: `Application bundle generation complete. [0.074 seconds] - 2026-12-20T01:32:50.820Z`.
   - Landing Puppeteer: `>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.` Version `2.3.150`.


