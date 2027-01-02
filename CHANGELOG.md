# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions are listed **newest first**. Entries use **past tense**, one line per item where possible, and emphasize **user-visible impact**. Issue numbers in parentheses point to GitHub when they add context.

**Versioning:** [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`): incompatible API or behavior → major; backward-compatible features → minor; fixes and small improvements → patch.

## [Unreleased]

## [2.3.175] - 2027-01-02

### Added

- **Weekly features roundup (2 Jan 2027):** Public `/news` post covering compact kitchen tickets, the MCP / Agents setup page, use-case and buyer-guide pages, and guest order PIN checks. Index and sitemap updated for the new slug.

## [2.3.174] - 2026-12-31

### Fixed

- **Mobile landing header CTA in German and French (#707):** On a phone-width landing, the header register button stays fully visible in every UI language. Longer labels such as German `Jetzt QR-Speisekarte erstellen` and French `Créez votre menu QR maintenant` wrap under the language picker instead of clipping at the edge. Desktop header layout stays the same.

### Changed

- **Fiscal / Wallet live unlock wait archived (#468):** After 30 days with no human reply, the parked ops checklist for production VeriFactu, TSE, and Wallet certificates was archived. Settings readiness hints and the unlock runbook stay as already shipped; live credentials remain a human ops step.

## [2.3.173] - 2026-12-31

### Added

- **Public MCP / Agents page and user-manual setup (#706):** Visitors can find optional tenant MCP keys on the features list and `/features/mcp-agents`, then follow setup steps in the user manual. MCP stays default off and requires a restaurant-issued key.

## [2.3.172] - 2026-12-30

### Changed

- **Use-case and buyer-guide marketing copy in Catalan, French, Bulgarian, Chinese, Hindi, Urdu, Japanese, and Arabic (#705):** Cafe, restaurant, food-truck, and multi-location pages, plus the self-host, free POS, short-outage vs cloud, and AGPLv3 guides, now appear in those languages instead of English fallback. Offline notes still describe a short staff cash queue, not an offline-only POS.

## [2.3.171] - 2026-12-30

### Added

- **Public buyer-guide pages for self-host, free POS, offline vs cloud, and AGPLv3 (#702):** The homepage, `/features`, and `/pricing` now link to crawlable guides on when to self-host, what a free restaurant POS includes, short-outage staff queue vs cloud, and AGPLv3 self-hosting. Copy stays factual and does not name other products.

### Changed

- **SEO marketing copy in Catalan, French, Bulgarian, Chinese, Hindi, Urdu, Japanese, and Arabic (#704):** Homepage, features, pricing, about, and feature-detail strings from the open-source restaurant POS slice now appear in those languages instead of English fallback. Offline notes still describe a short staff cash queue, not an offline-only POS.

## [2.3.170] - 2026-12-30

### Added

- **Public use-case pages for cafes, restaurants, food trucks, and groups (#701):** The homepage and `/features` now link to crawlable pages for cafe POS, full-service restaurant POS, food truck POS, and multi-location restaurant groups. Each page says what the product does, who it is for, and how to start.

## [2.3.169] - 2026-12-30

### Changed

- **Public pages point to open-source restaurant POS paths (#700):** The homepage, features, pricing, about, and footer now link to open-source self-host, hosted vs self-host pricing, QR menu and table ordering, and the kitchen display. Titles, README, and crawler notes use those same phrases. Offline copy stays limited to short staff outages.

## [2.3.168] - 2026-12-29

### Fixed

- **Signup ignores a second submit while creating an account (#699):** On `/register`, a second click or passkey tap while signup is in flight is ignored. A concurrent signup with the same mailbox rolls back and reports that the email is already registered, so one owner account cannot leave a second restaurant behind. Two restaurants may still share a display name; the platform **All tenants** list already shows **Id**, **Created**, and **Owner** so operators can tell those rows apart.

## [2.3.167] - 2026-12-28

### Fixed

- **Platform All tenants search placeholder (#688):** On the platform overview, the empty **All tenants** search field now shows the full placeholder (**Search by name, owner, or email**, and the other locale strings) instead of clipping the last word.
- **Platform usage chart last axis date (#687):** On the platform overview, the **Usage over time** chart keeps the last x-axis date fully readable on the 7 / 30 / 90 day and 1 year / 3 year windows.

## [2.3.166] - 2026-12-28

### Fixed

- **Product photos stay on this restaurant's files (#686):** Creating a product no longer keeps a client-chosen id or image filename. A product tax must belong to the same restaurant. Replacing a product photo only removes that restaurant's own previous photo, so another restaurant's public images and shared catalog photos stay on disk.

## [2.3.165] - 2026-12-28

### Fixed

- **Guest order changes require the table PIN (#684):** After placing a dine-in order, changing quantity, removing a line, or cancelling now needs the same table PIN as placing the order. Take-away and staff menu links stay PIN-free, matching place-order. Guests cannot change or cancel an order that is already paid or completed.

## [2.3.164] - 2026-12-27

### Fixed

- **Footer News opens the list from the top (#683):** On marketing pages, scrolling to the footer and clicking **News** now shows the news heading at the top of the list. Clicking **News** again while already on `/news` (or a locale path such as `/en/news`) also returns to the top. Landing `#guests` and `#demo` links still jump to those sections.

## [2.3.163] - 2026-12-27

### Fixed

- **Public booking Arabic calendar weekday headers (#682):** On a phone-width booking page, switching the guest language to Arabic no longer runs the month-calendar weekday names together. Headers stay in seven columns over the day buttons, with the full weekday name available on hover and for screen readers. English (`Mon`-`Sun`) and Spanish (`lun`-`dom`) short names are unchanged.

## [2.3.162] - 2026-12-27

### Fixed

- **Signup congratulations still reach later restaurants (#678):** The 5-minute congratulations worker now skips already-sent, backoff, unverified, and other ineligible restaurants before the batch of 40, so a later verified signup still gets the once-only welcome mail after the oldest restaurants in the window have been handled.

## [2.3.161] - 2026-12-27

### Fixed

- **Staff WebSocket sessions honour password-change revocation (#681):** After a password change or reset, a previous staff access token can no longer open live order and reservation updates. Current sessions still connect, and open sockets drop about every 30 seconds when the session is no longer valid.

## [2.3.160] - 2026-12-27

### Fixed

- **Staff WebSocket tokens stay out of access logs (#680):** Staff browsers now open live order and reservation updates with the session cookie, so the access token is not put in the socket URL. HAProxy and the WebSocket bridge redact query credentials and table capability tokens if an older client still sends them.

## [2.3.159] - 2026-12-27

### Fixed

- **Kitchen tickets print item comments (#679):** LAN-agent kitchen and bar slips now include the trimmed line comment together with customization and modifiers. Receipts and guest bills stay on customization and modifiers only.

## [2.3.158] - 2026-12-26

### Fixed

- **Tables stay on this restaurant's own floors (#677):** Creating, updating, or CSV-importing a table now rejects a missing floor or a floor that belongs to another restaurant. Table lists no longer show another restaurant's waiter from a stored foreign floor, and another floor's extra charge is not applied.

## [2.3.157] - 2026-12-26

### Fixed

- **Staff and platform 2FA pending tokens are not full sessions (#676):** After password login with authenticator 2FA on, the short-lived pending token cannot call staff or platform APIs or open the staff WebSocket until the one-time code succeeds. Completing OTP still signs the user in.
- **False production ASGI log alarm (#675):** Shared-dev logs and public production checks found no standing `Exception in ASGI` or Internal Server Error. No app handler change was needed; the existing log lookback and cooldown guards still pass.

## [2.3.156] - 2026-12-26

### Fixed

- **Platform mail no longer retries a failed send every 5 minutes:** Signup congratulations wait about an hour after a failed SMTP send, and a tick stops after the first failure. Activation notices and the daily summary use a similar cooldown. If platform SMTP fails, those mails can fall back to global SMTP and then optional `SMTP_FALLBACK_*`. Tenant Settings SMTP is unchanged.

## [2.3.155] - 2026-12-26

### Added

- **Optional compact kitchen tickets (#674):** Settings → Printing can switch kitchen and bar slips from the classic long header to a short layout: station, time, table or order type, items, and a short order number. Classic stays the default. Guest bills, Factura, and receipts are unchanged. Thermal compact slips need print agent 1.4.0.

## [2.3.154] - 2026-12-26

### Added

- **Weekly features roundup (26 Dec 2026):** Public `/news` post covering merged guest bills, signup congratulations mail, QR menu links, and the mobile landing paste field. Index and sitemap updated for the new slug.
- **Idle improvement when the agent loop is quiet (#673):** When no product work is queued, the loop can wake one existing reviewer (enhancement, console, code, security, design, or code scanning) so unused time can still find real bugs, docs drift, or alerts. Existing skip rules and caps stay in place, and the loop does not invent busywork to raise host load.

### Changed

- **Angular framework packages to 22.3.4 (#670):** Aligned `@angular/*` (common, compiler, core, forms, platform-browser, platform-server, router, compiler-cli) to **22.3.4** so router peers resolve. Restored `typescript` to **6.0.3** for Angular 22 peers after the 7.x pin broke `npm ci`. Dependabot router-only PR #664 was closed as superseded (not merged).

### Fixed

- **Mobile landing guest menu-link row (#672):** On a narrow phone screen, the **For guests** paste field is full width and **Go** sits below as a compact button, so placeholders such as `Paste QR menu link` stay readable. Desktop keeps the field and **Go** on one row.
- **Register page smoke after guided signup (#671):** `test:register-page` now clicks **Get started** on the guided `/register` intro and checks Spanish placeholders on `/es/register`. Restaurant signup itself was working; a quiet stretch of new restaurants matched low traffic, not a broken page or API.

## [2.3.153] - 2026-12-21

### Added

- **Signup congratulations email (#658):** Verified restaurant owners get a once-only welcome mail two days after signup. Platform operators can edit per-language templates, delay, and CC at `/platform/signup-congrats`. Demo tenant 1, unverified owners, and restaurants that joined before this feature are skipped.

## [2.3.152] - 2026-12-21

### Fixed

- **Platform All tenants Client logins (#657):** Each **Client logins** cell now stacks the login count above the muted last-login date, so the cell is readable. **Menu** and **Details** in Actions stay visually separate.

## [2.3.151] - 2026-12-20

### Fixed

- **Handbook landing form and demo Take Away (#653):** Operator handbook screenshots and copy now show the guest **Paste QR menu link** form. Printed table names still do not open the menu. Landing **Try demo: Take Away** prefers an active tenant 1 Take Away table so the demo can open when an inactive duplicate exists.

## [2.3.150] - 2026-12-20

### Added

- **Staff login days activation milestone (#656):** Platform operators can get a once-per-restaurant email when staff have successfully logged in on 3 distinct Europe/Madrid days. Existing first-* milestone emails stay the same. The master activation switch remains off by default.

## [2.3.149] - 2026-12-20

### Fixed

- **Emailed invoices keep lines that differ by modifiers (#651):** Invoice email and customer-portal invoice HTML now show both customization and modifiers, matching printed receipts. Same-price items with different modifiers stay on separate rows; identical notes still merge when **Merge identical items on guest bills** is on.

## [2.3.148] - 2026-12-20

### Fixed

- **OTP and customer MFA setup cannot turn off an enabled second factor (#654):** Setup now rejects when staff OTP or customer MFA is already on, so the live secret, enabled flag, and recovery codes stay in place. First-time enrollment still works. Replacing the authenticator still needs the account password.

## [2.3.147] - 2026-12-20

### Fixed

- **Public table lookup no longer returns menu tokens (#653):** Printed table names on the public page do not open a table menu or reveal the QR capability. Guests scan the table QR or paste the menu link. Landing **Try demo: Take Away** still opens the demo table.

## [2.3.146] - 2026-12-20

### Fixed

- **Signup landing path no longer stores URL secrets (#652):** First-touch attribution keeps a path-only landing value (query string and guest capability segments removed). Platform tenant detail sanitizes older stored paths on read.

## [2.3.145] - 2026-12-19

### Added

- **Merge identical items on guest bills (#650):** Settings → Printing can group the same product, price, and notes into one printed row with summed quantity. Default on. Kitchen tickets and order totals stay unmerged.

## [2.3.144] - 2026-12-19

### Added

- **Weekly features roundup (19 Dec 2026):** Public `/news` post covering custom domains, customer invoices and MFA, host calendar, delivery maps, offline POS, and warehouse transfers. Index and sitemap updated for the new slug.

## [2.3.143] - 2026-12-18

### Fixed

- **Mobile public guest header nav (#649):** On narrow viewports the sticky guest header wraps brand/language and nav onto two rows so Delivery, Loyalty, Feedback (and peers) stay fully readable instead of clipping mid-label behind a hidden horizontal scroll.
- **Front Docker stale `node_modules` after lockfile bumps:** The front entrypoint now re-runs `npm ci --ignore-scripts` when `package-lock.json` changes, so anonymous volumes cannot keep old ngx-translate types and break the Angular compile.

## [2.3.142] - 2026-12-17

### Added

- **Signup attribution on /platform:** First-touch UTM, referrer host, and landing path on owner `/register`; anonymous register visits; platform sources table, category bars, top referrers, conversion, and tenant detail fields. See `docs/0132-signup-attribution.md`.

## [2.3.141] - 2026-12-16

### Changed

- **Auth / OTP / onboarding HTTP moved out of `main.py` (#648):** Register, login/token, OTP, password-reset, refresh, logout, captcha, `/users/me`, and onboarding-checklist now live in `auth_routes.py` with the same paths and auth. Continues the #601 size-reduction plan (slice 14); `main.py` is down to ~9,360 lines.

## [2.3.140] - 2026-12-16

### Changed

- **Tenant settings HTTP moved out of `main.py` (#647):** `/tenant/settings` (including custom-domain verify, test emails, clock-qr), opening-hours, kitchen display/stations, logo, and header-background now live in `tenant_settings_routes.py` with the same paths and auth. Continues the #601 size-reduction plan (slice 13); `main.py` is down to ~10,400 lines.

## [2.3.139] - 2026-12-16

### Changed

- **Front dependency majors:** Exact-pin upgrades on `development` for ngx-translate 18, AG Grid 37, jasmine-core 7, puppeteer-core 26, `@types/node` 26, and Node Docker `26.15.0-alpine` (closes Dependabot #638, #617, #637, #641, #616, #603).
- **ngx-translate v18:** Replaced `TranslateModule` with `provideTranslateService` / `TranslatePipe` / `TranslateDirective`; language fallback uses Signals (`fallbackLang`, `currentLang()`).

## [2.3.138] - 2026-12-16

### Changed

- **Backend Python 3.15:** Backend Docker image and security-audit workflow use `python:3.15-slim` (closes Dependabot #636).

### Fixed

- **Customer email verify under rate limits:** `GET /customer/verify-email` and resend return `JSONResponse` so SlowAPI can inject headers without HTTP 500.
- **Pytest rate-limit isolation:** Restored `back/tests/conftest.py` so the suite loads with `RATE_LIMIT_ENABLED=false`.

## [2.3.137] - 2026-12-15

### Fixed

- **Guest menu current order 500:** Restored missing imports in `public_menu_routes` so `GET /menu/{token}/order` returns the active table order again (regression from the #634 extract). Also reload orders after a table session reset on the menu page.

## [2.3.136] - 2026-12-15

### Changed

- **Guest menu empty order:** Hide the **Current order** heading and empty card when there is no active order, so the menu starts higher.

## [2.3.135] - 2026-12-15

### Fixed

- **Tables QR phone icon:** Corrected a broken SVG arc so the phone mark above table QR cards is no longer distorted.

## [2.3.134] - 2026-12-15

### Added

- **Waiter floor recent order:** Tapping a past order on `/waiter` opens a summary on the floor (lines, status, total) with Print invoice and Email invoice. Staff stay on the floor; Open in full orders is still available (#645).

### Changed

- **Daily demo reset fills missing products:** `reset_demo_data` now runs `seed_demo_products` so tenant 1 cannot stay missing names such as Coca Cola Zero after catalog drift.

## [2.3.133] - 2026-12-15

### Changed

- **Branded guest QR codes:** Table, landing, signup, and feedback QRs show the Satisfecho mark in the centre and a tight vertical **powered by satisfecho.de** label. Smoke: `npm run test:tables-qr-labels`.

## [2.3.132] - 2026-12-15

### Changed

- **Bulk price default rounding:** Nearest ten cents (e.g. 2.70, 3.10, 21.10) is the default option (`step_10`).

## [2.3.131] - 2026-12-15

### Added

- **Bulk price update on Products:** Raise or lower all (or filtered) product prices by percent, with rounding to .95 / .99 / whole units / 0.50 (`/products/bulk-price-adjust`).

## [2.3.130] - 2026-12-15

### Added

- **Demo tenant product pack:** Export/restore all tenant 1 products + images via `export_demo_tenant_products` / `seed_demo_tenant_from_pack` (`back/seed-assets/demo-tenant-products/`).

## [2.3.129] - 2026-12-15

### Changed

- **Demo drink photos:** Coca Cola / Zero and Tecate use Commons photos of real cans/bottles; Café americano gets a CC0 cup photo (`seed_demo_product_images`, credits updated).

## [2.3.128] - 2026-12-15

### Fixed

- **Products inline subcategory save:** Selecting a subcategory (e.g. Alcoholic on Tecate) now reads the select value before save so `[(ngModel)]` timing cannot persist an empty value.

## [2.3.127] - 2026-12-15

### Added

- **Demo product Coca Cola Zero** on tenant 1, with Commons stand-in photo in the demo image pack.

### Changed

- **Demo Coca Cola photo** replaced with a sharper Commons glass-of-cola image; credits updated.

### Fixed

- **Products list empty thumbs for demo dishes:** Re-run cleanup removes seed-like Mexican demo rows from non-demo tenants (restaurant groups were mixing those with tenant 1).

## [2.3.126] - 2026-12-15

### Fixed

- **Products inline category/subcategory select:** Choosing a value no longer closes the dropdown immediately (blur was saving and ending edit before `change` applied).

## [2.3.125] - 2026-12-15

### Changed

- **Products image previews:** Staff `/products` table thumbs are 96px; edit/upload preview is 160px (was 48px / 60px).

## [2.3.124] - 2026-12-15

### Fixed

- **Passkeys on local `http://localhost`:** `CORS_ORIGINS` / WebAuthn allowlist examples include bare `http://localhost` and `http://127.0.0.1` (HAProxy :80). Account security shows the API origin error instead of a generic add failure.

## [2.3.123] - 2026-12-15

### Added

- **Demo product images (tenant 1):** Curated Wikimedia Commons stand-in photos for the Mexican demo menu; `seed_demo_product_images` copies them into uploads; credits in `back/seed-assets/demo-product-images/CREDITS.md` (`docs/0128-demo-product-images.md`).

### Changed

- **Catalog seed images offline-first:** Wine import reuses local/provider files and optional `back/seed-assets/catalog-images/` before HTTP; caches 404 URLs; `SEED_CATALOG_IMAGES=local` skips downloads (`docs/0127-catalog-seed-images-offline.md`).
- **Settings env load:** Skip unreadable `config.env` paths (Docker Desktop file-mount races) instead of crashing on reload.

## [2.3.122] - 2026-12-15

### Fixed

- **News article rendering:** Marketing markdown now supports GFM tables and numbered lists; news detail adds table/ol styles and more space above H2. Odoo comparison post clarifies Satisfecho restaurant stock/alerts vs company-wide ERP warehouses.

### Changed

- **Uber Eats / aggregator delivery deferred (#587):** Product decision to wait for clear client demand before expanding marketplace adapters; existing stub integrations unchanged.

## [2.3.121] - 2026-12-15

### Changed

- **Activation milestone emails include tenant contact details:** Owner email/name, restaurant phone/email when set, registration time, menu item count, staff login count, staff users, and public slug so operators can write the restaurant directly from the mail.

## [2.3.120] - 2026-12-15

### Fixed

- **SEO production acceptance understands www→apex:** Gate expects host redirects on `www.satisfecho.de` (path preserved) instead of duplicate full-page checks that failed after canonical-host redirect.

## [2.3.119] - 2026-12-15

### Fixed

- **Deploy smoke uses apex + follows redirects:** Default `SMOKE_TEST_BASE_URL` is `https://satisfecho.de`; landing/health curls use `-L` so www→apex 301 no longer fails the job after canonical-host redirect.

## [2.3.118] - 2026-12-15

### Fixed

- **Deploy migration `platform_activation_settings` seed:** Seed insert now sets all NOT NULL event flags explicitly and applies PostgreSQL DEFAULTs. Fixes amvara9 migrate failure when SQLModel `create_all` had already created the table without DB defaults (NotNullViolation on `event_first_menu_item`).

## [2.3.117] - 2026-12-14

### Changed

- **Public tenants / resolve-host / public waiting-list HTTP moved out of `main.py` (#635):** `GET /public/tenants`, legal-urls, resolve-host, BYOD well-known verification, public tenant get/menu, Satisfecho Delivery public create/config/status, reservation-agent + book-zones, table-lookup, public guest-feedback + waiting-list create, and staff `/tenant/guest-feedback*` now live in `public_tenant_routes.py` with shared summary/legal/waiting-list helpers in `public_tenant_helpers.py` (same paths and rate limits). Staff waiting-list CRUD and tenant settings stay in `main.py`. Continues the #601 size-reduction plan (slice 12).

## [2.3.116] - 2026-12-14

### Changed

- **Public menu / draft cart / call waiter HTTP moved out of `main.py` (#634):** `GET /menu/{table_token}`, draft cart CRUD, current order / invoice-email / order-history / create order, request-payment, and call-waiter now live in `public_menu_routes.py` with shared tax/geo/price helpers in `public_menu_helpers.py` (same paths and rate limits). Public order-item modify and `/internal/validate-table` stay in `main.py`. Continues the #601 size-reduction plan (slice 11).

## [2.3.115] - 2026-12-14

### Changed

- **Tables / table session HTTP moved out of `main.py` (#633):** Staff `/tables` CRUD, with-status, activate/close/PIN/assign-waiter/staff-menu-token/combine-open-orders, and `/table-groups` now live in `table_routes.py` with shared helpers in `table_helpers.py` (same paths and permission gates). Requested-language resolution moved to `language_service.py`. Bulk import and public menu/validate-table stay in `main.py`. Continues the #601 size-reduction plan (slice 10).

## [2.3.114] - 2026-12-14

### Fixed

- **Google review URL host check uses URL hostname (code-scanning:#18):** Settings Place ID auto-detect no longer uses substring matches for `search.google.com` / `g.page` (`js/incomplete-url-substring-sanitization`).

## [2.3.113] - 2026-12-14

### Changed

- **Catalog / providers / tenant-products HTTP moved out of `main.py` (#632):** `GET /catalog`, `/catalog/categories`, `/catalog/{id}`, staff providers CRUD plus `/providers/{id}/products`, and tenant-products CRUD now live in `catalog_routes.py`, `providers_routes.py`, and `tenant_product_routes.py` (same paths and permission gates). Product and provider image uploads stay in `main.py`. Continues the #601 size-reduction plan (slice 9b).

## [2.3.112] - 2026-12-14

### Fixed

- **Guest menu session UUID uses secure randomness (code-scanning:#16):** `menu.component.ts` now builds session ids with `crypto.randomUUID` / `getRandomValues` instead of `Math.random` (`js/insecure-randomness`).

## [2.3.111] - 2026-12-14

### Changed

- **Staff products HTTP moved out of `main.py` (#631):** `GET/POST /products`, `PUT/DELETE /products/{id}`, `DELETE /products/all`, and product questions CRUD/reorder now live in `product_routes.py` (same paths and permission gates). Shared sell-price helper lives in `product_pricing.py`. Product image upload and catalog/providers/tenant-products stay in `main.py` for the next sub-slice. Continues the #601 size-reduction plan (slice 9a).

## [2.3.110] - 2026-12-14

### Fixed

- **SEO static signup redirects use a locale allowlist (code-scanning:#15):** `serve-seo-static.mjs` maps `/{en|de|es}/signup` to fixed `/en|/de|/es/register` Location values (`js/server-side-unvalidated-url-redirection`).

## [2.3.109] - 2026-12-14

### Changed

- **Schedule / working plan HTTP moved out of `main.py` (#630):** `/schedule` list, shift CRUD, bulk, copy-week, notification, export, plan-users, planned-vs-actual (+ export), and compliance-summary now live in `schedule_routes.py` (same paths and permission gates). Tenant opening-hours schedule and attendance clock routes stay in `main.py`. Continues the #601 size-reduction plan (slice 8).

## [2.3.108] - 2026-12-14

### Fixed

- **Tenant product upload path injection hardened (code-scanning:#11):** `/uploads/{tenant_id}/products/{filename}` now sanitizes the filename to a single path component and requires the resolved path to stay under `uploads/` (`py/path-injection`).

## [2.3.107] - 2026-12-14

### Changed

- **Floors HTTP moved out of `main.py` (#629):** `GET/POST /floors`, `PUT/DELETE /floors/{floor_id}`, and `PUT /floors/{floor_id}/assign-waiter` now live in `floor_routes.py` (same paths and permission gates). Public bookable-floor helpers stay in `main.py`. Continues the #601 size-reduction plan (slice 7).

## [2.3.106] - 2026-12-14

### Fixed

- **Provider product upload path injection hardened:** `/uploads/providers/{token}/products/{filename}` now sanitizes token and filename to single path components and requires the resolved path to stay under `uploads/` (`py/path-injection`).

## [2.3.105] - 2026-12-14

### Changed

- **Taxes / IVA HTTP moved out of `main.py` (#628):** `GET/POST /taxes` and `PUT/DELETE /taxes/{tax_id}` now live in `tax_routes.py` (same paths and `SETTINGS_READ` / `SETTINGS_UPDATE` gates). Continues the #601 size-reduction plan (slice 6).

## [2.3.104] - 2026-12-14

### Fixed

- **Tenant header upload path injection hardened (code-scanning:#8):** `/uploads/{tenant_id}/header/{filename}` now sanitizes to a single path component and requires the resolved path to stay under `uploads/` (`py/path-injection`).

## [2.3.103] - 2026-12-14

### Changed

- **Translations / i18n HTTP moved out of `main.py` (#627):** `GET/PUT /i18n/{entity_type}/{entity_id}` now live in `translation_routes.py` (same paths and `TRANSLATION_READ` / `TRANSLATION_WRITE` gates). Continues the #601 size-reduction plan (slice 5).

## [2.3.102] - 2026-12-14

### Fixed

- **Tenant logo upload path injection hardened (code-scanning:#7):** `/uploads/{tenant_id}/logo/{filename}` now sanitizes to a single path component and requires the resolved path to stay under `uploads/` (`py/path-injection`).

## [2.3.101] - 2026-12-14

### Changed

- **Courier portal HTTP moved out of `main.py` (#626):** `/courier/me` and `/courier/orders*` now live in `courier_routes.py` (same paths and courier-scoped auth). Shared `_order_channel_value` stays in `main.py` for public delivery / order payloads. Continues the #601 size-reduction plan (slice 4).

## [2.3.100] - 2026-12-14

### Fixed

- **Meta OAuth callback no longer puts provider error text in the redirect URL (code-scanning:#6):** `/tenant/social/oauth/meta/callback` redirects to a fixed `socialOAuth=error` settings URL only (`py/url-redirection`). The Settings UI already used generic copy and ignored `reason`.

## [2.3.99] - 2026-12-14

### Changed

- **Provider portal HTTP moved out of `main.py` (#625):** `/provider/me`, catalog, and products CRUD now live in `provider_portal_routes.py` (same paths and auth). Product image upload stays in `main.py` until shared image helpers are extracted. Continues the #601 size-reduction plan (slice 3).

## [2.3.98] - 2026-12-14

### Fixed

- **Newsletter click redirect requires HMAC + known recipient (code-scanning:#5):** Public `/public/newsletter/c/{token}` no longer redirects on an unsigned `u` query alone (`py/url-redirection`). Links get `s=<hmac>` at send time; only `http`/`https` canonical URLs with a valid signature and recipient token redirect.

## [2.3.97] - 2026-12-14

### Fixed

- **Menu order location-check debug logs no longer include customer GPS:** Avoids CodeQL `py/clear-text-logging-sensitive-data` on public menu order placement (code-scanning:#3). Distance and radius remain for debugging.

## [2.3.96] - 2026-12-14

### Changed

- **Closer archive gate enforces follow-up issues (#623):** `move-agent-task-to-done.sh` now runs `check-agent-partial-close.sh` and refuses partial CLOSED tasks that lack `Created follow-up: #NN` (emergency override `AGENT_PARTIAL_CLOSE_SKIP=1`). Docs point at the #601/#624 recovery pattern.

## [2.3.95] - 2026-12-14

### Changed

- **Loyalty HTTP moved out of `main.py` (#624):** Staff `/loyalty/*` and public loyalty/passkit routes now live in `loyalty_routes.py` (same paths and auth). Order-linked loyalty membership/redeem stay in `main.py`. Continues the #601 size-reduction plan (slice 2).

## [2.3.94] - 2026-12-14

### Fixed

- **ws-bridge invalid-token logs no longer include SECRET_KEY-derived flags:** Avoids CodeQL `py/clear-text-logging-sensitive-data` on staff WebSocket auth failures (code-scanning:#2). Operators still see placeholder vs configured via `/health` and startup logs.

### Changed

- **Closer partial-delivery hard gate (#623):** Closing reviewer must create open GitHub follow-up issues before archiving partial work; prompts/docs updated (`030-closing-reviewer`, agent-loop, TASKS-README). Prevents #601-style forgotten slices.
- **019 Code Scanning drain:** Preflight skips alerts already fixed on `development` (promote-pending on master) and no longer blocks the queue on promote-only issues. Dependabot lessons recorded in `agents2/017-dependabot-steward/NOTES.md` for the loop.

## [2.3.93] - 2026-12-14

### Changed

- **GitHub Actions runner actions bump:** checkout/setup-node/setup-python to v7; CodeQL action to v4. Supersedes Dependabot PRs #602 #604 #606 #607.
- **Angular 22.3.x coordinated bump:** Align `@angular/*` packages (core/common/… 22.3.3, build/cli/ssr 22.3.1) so Dependabot single-package PRs stop failing `npm ci` peer resolution. Supersedes open PRs #612 and #608.
- **npm exact-pin guard:** `scripts/check-npm-exact-pins.py` plus Cursor rule `npm-exact-pins-supply-chain` (exact versions only, lock integrity, prefer fewer deps); CI runs the check before `npm ci` in Dependency audit.

## [2.3.92] - 2026-12-14

### Fixed

- **Fiskaly SIGN ES error logs no longer include response bodies:** Avoids clear-text logging of tenant fiscal client ids that can appear in provider error paths (CodeQL `py/clear-text-logging-sensitive-data`).

### Added

- **Agent 017 one safe Dependabot merge per loop:** Local steward squash-merges at most one green patch/minor Dependabot PR into `development` each cycle; majors stay manual (`AGENT_017_AUTO_MERGE`).
- **Agent 019 Code Scanning fixer:** Full loop step drains GitHub CodeQL alerts one-by-one (fix, dismiss false positive, or open a `code-scanning` tracking issue). Preflight: `scripts/code-scanning-fixer-preflight.sh`.
- **News: Satisfecho POS and Odoo buyer guide:** Public post at `/news/2026-12-14-satisfecho-pos-and-odoo` (hospitality POS vs ERP till, when-to-choose, decision table). Editorial brief: `docs/0126-news-satisfecho-vs-odoo-brief.md`.

## [2.3.91] - 2026-12-14

### Fixed

- **Demo product seed no longer pollutes paying tenants (#621):** `seed_demo_products` seeds the demo restaurant (tenant 1) only and removes seed-like demo rows (matching name, price, and category, with no image) from other tenants so public delivery and menus stop showing Tecate/Enchiladas on real restaurants.
- **Public book form Spanish name label:** Guest booking uses **Tu nombre** (`BOOK.YOUR_NAME`) instead of staff wording **Nombre del cliente**.

## [2.3.90] - 2026-12-14

### Added

- **Agent 018 daily design reviewer:** Rotates one UI surface per day (landing, public menu, delivery, book, platform, waiter, …) via `config/design-review-surfaces.json`. Files `design-review` issues for overlap / oversized sticky chrome. See `docs/agent-loop.md`.
- **Platform feature digest test email:** On `/platform/feature-digest`, operators can enter a recipient and send one wrapped `[TEST]` preview without mailing the owner audience.

## [2.3.89] - 2026-12-14

### Fixed

- **Public delivery View cart overlap (#620):** The floating menu bar CTA no longer stretches full-bleed over item count and total; guests can read the meta and open a compact View cart control.

## [2.3.88] - 2026-12-14

### Added

- **Agent 017 Dependabot steward:** Loop step lists open Dependabot PRs, comments `@dependabot rebase` on conflicts (cooldown), and can run a cursor agent for stuck conflicts. Dependabot-only; no GitHub issues. See `docs/agent-loop.md` and `agents2/017-dependabot-steward/NOTES.md`.

### Changed

- **BYOD ACME issue script refuse on empty verified list (#594):** `issue-byod-acme-certs.sh --dry-run <hostname>` exits 1 with `Refuse ACME: hostname not in verified list` when the DB has no verified hosts (or the host is not listed), instead of exiting 0 on the empty-list short-circuit.

## [2.3.87] - 2026-12-14

### Added

- **Host-stand multi-day calendar (#579):** Staff can open a rolling 7-day Host calendar from Reservations (`?view=calendar`) or the Waiter floor link. Each day shows bookings and waitlist; waitlist entries can target a preferred date (null = same-day walk-in). Floor waitlist stays today-only. Backend: `preferred_date` on waiting list, `GET /reservations/host-calendar`, and `for_date` on waiting-list list.

## [2.3.86] - 2026-12-14

### Fixed

- **Platform overview tenant grid links (#619):** Name, owner mailto, Menu, and Details on the All tenants AG Grid navigate again (Angular Router / explicit open; grid no longer steals cell focus from links). Platform operator Puppeteer smoke covers those clicks.

## [2.3.85] - 2026-12-14

### Added

- **BYOD automated ACME TLS for verified custom domains (#594):** On the production edge, an ops script can issue and renew Let's Encrypt certificates only for ownership-verified restaurant hostnames. Combined PEMs land under `certbot/haproxy-certs/` for HAProxy SNI; pending domains stay fail-closed. Config flags in `config.env.example`; operator docs in `0120`, `0026`, and `certbot/README.md`.

### Changed

- **Host-stand waitlist scope (#579):** Active work is the multi-day host calendar only. SMS paging stays in the product backlog (legacy vs WhatsApp/email notify). Docs `0116` / `0121` updated to match.

## [2.3.84] - 2026-12-14

### Fixed

- **Amvara9 deploy no longer leaves the site offline after a mid-deploy failure (#618):** If SSH or CI dies after app containers are stopped, deploy now best-effort brings the stack back up, keeps HAProxy available longer through migrate, and Actions runs a recovery script when the deploy step fails (job still fails so the problem stays visible). Optional host watchdog and one-command recovery are documented in `docs/0001-ci-cd-amvara9.md`.

## [2.3.83] - 2026-12-13

### Added

- **Auto-link public orders to customer (#585):** When a verified customer is logged in, public menu and Satisfecho Delivery checkouts set `order.customer_id` so the order appears under `/customer` orders. Guests and unverified accounts stay unlinked. See `docs/0002-customer-features-plan.md` and `docs/0053-satisfecho-delivery-order-channel.md`.

## [2.3.82] - 2026-12-13

### Added

- **Customer portal tax invoices (#584):** Logged-in customers can request or download a tax invoice for their linked paid orders on `/customer`. Reuses the restaurant's existing fiscal / Factura path; shows a clear empty state when fiscal invoicing is off. Email must be verified. See `docs/0017-billing-customers-factura.md` and `docs/0018-verifactu-fiscal-invoicing.md`.

## [2.3.81] - 2026-12-13

### Added

- **Historical orders CSV import (#589):** Tenant-scoped preview → confirm (CLI + staff Orders → Import CSV). One CSV row per line item; idempotent via `migration:{external_ref}`. Creates paid history only (no live fiscal numbers, no open-table cutover). See `docs/0062-pos-migration-import.md`.

## [2.3.80] - 2026-12-13

### Added

- **Warehouse transfers + pick lists (#588):** Same-tenant stock moves draft → ship → receive between warehouses. Thin WMS pick lists for transfers and PO receive. Negative warehouse stock blocked by default; tenant toggle `inventory_allow_negative_stock` on Inventory → Transfers. See `docs/0061-multi-warehouse-inventory.md`.

## [2.3.79] - 2026-12-13

### Added

- **Orders Phase 4 first slice (#586):** Staff can batch-update order item statuses and mark many lines delivered in one request. Waiter floor "Deliver all ready" uses the mark-delivered API. Orders edit can replace the product on unpaid, undelivered lines (audit `item_replace`). Post-payment mods with refund, customer menu replace, and auto ready→delivered stay open.

## [2.3.78] - 2026-12-13

### Added

- **SMS marketing win-back (#592):** Twilio SMS provider (platform `TWILIO_SMS_FROM` + optional tenant From), guest consent on `/book`, public unsubscribe link, and one automated win-back SMS after N days without a finished visit or paid order (Settings default off). See `docs/0125-sms-win-back-marketing.md`.

## [2.3.77] - 2026-12-13

### Added

- **Offline POS cash-only tips (#591):** Staff can enter an optional tip on offline cash take-away sales. The tip syncs with the paid cash order and payment leg. Deferred-card offline sales reject tips. No offline card tips or fiscal numbering.

## [2.3.76] - 2026-12-13

### Added

- **Offline POS add-item to open tables (#590):** Staff can queue adding a product to an already-open dine-in order while offline. On sync, a fingerprint conflict shows Discard or Apply anyway (force). Paid or cancelled tickets stay blocked. Open orders join the offline menu cache; sidebar shows conflict count. See `docs/0063-offline-capable-client.md`.

## [2.3.75] - 2026-12-13

### Fixed

- **Waiter floor Kitchen/Bar strip link contrast (#578):** Darkened the strip jump-link colour (via `--color-primary-hover`) so small text clears WCAG AA on the white panel (~5.8:1). Smoke test asserts contrast >= 4.5:1.

### Changed

- **Plan to shrink `main.py` (#601):** Documented an incremental extraction plan in `docs/0124-reduce-main-py-size.md`. First slice: staff `/promos` CRUD moved to `back/app/promo_routes.py` (paths and behaviour unchanged).

## [2.3.74] - 2026-12-13

### Added

- **Platform activation and usage emails (#600):** Opt-in platform operator notifications for first menu item, table, public menu slug, order, and staff invite (once per tenant), plus an optional daily signup/login summary. Configure under `/platform/settings`. Default off. See `docs/0123-platform-activation-notifications.md`.

## [2.3.73] - 2026-12-13

### Added

- **Satisfecho Delivery maps + auto-assign (#593):** Staff and courier order views show an OpenStreetMap embed when restaurant or drop-off coordinates exist (no paid map API key). Tenant setting `delivery_auto_assign_enabled` (default off) assigns the least-busy courier on staff create or after public pay; Edit delivery still overrides. Drop-off lat/lng persist on the order; public track stays status-only.

### Changed

- **Marketing home mobile lab (#599):** Recorded a 2026-12-13 production Lighthouse run on `satisfecho.de` (Performance 93, LCP 3.1 s, CLS 0). The 2026-12-06 baseline stays in the docs. LCP is still above 2.5 s.

## [2.3.72] - 2026-12-13

### Added

- **Custom-domain storefront layout (#595):** On a verified restaurant domain, owners can keep the current **menu first** home or switch to a **simple storefront** with optional About, Book, and Waitlist links. Platform marketing on `satisfecho.de` is unchanged. Unverified domains still do not route guests.

## [2.3.71] - 2026-12-13

### Changed

- **WhatsApp reminder templates and per-tenant Twilio (#598):** Reservation WhatsApp can use a Meta-approved Twilio `ContentSid` (env or Settings). Optional restaurant Twilio credentials (token encrypted at rest) fall back to platform `TWILIO_*`. The public view/cancel link is included when a reservation token and `PUBLIC_APP_BASE_URL` are set. Staff **Send reminder** and the 24h/2h heartbeat share this path.

## [2.3.70] - 2026-12-13

### Security

- **Guest Stripe and Revolut payment webhooks (#596):** Signed public endpoints (`/public/webhooks/stripe/{tenant_id}` and `/public/webhooks/revolut/{tenant_id}`) mark guest orders paid only when the provider signature, amount, currency, and order metadata match. Settings stores per-restaurant webhook secrets; leaving those fields blank does not overwrite existing secrets. Browser retrieve confirm stays as the fast path. Platform SaaS billing (`/saas/webhook`) is unchanged.

## [2.3.69] - 2026-12-13

### Added

- **Customer portal TOTP MFA (#583):** After email verify, `/customer` accounts can enable an authenticator app plus hashed recovery codes. Login then asks for a 6-digit code or unused recovery code. Disable and new recovery codes need the account password. Staff 2FA is unchanged. MFA stays optional.

## [2.3.68] - 2026-12-13

### Security

- **Refresh token rotation and reuse detection (#597):** Each login mints a refresh family. `POST /refresh` issues a new HttpOnly refresh cookie and spends the previous one. Reusing a spent refresh revokes that family (other devices keep theirs). Password change still bumps `token_version`.

## [2.3.67] - 2026-12-13

### Security

- **BYOD HTTP ownership check destination lock (#581):** Custom-domain verify still prefers DNS TXT. The optional HTTP well-known GET now resolves the hostname first, refuses non-public destinations, does not follow redirects, and connects only to a public IP with the well-known path.

## [2.3.66] - 2026-12-13

### Security

- **Staff profile no longer returns secret fields (#582):** `GET /users/me` now returns the public staff profile only (id, email, name, role, tenant, provider). Password hash, OTP secret, email-verify hash, and digest unsubscribe token stay on the server. Anonymous callers still get HTTP 200 with `null`. Tenant export dumps redact the same fields.

## [2.3.65] - 2026-12-13

### Changed

- **Waiter floor docs (#577):** Rewrote `docs/0116-waiter-floor-design.md` so it opens with what `/waiter` is for, then short sections (map, table detail, waitlist, kitchen strip, pay, themes) with current screenshots. Handbook `waiter-floor.png` matches the new floor capture. Recapture: `npm run capture-waiter-floor`.
- **Deferred product backlog (#583-#598):** Filed GitHub issues for not-shipped work in ROADMAP / docs (customer MFA/invoices, WMS, Uber Eats, offline phases, BYOD ACME, payment webhooks, and more). Index: `docs/0121-deferred-product-backlog.md`. Did not file rejected items (#458) or research-only docs.

## [2.3.64] - 2026-12-13

### Changed

- **Waiter floor vs Tables setup (#580):** Layout, QR, PIN, and décor stay on `/tables` and `/tables/canvas`. Waiter floor overflow Tables setup is a jump only. Docs and handbook state the split; no canvas redesign.

## [2.3.63] - 2026-12-13

### Changed

- **Waiter floor keeps Kitchen and Bar displays (#578):** The kitchen/bar/orders strip stays cues only. Staff can open fullscreen Kitchen and Bar from the expanded strip and from the overflow menu. Copy and docs say this is not a second KDS.
- **Waiter floor deferred scope (#578 #579 #580):** `docs/0116-waiter-floor-design.md` records that growing the strip into a KDS, host-stand SMS/calendar waitlist, and owner tables-setup redesign are still not shipped.
- **Autoshelve prune after merge review (#576):** `scripts/prune-agent-host-autoshelve-branches.sh` still keeps the newest 2 shelves by default. `AGENT_AUTOSHELVE_KEEP=0` deletes remaining `wip/agent-host-autoshelve-*` remotes after confirming unique product work already landed on `development`. Docs in `docs/agent-loop.md`.
- **Autoshelve prune empty inventory (#576):** `scripts/prune-agent-host-autoshelve-branches.sh` exits 0 with `no matching remote branches` when none exist (dry-run or live). A `grep` no-match no longer fails the script under `pipefail`.

## [2.3.62] - 2026-12-13

### Added

- **Security program:** Public policy in `SECURITY.md` (private GitHub reporting + email, coordinated disclosure). Weekly agent **016** hunts tenant/auth/payment bugs. CI: Dependabot, CodeQL, npm/pip audit (audit jobs do not fail deploy). Docs: `docs/0114-security-program.md`.

## [2.3.61] - 2026-12-13

### Security

- **BYOD custom domain ownership proof (#574):** Setting a custom hostname now starts as pending until the restaurant proves DNS TXT or HTTP well-known control. Guests are not routed to that Host until verified; clearing the domain or soft-deleting the tenant releases the unique claim so another owner can use it.

## [2.3.60] - 2026-12-13

### Changed

- **LiveKit reservation agent Idempotency-Key on retries (#573):** `ReservationAgentClient.create_reservation` accepts an optional stable `idempotency_key` (mints a UUID only when omitted). The voice agent reuses one key across HTTP retries of the same booking attempt so timeouts no longer create duplicate reservations.

## [2.3.59] - 2026-12-12

### Added

- **Idempotent reservation create (#572):** Public and staff booking create accept an optional `Idempotency-Key` (header or body). Retries and double-submits with the same key return the original reservation; the same key with a different payload returns 409. Keys are tenant-scoped. Book and staff forms send a fresh key per submit.

## [2.3.58] - 2026-12-12

### Fixed

- **Menu CSV import names failing row and column (#571):** Hard cell parse failures (e.g. non-numeric price) return `csv_cell_error` with spreadsheet line and header name instead of a generic import error. Soft preview invalids and the staff Products bulk-import UI show the same row/column detail so operators can fix the cell before confirm.

## [2.3.57] - 2026-12-12

### Added

- **Bring your own domain (#570):** Owners can set a custom hostname under Settings → Business profile. Guests who open that Host land on the restaurant public menu (`GET /public/resolve-host` + front redirect). Docs cover DNS, manual TLS PEMs, and optional HAProxy map export. Layout templates / multi-page nav and automated ACME remain follow-ons.

## [2.3.56] - 2026-12-12

### Added

- **Weekly features roundup (12 Dec 2026):** Public `/news` post covering Waiter floor pay/free/waitlist, passkeys, email invoice from the floor, KDS course pacing, and marketing SEO locale/prerender work. Index and sitemap updated for the new slug.

## [2.3.55] - 2026-12-10

### Fixed

- **News article click no longer shows "Post not found" (#569):** Production nginx and the SEO static server no longer locale-redirect `/news/<slug>.md` or `/news/index.json` to `/en/news/…`. Detail pages fetch those absolute paths, so the old catch-all `/news/` redirect returned a 404 markdown response and the UI showed not found. Legacy extensionless `/news/<slug>` still 301s to `/en/news/<slug>`. Docs and `test:news` cover list click and the no-locale-redirect guard.

## [2.3.54] - 2026-12-08

### Added

- **Reject reserved email domains on signup (#567):** Public restaurant, provider, customer, and WebAuthn signup reject RFC 2606 / special-use addresses (`example.com` / `.net` / `.org`, and `.test` / `.invalid` / `.localhost` / `.example`) with `email_domain_not_allowed` (400). Register forms show a client-side message; `myexample.com` and similar real domains still work. Docs `0088` / `0052` note the rule.

### Fixed

- **001 preflight no longer re-opens archived security advisories (#566):** Agent-loop advisory dedupe now treats a `GHSA-…` as tracked when it appears under `agents2/tasks/done/` or on any GitHub issue with a `security-advisory:` marker, so published advisories like GHSA-x42g-6676-69cj stop forcing 001 every cycle after the fix task is archived.

### Changed

- **Security advisory GHSA-x42g-6676-69cj published (#508):** Public advisory lists affected `< 2.3.12` and patched `2.3.12`; CVE requested; credit Intelliapp AS (skeetd). See `docs/SECURITY-REVIEW.md`.

## [2.3.53] - 2026-12-06

### Fixed

- **Marketing home mobile LCP/CLS and Agentic soft-404 (#565):** Landing hero ships responsive AVIF/WebP/JPEG `srcset` sizes with LCP preload, self-hosted Instrument Serif (`font-display: optional`), deferred hero motion, and a `<main>` landmark. nginx and `serve:seo-static` return hard JSON 404 for `/.well-known/ard.json` and `ai-catalog.json` (no HTML soft-404). SEO acceptance asserts those 404s; docs `0117`/`0055` updated. Production lab re-measure still needs promote + amvara9 deploy.

## [2.3.52] - 2026-12-06

### Added

- **Waiter floor Free now on paid table (#564):** On `/waiter`, a paid selected table shows **Free now** under New order. One tap closes the session (`POST /tables/{id}/close`), toasts success, and refreshes the floor so the table is available again - no confirm when already paid. Hidden when free, unpaid open check, or without close permission. Docs, handbook EN/ES, i18n, and `test:waiter-floor` cover the path.

### Changed

- **Roadmap refresh vs shipped (#557):** Root `ROADMAP.md` and `docs/0032-github-issues-roadmap.md` now mark the Nov 2026 batch (#459-#467) as shipped, list the current waiter/passkey/docs queue as implemented awaiting test, and keep #468 as ops waiting on human. Last refresh date is 2026-12-06.

## [2.3.51] - 2026-12-06

### Fixed

- **Waiter floor Ready strip opens edit (#548):** Tapping a dine-in Ready, held, or open-check cue on `/waiter` opens the in-rail edit-order panel using that cue's order, even when the canvas table has no `active_order_id`. Courier channels stay off the floor strip. Docs and `test:waiter-floor` cover the path.

## [2.3.50] - 2026-12-06

### Added

- **Markdown ASCII-hyphen gate (#540):** `scripts/check-markdown-no-long-dashes.py` rejects em/en/figure dashes and Unicode minus in `.md`/`.mdc`; pre-commit runs it on staged files after the secret scan. Live docs and agent prompts swept to ASCII `-`.
- **Weekly browser console reviewer (#533):** Agent loop step **014** + `npm run test:console-clean` scan public/staff pages for console/page errors; opens labeled `console-error` issues (skips while any such issue is still open to avoid duplicates).

### Fixed

- **Email invoice after pay (#549):** Staff Email invoice from Orders and Waiter no longer fails with a 500 after save. SMTP settings are copied before the DB commit, so send still works without touching a detached Tenant (pytest covers the commit-then-send path).

## [2.3.49] - 2026-12-06

### Added

- **Global compact staff toast (#563):** One shell-wide corner toast (`StaffToastService` + `app-staff-toast` on the sidebar) for staff success/error feedback. Waiter floor waitlist Remove/Notify/Seat and Orders use it instead of per-page toast CSS; short i18n copy, auto-dismiss, no raw API JSON. Docs `0116` and `test:waiter-floor` updated.

## [2.3.48] - 2026-12-06

### Added

- **Waiter floor email invoice search + guest form (#562):** On `/waiter` Email invoice, staff can search billing customers (name/email/tax id), tap an order-email chip when set, or open a tenant-branded fullscreen guest form (name + email required) that creates/links a BillingCustomer before send. Typed email-only send remains. Docs `0017`/`0116`, handbook EN/ES, i18n, and `test:waiter-email-invoice`.

## [2.3.47] - 2026-12-06

### Added

- **Waiter floor waitlist Seat picks a table (#561):** On `/waiter` (and Reservations Mark seated), Seat opens a dialog that requires a table before confirm. API `PUT /waiting-list/{id}/status` with `status=seated` validates `table_id` and capacity, stores `table_id` / `seated_at`, and the floor selects that table. Soft-deleted or cancelled rows cannot be seated. Migration, pytest, docs, handbook EN/ES, i18n, and `test:waiter-floor` cover the path.

## [2.3.46] - 2026-12-06

### Added

- **Waiter floor assign waiter (#560):** On `/waiter` table detail, staff with table edit permission get a compact waiter select that saves immediately (no Save button), toasts success/error, and updates floor initials. Clear falls back to the floor default; roles without permission see a readonly name. Docs, handbook EN/ES, i18n, and `test:waiter-floor` cover the path.

## [2.3.45] - 2026-12-06

### Added

- **Waiter floor Pay dialog (#559):** On `/waiter`, unpaid open orders show **Pay now** (and **Finish** when permissions match Orders). Opens the shared staff payment dialog extracted as `OrderPaymentModalComponent` - same mark-paid / finish / tips / partial path as `/staff/orders`. Payment strip cues open Pay when payable; Escape closes; settle refreshes the floor. Docs and `test:waiter-floor` cover the path.

## [2.3.44] - 2026-12-06

### Added

- **Waiter floor waitlist phone, WhatsApp, Remove (#558):** On `/waiter` Reservations waitlist, show guest phone with `tel:` and a WhatsApp deep link when a number is present. **Remove** soft-deletes the row (`deleted_at` / `deleted_by_user_id`) so it leaves the active queue but stays for audit. Staff `GET /waiting-list` omits soft-deleted rows; migration, pytest, docs, i18n, and `test:waiter-floor` cover the path.

### Changed

- **Agent loop autoshelve thrash guards:** Restore task-queue files after autoshelve hard-reset; commit after each FEAT; skip more FEAT when dirty paths stay high; raise default autoshelve thresholds (see `docs/agent-loop.md`, `docs/pos-dev-amvara3.md`).
- **Autoshelve branch housekeeping:** `scripts/prune-agent-host-autoshelve-branches.sh` keeps the newest 2 `wip/agent-host-autoshelve-*` remotes; runs after each autoshelve and once per agent loop cycle.
- **GitHub label `needs-human`:** Created on satisfecho/pos; documented in `docs/agent-loop.md`; 001 skips FEAT planning while the label is present (agents must not invent missing human decisions).
- **SEO Phase 2 issue map:** Epic #512 and children #513-#516 documented in `docs/0114-seo-phase2-issues.md` (prod acceptance gate, localized meta, indexability, exhaustive tests).
- **Waiter floor proposal:** Epic #519 + `docs/0116-waiter-floor-design.md` feature list (service floor, reservations, no giant QR; #520-#523).
- **Night-only production promote:** Routine `development` → `master` (step 009 / `promote-development-to-master.sh`) runs only in **02:00-05:00 Europe/Madrid**. Only human `AGENT_PROMOTE_FORCE=1` bypasses the night window; security/urgent auto-force skips the 24h cadence but still waits for night. Helpers + test in `scripts/lib/promote-window.sh` / `scripts/test-promote-window.sh` (`docs/0113-amvara9-deploy-downtime-window.md`).
- **Agent loop host env file:** `start-pos-cursor-loop-background.sh` loads optional `tmp/pos-cursor-loop.env` so amvara3 can keep `AGENT_PROMOTE=1` across watchdog restarts.
- **Prod HAProxy front check:** Health-check `/en/` instead of `/` so locale SEO 302 on `/` does not mark `frontend_backend` DOWN (503 after #506 deploy).
- **Landing version smoke after prerender:** Inject `app-version` into all prerendered `index.html` shells (including `/en/`); deploy smoke accepts footer version as fallback.
- **SEO exhaustive sitemap regression (#516):** `npm run test:seo-sitemap` crawls every sitemap canonical (en/de/es) for JS-off HTML, lang/canonical/hreflang, uniqueness, JSON-LD parse, and internal-link 404s; wired into `test:seo-js-off`. CWV measurement procedure + dated snapshot: `docs/0117-seo-core-web-vitals.md`.
- **Login & security activity location (#543):** Moved owner/admin login history and security activity from Reports to **Settings → Security** (Sales & revenue stays revenue-focused).
- **Waiter floor sticky hub columns (#545):** Wide `/waiter` layout keeps a stable ~60/40 canvas/rail split when reservations or kitchen/orders collapse; collapse no longer shrinks the rail or jumps the map.

### Fixed

- **Reports By payment method layout (#542):** Removed the oversized standalone bar chart; gave the 5-column payment-method table its own width template so the share **%** is no longer crushed to 0 width / hidden behind horizontal scroll; share uses an inline bar like By product.
- **Agent 001 related ASGI fingerprint cooldown (#518):** Severe escalate treats `asgi-exception`, `internal-server`, and `asgi-exception+internal-server` as one open-issue / closed-cooldown family so a closed sibling cannot false re-file under a combined fingerprint.
- **Weekly senior code reviewer (#544):** Agent loop step **015** reviews recent `development` commits for security, concrete bugs, and duplication; opens at most two `code-review` issues (skips while any such issue is still open). Prompt stays lean; think before filing.

## [2.3.43] - 2026-12-06

### Added

- **Tables canvas soft snap (#534):** Optional magnetic snap on `/tables/canvas` eases tables and décor onto a grid or neighbour align guides within a small threshold; free placement outside it. Snap on/off and grid size (10/20/25) in canvas chrome (remembered in the browser); hold Alt to disable for one drag. Docs, handbook EN/ES, i18n, and `test:tables-canvas-soft-snap` updated.

## [2.3.42] - 2026-12-06

### Added

- **Waiter floor themes + chrome declutter (#531):** On `/waiter`, pick Night, Day, Grid, or Soft room floor themes (remembered in the browser). Day-to-day chrome keeps floor tabs and Refresh; theme picker, status legend, zoom, and Tables setup live under the **⋯** overflow so the map stays clear. Docs, handbook EN/ES, i18n, and `test:waiter-floor` updated.

## [2.3.41] - 2026-12-06

### Changed

- **User handbook freshness + docs ownership (#556):** `/manual-usuario` Updated chip set to December 2026; en/es cover Waiter floor, Satisfecho Delivery, and service run with a new waiter-floor screenshot; other locales note EN/ES fallback. Agent-loop RACI and coder/tester/008 prompts cross-link ownership so docs and handbook stay current.

## [2.3.40] - 2026-12-06

### Changed

- **Passkeys under Account security (#536):** Move passkey list / add / remove from Settings → Security to `/account/security` (per user, not per restaurant). Settings → Security keeps a link; login soft-banner CTA opens Account security. Docs and i18n updated.

## [2.3.39] - 2026-12-06

### Added

- **Settings search (#535):** Search box at the top of the Settings nav finds sections and common fields by keyword (for example `passkey`, `tax`), respects role/module visibility, and jumps to the matching section (optional field highlight). Keyword registry in `settings-search-registry.ts`; smoke: `npm run test:settings-search`.

## [2.3.38] - 2026-12-06

### Added

- **Waiter floor New order + recent history (#547):** Empty table detail shows primary **New order** (staff-menu create flow in a new tab so `/waiter` stays open). Recent orders list under table detail respects tenant `waiter_floor_recent_orders_limit` (Settings → Navigation UI; default 5, 0-20, 0 hides). Smoke: `npm run test:waiter-floor`.

## [2.3.37] - 2026-12-06

### Added

- **Login passkey setup after verify (#537):** When **Sign in with passkey** finds no credential, guide the user to password login, then offer the same register-passkey ceremony as Settings (skippable). After a normal password login with no passkeys, show a dismissible staff-shell soft prompt. Docs: `docs/0115-passkeys-webauthn.md`.

## [2.3.36] - 2026-12-06

### Added

- **Reports Quick Range presets (#541):** Sales Reports date bar now includes Yesterday, Last 30 days, This/Previous quarter (calendar Q1-Q4), YTD (1 Jan to today), and This/Last year, alongside the existing week/month presets. Shared helper + unit tests; docs and i18n updated.

## [2.3.35] - 2026-12-06

### Added

- **Waiter service run checklist (#555):** Optional tenant feature for `/waiter` table detail: configurable Dinner-style steps (welcome through close), next/due step with Done/Skip, VIP/guest name and allergy cues, and append-only Done audit events. Owner Settings → Service run; flag defaults off.

## [2.3.34] - 2026-12-06

### Added

- **Waiter floor waitlist in Reservations (#551):** On `/waiter`, add guests to the waitlist from the Reservations rail (name, party, phone and/or email, optional WhatsApp/email notify prefs), see the active queue next to upcoming bookings, and Notify or Seat without leaving the floor. Public `/waitlist` and staff Waitlist share the same contact and notify prefs; notify sends only opted-in channels when configured.

## [2.3.33] - 2026-12-06

### Added

- **Waiter floor strip table + waiting time (#546):** Kitchen / bar / orders cues on `/waiter` show table name (or dash) and waiting age at a glance (ready/held from item status time; open check from order open; payment from table activated). Order item JSON includes `status_updated_at`. Docs and `test:waiter-floor` updated.

## [2.3.32] - 2026-12-06

### Added

- **Waiter floor takeaway Picked up (#554):** On `/waiter`, Take away / counter orders that are ready for guest handoff show **Picked up** (instead of dine-in Delivered). One tap completes the order via the same staff Orders status path; courier delivery pickup stays on `/courier`. Docs, i18n, and `test:waiter-floor` updated.

## [2.3.31] - 2026-12-06

### Fixed

- **Virgin signup tenant check (#553):** Password register and WebAuthn owner signup detect the single-tenant virgin deploy with shared `COUNT(*)` queries instead of loading every user and tenant into memory.

## [2.3.30] - 2026-12-06

### Changed

- **Shared login success audit (#552):** Password and passkey login both record `login_event`, `last_login_at`, and tenant Security activity through one helper, so scope labels and inactivity clearing stay aligned; activity payload can include `method` (`password` / `webauthn`).

## [2.3.29] - 2026-12-06

### Changed

- **Waiter floor icon collapse + reservations cue (#550):** Reservations and kitchen/orders panel toggles use accessible chevron icons instead of Collapse/Expand text. A one-line cue under Upcoming reservations stays visible when collapsed: “none upcoming”, or free-table summary with OK / Tight / Overbooked vs current free capacity. Docs and `test:waiter-floor` updated.

## [2.3.28] - 2026-12-06

### Added

- **Email invoice / Factura (#549):** Staff can email invoice HTML to a guest mailbox from Orders (Factura modal) and Waiter floor table detail. Prefills `order.invoice_email` then billing-customer email; uses tenant SMTP; clear error when SMTP is missing; resend with already-sent hint (`invoice_email_sent_at`). API: `POST /orders/{id}/invoice-email`.

## [2.3.27] - 2026-12-06

### Added

- **Waiter floor edit order + Delivered (#548):** From table detail or kitchen/orders strip cues on `/waiter`, open a compact in-rail editor to view lines and mark ready items delivered (same item-status API as staff Orders). Escape/Close returns to table detail without clearing selection. Docs and `test:waiter-floor` updated.

## [2.3.26] - 2026-12-06

### Changed

- **Waiter floor left canvas + right dual panels (#539):** `/waiter` uses a large floor map on the left and a right rail with independently collapsible Upcoming reservations and Kitchen/bar/orders panels. Collapse prefs are tenant-scoped in the browser (first visit: reservations open, kitchen collapsed); both collapsed keeps a thin rail so the map stays large. Narrow viewports stack map above panels. Docs and `test:waiter-floor` updated.

## [2.3.25] - 2026-12-06

### Changed

- **MCP settings agent-neutral copy and key order (#538):** Settings → MCP / Agents lists active keys first and revoked keys under a separate heading; copy and supported-agents list are vendor-neutral (open-source clients first, then commercial including Claude and Cursor/Grok). Client config exposes `mcp_remote` (Claude Desktop name kept as alias). Docs and i18n updated.

## [2.3.24] - 2026-12-06

### Fixed

- **Staff WebSocket auth / SECRET_KEY parity (#532):** `pos-ws-bridge` resolves the same JWT `SECRET_KEY` as `pos-back` (Compose env, with fallback to mounted `config.env`), refuses placeholder keys when `PRODUCTION=true`, and exposes `secret_key_is_placeholder` on `/health`. The front latches close code **1008** so staff pages stop reconnect spam when keys mismatch. Deploy and amvara3 docs note that both services must share one `--env-file config.env`.
- **Console-clean Chromium path:** `test-console-clean.mjs` prefers Linux Chromium binaries before the macOS Chrome path so the weekly scan runs on amvara3.

## [2.3.23] - 2026-12-06

### Added

- **Waiter floor remembers pan/zoom (#530):** Leaving and returning to `/waiter` restores the last canvas zoom, pan, and floor for that tenant/user in the browser. Reset view clears the saved position for the current floor. Docs: `docs/0116-waiter-floor-design.md`. Smoke: `npm run test:waiter-floor`.

## [2.3.22] - 2026-12-06

### Added

- **Waiter floor hub panels (#528):** Collapsible upcoming reservations and kitchen/bar/orders strip on `/waiter`; collapse prefs remembered in the browser. Tapping a table stays on Waiter floor and opens an in-place detail panel (covers, status, order summary) with a secondary Open full orders link. Seat selects the table instead of navigating away. Docs: `docs/0116-waiter-floor-design.md`. Smoke: `npm run test:waiter-floor`.

## [2.3.21] - 2026-12-06

### Fixed

- **Print invoice on `/staff/orders` (#529):** Always open the browser invoice dialog; do not return early when the LAN print bridge is online. Toast if the print popup is blocked.

## [2.3.20] - 2026-12-06

### Fixed

- **Tables canvas edge drag (#527):** Floor plan drag/drop no longer stops ~50px short of the black edge. Table and décor centers clamp by footprint with a small inset, so operators can place shapes into the top and side margins. Smoke: `npm run test:tables-canvas-edge-drag`.

## [2.3.19] - 2026-12-06

### Changed

- **Shared staff POS header (#526):** Orders, Waiter Floor, Tables list, and Tables canvas use one `app-staff-pos-page-header` shell so the Orders / Waiter Floor / Tables segment bar stays at a stable position when switching routes. Smoke: `npm run test:staff-pos-header-alignment`.

## [2.3.18] - 2026-12-06

### Added

- **Waiter floor upcoming reservations (#521):** Side panel on `/waiter` lists today's booked reservations in the next 4 hours (plus 60 minutes late). Rows show time, guest, party, table, and soon/due/late; selecting highlights the assigned table; Seat uses the existing seat API then opens staff orders. Smoke: `npm run test:waiter-floor`.

## [2.3.17] - 2026-12-06

### Changed

- **Signup canonical (#515):** `/signup` and `/{en|de|es}/signup` 301 to register (nginx + `serve:seo-static` + Angular `redirectTo`); signup removed from prerender and regenerated sitemap.
- **Prod nginx transactional noindex (#515):** Split CSR locations so staff/auth/token paths (`/reservation`, `/menu/…`, `/loyalty/card/…`, delivery `payment-success`/`track`, portals) send `X-Robots-Tag: noindex, nofollow`; published storefronts (`/book`, `/delivery`, `/waitlist`, …) stay without that header.

## [2.3.16] - 2026-12-06

### Added

- **SEO production acceptance gate (#513):** After Deploy to amvara9 smoke, `./scripts/seo-production-acceptance.sh` (and `npm run test:seo-production-acceptance`) checks apex + www for discovery Content-Types, JS-off title/H1/app-root, real 404, Googlebot parity, and release fingerprints. Tip-of-tree prerender nesting stays opt-in (`SEO_RUN_PRERENDER_SMOKE=1`) so the default live gate can pass before later locale/canonical slices ship.

## [2.3.15] - 2026-12-06

### Added

- **Passkeys / WebAuthn (#517):** Optional owner signup and staff login with platform authenticators (Touch ID, Face ID, Windows Hello). Settings → Security manages passkeys; password auth remains. Docs: `docs/0115-passkeys-webauthn.md`.
- **Floor decorations (#524):** Owners can place walls and plants on the Tables canvas (move, rotate, delete). Persisted as `floor.decorations` JSON; shown read-only on Waiter floor for orientation (not seats/orders/QR). Docs: `docs/0118-floor-decorations.md`.

### Changed

- **SEO Phase 2 localized marketing meta (#514):** en|de|es titles, descriptions, H1, `html[lang]`, and OG/Twitter for indexable marketing pages (JS-off smoke green after signup/sitemap fixes).

## [2.3.14] - 2026-12-05

### Added

- **Waiter floor MVP (#520/#522):** Staff route `/waiter` shows a read-only floor plan with live table status (covers, open duration, payment chip, server cue). Tap a table to open or start an order. No layout edit or giant QR on this screen; setup stays under Tables. Status-first tiles on `/tables` for roles without `table:write`. Smoke: `npm run test:waiter-floor`.
- **Waiter default home (#523):** Tenant Navigation setting `staff_home_mode` gains `waiter_floor` (login / brand → `/waiter`). With `tables_canvas`, waiter and receptionist roles land on Waiter floor while owners/admins keep the setup canvas. Default remains `dashboard`. Smoke: `npm run test:staff-home-waiter-floor`.

### Fixed

- **satisfecho.de → localhost redirect (P1):** Stop rewriting front `Host` to `localhost` in prod HAProxy; nginx `absolute_redirect off` so locale redirects stay relative (`/en/`).

## [2.3.13] - 2026-12-05

### Added

- **Opt-in table-first POS home (#510):** Tenant Navigation setting `staff_home_mode` (`dashboard` default or `tables_canvas`) so opted-in staff land on the floor canvas after login and brand home, while sidebar Home stays on the dashboard for onboarding cards.
- **KDS course pacing hold/fire (#511):** Opt-in kitchen course pacing (default off). Later courses can stay held on kitchen/bar until staff fire them; products support serving course 1-9.

### Changed

- **Agent loop self-reload after orchestrator edits (#509):** Long-running `pos-cursor-loop` re-execs when `agents2/pos-cursor-loop.sh` changes on disk so 001 lookback clamp and severe-fingerprint cooldown cannot stay dead behind a stale process (false `asgi-exception` re-file after cooldown).

## [2.3.12] - 2026-12-05

### Fixed

- **Inventory PO supplier tenant scope (#508):** Purchase-order update and inventory item create/update reject suppliers from another tenant (or soft-deleted). PO list, detail, and PDF resolve supplier with an explicit tenant match so cross-tenant supplier identity and contact fields cannot leak.

## [2.3.11] - 2026-12-05

### Changed

- **SEO webmaster runbook (#507):** Operator guide `docs/0110-seo-webmaster-submission-runbook.md` (GSC / Bing / Brave); optional bounded IndexNow helper `npm run indexnow:submit`; nginx serves deploy-host IndexNow key as `text/plain` (no keys in git).

## [2.3.10] - 2026-12-05

### Added

- **Marketing locale URLs + hreflang (#506):** Crawlable `/{en|de|es}/…` marketing routes with reciprocal `hreflang` + `x-default` → `/en/…`; `/` and legacy unprefixed paths redirect by browser preference (default `en` for crawlers); sitemap/robots emit locale URLs; language picker navigates SEO locales on marketing pages.
- **SEO JS-off CI (#505):** Expand `test:seo-prerender` for registry-driven indexable pages (unique title/description, H1, canonical, non-empty app-root). Add `npm run test:seo-js-off` (serve production-static + STRICT_404) and GitHub Actions workflow `.github/workflows/seo-js-off.yml`.

### Fixed

- **SEO JS-off CI SPA shell (#505):** `npm run test:seo-js-off` accepts `index.csr.html` as the production-static SPA shell when locale prerender omits root `index.html`, while still requiring `en/index.html` and STRICT_404 / filled app-root checks.

## [2.3.9] - 2026-12-05

### Changed

- **SEO registry SSOT (#504):** `npm run generate:sitemap` parses `seo-registry.ts` (no hardcoded marketing URL list), regenerates `sitemap.xml` from indexable canonicals only, and aligns `robots.txt` Allow lines with the registry. Docs: `docs/0055-public-seo.md`.

## [2.3.8] - 2026-12-05

### Changed

- **SEO prerender harden (#503):** Static `404.html` (noindex) for unknown marketing paths; nginx `/blog` → `/news` 301; `npm run serve:seo-static` for local STRICT_404 smoke against the production-static dist without a full prod image rebuild.

## [2.3.7] - 2026-12-05

### Added

- **Public SEO prerender (#502):** Marketing routes (home, features + detail, pricing, about, news, register/signup, orders, legal, manual) are build-time prerendered so crawlers get real HTML (title, meta, H1, body) without JavaScript. SEO registry drives meta + generated sitemap; prod nginx serves prerendered files, CSR `index.csr.html` for app shells, and HTTP 404 for unknown marketing paths (no soft-404 to home). Docs: `docs/seo-audit-baseline.md`, `docs/0055-public-seo.md`. Smoke: `npm run test:seo-prerender`. Remaining epic slices: #503-#507.

## [2.3.6] - 2026-12-05

### Added

- **Discoverability / SEO (#501):** Public `llms.txt` (and `/.well-known/llms.txt`) as `text/plain`; sitemap adds `/pricing` and `/signup`; JSON-LD Organization + SoftwareApplication on the landing shell; stronger POS keywords in titles/meta; docs checklist in `docs/0055-public-seo.md`.

## [2.3.5] - 2026-12-05

### Added

- **Public news / blog (#500):** Marketing `/news` (and `/blog` alias) lists markdown posts without login; seed English posts and static `index.json` / `.md` for agents. Weekly agent **013** digests CHANGELOG and closed work into at most one post per week (skips empty weeks; Discord only when configured). Docs: `docs/0109-public-news-blog.md`. Smoke: `npm run test:news`.

## [2.3.4] - 2026-12-05

### Added

- **Public menu product detail (#499):** Guests on Satisfecho Delivery and table QR menus open a full-screen product sheet with a large image, optional description/ingredients, swipe or prev/next between neighbours, and close via X, backdrop, or Escape. Add-to-cart from the sheet still feeds checkout. Smoke: `npm run test:public-product-detail`.

## [2.3.3] - 2026-12-05

### Added

- **Table QR card labels (#498):** Tables QR print/display cards show a large table name (and number hint when useful) plus the public platform host so staff can identify tables without scanning. QR payload stays the full `/menu/{token}` URL. Smoke: `npm run test:tables-qr-labels`.

## [2.3.2] - 2026-12-05

### Added

- **Dish-ready floor alerts (#496):** When kitchen or bar marks a dish ready, assigned waiters hear a distinct sound (and optional vibrate) on any staff screen, not only Orders. Tenant toggles live under Settings → Kitchen stations; alerts coalesce briefly to avoid spam.
- **Optional ready broadcast + Call pickup (#497):** Tenant setting to broadcast ready alerts to all floor roles (off by default: assigned waiter + managers). Kitchen/bar cards with ready lines get **Call pickup** to re-ping the floor (`pickup_notice`, ~20s cooldown), separate from Mark urgent.

## [2.3.1] - 2026-12-05

### Added

- **MCP Settings screenshots (#495):** Redacted Settings → MCP / Claude captures in `docs/0108-tenant-mcp.md` (overview, create key, key list, activity) plus `npm run capture-mcp-settings`.

### Changed

- **MCP write scope includes read (#495):** `mcp:write_menu` keys can call all read tools as well as menu updates, so owners typically need one write key instead of two. Settings create-key hint and docs spell this out; Streamable HTTP remains the only wired transport (legacy SSE deferred).

### Fixed

- **MCP Bearer privacy (#495):** Probe and tool responses no longer expose numeric `tenant_id` (display `tenant_name` only). Covered by pytest on Bearer MCP payloads.

## [2.3.0] - 2026-12-05

### Added

- **Tenant MCP / Claude API keys (#494):** Optional Settings → MCP / Claude for hashed `smcp_` integration keys (Bearer Streamable HTTP `/mcp`), scopes `mcp:read` / `mcp:write_menu`, audit activity, and dedicated `RATE_LIMIT_MCP_*` limits. Docs: `docs/0108-tenant-mcp.md`.
- **Combine table orders for payment:** On `/staff/orders?table=…` with 2+ unpaid open orders, **Combine N for payment** merges lines into one order so staff can print one bill and take one payment (`POST /tables/{id}/combine-open-orders`). See `docs/0051-table-groups-mvp.md`.
- **Settings → Printing controls:** Thermal paper width (58/80 mm), agent-reported printer hosts/models from heartbeat, and **Test kitchen / bar / receipt** (`POST /print-jobs/test`). Agent supports optional `BAR_PRINTER_HOST`. Pending-job cap + test endpoint 10/min rate limit; security notes in `docs/0070-hardware-printing.md`.
- **Thermal layout research:** `docs/0071-thermal-receipt-layout-research.md` - how other POS systems get nicer thermal tickets (ESC/POS graphics vs full raster); linked from `docs/0070-hardware-printing.md`.
- **Settings → Email test send:** **Send test email** button posts `POST /tenant/settings/test-email` and delivers a short message to the signed-in user (optional `to_email`). See `docs/0056-gmail-setup.md`.
- **Staff Edit order add item:** Adding products from **Edit order** works when the table session is inactive (common after join/expand). Staff `staff_access` re-activates the table, attaches lines to the edited order (`target_order_id`), and the UI shows the API error reason instead of a vague failure toast. Edit control/title are larger and shorter.
- **Menu pay sheet Pay later:** Guests can choose **Pay later** / **Pagar más tarde** when Settings → Immediate payment is off. Closes the sheet and keeps the unpaid table bill. Hidden when Immediate payment is on.

### Changed

- **Docs VeriFactu calendar:** User SIF adaptation deadline is **6 October 2028** (RDL 43/2026 / AEAT). Updated `docs/0065-verifactu-production.md` and `docs/0018-verifactu-fiscal-invoicing.md` (prior 2027 user dates withdrawn).
- **Docs email options (#489):** `docs/0005-email-sending-options.md` now lists km0digital domain mailbox SMTP as the current ops primary (with pointer to `0098`), and the docs README Email & SMTP index matches.
- **GitHub branch housekeeping:** Removed 41 stale remote branches (closed superseded i18n/RBAC tips + old `wip/agent-host-autoshelve-*`). Kept `master`, `development`, `gilberto-dev`, and the two newest autoshelve backups. Policy note in `docs/agent-loop.md`.
- **amvara9 prod-ops agent loop:** Production host runs `AGENT_LOOP_MODE=prod-ops` (Docker log preflight + severe-log alerts only). No development sync, coding, or promote on `/development/pos`; those stay on amvara3. Deploy remains GitHub Actions on push to `master`.
- **Joined-table Open Menu is party-first:** Open Menu adds to the party’s live ticket instead of a blocking “continue anyway” path that left an empty cart. Multi-ticket groups go to staff orders; **⋯** keeps “this table only”. Optional device preference under Tables header **⋯**. See `docs/0051-table-groups-mvp.md`.
- **Tablet join many tables:** Floor canvas **Select to join** mode lets staff tap tables (no Ctrl/Cmd) then **Join tables** - for large parties on tablet. Free tables can also expand an existing joined group (drag or multi-select). See `docs/0051-table-groups-mvp.md`.
- **Join anyway (occupied tables):** Staff can confirm joining several live parties into one seating group. Open orders stay per table (not transferred). See `docs/0051-table-groups-mvp.md`.
- **Print agent help:** Missing `PRINT_AGENT_TOKEN` (and `-h` / `--help`) shows Linux, PowerShell, and cmd examples plus a link to `docs/0070-hardware-printing.md`.
- **Print agent startup:** Logs resolved kitchen/receipt printer host:port (from local env) when the token is set; docs note why IPs stay on the LAN agent, not the cloud DB.
- **SMTP TLS default:** Settings → Email **Use TLS** defaults to on when unset (`smtp_use_tls ?? true`).
- **Company location copy:** About body and open-source footer tagline say Barcelona (no El Masnou); Los Mochis stays.
- **Agent loop git-sync recovery (#487):** Cleared the stale amvara9 `/development/pos` unmerged stamp; watchdog now auto-runs `scripts/recover-agent-git-sync-block.sh` (optional remote SSH) before opening a blocker issue so agents do not park forever when recovery is possible.
- **Settings → Promotions edit:** Edit existing promos (name, %, category, channel, start/end time); list shows start + end time columns.
- **Staff sidebar submenus:** Open nav groups (Operations, Planning, Catalog, Admin, Inventory) are remembered in `localStorage` per tenant/user so a full page reload keeps them open.
- **Tables canvas join layout:** After confirming a drag-to-join, the moved table docks beside its partner instead of snapping back; joined sets show a purple dashed hull and link line (`docs/0051-table-groups-mvp.md`).
- **Tables list copy control:** Larger copy-link button (SVG) in the table list actions column.
- **Tables canvas Unjoin:** Unjoin is also in the side panel when a joined table is selected (still in the top bar).
- **Tables join with open party:** Staff can join a free table onto one that already has an active session, open order, or seated reservation (expand a party). Joining two occupied tables, or any booked table, is still blocked (`docs/0051-table-groups-mvp.md`).
- **Staff orders empty joined table:** `?table=` includes joined group members so the party order appears; empty scope shows **Start order** (staff menu). Staff toasts auto-dismiss after 4s. Canvas **Open order** uses a sibling `active_order_id` when the selected joined table has none.
- **Start order on closed table:** Staff menu with `staff_access` can load and submit when the table session is inactive (joined free tables / Start order). Guests still get the closed screen.
- **Staff Start order name prompt:** Staff menu links skip the guest name modal and use the signed-in waiter's name on the order.
- **Staff menu chrome:** Staff Start order / Open menu hides the guest marketing hero and shows a compact bar with **Back to back-office** (scoped `/staff/orders`).
- **Edit order modal width:** Staff **Edit order** dialog uses more horizontal space (~920px) so item name, qty, status, and modifiers fit better.
- **Order history action icons:** Edit, print, and delete buttons in the past-orders grid share the same 40px size.
- **Reopen finished order:** Moving a completed order back to **Ready** also remaps delivered lines, so the ticket returns to Active instead of snapping back to completed.
- **Agent 001 severe escalate false re-file (#493):** Confirmed another immediate re-open after #492 closed (cooldown not yet live on escalate host); no standing ASGI/500. Documented in `docs/0099-prod-log-review-gap-password-reset.md`; lookback/cooldown regressions remain the guard.

### Fixed

- **Agent 001 severe escalate false re-file (#492):** Cap Docker log lookback (default 24h) and skip re-opening a closed severe fingerprint for 48h so stale ASGI lines cannot file a new issue minutes after close (as after #491).
- **Combine-open-orders SlowAPI regression (#486):** Added a pytest that re-enables rate limits so a plain-dict return cannot regress to ASGI 500 after a successful merge.
- **Menu pay sheet Total banner:** Payment options sheet no longer paints Total / option icons with the dark tenant wash (`--color-bg`); sheets reset to light chrome so labels and icons stay readable.
- **Menu order page contrast on dark tenant wash:** Category chips use light chrome (not the page wash fill); wash headings use `--color-on-bg` / muted ink from `pickContrastingForeground`. See `docs/0028-tenant-public-branding.md`.
- **Kitchen SLA select width:** Timer settings dropdowns (SLA mode / ticket aggregation) grow with the modal so long labels are not clipped (e.g. Spanish «Absoluto (vencido…)»).
- **Mark-as-paid modal scroll:** Payment / finish dialog is wider and uses a scrollable body so tip, split-pay, and loyalty controls stay reachable on short screens.
- **Print agent version check:** Heartbeat reports agent version; Settings shows an update banner + URL when it differs from the repo expected version. Last-seen times use the browser locale/timezone (`date` pipe).
- **Print tickets show date/time:** Every kitchen/receipt/test slip includes `Printed: YYYY-MM-DD HH:MM` (tenant timezone when set).
- **Settings → Printing protocol:** Choose **Thermal ESC/POS** or **Plain text** (office printers like HP ENVY). Plain mode drops ESC bytes that printed as ☺ and split pages.
- **Settings → Printing per-printer Test:** Each reported kitchen/bar/receipt row has a **Test print** button (next to host:port).
- **Print agent no paper on start:** Disable automatic `GS I` model probe by default (`PRINT_AGENT_PROBE=0`). The probe was sent once per kitchen/bar/receipt role and made many printers spit blank pages or a single glyph. Paper output is only from queued jobs / Settings test buttons.
- **Print agent staircase receipts:** ESC/POS output uses CR+LF per line (many printers treat bare LF as feed-only and skew text). Title is centered/bold; receipt `plain_text` aligns item prices on 32 columns. Docs clarify browser HTML preview vs thermal agent print (`docs/0070-hardware-printing.md`).
- **Print agent richer tickets:** Structured ESC/POS from job payload (business header, line totals, bold TOTAL); optional Epson-style `GS I` model probe only when `PRINT_AGENT_PROBE=1`.
- **Settings careers toggle spacing:** Reservations → Careers uses the same switch + label layout as neighboring toggles so the label is not tight against the control.
- **Loyalty save toast:** Settings → Loyalty save feedback uses a top toast (auto-hide) instead of inline “Success” next to the button.
- **Settings save toast:** Success (and save-error) toasts auto-hide after 4 seconds instead of lingering for 60 seconds.
- **Settings cash-only checkbox:** Stop applying full-width text-input styles to checkboxes so Setup / Payments “Cash-only” control stays compact.
- **Settings → Email sample confirmation:** Under the reservation confirmation subject/body, **Send sample confirmation email** delivers a real layout preview with sample guest data and `{{placeholder}}` replacement (`POST /tenant/settings/test-reservation-confirmation-email`). Uses the form draft (save optional); subject is prefixed with `[TEST]`.

## [2.2.7] - 2026-12-03

### Fixed

- **QueuePool idle-in-transaction follow-up (#490):** Social publish no longer holds a Session across Meta HTTP after `expire_on_commit` refresh; request SMTP paths release the pool before await; workers skip ticks when the pool is nearly full; `/health` returns 503 when the pool is exhausted. Docs/tests updated.
- **Agent 001 stale ASGI escalate (#491):** Log lookback now uses the latest `time-of-last-review` stamp (not the first line) and rotates the 001 stamp file, so old `Exception in ASGI` lines (e.g. fixed #486 combine-open-orders) no longer re-open severe fingerprint issues.

## [2.2.6] - 2026-12-03

### Fixed

- **API login/health 503 from QueuePool exhaustion (#490):** Explicit SQLAlchemy pool settings (`DB_POOL_*` in `config.env`); request sessions always roll back/close; newsletter, feature-digest, owner-digest, social-publish workers, OTP middleware, and background reservation emails no longer hold a DB session across awaits or SMTP. Docs: `docs/0107-sqlalchemy-pool-idle-in-transaction.md`.

## [2.2.5] - 2026-12-01

### Fixed

- **Dashboard Urdu onboarding / Setup copy (#488):** Under locale Urdu, the staff home onboarding checklist and Settings Setup chrome no longer stay in English next to RTL dashboard text.

## [2.2.4] - 2026-12-01

### Fixed

- **Dashboard Need help? Urdu copy (#488):** Under locale Urdu, the help block and a few nearby dashboard strings no longer mix English fragments into RTL sentences.

## [2.2.3] - 2026-12-01

### Added

- **Platform support WhatsApp contacts:** Operators manage multiple named numbers (e.g. Yoel and Ralf) under `/platform/settings`. Staff dashboard **Need help?** shows a WhatsApp button per enabled contact. See `docs/0106-platform-support-whatsapp-contacts.md`.

## [2.2.2] - 2026-12-01

### Fixed

- **Combine table orders toast / 500:** `POST /tables/{id}/combine-open-orders` returned a plain dict under slowapi, so the merge could commit and still show **Could not combine table orders**. Now returns `JSONResponse`. Target pick prefers newest live tickets over old completed unpaid rows.

## [2.2.1] - 2026-12-01

### Added

- **Security & activity audit:** Owner/admin Reports section for failed/OK logins, staff create/delete/role changes, table join/unjoin, and cash/security settings (`tenant_activity_event`). Devops: `X-Request-ID` on API responses, access logs, and staff UI error reports (`POST /client-errors`). See `docs/0105-tenant-activity-audit.md`.

## [2.2.0] - 2026-12-01

Production catch-up release: everything verified on `development` since **2.1.207** (amvara9 was still on that build). This cut brings owners stronger daily ops, Spain fiscal TEST readiness, safer money controls, and a fresher staff client.

### Highlights

- **Spain fiscal TEST path (VeriFactu / Fiskaly SIGN ES):** Separate TEST vs LIVE credentials, fixed SIGN ES bearer parsing, Factura copy for middleware-accepted TEST invoices, and docs for managed Organization Units plus DPA/hosting notes. LIVE remisión stays locked until ops unlock.
- **Owner day-one and morning loop:** Onboarding checklist, optional daily sales digest, post-visit thank-you mail, and clearer Setup / Email settings.
- **Money and access controls:** Enforce staff 2FA, strict must-pay-to-close, owner-gated paid-order delete, configurable unmark-paid roles, reports-only accountant, and payment-method totals in Reports.
- **Floor / terrace surcharge:** Optional percent per floor, baked into server `order_due_cents` and shown on pay / pre-cuenta / fiscal when active.
- **Staff client:** Angular **22**, offline menu + shell cache (IndexedDB + SW), LiveKit reservation agent Settings + pilot UI, CSV import for tables and billing customers.
- **Hardening:** Pre-commit secret scan (blocks `config.env` / bak leaks), password-reset rate-limit fix, join-tables canvas flicker fix, delivery status i18n.

### Added

- **Floor / terrace surcharge (#482):** Optional per-floor `surcharge_percent` (0-100, default **off** / 0%). Included in server-authoritative `order_due_cents` for table orders on that floor; snapshotted at mark-paid. Configure on Tables tiles; shown on mark-paid / pre-cuenta / fiscal when > 0. See `docs/0104-floor-surcharge.md`.
- **Enforce staff 2FA (#481):** Settings → Security toggle `require_staff_otp` (default off). Owner/admin must enable their own authenticator first. Staff without OTP are sent to `/account/security` and blocked from other APIs until they enroll. See `docs/0101-enforce-staff-2fa.md`.
- **Order change audit log (#473):** Append-only tenant audit for mark paid, unmark paid, payment legs, soft-delete, and staff item cancel/remove/edit. Owner/admin APIs and UI on Orders and Reports. See `docs/0096-order-change-audit.md`.
- **LiveKit reservation agent pilot UI (#457):** Guest join page `/reservation-agent-pilot.html`, Puppeteer harness, and gated docs without Cloud credentials. See `docs/0093-livekit-reservation-agents.md`.
- **Pre-commit secret scan:** Blocks staging `config.env` / `.env` / `.secrets` / `config.env.bak*` and non-placeholder password/API-key assignments; matches env-style `KEY=value` only (not Python `Field(...)`). See `docs/0102-pre-commit-secret-scan.md`.
- **Fiscal / Wallet / TSE Settings readiness (#468):** Non-secret live unlock and credentials-ready flags in Settings; ops unlock runbook (VeriFactu → Wallet → TSE). Secrets stay ops-only. See `docs/0074`.
- **Migration tables + billing customers CSV (#467):** CLI + staff Tables/Customers **Import CSV** (preview → confirm); match setting for billing customers. See `docs/0062`.
- **Strict must-pay-to-close (#465):** Optional Settings → Payments toggle (default **off**). Blocks close / soft-delete / complete while unpaid (delivery opt-in); owner/admin password override with audit. See `docs/0097-strict-must-pay-to-close.md`.
- **Reservation voice/chat agent Settings (#466):** Tenant master / chat / voice toggles; public mint needs LiveKit + allowlist + tenant on. See `docs/0093-livekit-reservation-agents.md`.
- **Daily owner digest email (#464):** Optional morning email of yesterday's paid sales, channel mix, unpaid/deferred-card, low-stock. See `docs/0095-daily-owner-digest.md`.
- **Soft-delete paid orders owner-only (#472)** and **restrict unmark-paid (#471):** Defaults keep money corrections with owner/admin; Settings → Access rights configures roles.
- **Reports payment method totals (#470):** Cash vs card (and other methods) from payment legs in reports and Excel/CSV.
- **Reports-only accountant role (#474):** `accountant` with `report:read` only; login lands on `/reports`.
- **Pre-cuenta print disclaimer (#475):** «Documento no válido como factura» for non-fiscal guest bills (`auto` / `on` / `off`; `auto` defaults on for ES).
- **Post-visit thank-you email (#462):** Optional mail after reservation finish with feedback link and Google review CTA.
- **Owner onboarding checklist (#463):** Staff home + Settings → Setup for SMTP, products, payment path, and optional public/review items. See `docs/0103-owner-onboarding-checklist.md`.
- **Owner help chat options:** Docs for safe help-chat paths without wiring IDE agents to tenants (`docs/0100-owner-help-chat-options.md`).

### Changed

- **Angular 22 upgrade (#459):** Front on Angular / CLI / build **22.3.0**, TypeScript **6.0.3**; exact pins via `npm ci --ignore-scripts`.
- **Offline menu cache + shell SW (#461):** IndexedDB `pos_offline_v1` + network-first `/sw-offline-cache.js` for app shell (never `/api/`). Cash + deferred-card only; no offline fiscal. See `docs/0063-offline-capable-client.md`.
- **Offline card / fiscal policy (#458):** True offline card capture and offline fiscal numbering stay rejected.
- **VeriFactu / Fiskaly SIGN ES:** Separate TEST vs LIVE env vars; nested bearer token parse; Factura TEST accepted copy; managed Unit + signer `{}` docs; EU hosting / DPA notes; TEST remisión proven for tenant 1 locally. LIVE still gated. See `docs/0065`, `docs/0074`.
- **SMTP primary + fallback:** km0digital primary with optional Gmail `SMTP_FALLBACK_*`. Prefer `.env` → `config.env` symlink. See `docs/0098-smtp-fallback-and-env.md`.
- **Public marketing logo (#460):** Real Satisfecho four-square mark on landing surfaces.
- **Public pricing + tax:** Hosted plan / paywall show net + clear **+ tax** / **+ IVA**.
- **Platform operator password:** Changing `PLATFORM_OPERATOR_PASSWORD` needs `ensure_platform_operator` (DB hash); login rate limit noted (`docs/0059`).
- **Agent loop reliability:** CHANGELOG park/union on sync (#476), autoshelve for runaway dirty trees, severe ASGI log escalate to GitHub (#477), amvara3 shared-dev docs.

### Fixed

- **Join tables layout flicker (#480):** Fixed-height join/overlap hint strip; hidden while dragging so the canvas no longer jumps under the pointer.
- **Orders out-for-delivery label (#479):** Translated status in all shipped locales (no raw i18n key).
- **Password reset confirm 500:** SlowAPI `response: Response` on `/password-reset/confirm` so rate limiting no longer breaks valid reset links.
- **Agent git-sync CHANGELOG loop (#476):** Park/union Unreleased so agent-host WIP no longer blocks every cycle on `CHANGELOG.md` alone.

## [2.1.210] - 2026-11-30

### Added

- **Enforce staff 2FA (#481):** Settings → Security toggle `require_staff_otp` (default off). Owner/admin must enable their own authenticator first. Staff without OTP are sent to `/account/security` and blocked from other APIs until they enroll. Disable is blocked while enforced; password reset replaces the secret. See `docs/0101-enforce-staff-2fa.md`.

## [2.1.209] - 2026-11-30

### Added

- **Order change audit log (#473):** Append-only tenant audit for mark paid, unmark paid, payment legs, soft-delete, and staff item cancel/remove/edit. Owner/admin APIs and UI on Orders (per order) and Reports (date filter). See `docs/0096-order-change-audit.md`.

### Changed

- **Reports screenshots (#470):** Refreshed `docs/screenshots/reports.png` and added `reports-payment-method.png` (cash / TPV overview) in `docs/0016-reports.md`.

## [2.1.208] - 2026-11-27

### Added

- **LiveKit reservation agent pilot UI (#457):** Human-testable guest join page at `/reservation-agent-pilot.html` (session mint + LiveKit CDN client), Puppeteer harness `npm run test:reservation-agent-pilot`, and step-by-step docs including gated checks without Cloud credentials. See `docs/0093-livekit-reservation-agents.md`.

## [2.1.207] - 2026-11-27

### Fixed

- **Platform feature digest migration:** Seed `platform_mail_settings.updated_at` so deploy no longer fails NotNullViolation on amvara9.

## [2.1.206] - 2026-11-27

### Fixed

- **Platform tenant website links:** Bare website values without `https://` (e.g. `SATISFECHO.DE/PUBLIC-MENU/141`) no longer resolve as relative paths under `/platform/tenants/…`. Public menu operator links always use `/public-menu/{id}`.

## [2.1.205] - 2026-11-26

### Added

- **Platform monthly feature digest (#453):** Operators compose and queue a monthly email to verified subscribed owners from `/platform/feature-digest` (SMTP/locale settings, audience count, public unsubscribe). Owner signup verification mail notes the subscription. See `docs/0093-platform-feature-digest.md`.

## [2.1.204] - 2026-11-26

### Added

- **Price display mode (#455):** Settings → Taxes can show guest menu unit prices as tax-inclusive (default) or tax-exclusive. Staff order totals, receipts, and courier amounts follow server `order_due_cents` so payable figures match the payment modal (including delivery fees). See `docs/0094-price-display-mode.md`.
- **LiveKit reservation agents (#456):** Optional voice/chat pilot that books and cancels via existing public reservation APIs. Off until `LIVEKIT_*` and a tenant allowlist are set; optional worker under `back/livekit_reservation_agent/` (separate deps). See `docs/0093-livekit-reservation-agents.md`.

### Changed

- **Agent prefer config over parking:** Feature coder **010** must not park FEATs for multi-option product choices; ship a setting with a sensible default. Park only for hard gates (secrets, irreversible ops, legal, paid third-party, or issue says wait).
- **Agent waiting-human filters:** Preflight and stale-reject scripts treat `Agent NNN:` and "Restored missing feature task" issue comments as agent noise, so restore/recheck traffic does not unblock parked FEATs (#453).

## [2.1.203] - 2026-11-25

### Fixed

- **Platform AG Grid quick filter:** Register `QuickFilterModule` so tenant search works without AG Grid error #200.

## [2.1.202] - 2026-11-25

### Added

- **Platform tenants AG Grid:** Operator tenants list uses AG Grid with sort, filters, quick search, and pagination (default 500 rows). Usage chart adds **1 year** and **3 years** (monthly buckets) beside 7 / 30 / 90 days.

## [2.1.201] - 2026-11-25

### Added

- **Ready-made products skip kitchen (#454):** Products can be marked ready-made so order lines start as ready, stay off kitchen/bar displays, and are omitted from kitchen print tickets (receipts unchanged).

### Fixed

- **Demo data reset:** Tenant 1 daily reset now deletes split-payment lines (`order_payment_item` / `order_payment`) before order items, so the FK no longer blocks the cron.

## [2.1.200] - 2026-11-25

### Added

- **Platform top active clients:** Operator overview shows Top 10 tenants by staff logins for the selected 7 / 30 / 90 day window, with clearer sortable tenants table (default: client logins desc). Weekly feature-digest email stays a product proposal ([#453](https://github.com/satisfecho/pos/issues/453)).

## [2.1.199] - 2026-11-25

### Added

- **Platform usage period selector:** Operator overview usage chart supports 7 / 30 / 90 day windows (`/platform/metrics?usage_days=` and `/platform/usage?days=`).

## [2.1.198] - 2026-11-25

### Added

- **Kitchen expected prep times (#450):** Owners can set category and product expected prep minutes, choose absolute or percent-of-expected SLA bands, and how multi-item tickets aggregate (max line default). Kitchen badges use those clocks with fallback to the existing 5/10/15 thresholds.
- **Login CAPTCHA after failed attempts (#452):** Self-hosted SVG challenge on staff, provider, courier, and platform login after N failed attempts per IP (default 3); env knobs, docs, pytest, and smoke coverage.

## [2.1.197] - 2026-11-25

### Added

- **Platform usage chart:** Operator overview shows daily logins and tenant sign-ups for the last 30 days (`usage_last_30_days` on `/platform/metrics`).

### Changed

- **Platform tenants table:** Sortable columns, search filter, and a compact layout (merged owner activity, shorter dates, links under the name) to reduce horizontal scrolling.

## [2.1.196] - 2026-11-25

### Added

- **Kitchen SLA badges and placed clock (#450):** Kitchen/bar tickets show Placed HH:MM, a Fresh / At risk / Overdue badge from timer thresholds, and an urgent toggle; i18n, unit, and Puppeteer coverage updated. Category expected-prep config remains open.
- **Order customization price deltas (#451):** Choice options may carry `price_delta_cents` (staff: `Label|1.00` lines). Public menu shows priced modifiers; cart and menu order lines use `base + sum(deltas)` (floored at 0) before promos; kitchen/invoice summary includes signed deltas. Backward compatible with plain string options.

## [2.1.195] - 2026-11-25

### Added

- **Careers email confirmation (#448):** Public apply requires a six-digit email code before any application or CV is stored (`request-code` / `confirm-code` / submit with `submit_token`); short-lived challenge table, rate limits, i18n, docs, and API/smoke coverage.

### Changed

- **Repo cleanup (#449):** Removed unused empty root `Contact` file (no product or docs references).

## [2.1.194] - 2026-11-24

### Added

- **Careers / Trabaja con nosotros (#447):** Public apply page with optional CV upload, Fernet-encrypted PII and CV files at rest, configurable retention (default 180 days), and an owner-only staff inbox with status, CV download, and notify-all email when a role opens.
- **Agent git-sync stuck alert:** `git-sync-development.sh` discards stamp-only dirt before pull and writes `tmp/agent-git-sync-blocked.txt` on unmerged conflicts; the 5-minute watchdog escalates with a GitHub issue (`agent-loop-blocker: git-sync`) so a live loop pid cannot hide a blocked FEAT intake again.
- **Stale waiting FEAT → REJECTED:** After 30 days with no human reply on a parked waiting-for-human FEAT, the loop archives `REJECTED-…` under `agents2/tasks/done/` and closes the linked issue as not planned (`scripts/agent-feat-stale-waiting-reject.sh`).

## [2.1.193] - 2026-11-13

### Changed

- **Main contact via GitHub Discussions (#446):** About, Pricing, landing footer, and provider login/register contact CTAs now open public GitHub Discussions instead of mailto; i18n and landing Puppeteer expectations updated.

### Fixed

- **Kebab Factory menu images:** Removed hardcoded `menu-recortes` image paths from the marketing carta fallback so nginx no longer 404s on missing dish PNGs; photos still load when the POS public menu supplies them.

## [2.1.192] - 2026-11-12

### Changed

- **Public landing hero (#445):** Replaced the CSS/SVG phone mock with a restaurant POS terminal photograph (`hero-pos-restaurant.jpg`), including alt text in all locales and responsive layout (tilt on desktop, stacked on mobile).

## [2.1.191] - 2026-11-12

### Changed

- **Docs screenshots (#444):** Moved automatic and manual capture steps into `docs/screenshots/how-to-capture-screenshots-automatically.md`; left the inventory README as a visual index with a link to the how-to; updated docs index and promo-videos cross-links.

## [2.1.190] - 2026-11-10

### Added

- **Split bill + join tables as Features (#443):** Public marketing pages `/features/split-bill` and `/features/join-tables`.
- **Guest-session split payments (#443):** Staff can pay unallocated lines by guest browser session; reconciliation returns `guest_sessions[]`.
- **Stripe multi-intent partial pay (#443):** Guest create-payment-intent accepts amount / lines / session; confirm records a payment leg and settles only when remaining is zero. Menu **Pay my items** uses a session-scoped intent.
- **Per-payer Factura prep (#443):** After full settlement, staff can issue a fiscal alta per payment leg (`order_payment_id`); mutually exclusive with the classic order-level Factura. Still VeriFactu preparation, not production AEAT filing.

### Changed

- **Docs (#443):** Updated split-bill and VeriFactu docs plus the roadmap row for split/join.

## [2.1.189] - 2026-11-10

### Changed

- **Docs screenshots (#441):** Removed staff `dashboard.png` from the repo and README collage (kitchen + menu only); capture script no longer regenerates it. Archived the verified agents2 task after PASS checks (file absence, docs refs, collage, capture script, landing smoke).

### Fixed

- **Owner signup resend (#442):** Resending the signup verification code no longer 500s when rate limiting is on (`JSONResponse` so SlowAPI can set headers). Regression test covers SlowAPI-enabled load; docs note the response shape.

## [2.1.188] - 2026-11-10

### Added

- **Agent loop (001):** Preflight also watches repository **security advisories** (`triage` / `draft` / `published`). Untracked GHSA ids wake **001**, which opens a tracking issue (`security-advisory: GHSA-…`) and queues **`FEAT-`**. Docs: `docs/agent-loop.md`, `agents2/001-gh-reviewer.md`.
- **Agent loop (009):** After a verified **`CLOSED-#N`** task, promote auto-forces **`development` → `master`** when pending commits reference issue **#N** labeled **`security`** or **`production-urgent`** (no 24h wait). Disable with **`AGENT_PROMOTE_SECURITY_FORCE=0`**.

### Changed

- **Pay with crypto (#439):** Archived the verified agents2 task after PASS retest (Settings toggle plus menu/delivery Pay with crypto confirmed on the rebuilt front).

### Fixed

- **Guest order quantity (#440):** Reject zero and negative line quantities on guest/staff create and merge so payable totals cannot be shrunk; payment intents keep using server-side quantities. Docs: `docs/SECURITY-REVIEW.md`.

## [2.1.187] - 2026-11-10

### Added

- **Guest Pay with crypto / stablecoins via Stripe (#439):** Tenant Settings toggle; public menu and Satisfecho Delivery offer Stripe Crypto (`method=crypto` PaymentIntent); confirm marks `payment_method=crypto`. Docs: `docs/0080-stripe-crypto-stablecoin-payments.md`.
- **Agent loop watchdog (reboot-safe):** systemd unit **`pos-cursor-loop.service`** (`Restart=always`, enable on boot) via **`scripts/install-pos-cursor-loop-systemd.sh`**, plus a 5-minute cron **`scripts/watchdog-pos-cursor-loop.sh`** that restarts the loop if it stops. Docs: `docs/agent-loop.md`.
- **Marketing landings:** Published tenant sites for Bar Jupiter, Kebab Express, and Kebab Factory under `front/sites/`.

### Changed

- **Agent host gh auth / queue (#438, #439):** Restored working `gh` keyring auth on the agent host, documented the Agent host refresh path in `docs/agent-loop.md` and `config.env.example`, and cleared waiting notices after human replies (prod access restored; crypto MVP decisions recorded).
- **README Star History (#437):** Added a short note on why stars help the project keep moving, plus a single CTA to open GitHub issues; chart image/link unchanged.
- **Docs (#436):** Removed typographic em/en dashes from live Markdown and Cursor rules; ASCII hyphen only. Standing rule: `.cursor/rules/markdown-no-long-dashes.mdc` (archived `agents2/tasks/done/` left as historical).
- **ROADMAP / docs index:** Shipped surface now runs through **2026-10-22** (customer-facing counter display, newsletter, VeriFactu staff anulación / multi-rate IVA). `docs/README.md` indexes **0078**, **0079**, and **0080**; `docs/0032` notes newsletter MVP vs open #54 automation. Archived the verified agents2 docs task after PASS checks (Shipped date, theme coverage, CHANGELOG/CLOSED evidence).
- **Marketing sites:** Refreshed Material Symbols font URLs on existing landings; Rico Kebab hero asset and bundle hash update.

### Fixed

- **Delete floor 500 (#438):** Unlink tables (`floor_id=null`) before deleting a floor; repair `table_floor_id_fkey` to `ON DELETE SET NULL` so Postgres matches the API docs.

## [2.1.186] - 2026-10-22

### Added

- **Newsletter sending (#435):** Settings → Newsletter lets owners/admins compose HTML email, queue sends to billing customers and/or reservation emails (~30/min via tenant SMTP), with open/click tracking and consent confirmation. Docs: `docs/0079-newsletter.md`.
- **Customer-facing counter display (#434):** Public `/display/{table_token}` shows a live order summary (items, discounts, totals), payment option labels, and optional invoice email capture. Staff open it from Orders; docs in `docs/0078-customer-facing-display.md`.
- **Upstream monitor (#432):** The agent loop now checks public activity on URY, FloCafe, NodeDR OrderRestro, and TastyIgniter about once a week. When something looks worth adapting, it can open at most one Satisfecho issue per project. The first scan only records a baseline and files nothing.

### Changed

- **Front Node images (#433):** Dev and prod front Dockerfiles both use `node:22.23.4-alpine` (prod builder was `node:20-alpine`). Host prerequisite docs now say Node.js 22+.

## [2.1.185] - 2026-10-14

### Added

- **VeriFactu staff anulación UI (#431):** Orders Factura and Edit order show cancel (anulación) when an active fiscal alta exists; wired to existing cancel API with success/error toasts.
- **Fiskaly SIGN ES multi-rate IVA (#431):** Fiscal `request_payload.line_items` from order tax snapshots; middleware adapter maps per-line VAT rates (fallback single 21% only when lines missing).

### Changed

- **Docs (#431):** `docs/0018` / `docs/0065` mark anulación UI and payload fidelity as shipped; remaining gaps are ops/legal.

## [2.1.184] - 2026-10-14

### Added

- **VeriFactu status / gap audit (#431):** Documented ships-today vs remaining gaps for live AEAT remisión in `docs/0065` (ops credentials, unlock, anulación UI, multi-rate IVA); cross-links in `docs/0018` and ROADMAP.
- **Fiscal cancel API client (#431):** Angular `cancelOrderFiscalInvoice` plus richer `FiscalInvoicePublic` fields for anulación / hash / submission status.

### Fixed

- **Delete order fiscal 409 toast (#431):** When a fiscally issued order cannot be deleted, the staff toast shows the server immutability `detail` instead of a generic failure message.

## [2.1.183] - 2026-10-10

### Fixed

- Menu ordering photos (`/menu/…`): use `object-fit: contain` on grid, featured, and detail images so offer posters are not cropped; remove hover image zoom (#429).

## [2.1.182] - 2026-10-09

### Fixed

- **Guest confirm-payment 500 (#427):** After Stripe succeeds, `confirm-payment` no longer crashes when PaymentIntent metadata is a stripe-python `StripeObject` (no `.get`). Order matching still returns a controlled 400 on mismatch.

## [2.1.181] - 2026-10-08

### Fixed

- **Guest Stripe checkout 500 (#425):** `create-payment-intent` and `confirm-payment` return `JSONResponse` so SlowAPI can attach rate-limit headers after Stripe succeeds (bare `dict` returns caused HTTP 500).

## [2.1.180] - 2026-10-05

### Fixed

- **Deploy CORS rewrite (#424):** `deploy-amvara9.sh` replaces empty or `*` `CORS_ORIGINS` in server `config.env` with `https://satisfecho.de,https://www.satisfecho.de` (override via `PRODUCTION_CORS_ORIGINS`) so production migrate/boot succeeds after `PRODUCTION=true` rejects wildcards.

### Added

- **Marketing / Kebab Factory:** Registered **satisfecho.de/kebab-factory/es/** - manifest entry for **`092_kebabfactory`** (slug **`kebab-factory`**; artifact **`kebab-factory-satisfecho-deploy`**; **`deploySubpath`** **`es`**).

## [2.1.179] - 2026-10-05

### Changed

- **Production CORS allowlist (#421):** Example and compose defaults use local HAProxy origins (4202/4200) instead of `*`. When `PRODUCTION=true`, the backend refuses to start if `CORS_ORIGINS` is empty or contains `*`. Dev/`./run.sh` may still use `*` for LAN testing.

## [2.1.178] - 2026-10-05

### Changed

- **Reject placeholder secrets in production (#423):** When `PRODUCTION=true`, the backend refuses to start if `SECRET_KEY` or `REFRESH_SECRET_KEY` still starts with `CHANGE_THIS`. Local/dev may keep placeholders; `deploy-amvara9.sh` generates real keys on virgin deploy.
- **Production API docs off (#422):** When `PRODUCTION=true`, Swagger/ReDoc/OpenAPI (`/docs`, `/redoc`, `/openapi.json`) are not mounted (404). Dev keeps `/api/docs` for local smoke. Opt-in remount: `ENABLE_API_DOCS=true`.
- **Production `PRODUCTION=true` (#420):** `docker-compose.prod.yml` sets `PRODUCTION=true` on the **back** service so Secure auth cookies and production rate limits apply on amvara9 without requiring `PRODUCTION` in `config.env`. Dev overlay unchanged (`is_production=False`).

## [2.1.177] - 2026-10-05

### Fixed

- **Tenant logo SVG (#419):** SVG logos are sanitized on upload (script / event handlers / unsafe URLs rejected). Logo and related `/uploads` responses send `X-Content-Type-Options: nosniff`; SVG responses also use `Content-Disposition: attachment` and a restrictive CSP.

## [2.1.176] - 2026-10-04

### Added

- **README Getting Started:** The section now points readers to the hosted demo at satisfecho.de and says tenant data can be exported and imported on a self-hosted stack.
- **Public menu URL slug (#413):** `/public-menu/{slug}` uses a unique **name-city** `public_slug` (plus optional `city` in Settings). Numeric `/public-menu/{id}` still works and redirects to the slug when set. Landing QR, guest nav, delivery, loyalty CTAs, and platform shortcuts prefer the slug.
- **Agent loop vs untrusted GitHub input:** `docs/0077-agent-untrusted-github-input.md` states the rule only. It does not list hosts, paths, keys, or commands.
- **Public menu contact footer (#412):** `/public-menu/{tenantId}` shows restaurant phone, WhatsApp, email, address, and maps links above the existing back/legal footer (same tenant fields as `/book`).
- **Loyalty public Menu / Book / Delivery CTAs (#374):** `/loyalty/card/:token` uses the sticky guest header; card and join-success show body CTAs to `/public-menu`, `/book`, and `/delivery` for that tenant.

### Changed

- **Kitchen display doc:** `docs/0015-kitchen-display.md` explains that a restaurant can run as many prep displays as it needs. Each product goes to one station, so that display shows only the lines it must prepare (for example starters or cocktails).
- **README (#418):** Each topic is stated once. Payments, reservations, languages, deploy settings, and URLs are not repeated. Detail stays in `docs/`.
- **Agent instructions:** `AGENTS.md` no longer names the git key file, production host access, or demo passwords. Those values stay in local env files. Archived agent task notes no longer include the production address, host alias, deploy path, or SSH port.
- **Settings RAL5002 preset clarity (#367):** Public background colour preset is labelled **Apply RAL5002 (#1E22AA)** with hint/title that it is optional and does not lock the field; colour picker and hex stay in sync while typing.
- **Settings → Loyalty club docs link (#394):** Loyalty club tab links to the runbook on GitHub (`docs/0066-club-loyalty.md`). Smoke: `npm run test:settings-loyalty-docs --prefix front`.
- **Sidebar Log Out as icon (#383):** Staff sidebar Log Out is a compact icon left of `POS` (not a full-width footer button). Logout still goes to staff `/login`. Smoke: `npm run test:sidebar-logout --prefix front`.
- **Sidebar language as flat icon (#384):** Staff sidebar language control is a compact globe+code icon to the right of `POS` (not a full select in the footer). Other pages keep the select picker.

### Fixed

- **Demo tenant 1 waitlist and Satisfecho Delivery samples:** Local reset re-seeds waiting-list and Delivery orders. `seed_demo_orders` now adds Delivery samples when table orders already exist so staff Delivery / courier Mine are not empty. Daily amvara9 reset is already documented in `docs/0001-ci-cd-amvara9.md`.
- **Open menu icon on staff orders (#416):** The Open menu button on the internal order view uses a complete box-and-arrow icon. Click still opens the table menu when `table_id` and `table_token` are set.
- **Public guest nav contrast on light wash (#411):** Sticky `app-public-guest-header` picks dark or white ink from tenant `public_background_color` (`pickContrastingForeground`) so light washes no longer leave white-on-lime unreadable labels. Design rule `.cursor/rules/ui-contrast.mdc`; tester must fail unreadable contrast.
- **Book a table hero pill scrolls to form (#364):** On `/book/:tenantId`, the hero **"Book a table"** pill is a button that smooth-scrolls to the booking form (clears sticky guest header). Smoke: `npm run test:public-guest-header --prefix front`.
- **Platform operator role i18n (#409):** Add `USERS.ROLES.PLATFORM_OPERATOR` to all `front/public/i18n/*.json` locales so sidebar/users/working-plan show a translated label instead of the raw key.
- **Public button contrast on branded page wash (#408):** Secondary and calendar-nav controls use `--color-subtle` (not `--color-bg`) so a dark tenant page background no longer makes black-on-blue map/calendar buttons; primary CTAs keep white `--color-on-primary` text.
- **Overbooking 0025 pytest without demo seed (#407):** `tests/test_overbooking_0025.py` creates its own tenant and 10 tables (5×4 + 5×2 = 30 seats) and no longer needs `seed_demo_tables` / tenant 1.
- **SQLite tenant tip presets for pytest (#406):** `Tenant.tip_preset_percents` (and sibling tenant JSON fields) use dialect-aware JSON so SQLite unit tests can `create_all`; PostgreSQL still stores JSONB. No migration change.
- **Book Party size label once (#368):** Public `/book` (and staff reservation modal) no longer repeats **Party size** in the week-grid summary; the form field label is the single visible name.
- **SMTP From name defaults to Business Name (#366):** Empty Settings → Email **From name** uses the tenant Business Name at send time; the field shows Business Name as a placeholder and does not overwrite a saved value.
- **Book Time slot alignment (#369):** Public `/book` week summary keeps Time slot left-aligned under Date (no right-side float on wide viewports).
- **Public menu Back to home (#386):** `/public-menu/:tenantId` (and delivery) **Back to home** goes to `/book/:tenantId` instead of marketing `/`.
- **Sidebar mobile brand link (#390):** Close the broken mobile header `<a>` so the Angular template compiles again (desktop POS → dashboard link was already correct).

### Removed

- **Unused agent prompt copy (#417):** Removed the old `zz_cursor-agents-do-not-use/` tree (old prompts and archived task copies). The live loop stays in `agents2/`.

## [2.1.175] - 2026-09-18

### Added

- **Public booking URL slug (#415):** Guest booking prefers `/{public_slug}/book` (same name-city slug as the public menu). Numeric `/book/{id}` still works and redirects to the slug form when set. Guest nav, menu/delivery/waitlist/loyalty CTAs, and platform shortcuts prefer the slug path. Smoke: `npm run test:public-book-slug --prefix front`.

## [2.1.174] - 2026-09-14

### Added

- **Delete Loyalty Club members (#362):** Settings → Loyalty club has a Delete action per member (confirm). `DELETE /loyalty/memberships/{id}` requires `loyalty:write`; hard delete cascades ledger/devices and unlinks orders.

## [2.1.173] - 2026-09-14

### Added

- **Booking service labels on opening hours (#404):** Settings → Opening hours accepts optional service names (`serviceLabel`, or `morningLabel` / `eveningLabel` with a break). Public `/book` and staff reservations show those names instead of fixed “Lunch and dinner” when set; empty keeps the previous defaults.

## [2.1.172] - 2026-09-14

### Added

- **Loyalty recover lost card (#372):** Public `/loyalty/{tenantId}` has **Already a member?** (email/phone → card link via `POST …/loyalty/recover`). Join/recover always show the balance card link. Staff Settings → Loyalty club: member search + copy card link. Smoke: `npm run test:loyalty-recover --prefix front`.

## [2.1.171] - 2026-09-14

### Added

- **Public primary button colour (#370):** Settings → Business profile can set a **primary button colour** for public pages. Empty uses blue (`#2563EB`). Waiting-list link on `/book` is muted (not the same strong colour as Book table). See `docs/0028-tenant-public-branding.md`.

## [2.1.170] - 2026-09-14

### Fixed

- **Public menu currency symbol (#387):** `/public-menu/:tenantId` and delivery menu prices use the same Intl currency formatting as Products (tenant ISO code → symbol, e.g. `€9.50` / `£9.50`), via shared `formatMoneyCents`.

## [2.1.169] - 2026-09-14

### Added

- **Sidebar POS → dashboard (#390):** The staff sidebar (and mobile header) **POS** brand is a link to `/dashboard`. Version control still opens the changelog. Smoke: `npm run test:sidebar-brand-home --prefix front`.

## [2.1.168] - 2026-09-14

### Changed

- **Settings default tax placement (#371):** **Default tax (IVA)** moves from Contact Information to **Settings → Taxes**, with its own Save control.

### Fixed

- **Default tax (IVA) save (#371):** `PUT /tenant/settings` now clears `default_tax_id` when the client sends `null` (previously ignored). Changing the default rate and saving persists across reload.

## [2.1.167] - 2026-09-14

### Added

- **2FA recovery codes (#400):** Settings → Security shows one-time recovery codes after enabling OTP (copy/download + confirm saved). Login accepts a 6-digit TOTP or an unused recovery code (`XXXX-XXXX`); used codes cannot be reused. Regenerate with account password. Backend: `user_otp_recovery_code` (hashed). Smoke: `npm run test:otp-recovery-codes --prefix front`.

## [2.1.166] - 2026-09-14

### Changed

- **Settings Payment / Delivery regroup (#396):** Payment Settings keeps currency, gateways, fiscal, and tips. **Delivery** is its own nav section (Satisfecho Delivery + marketplace integrations). **Location Verification** moves under Business Profile. Legacy `?section=delivery-integrations` opens Delivery. Smoke: `npm run test:settings-vertical-nav --prefix front`.

## [2.1.165] - 2026-09-14

### Changed

- **Settings vertical menu (#395):** `/settings` replaces the horizontal scrolling tab strip with a vertical section menu (sidebar from 900px up; stacked scrollable list on narrow viewports). Section deep links use `?section=` for all settings areas (including Security). Smoke: `npm run test:settings-vertical-nav --prefix front`.

## [2.1.164] - 2026-09-14

### Added

- **Sidebar version opens changelog (#399):** The version string under **POS** in the staff sidebar is a button. It opens the same changelog modal as Dashboard **What's new**. Smoke: `npm run test:changelog --prefix front`.

- **Settings → Printing docs link (#397):** Hardware printing tab links to the runbook on GitHub (`docs/0070-hardware-printing.md`). Smoke: `npm run test:settings-printing-docs --prefix front`.

### Changed

- **Disable 2FA with password while logged in (#401):** Settings → Security no longer requires an authenticator code to turn off OTP. Re-enter the account password instead (session still required). Smoke: `npm run test:settings-otp-disable-password --prefix front`.

- **Settings fiscal sections by country (#392):** Payments shows VeriFactu prep only for Country ISO `ES` (or when `fiscal_mode` is already on) and German TSE / KassenSichV prep only for `DE` (or when `tse_mode` is already on). Currency alone does not gate these blocks.

### Fixed

- **Staff sidebar Logout (#402):** After logout, the sidebar sends staff to `/login` instead of `/` (embedded Satisfecho marketing landing). Provider / courier / platform / customer logout destinations unchanged.

- **Public loyalty Wallet copy (#393):** Guests on `/loyalty/{tenantId}` no longer see operator PassKit / Google issuer setup text. Add-to-Wallet and “Save this card link” show only when Wallet issuance is available; staff Settings still show wallet status detail.

## [2.1.163] - 2026-09-14

### Added

- **Catalog & Inventory hub (#391):** Sidebar **Catalog & Inventory** opens a `/dashboard`-style hub at `/catalog-inventory` with tiles for products, provider catalog, and inventory destinations. Chevron still expands the nested menu; child deep links unchanged.

## [2.1.162] - 2026-09-14

### Added

- **Public sticky guest header (#376, #364):** Tenant-scoped public pages (`/book`, `/public-menu`, `/waitlist`, `/delivery`, `/loyalty`, `/feedback`, reservation view) show a compact sticky bar with branding and links while the guest scrolls.

### Fixed

- **Bare `/loyalty` landing (#373):** `/loyalty` and `/loyalty/` show a short “need a restaurant link” page instead of falling through to the Satisfecho marketing landing. Join `/loyalty/{tenantId}` and card `/loyalty/card/{token}` unchanged.
- **2FA secret Copy (#377):** Settings → Security Copy uses Clipboard API with an `execCommand` fallback and shows Copied / error feedback (helps LibreWolf and other strict browsers).
- **Delivery floating CTA overlap (#360):** Fixed bottom total + CTA shows on the delivery **menu** step only. Cart and address keep inline actions so the bar no longer covers cart lines or Continue buttons.

## [2.1.161] - 2026-09-14

### Added

- **Floating order total + CTA (#360):** Satisfecho Delivery shows a fixed bottom bar (item count, total, next-step button) on menu, cart, and address. QR menu cart bar shows total plus a **Checkout** button that opens the order sheet.
- **Marketing / Kebab Express:** Registered **satisfecho.de/kebab-express/es/** - manifest entry for **`092_kebabexpress`** (slug **`kebab-express`** matches SPA **`baseHref`**; artifact **`kebab-express-satisfecho-deploy`**; **`deploySubpath`** **`es`**).

## [2.1.160] - 2026-08-26

### Changed

- **Public pricing page (#358):** Added **QR Menu - free forever** as its own tier before paid plans, a hero callout, and optional **professional support** at **€50/h + tax** with a contact link.

## [2.1.159] - 2026-08-26

### Added

- **Product image deploy repair:** `sync_product_images` and `check_product_image_health` seeds repair stale `Product.image_filename` after catalog import; deploy runs them after linking demo products to catalog.

### Fixed

- **`/products` vs public menu:** `GET /products` no longer overwrites custom tenant upload paths when the file exists on disk; stale `providers/...` refs are repaired from the linked catalog.

## [2.1.158] - 2026-08-26

### Added

- **Customer stock alerts (#356):** QR menu and Satisfecho Delivery show **Only X left** when a product’s sellable stock is at or below its alert level. From discussion #21.
- **Tenant ID in staff header (#357):** The staff sidebar shows the logged-in tenant number after the version and commit hash (compact tooltip “Tenant ID”).

### Changed

- **Products form:** Default stock alert level for new products is **5** (was 0).

### Fixed

- **`/products` thumbnails vs public menu:** `GET /products` repairs stale `Product.image_filename` values when the file is missing on disk, using the linked `TenantProduct` / provider catalog image (same source as `/public-menu/{id}`).

## [2.1.157] - 2026-08-26

### Added

- **Product stock alerts (#356):** On `/products`, each product can enable a sellable-unit stock alert (`stock_qty` / `stock_alert_level`). Low stock shows a badge in the products list. From discussion #21.

## [2.1.156] - 2026-08-26

### Added

- **Platform owner/staff login counts (#315):** `/platform` All tenants table shows each owner's login count and last login; tenant detail staff table shows the same per user (from `login_event`).

## [2.1.155] - 2026-08-24

### Added

- **User manual translations (#354):** Full manual body HTML for de, fr, ca, bg, hi, ur, and zh-CN. `/manual-usuario` loads each locale’s content file; missing files fall back to English.
- **README starter paths (#355):** New “Start with one feature” section for newcomers who want only a QR menu or only online reservations - minimal setup steps, links to docs, and note that self-host has no license fee.

## [2.1.154] - 2026-08-24

### Added

- **User manual language switch (#353):** Public `/manual-usuario` is now an Angular page with the marketing language picker and shared footer. Spanish and English manual bodies load from `content/es.html` and `content/en.html`; other UI locales use English until more translations exist. Footer and About links use the SPA route.

## [2.1.153] - 2026-08-23

### Fixed

- **QR menu order history (#350):** Public `/menu/{table_token}` order history no longer lists every guest’s paid orders at the same table. `GET /menu/{table_token}/order-history` requires `session_id` and scopes results to that browser session or, when logged in, the end-user customer at the tenant. Table orders set `Order.customer_id` when the customer cookie is present. Staff back-office table views are unchanged.

## [2.1.152] - 2026-08-23

### Added

- **User manual on marketing site (#352):** Published the Spanish user manual at `/manual-usuario/` (static assets from `docs/manual-usuario/`). **User manual** links on the shared marketing footer, `/about`, and `/features`.

### Changed

- **Agent loop (FEAT waiting for human):** Feature coder step skips parked **FEAT** tasks after one waiting GitHub comment until a human replies on the linked issue (`scripts/agent-feat-waiting-human-preflight.sh`).

## [2.1.151] - 2026-08-20

### Added

- **Shared table cart for dine-in QR (#349):** Guests on the same activated table QR now share a live draft cart before Place Order (Redis + WebSocket). Each device keeps its own session for attribution; Place Order still sends only that device’s lines. Take Away stays local-only. Docs 0008/0009 updated.

## [2.1.150] - 2026-08-20

### Fixed

- **Feature page translations (#348):** Replaced English placeholders on `/features` and `/features/{slug}` with real copy in de, es, fr, ca, zh-CN, hi, ur, and bg (`FEATURES_PAGE` + all 31 `FEATURE_DETAIL` slugs). Compliance wording for VeriFactu/TSE stays honest. Locale parity and features smoke PASS.

## [2.1.149] - 2026-08-19

### Added

- **Feature landing pages (#347):** 31 public detail pages at `/features/{slug}` (e.g. `/features/reservations`, `/features/satisfecho-delivery`) with hero, benefits, how-it-works, and register/demo CTAs - no login. Grid cards on `/features` link to each page. Data-driven catalog in `feature-landings.ts`; `FEATURE_DETAIL.*` i18n in all locales; SEO meta and sitemap entries; honest preparation-only copy for invoicing/TSE. Smoke: `npm run test:features --prefix front`.

## [2.1.148] - 2026-08-13

### Fixed

- **Paid orders leave Active Orders (#345):** Full settlement (mark-paid, Finish, Stripe/Revolut, split bill, offline cash) sets `completed` when all items are delivered; pre-pay stays `paid` under Active until the last item is delivered, then moves to Order History. Active Orders / History filters and docs match that rule.
- **Enhancement preflight:** After a version cut, suppress `SIGNAL changelog_sparse` when Unreleased is empty and no `back/` / `front/src/` commits landed after the newest `## [X.Y.Z]` date (keeps the existing 2-day / 48h fresh-cut suppress).

## [2.1.147] - 2026-08-09

### Added

- **Talk to POS (#344):** Staff demo at `/talk` - browser voice (Web Speech) or typed commands map to navigation only (kitchen, tables, orders, etc.). No LLM, no API keys, no order/payment mutations. Doc: `docs/0076-talk-to-pos.md`. Smoke: `npm run test:talk --prefix front`.
- **Promo video recorder:** `front/scripts/record-promo-video.mjs` (`npm run record-promo-video`) captures a short public-page walkthrough via Puppeteer screencast, letterboxes to 1080p with ffmpeg, and muxes a **CC BY-SA 4.0** music bed (default: Homage by Kjartan Abel). Documented in `docs/0075-promo-videos.md` (mac-stats-style live capture pattern), including Loom-style **circular talking-head PiP** (QuickTime record, ffmpeg loop/overlay parameters, trim lead-in, music-only) and a small **bottom end-credit** for the music author (last ~6s).

### Changed

- **Agent loop daily promote:** Step **009** runs **`scripts/promote-development-to-master.sh`** after the committer so **`development` → `master`** (and Deploy to amvara9) happens at least once per day when there are pending commits (`AGENT_PROMOTE_INTERVAL_HOURS` default 24). Background helper: **`scripts/start-pos-cursor-loop-background.sh`**.
- **Loyalty wallet passes (#343):** Archived the verified agents2 task after PASS checks (migrate `20260801131339`, 5 wallet + 8 club-loyalty pytest, unconfigured join/fallback, staff `wallet_passes_enabled` toggle, i18n/landing/front compile, docs 0066). The feature itself shipped in 2.1.146; production Apple/Google issuer certs remain an ops follow-up.
- **Certified fiscal middleware (#342):** Archived the verified agents2 task after PASS checks (17 fiscal/TSE pytest including live gates and mock-live slice, HTTP smoke on `/` `/features` `/pricing` `/api/health`, marketing/Settings honesty). The feature itself shipped in 2.1.146; real AEAT/BSI remisión remains an ops follow-up with commercial Fiskaly credentials.

## [2.1.146] - 2026-08-01

### Added

- **Loyalty wallet passes (#343):** Apple PassKit `.pkpass` signing and PassKit web-service updates, plus Google Wallet loyalty object create/PATCH, when platform certs/issuer env are configured; per-tenant `wallet_passes_enabled` with balance-card fallback; Add-to-Wallet on join/card; setup steps in `docs/0066`. Real device acceptance still needs Apple/Google issuer credentials in each environment.
- **Certified fiscal middleware (#342):** Provider ADR (`docs/0074`) choosing Fiskaly SIGN ES (VeriFactu) and SIGN DE (TSE); adapters with `mock` / `generic` / Fiskaly modes; live issue and TSE sign require middleware acceptance (502 otherwise); mock blocked when `PRODUCTION=true`; Settings and `/features` stay honest until production credentials are verified.

### Changed

- **Roadmap (#341):** Moved end-user customer accounts (#340) from Deferred into Shipped; noted remaining MFA / self-serve invoice deferrals; refreshed Offline / loyalty / migration notes; added a short weekly ROADMAP review checklist; synced the offline row in `docs/0032`.

## [2.1.145] - 2026-07-31

### Added

- **Google Analytics 4:** Optional gtag in the Angular shell; measurement ID from gitignored `.secrets` (`GOOGLE_ANALYTICS_MEASUREMENT_ID`), injected at front container start via `runtime-config.js`. See `docs/0073-google-analytics.md`.
- **Secrets env overlay:** Optional gitignored `.secrets` (template `.secrets.example`) loaded by `./run.sh`, `deploy-amvara9.sh`, and `scripts/compose-env-file-args.sh` after `config.env`.

### Changed

- **Marketing sites:** Synced static builds into `front/sites/` (replaced placeholders for Dilruba, Hakone, Flama Napolitana, La Moca, La Bella Toscana, Wimpi, Boss Kebab, and related `/es` deploy paths).
- **End-user customer accounts (#340):** Archived the verified agents2 task after PASS checks (migrate, 7 pytest, API smoke, Puppeteer register→login→empty orders, staff Factura intact, front build). The feature itself shipped in 2.1.144.

## [2.1.144] - 2026-07-31

### Added

- **End-user customer accounts (#340):** First vertical slice - `Customer` model (separate from staff `User` and Factura `BillingCustomer`), register/login with `customer_access_token`, email verification + resend, `/customer` portal (profile + order list), nullable `order.customer_id`. MFA and self-serve invoices deferred. Smoke: `npm run test:customer-register-login --prefix front`.

### Fixed

- **GitHub license detection (#339):** Root file is now canonical `LICENSE` with the verbatim AGPL-3.0 text (project notice moved to README) so GitHub/Licensee can identify AGPL-3.0 instead of `NOASSERTION`.

## [2.1.143] - 2026-07-31

### Added

- **Public About us (#338):** Marketing `/about` page (no login) for Satisfecho / Amvara Consulting S.L., linked from landing/features/pricing nav and footer Support; company line in the shared marketing footer; SEO/sitemap and `npm run test:about`.

### Changed

- **WhatsApp reservation reminders (#335):** Clarified shipped Twilio send vs book-page `wa.me` CTA in `docs/0024-whatsapp-reminder-notes.md` (operator checklist, env vars, sandbox/template gaps); archived the verified audit task after PASS checks.

## [2.1.142] - 2026-07-30

### Changed

- **Loyalty Club settings (#337):** Settings → Loyalty Club is reorganized into Program / Earn & redeem / Bonuses & VIP / Public join / Members sections with per-field ⓘ tooltips (including clear Points vs Stamps Mode help), an improved members empty state, and matching i18n in all locales. UI/i18n only; earn/redeem behavior unchanged.
- **Agent loop:** `pos-cursor-loop.sh` drops invalid env `GITHUB_TOKEN`/`GH_TOKEN` so `gh` keyring auth works, and continues the cycle when a single step fails.
- **Offline deferred card (#333):** Archived the verified agents2 task after PASS checks (4 offline-cash pytest, landing smoke, i18n parity, staff queue→sync→mark-paid, API idempotency, no PAN/CVV or offline fiscal). The feature itself shipped in 2.1.140.
- **Roadmap (#332):** Archived the verified agents2 docs task after PASS checks (ROADMAP structure, no stale Missing for 2026-07-26 CLOSED features, required doc links, recurring 008 cadence, changelog line). The rewrite itself shipped in 2.1.139.
- **Production promote (#330):** Archived the verified agents2 ops task after PASS checks (GitHub release v2.1.138, `master` merge `f39127d7`, Deploy to amvara9 success, production landing/health/version smoke on satisfecho.de). Release/ops only; no new product code.
- **Day close-out (#329):** Archived the verified agents2 meta task after PASS checks (GitHub open issues empty, live queue clear of leftover product work, day archives #311-#328 present, landing + loyalty public API smoke). Status inventory only; no product code.
- **VeriFactu (#326):** Archived the verified agents2 task after PASS checks (hash-chain migration, 7 fiscal pytest, Settings Test save + Live 400, issue/cancel ValidarQR + sandbox, immutability 409→anulacion, landing smoke, docs 0018/0065). The feature itself shipped in 2.1.134.
- **Price promotions (#322):** Archived the verified agents2 task after PASS checks (7 pytest, Settings → Promotions create/toggle, QR menu live prices, order-line promo audit/tax, tenant isolation, landing smoke, front build). The feature itself shipped in 2.1.135.
- **Migration (#321):** Archived the verified agents2 task after PASS checks (17 pytest, CLI dry-run on sample CSV, invalid apply refused with no writes, docs 0062, landing smoke). The CSV cutover toolkit itself shipped in 2.1.134.
- **Docs (0051):** Archived the verified agents2 task after PASS checks confirming `docs/README.md` Feature guides lists the floor-plan table join/unjoin MVP (distinct from 0054 restaurant groups). The index itself shipped in 2.1.99.
- **Docs (SECURITY-REVIEW):** Archived the verified agents2 task after PASS checks confirming `docs/README.md` lists the security review notes under Quick links and Reference & notes. The index itself shipped in 2.1.103.
- **Inventory multi-warehouse (#320):** Archived the verified agents2 task after PASS checks (migration `20260726132730`, 6/6 pytest, warehouse CRUD + adjust/receive isolation, Stock Dashboard filter, landing smoke). The feature itself shipped in 2.1.134.
- **Guest feedback (#325):** Archived the verified agents2 task after PASS checks (12/12 pytest, staff trends + CSV export smoke, public `/feedback/1`, docs 0064, front build). The feature itself shipped in 2.1.134.
- **Guest birthdays (#324):** Archived the verified agents2 task after PASS checks (migration, 8/8 pytest, public book + staff create/edit/clear, settings capture/marketing consent toggles, front build, landing smoke). The feature itself shipped in 2.1.135.
- **Docs (0030):** Archived the verified agents2 task after PASS checks confirming `docs/README.md` lists the reservation confirmation email troubleshooting runbook under Email & SMTP and Quick links. The index itself shipped with the 0030 refresh in 2.1.100.
- **Hardware printing (#317):** Archived the verified agents2 task after PASS checks (print_jobs migration/API, Settings → Printing, dry-run LAN agent kitchen ticket, offline browser fallback, 401 without agent token, landing smoke). The feature itself shipped in 2.1.136.
- **Public pricing (#328):** Archived the verified agents2 task after PASS checks on the live `/pricing` page (saas config price/trial, paywall-inactive note, DE/ES i18n, `test:pricing`, and saas billing unit tests). The page itself shipped in 2.1.136.

## [2.1.141] - 2026-07-30

### Added

- **Products / bulk import (#336):** Staff **Products → bulk import** accepts **CSV/TSV** (file or paste) through the same preview → confirm pipeline as JSON; common header aliases; optional AI column mapping when vision is configured (`POST /products/bulk-import/preview-csv`). Docs: `docs/0062-pos-migration-import.md`.

## [2.1.140] - 2026-07-27

### Added

- **Loyalty VIP + referral (#334):** Tenant-configurable VIP silver/gold thresholds on **lifetime earn** (not balance), surfaced on staff member list and public card; referral codes/links award referrer (and optional invitee) units once on successful referred join. Settings → Loyalty club; see `docs/0066-club-loyalty.md`.
- **Offline deferred card (#333):** Staff offline sale panel can queue `payment_intent=card` (intent metadata only - no PAN/CVV). Sync creates an unpaid take-away order; card is collected online after reconnect. True offline card capture and offline fiscal numbering remain blocked; ADR updated in `docs/0063-offline-capable-client.md`.

## [2.1.139] - 2026-07-26

### Added

- **Overnight completeness (#331):** Split bill **by line** (pick order items in the payment modal; tracked via `order_payment_item`), loyalty **birthday bonus** units (program setting + optional birthday on join; awarded once per year on a paid order), and German **TSE auto-sign** when offline-cash sales sync (plus a payment audit leg). See `docs/0071-split-bill.md`, `docs/0066-club-loyalty.md`, `docs/0072-tse-fiscal-compliance.md`.

### Changed

- **Roadmap (#332):** Rewrote root `ROADMAP.md` into short Shipped / In progress / Deferred tables (links to `docs/` + issues); removed the inline rate-limit strategy draft (still in `docs/0020`); synced `docs/0032` #52 statuses for split bill, promos, join tables, and birthdays; documented recurring refresh with agent **008** / `docs/agent-loop.md`.

## [2.1.138] - 2026-07-26

### Fixed

- **Club loyalty (#327):** Public join, balance, and wallet endpoints no longer return 500 under live SlowAPI - correct `@public_menu_ip_limit()` usage and inject `response: Response` like other public menu routes.

### Changed

- **Club loyalty (#327):** Archived the verified agents2 task after PASS checks (live public APIs under SlowAPI, UI join + card, 5 pytest, landing smoke, docs 0066). The MVP itself shipped in 2.1.134.

## [2.1.137] - 2026-07-26

### Added

- **German TSE / KassenSichV preparation (#316):** Cloud-TSE ADR and Phase 1 MVP - per-tenant fiscal country and TSE mode (off/test/live, independent of VeriFactu), stub-signed sale/storno on pay and unmark-paid, receipt TSE fields (print-bridge + browser), DSFinV-K date-range export stub, Settings UI and `/features` honesty. Live mode stays gated until provider unlock; not marketed as BSI-certified. See `docs/0072-tse-fiscal-compliance.md`.

## [2.1.136] - 2026-07-26

### Added

- **Split bill / partial payments (#318):** Staff can record multiple payment legs on one order (by amount), with remaining-balance reconciliation; order marks paid only when covered. One Factura/VeriFactu alta per settled order; loyalty still earns once. See `docs/0071-split-bill.md`.
- **Public pricing page (#328):** Real `/pricing` route shows trial length and monthly hosted price from `GET /saas/config` (not hardcoded), plus AGPLv3 self-host tier; respects `SAAS_PAYWALL_ENABLED` so inactive billing is not implied everywhere. Multi-tier-ready `plans[]` on the config payload.
- **Hardware printing (#317):** Option C ADR + LAN print agent - staff `POST /print-jobs` (kitchen|receipt), agent auth token, poll/claim/complete, Settings → Printing, ESC/POS agent script (`scripts/print-agent/`), browser `window.print()` fallback with offline warning (`docs/0070-hardware-printing.md`).

## [2.1.135] - 2026-07-26

### Added

- **Branch hub fulfillment (#323):** ADR chooses linked tenants via restaurant groups (not a parallel site hierarchy); warehouses stay same-tenant stock bins. Designate a group **hub kitchen**, branch staff can request HQ prep (fulfillment record), hub marks **prepared at HQ**; Orders show the state. See `docs/0069-branch-hub-fulfillment.md`.
- **Price promotions (#322):** Tenant %-off category engine (time window + channel eligibility), Settings → Promotions, live QR/public menu prices, order-line promo audit snapshot, shared order-level discount helper for loyalty (`docs/0068-price-promotions.md`).
- **Guest birthdays (#324):** Optional month/day on reservations (public `/book` + staff create/edit), staff visibility, tenant settings for capture vs marketing consent (capture-only by default; no outbound messages). See `docs/0067-guest-birthday.md`.

## [2.1.134] - 2026-07-26

### Added

- **Club loyalty (#327):** Tenant points/stamps program - Settings tab, public join `/loyalty/{tenantId}` + balance card, auto-earn once per paid order, staff redeem at checkout (`loyalty_discount_cents` until #322 promos), append-only ledger; Apple/Google Wallet issuance gated on certs (`docs/0066-club-loyalty.md`).
- **VeriFactu (#326):** Production-path prep - Phase 0 build-vs-buy ADR (`docs/0065-verifactu-production.md`), internal hash chain, AEAT ValidarQR URL shape, test-mode sandbox submission, order immutability after fiscal issue, anulación (credit-note cancel) endpoint; `fiscal_mode: live` gated until middleware unlock. Official AEAT SOAP/huella still via certified middleware (not invented in-app).
- **Guest feedback (#325):** Staff trends dashboard (averages, star distribution, daily volume) and CSV export on `/guest-feedback`; APIs `GET /tenant/guest-feedback/summary` and `GET /tenant/guest-feedback/export` (`docs/0064-guest-feedback-analytics.md`).
- **Migration (#321):** CSV cutover toolkit for products + categories - sample CSV, idempotent CLI (`--dry-run` / `--apply`), validation report that refuses writes on bad rows, and cutover runbook (`docs/0062-pos-migration-import.md`).
- **Inventory (#320):** Multi-warehouse (almacenes) MVP - tenant-scoped warehouses, per-location stock on receive/adjust, warehouse CRUD under Inventory, and stock dashboard filter by location.

## [2.1.133] - 2026-07-26

### Added

- **Offline POS (#319):** Architecture ADR + threat model (`docs/0063-offline-capable-client.md`); staff MVP queues a take-away **cash** sale offline and syncs via idempotent `POST /orders/offline-cash`, with a clear offline/pending banner.

## [2.1.132] - 2026-07-26

### Changed

- **Docs (0060 / 0021):** Confirmed the working-plan implementation plan is marked **historical / pre-build** (use the living 0021 guide) and archived the verification task.

## [2.1.131] - 2026-07-26

### Changed

- **Ops (#311):** Closed the verified production promote task for release **2.1.92** (merge to `master`, GitHub release, Deploy to amvara9, and production smoke already green).

## [2.1.130] - 2026-07-26

### Changed

- **Repo hygiene (#314):** Removed stale merged remote and local feature branches while keeping `development`, `master`, and unmerged tips that still need a human keep-or-delete decision.

## [2.1.129] - 2026-07-26

### Changed

- **Docs (0022):** Marked OAuth / social-login notes as **research / deferred** (auth remains email/password; do not queue implementation from this doc) and aligned README plus the 0019-0022 prioritisation guide.

## [2.1.128] - 2026-07-26

### Changed

- **Docs (0031 / #50):** Marked core order customizations as **shipped** (staff product questions, public menu answers including multi-select, kitchen/invoice summary); optional per-option price deltas remain open - aligned README and ROADMAP.

## [2.1.127] - 2026-07-26

### Changed

- **Docs (0002):** Clarified the customer features plan as **partial** - staff Billing Customers (Factura) and fiscal invoices are shipped; end-user accounts, MFA, and self-serve history are not - and aligned README indexes plus ROADMAP.

## [2.1.126] - 2026-07-26

### Changed

- **Docs (0009):** Marked table PIN security as **shipped** (staff activate / PIN / regenerate / close; public-menu gates; optional GPS flagging off by default) and aligned the docs README Plans blurb.

## [2.1.125] - 2026-07-26

### Changed

- **Docs (0051):** Marked floor-plan table join/unjoin as a **shipped** behavioural reference (canvas join/unjoin, combined seats, reservation pool, per-table QR tokens) and aligned the docs README Feature guides blurb.

## [2.1.124] - 2026-07-26

### Changed

- **Docs (0008):** Marked the order-management logic spec as **shipped core / design reference** (session-scoped orders are live; do not re-open the shared unpaid-order problem as backlog) and aligned the docs README blurb.

## [2.1.123] - 2026-07-26

### Added

- **Platform operator dashboard (#315):** Show all-time login count and last-login time on `/platform` (API `logins_total` / `last_login_at`, metric cards, i18n, smoke coverage).

### Changed

- **Docs (0057):** Marked the amvara9 deploy/CSS stale-build guide as **shipped** (`deploy-amvara9.sh` `--no-cache` front + SPA `index.html` no-cache headers) and aligned the docs README blurb.

## [2.1.122] - 2026-07-26

### Changed

- **Docs (0005):** Marked email-sending options as **research only** (not a shipping checklist), with ops pointers to **0056** (Gmail/SMTP) and **0030** (confirmation troubleshooting), and aligned the docs README blurb.

## [2.1.121] - 2026-07-26

### Changed

- **Docs (0050 / #52):** Marked the GitHub #52 split plan as **historical** (parent umbrella closed; do not re-file paste bodies without review) and aligned the docs README Plans blurb toward **0032** and shipped feature docs.

## [2.1.120] - 2026-07-26

### Changed

- **Docs (0028):** Documented that tenant public branding (background colour and header image) also covers waitlist and guest feedback, marked the guide as shipped, and aligned the docs README blurb.

## [2.1.119] - 2026-07-26

### Changed

- **Docs (0013):** Marked customer verification alternatives as **research only** (not a shipping decision; app uses email/password), softened SMS “recommended” framing to research-relative language, and aligned the docs README Reference blurb.

## [2.1.118] - 2026-07-26

### Changed

- **Docs (0010):** Marked the table-reservation implementation plan as **shipped core / design history** (pointing readers to **0011** for live how-to) and reframed later-phase items as backlog; updated the docs README Plans blurb.

## [2.1.117] - 2026-07-26

### Changed

- **Ops docs (0027):** Clarified that amvara9 upload routes are already shipped; JSON `Image not found` means a missing file or orphan DB ref (not a StaticFiles redeploy), and aligned orphan-clear compose paths plus the docs README blurb.

## [2.1.116] - 2026-07-26

### Changed

- **Docs (0032 / #52 roadmap):** Noted first-party **Satisfecho Delivery** as **Partial / shipped core** (with link to 0053), and clarified that **Uber Eats** remains separate **Not started** aggregator work; short cross-link in the 0050 Issue 10 context.

## [2.1.115] - 2026-07-26

### Changed

- **Docs (0023):** Refreshed prioritisation for docs 0019-0022 so **0021 (working plan)** is treated as shipped background and the next open item is **0022 (OAuth)**, with optional **0020** rate-limit follow-ups as non-blocking hardening; aligned the docs README index blurb.

## [2.1.114] - 2026-07-26

### Changed

- **Docs (0007):** Marked the January 2026 implementation verification report as a **historical** snapshot (stale `main.py` line refs are not current truth) and clarified the docs README index to point readers to 0008 / live code / tests for order behaviour.

## [2.1.113] - 2026-07-26

### Changed

- **Overbooking docs (0025):** Marked reservation overbooking detection as **shipped** (live report API, 400 on over capacity, UI/reports pointers, 0058 / checker links) and aligned the docs README Plans blurb so agents no longer treat it as an unstarted proposal.

## [2.1.112] - 2026-07-26

### Changed

- **Testing docs:** Documented `test:working-plan-calendar` (direct `/working-plan/calendar` load, fails on console errors) in section 2b and the npm scripts table, distinct from week-view `test:working-plan`.

## [2.1.111] - 2026-07-26

### Changed

- **Docs Quick links:** Added multi-location restaurant groups (`0054-restaurant-groups.md`) so operators can open that guide from the docs index without digging into Feature guides.

## [2.1.110] - 2026-07-26

### Changed

- **Docs index (VeriFactu):** Feature guides now list `0018-verifactu-fiscal-invoicing.md` after billing/Factura 0017, with a short cross-link on the 0017 blurb (tenant `fiscal_mode`, server-issued fiscal stub, Factura QR/disclaimer; no production AEAT submission yet).

## [2.1.109] - 2026-07-26

### Changed

- **Docs index (reservations):** Feature guides and Quick links now mention the public waiting list (`/waitlist/:tenantId`) and staff Waiting list tab alongside booking in the 0011 blurbs.

## [2.1.108] - 2026-07-26

### Changed

- **Docs index (agent-loop):** Reference blurb now points at the live `agents2/tasks/` queue (+ prompts), with a short note that legacy `agents/` may appear in older notes.

## [2.1.107] - 2026-07-26

### Changed

- **Reports guide (0016):** Documented the Overbooking slots summary card (`overbooking_slots_count`, shown when count &gt; 0) and cross-linked to 0025 overbooking detection; updated the docs README 0016 blurb.

## [2.1.106] - 2026-07-26

### Changed

- **Docs index (Deployment):** Listed `0027-amvara9-menu-images-troubleshooting.md` under Deployment & operations in `docs/README.md`, with short see-also links from the 0004 and 0026 blurbs, so operators find the uploads-404 runbook next to HAProxy/deploy docs.

## [2.1.105] - 2026-07-26

### Changed

- **Docs Quick links:** Added Satisfecho Delivery (`0053`), SaaS signup paywall (`0052`, keep-off until runbook), and platform operator (`0059`) so operators find those guides without digging into Feature guides.

## [2.1.104] - 2026-07-26

### Changed

- **Docs renumber (working plan):** Kept the living shift-schedule guide as `0021-working-plan.md`; moved the pre-build BetterShift/implementation plan to `0060-working-plan-implementation-plan.md` with a historical banner. Updated `docs/README.md` Implementation plans rows.

## [2.1.103] - 2026-07-26

### Changed

- **Docs index:** Listed `SECURITY-REVIEW.md` under Quick links and Reference & notes in `docs/README.md` (structured security pass - not a pentest).
- **Agent cursor-rules catalog:** Related link in `docs/agent-cursor-rules.md` now points at `agents2/TASKS-README.md` and the live `agents2/tasks/` queue (legacy `agents/tasks/` noted only).

## [2.1.102] - 2026-07-26

### Changed

- **Docs renumber (platform operator):** Kept kitchen display as `0015-kitchen-display.md`; moved the platform operator portal guide to `0059-platform-operator-portal.md`. Updated Feature guides, root README, ROADMAP, testing, screenshots, and SaaS paywall cross-links.

## [2.1.101] - 2026-07-26

### Changed

- **Docs renumber (unique prefixes):** Kept VeriFactu as `0018`, WhatsApp as `0024`, and overbooking detection as `0025`; moved Gmail setup → `0056-gmail-setup.md`, deploy CSS fix → `0057-deploy-css-fix-amvara9.md`, and overbooking one-empty-table scenario → `0058-test-scenario-one-empty-table.md`. Updated `docs/README.md`, cross-links, and `config.env.example`.

## [2.1.100] - 2026-07-26

### Changed

- **Reservation confirmation email troubleshooting (0030):** Refreshed the ops runbook - current-status banner with links to Gmail setup (now `0056-gmail-setup.md`) and email research (0005), local Docker diagnose command, log strings aligned with the backend, and indexing under Email & SMTP plus Quick links in `docs/README.md`.

## [2.1.99] - 2026-07-26

### Changed

- **Agent committer:** Stamp/scan-only dirty trees (`agents2` 001/005/008 `time-of-last-review` / `last-scan.json`) are no longer auto-committed; stamps stay local until a commit that also includes real code, docs, or task work (#313).
- **Docs index:** Listed `0051-table-groups-mvp.md` under Feature guides in `docs/README.md` (floor-plan join/unjoin MVP; distinct from 0054 restaurant multi-location groups).

## [2.1.98] - 2026-07-26

### Changed

- **Customers / Factura docs (0017):** Documented that **Customers (Invoice)** (`/customers`) lives under **Operations** in the staff sidebar, not under Catalog & inventory, so operators find the page after the #290 nav regroup.

## [2.1.97] - 2026-07-26

### Changed

- **Root ROADMAP:** Listed shipped Jul areas under Completed Features - Satisfecho Delivery, waiting list, restaurant groups, SaaS signup paywall, platform operator portal, and order/item comments - with links to `docs/0052`-`0054`, platform operator, kitchen display, and reservation guides.

## [2.1.96] - 2026-07-26

### Changed

- **Docs index:** Listed `agent-cursor-rules.md` under Reference & notes in `docs/README.md` (categorized Cursor/agent stack rules; also linked from `AGENTS.md`), next to `agent-loop.md`.

## [2.1.95] - 2026-07-26

### Fixed

- **Satisfecho Delivery product images:** Public `/delivery/{tenantId}` now loads product photos through `/api/uploads/...` (HAProxy → backend) instead of bare `/uploads/...`, which 404’d on the front container. Public menu omits `image_url` when the file is missing on disk so the UI shows placeholders instead of broken images (#312).

### Changed

- **Deploy-via-images plan (0029):** Marked as deferred / not scheduled; `docs/README.md` points operators at the current build-on-server path in 0001 / 0004.

## [2.1.94] - 2026-07-26

### Changed

- **Gmail setup docs (0018):** Mapped Settings Email SMTP fields to Gmail values (host `smtp.gmail.com`, port `587`, TLS on, App Password, optional From) so operators can fill every field without guessing or opening sibling docs.

## [2.1.93] - 2026-07-26

### Changed

- **Docs index:** Listed `PRINTING.md` under Reference & notes in `docs/README.md` (LAN/kitchen ticket print design; not implemented; browser/invoice print supported today).

## [2.1.92] - 2026-07-26

### Changed

- **WhatsApp reminder docs (0024):** Marked reservation reminders as shipped via Twilio (email and/or WhatsApp on Send reminder), documented `TWILIO_*` / `DEFAULT_PHONE_COUNTRY`, and reframed older sections as historical design notes; updated the `docs/README.md` Reference blurb.

## [2.1.91] - 2026-07-26

### Changed

- **Postgres ad-hoc SQL docs (0033):** Documented restaurant group tables as `restaurant_group` and `restaurant_group_member` (with wrong-name hints and a join example by tenant), so operators inspecting multi-location groups avoid relation errors.

## [2.1.90] - 2026-07-26

### Changed

- **Testing docs:** Indexed `npm run debug:working-plan-calendar` in `docs/testing.md` (working-plan §2b and npm scripts table) as a debug inspector for red/staffing days - not a pass/fail smoke; points to `test:working-plan` / `test:working-plan-calendar` for CI checks.

## [2.1.89] - 2026-07-26

### Changed

- **Printing docs:** Marked `docs/PRINTING.md` as design notes / not implemented (no LAN print agent or `/api/print-jobs` yet); clarified that browser and invoice print remain the supported path today.

## [2.1.88] - 2026-07-26

### Changed

- **Kitchen display docs (0015):** Documented Satisfecho Delivery cards (table label “Satisfecho Delivery”), the five active kitchen/bar statuses including `paid`, and that `out_for_delivery` is dropped after courier pickup; updated the Feature guides blurb in `docs/README.md`.

## [2.1.87] - 2026-07-26

### Changed

- **Postgres ad-hoc SQL docs (0033):** Documented the waiting-list table as `waiting_list_entry` (with tenant/status filters and an example active-queue query), and noted that Satisfecho Delivery rows live on `"order"` - there is no separate `deliveryorder` table.

## [2.1.86] - 2026-07-26

### Fixed

- **Translation how-to docs (0012):** Replaced the “add a new language” walkthrough that still used French/`fr` (already shipped) with a hypothetical Portuguese/`pt` example, and noted that §4 locales including `fr` and `bg` should not be recreated.

## [2.1.85] - 2026-07-26

### Changed

- **Root README Features / Access Points:** Documented restaurant groups (create/join/leave, optional shared customers and catalog; link to `docs/0054`) and waiting list (Reservations cue + public `/waitlist/{tenantId}` Access Point; link to `docs/0011`).

## [2.1.84] - 2026-07-26

### Changed

- **Deployment ops docs:** Indexed the hourly unpaid public Satisfecho Delivery cleanup cron (all tenants) in `docs/README.md` (0001 Deployment blurb) and `docs/0004-deployment.md` (deploy steps + summary), with links to `docs/0001` and `scripts/cleanup-unpaid-public-delivery-on-server.sh`, so operators scanning indexes see it beside the tenant-1 demo reset.

## [2.1.83] - 2026-07-26

### Changed

- **Public features docs:** Indexed the marketing `/features` page (no login) in root README Features and Access Points, and in `docs/README.md` Quick links / Feature guides, so contributors can find the prospect-facing capabilities list without digging through changelog or Angular routes.

## [2.1.82] - 2026-07-26

### Changed

- **AGENTS.md Key URLs:** Listed public booking, waiting list, Satisfecho Delivery, marketing features, courier portal, and platform operator entry points so agents can find Jul guest/ops routes without hunting feature docs.

## [2.1.81] - 2026-07-26

### Changed

- **Public guest feedback docs:** Added the public `/feedback/{tenantId}` Access Point in the root README, and short public/staff feedback pointers (`/feedback/:tenantId`, `/guest-feedback`) in the table reservation user guide (`docs/0011`).

## [2.1.80] - 2026-07-26

### Changed

- **Root README Configuration:** Documented `SAAS_PAYWALL_ENABLED` (default `false`; when `true`, new restaurant signups hit `/paywall`) with a link to `docs/0052-saas-signup-paywall.md`.

## [2.1.79] - 2026-07-26

### Fixed

- **Overbooking scenario docs (0058, maps 0025):** Corrected demo venue seat math to `5×4 + 5×2 = 30` (was a wrong `10×4 + 10×2` formula) in `docs/0058-test-scenario-one-empty-table.md` (formerly `0025-test-scenario-one-empty-table.md`), and indexed `check_overbooking_0025` plus its unittest under Backend / data checks in `docs/testing.md`.

## [2.1.78] - 2026-07-26

### Changed

- **Provider portal docs:** Clarified that `/provider` is the supplier catalog portal, not the courier delivery portal (`/courier`), with a callout in `docs/0014-provider-portal.md` and a matching Feature guides row in `docs/README.md` linking to Satisfecho Delivery (`docs/0053`).

## [2.1.77] - 2026-07-26

### Changed

- **Root README Access Points:** Added a Bar display row (`http://localhost:4202/bar`) next to Kitchen, noting it is the beverage-station view of the kitchen display.

## [2.1.76] - 2026-07-26

### Changed

- **Root README Documentation index:** Added links to the July feature guides for SaaS signup paywall (`docs/0052`), Satisfecho Delivery (`docs/0053`), and restaurant groups (`docs/0054`).

## [2.1.75] - 2026-07-26

### Changed

- **Agent loop docs:** `docs/agent-loop.md` now points the live task queue, archive, and orchestrator at `agents2/tasks/`, `agents2/TASKS-README.md`, and `agents2/pos-cursor-loop.sh` (legacy `agents/tasks` mentions kept only for mac-stats sources and the symlink note).

## [2.1.74] - 2026-07-26

### Changed

- **SaaS signup docs:** Documented the guided restaurant signup wizard (`/register` / `/signup`) in `docs/0052-saas-signup-paywall.md` - steps 0-4, paywall vs dashboard finish destinations, 402-exempt priming paths, and a link to the platform operator portal - with a matching `docs/README.md` index blurb.

## [2.1.73] - 2026-07-26

### Changed

- **Security review docs:** Documented public waiting-list signup (PII, per-IP rate limit, no public status page) and restaurant groups (`join_code` capability secret, share flags) in `docs/SECURITY-REVIEW.md`, with links to `docs/0011`, `docs/0020`, and `docs/0054`.

## [2.1.72] - 2026-07-26

### Fixed

- **HAProxy SSL docs (amvara9):** `docs/0026-haproxy-ssl-amvara9.md` now points the production `bind *:443` SSL config at `haproxy.prod.cfg` (not the HTTP-only local `haproxy.cfg`), with a short local/dev vs prod/amvara9 split.

## [2.1.71] - 2026-07-26

### Added

- **Orders edit smoke alias:** `npm run test:review-order-edit` runs the existing staff Orders Edit / modal / status popover Puppeteer smoke, indexed in `docs/testing.md`.

## [2.1.70] - 2026-07-26

### Changed

- **Agent task paths:** Root `AGENTS.md` and always-applied cursor rules now name the live queue as `agents2/tasks/` (with `agents2/TASKS-README.md`) instead of the legacy `agents/tasks/` path.

## [2.1.69] - 2026-07-26

### Changed

- **Root README (Delivery / courier / SaaS):** Features, Multi-tenant roles, and Access Points now cover Satisfecho Delivery, the courier portal, SaaS signup paywall (default off), and the platform operator portal, with links to `docs/0052`, `docs/0053`, and `docs/0015-platform-operator-portal.md`.

## [2.1.68] - 2026-07-26

### Removed

- **One-off Puppeteer scripts:** Deleted undocumented `front/scripts/review-orders-buttons.mjs` and `capture-reports-screenshot.mjs`. Use `npm run capture-screenshots` and `npm run test:reports` instead.

## [2.1.67] - 2026-07-26

### Changed

- **Enhancement reviewer (owned SIGNAL stamp-only):** When the NEW backlog is deep and every digest SIGNAL theme is already owned (or a known false positive) with no failing demo SIGNAL, 008 now stamps only (`stamp-only: owned_signals`) instead of inventing more README/index/smoke micro-tasks; a new unqueued product/demo finding can still queue up to three tasks. Documented in `docs/agent-loop.md`.
- **Agent task queue:** Archived the stale July-12 changelog Unreleased NEW and its retarget follow-up under `agents2/tasks/done/`, and retargeted sibling Evidence so Unreleased ownership points at the committer workflow instead of an outdated root NEW.

## [2.1.66] - 2026-07-26

### Added

- **Platform operator Puppeteer smoke alias:** `npm run test:platform-operator` runs the existing `/platform` login → dashboard metrics → tenant detail delivery-link smoke, indexed in `docs/testing.md` with env/seed notes and a pointer to `docs/0015-platform-operator-portal.md`.

## [2.1.65] - 2026-07-26

### Changed

- **Enhancement preflight (deep NEW backlog):** When root `NEW-*` tasks exceed the pause threshold (default 20), preflight now emits `SIGNAL task_backlog new=…` and increments `G008_TASK_SIGNALS` (in addition to the existing `PAUSE new_backlog`), so the agent loop can stop piling more FEAT/doc tasks until the queue drains. Below the threshold it prints a soft `hint new_queue` only.

## [2.1.64] - 2026-07-26

### Changed

- **No-show docs (reminder channels):** `docs/0019-no-show-implementation-plan.md` now matches the live send-reminder API - email and/or WhatsApp when phone + Twilio are set - with a link to `docs/0024-whatsapp-reminder-notes.md`, and notes shipped scheduled reminders and `PUBLIC_APP_BASE_URL` view/cancel links.

## [2.1.63] - 2026-07-26

### Changed

- **Kitchen display docs (order comments):** `docs/0015-kitchen-display.md` now documents optional order/item comments (#284) - public menu Add comment and order-level note, staff edit on `/orders`, highlighted full text on `/kitchen` and `/bar` - with a short pointer in `docs/0008-order-management-logic.md` and a `docs/README.md` index cue.

## [2.1.62] - 2026-07-26

### Changed

- **Satisfecho Delivery docs (product IDs):** `docs/0053-satisfecho-delivery-order-channel.md` now states that staff and public create accept tenant-scoped `TenantProduct.id` (resolved to `Product`) or legacy `Product.id`, with pointers to the regression pytest and `test:delivery-checkout` (#304).
- **Config example (unpaid delivery cleanup):** `config.env.example` now points operators to the unpaid public Satisfecho Delivery TTL cleanup CLI, amvara9 cron wrapper, and related docs (`docs/0053`, `docs/0001`).

## [2.1.61] - 2026-07-26

### Changed

- **Enhancement preflight (stale docs):** When a stale `docs/*.md` basename is already covered by an open root task, preflight logs `docs_stale_owned` instead of emitting `SIGNAL docs_stale` / bumping `G008_DOC_DRIFT`, so 008 is not re-woken for work already queued.

## [2.1.60] - 2026-07-26

### Changed

- **Testing docs index:** `docs/testing.md` now documents five existing Puppeteer npm aliases - settings logo upload, support access, kitchen timer, book WhatsApp CTA, and my-shift clock QR - with how-to sections and npm scripts table rows.

## [2.1.59] - 2026-07-26

### Changed

- **Security review (public delivery IDs):** `docs/SECURITY-REVIEW.md` now documents that public Satisfecho Delivery create accepts tenant-scoped `TenantProduct.id` or legacy `Product.id` (#304), with a residual note on the dual ID space and the regression test cite.

## [2.1.58] - 2026-07-26

### Added

- **Public delivery-checkout Puppeteer smoke alias:** `npm run test:delivery-checkout` runs the committed public `/delivery/:tenantId` checkout smoke (menu → cart → address → create), indexed in `docs/testing.md` with a courier portal section (`test:courier-actions`).

## [2.1.57] - 2026-07-26

### Added

- **Jul product screenshots:** `capture-screenshots.mjs` now captures public delivery and waitlist (by `TENANT_ID`), plus optional courier and platform operator pages; new PNGs and README sections under `docs/screenshots/` (classic staff shots regenerated in the same run).

## [2.1.56] - 2026-07-26

### Added

- **Puppeteer smoke aliases:** `test:api-docs`, `test:websocket`, `test:amvara9-smoke`, `test:menu-logo`, `test:settings-contact-tax`, and `test:staff-menu-link` in `front/package.json`, indexed in `docs/testing.md` (amvara9 smoke documents its production default `BASE_URL`).

### Fixed

- **Enhancement preflight cadence:** `last_review_iso` now uses the latest agent stamp (`| FEAT:` / `| NEW:`) from the append-only review log instead of the first line, so weekly cadence no longer stays due after a same-week 008 run.

### Changed

- **Docs index (0053 Feature guides):** `docs/README.md` Feature guides blurb for Satisfecho Delivery now covers public checkout, fee/zone/radius, guest `/track`, and unpaid TTL cleanup - not only the staff/courier API (#297 / #306).
- **Courier portal test credentials:** Documented commented `COURIER_EMAIL` / `COURIER_PASSWORD` in `config.env.example`, plus matching manual-testing notes in `AGENTS.md` and the `test:courier-actions` row in `docs/testing.md` (defaults aligned with the smoke script and demo courier seed).
- **Daily demo reset ops doc:** `docs/0001-ci-cd-amvara9.md` now states that tenant-1 daily reset clears/reseeds orders (including Satisfecho Delivery samples), reservations, and waiting-list entries - not only orders and reservations.
- **Rate-limit ops doc:** `docs/0020-rate-limiting-production.md` now lists public `satisfecho-delivery-config` and `delivery-status` GETs under the shared public-menu IP bucket (`RATE_LIMIT_PUBLIC_MENU_PER_MINUTE`), including that track-page polling shares that budget.

## [2.1.55] - 2026-07-26

### Added

- **Public delivery-track Puppeteer smoke alias:** `npm run test:delivery-track` runs the committed invalid-token / error-state smoke for `/delivery/:tenantId/track`, indexed in `docs/testing.md` (cites `docs/0053`).

### Changed

- **Enhancement preflight:** When `check_demo_tables` fails but an open root task already owns demo-table repair, emit an informational line instead of a wake SIGNAL so 008 is not re-woken on the same owned failure.
- **Enhancement preflight:** After a recent CHANGELOG version cut (newest `## [X.Y.Z]` within 2 UTC days, or CHANGELOG touched within 48h with empty Unreleased), suppress `SIGNAL changelog_sparse` so an intentionally empty Unreleased does not keep waking 008.
- **Security review (delivery track):** `docs/SECURITY-REVIEW.md` now covers Satisfecho Delivery zone/fee validation, public config and delivery-status endpoints, the 24h `public_order_token` (pay + track), and the 2h unpaid-create cleanup residual; corrected the stale token-expiry comment in `main.py` (#306).

## [2.1.54] - 2026-07-26

### Added

- **Staff guest-feedback Puppeteer smoke:** `npm run test:guest-feedback-staff` covers staff `/guest-feedback` (login, page shell, list GET, no raw `FEEDBACK.*` keys; empty list OK), indexed in `docs/testing.md`.

## [2.1.53] - 2026-07-26

### Added

- **Public features page Puppeteer smoke:** `npm run test:features` covers `/features` (hero title, category sections, home/register nav), indexed in `docs/testing.md`.

### Changed

- **Agent task queue:** Archived the superseded demo-tables repair NEW (duplicate of #305) under `agents2/tasks/done/`, and retargeted the preflight skip-owner wording so it no longer points at that dead task.

## [2.1.52] - 2026-07-25

### Added

- **Bar display Puppeteer smoke:** `npm run test:bar-display` covers staff `/bar` route load (chrome + Bar title, not Kitchen), indexed in `docs/testing.md`.

## [2.1.51] - 2026-07-25

### Added

- **Guided signup wizard Puppeteer smoke:** `npm run test:guided-signup-wizard` covers `/register` step 0 intro → account fields + Back/Next without creating a tenant, indexed in `docs/testing.md`.

## [2.1.50] - 2026-07-25

### Added

- **Staff Satisfecho Delivery Puppeteer smoke:** `npm run test:staff-delivery` covers staff `/staff/orders` create + edit delivery metadata (channel badge, address, phone), indexed in `docs/testing.md`.

## [2.1.49] - 2026-07-25

### Added

- **Order comments Puppeteer smoke:** `npm run test:order-comments` covers public Take Away item + order notes through kitchen highlight (`.item-notes` / `.order-notes`), indexed in `docs/testing.md`.

### Changed

- **Front entrypoint commit-hash regen:** `docker-entrypoint.sh` now logs regen progress, the written `version`/`commitHash`, and clear warnings on script failure or package mismatch (container still starts). Dockerfile `ENTRYPOINT` uses the bind-mounted `/app/docker-entrypoint.sh` so host edits apply without baking a stale script into the image.

### Fixed

- **Landing footer git hash:** Regenerated `commit-hash.ts` so the landing footer short hash matches current `HEAD` while semver stays aligned with `package.json` (strict `test:landing-version` no longer needs a skip workaround).

## [2.1.48] - 2026-07-25

### Added

- **Restaurant groups Puppeteer smoke:** `npm run test:restaurant-groups` covers Settings → Restaurant group (create/join or member/leave), indexed in `docs/testing.md` and pointed from `docs/0054-restaurant-groups.md`.

## [2.1.47] - 2026-07-25

### Fixed

- **Chinese and Hindi UI strings:** Filled ~189 missing keys in `zh-CN.json` and `hi.json` (auth OTP, orders/tax, public take-away, Revolut payments, products availability/tax, reservations, reports overbooking, providers/taxes/OTP/UI modules, Settings delivery-integrations labels, co-owner hint, working-plan toasts) so Simplified Chinese and Hindi match English leaf keys.

## [2.1.46] - 2026-07-25

### Fixed

- **Catalan UI strings:** Filled ~132 missing `ca.json` keys (auth OTP, orders/tax, products availability, reservations, reports overbooking, providers/taxes/OTP/UI modules, Settings delivery-integrations labels, co-owner hint, working-plan toasts) so Catalan matches English leaf keys.

## [2.1.45] - 2026-07-25

### Fixed

- **Bulgarian UI strings:** Filled 25 missing `bg.json` keys (`PRODUCTS.PRODUCT_IMAGE` and Settings delivery-integrations labels) so Bulgarian matches English leaf keys.

## [2.1.44] - 2026-07-25

### Fixed

- **French UI strings:** Filled ~149 missing `fr.json` keys (auth OTP, kitchen stations, settings taxes/providers/security/UI modules, reservations notes/overbooking, products tax/availability, orders/tax, and related menu/reports/working-plan strings) so French matches English leaf keys.

## [2.1.43] - 2026-07-25

### Fixed

- **German UI strings:** Filled ~91 missing `de.json` keys (auth OTP, settings taxes/providers/security, reservations notes/overbooking, products tax/availability, book validation, and related menu/orders/reports strings) so German matches English leaf keys.

## [2.1.42] - 2026-07-25

### Added

- **Waiting list Puppeteer smoke:** `npm run test:waiting-list` covers public `/waitlist/:tenantId` join (success path) and staff Reservations → Waitlist tab (`GET /waiting-list`), indexed in `docs/testing.md`.

## [2.1.41] - 2026-07-25

### Fixed

- **Spanish UI strings:** Filled ~15 missing `es.json` keys (book validation, working-plan toasts, reservation cancel/rate-limit, auth, menu customize, co-owner hint) and corrected the terms-of-service placeholder key typo so Spanish matches English leaf keys.

## [2.1.40] - 2026-07-25

### Changed

- **Features page Delivery card:** Satisfecho Delivery marketing copy now mentions zone-based fees and customer order tracking across all shipped locales, matching the shipped Delivery product.

## [2.1.39] - 2026-07-25

### Added

- **Demo waiting-list check:** `python -m app.seeds.check_demo_waiting_list` fails when tenant 1 lacks at least one `waiting` and one `notified` Waitlist row, so ops/preflight catch a dropped waiting-list seed instead of relying on `demo_tables_check=ok` alone.

## [2.1.38] - 2026-07-25

### Added

- **Demo delivery orders check:** `python -m app.seeds.check_demo_delivery_orders` fails when tenant 1 has no Satisfecho Delivery sample orders (soft-warns only if courier is unassigned), so ops/preflight catch a dropped Delivery seed instead of relying on `demo_tables_check=ok` alone.

## [2.1.37] - 2026-07-25

### Added

- **Demo courier user:** Tenant 1 seed / `reset_demo_data` / bootstrap now create a courier-role user when missing (defaults match courier Puppeteer smokes), so Satisfecho Delivery samples can assign courier and `out_for_delivery` after daily reset. Run: `python -m app.seeds.seed_demo_courier_user`.

## [2.1.36] - 2026-07-25

### Added

- **Demo delivery fee/zone settings:** Tenant 1 seed / `reset_demo_data` now sets a demo Satisfecho Delivery fee (250¢) and Madrid postal codes when unset, so public `/delivery/1` shows a fee and rejects out-of-zone codes after daily reset. Check: `python -m app.seeds.check_demo_delivery_settings`.

## [2.1.35] - 2026-07-25

### Fixed

- **Demo products seed for partial tenants:** `seed_demo_products` now fills missing default menu names on tenants that already have catalog/import rows (instead of skipping any non-empty tenant), and `check_demo_products` verifies tenant 1 has the full demo set.
- **Delivery checkout smoke harness:** Public `test-delivery-checkout.mjs` now waits for the real cart step (`ul.delivery-cart-list`) and the cart Continue control, so it no longer false-passes on menu “View cart / Ver carrito” copy and then fails opening the address step.

## [2.1.34] - 2026-07-25

### Added

- **Marketing artifact refresh helper:** `scripts/refresh-expired-marketing-artifacts.sh` detects expired or missing GitHub Actions artifacts for sites in `config/marketing-sites.json` and can re-dispatch each site’s Build workflow (`DRY_RUN=1` / `WAIT=1`) before Deploy (#309).
- **Orphan provider image cleanup:** Seed `python -m app.seeds.clear_orphan_provider_product_images` clears DB image refs when files are missing under `uploads/providers/`.

### Changed

- **README discoverability:** Added license/stars/last-commit and stack badges, a topics line, live demo CTA, a three-image screenshot collage (dashboard, kitchen, menu), and a Star History chart; screenshots index updated to match (#310).
- **Agent queue paths:** Live prompts, `TASKS-README`, archive helper examples, and `pos-cursor-loop` now point at `agents2/tasks/`; added `agents2/tasks/done/README.md` and main coder prompt `agents2/002-coder/CODER.md`.
- **Enhancement reviewer backlog pause:** Preflight emits `PAUSE new_backlog` when the NEW queue is deep so 008 stamps only and does not mint more tasks until the coder drains work.

### Fixed

- **Catalog provider images:** API responses only include provider product image URLs when the file exists on disk, so staff Catalog no longer hammers missing `/uploads/providers/...` paths with 404s.
- **Deploy marketing fetch:** Artifact download skips expired Actions artifacts, scans recent successful runs, and reports clear HTTP/expiry errors; sync verify checks `deploySubpath` index paths and missing files so Deploy to amvara9 fails with actionable guidance instead of opaque download failures (#309).

## [2.1.33] - 2026-07-25

### Added

- **Public marketing SEO:** Per-route titles, meta descriptions, canonical and Open Graph/Twitter tags for public pages; `robots.txt`, `sitemap.xml`, and share image; nginx serves crawl files as static assets (not the SPA shell); staff/auth routes are `noindex` (#307).

## [2.1.32] - 2026-07-23

### Added

- **Satisfecho Delivery zones, fees, and live tracking:** Restaurants can set a delivery fee, radius, and/or allowed postal codes; public checkout validates the address and includes the fee in payment totals; customers get a token-gated track page with live statuses (received → preparing → out for delivery → delivered) without maps (#306).

### Fixed

- **Public order token verify:** HMAC digests that contain `.` no longer fail intermittent token checks on public delivery flows.

## [2.1.31] - 2026-07-23

### Added

- **Demo waiting-list entries:** Tenant 1 seed / `reset_demo_data` now clears and reseeds a small Waitlist queue (waiting + notified) so staff Waitlist and public `/waitlist/1` stay populated after daily demo reset.

## [2.1.30] - 2026-07-23

### Added

- **Demo Satisfecho Delivery orders:** Tenant 1 seed / `reset_demo_data` now creates a small mix of paid and active Satisfecho Delivery samples (address/phone, optional courier when one exists) so Delivery, kitchen, and courier demos stay populated after daily reset.

### Changed

- **Committer version bumps:** Regenerating and staging `commit-hash.ts` via `get-commit-hash.js` is now required whenever `front/package.json` is bumped, so the landing footer and landing-version smoke stay aligned with the new semver.

## [2.1.29] - 2026-07-23

### Added

- **i18n locale leaf-parity check:** `scripts/check-i18n-locale-parity.py` compares every shipped UI locale to `en.json` and fails when sibling locales miss keys; documented in `docs/testing.md`, referenced from the ngx-translate Cursor rule, and optionally runnable warn-only from `go-ahead-loop.sh` via `I18N_PARITY_CHECK=1`.

### Changed

- **Public `/features` page:** Added July capability cards - waiting list, Satisfecho Delivery, order comments, restaurant groups, guided signup, SaaS trial/paywall, and platform oversight - with localized copy in all shipped locales.
- **Enhancement reviewer stamp:** Preflight now rotates `agents2/008-enhancement-reviewer/time-of-last-review.txt` when it exceeds a line cap (default 100), archiving older lines instead of letting the stamp grow without bound.

## [2.1.28] - 2026-07-23

### Added

- **Unpaid public delivery cleanup cron:** Documented amvara9 host cron (hourly UTC) and added `scripts/cleanup-unpaid-public-delivery-on-server.sh` so abandoned unpaid public Satisfecho Delivery checkouts are cleaned on all tenants (separate from tenant-1 demo reset). Cron is installed and verified on amvara9 (hourly UTC at `:15`).
- **SaaS paywall production enablement:** Ordered ops checklist in `docs/0052` (Stripe Price, webhook secret, grandfather check, flag flip, smoke) plus an amvara9 keep-off pointer in `docs/0001`; paywall stays off until operators follow the runbook.

### Fixed

- **Public Satisfecho Delivery checkout:** Catalog items from the public menu now create orders successfully - line IDs resolve `TenantProduct` → `Product` (still accepts legacy `Product.id`); regression pytest + delivery smoke cover create past cart (#304).

## [2.1.27] - 2026-07-23

### Added

- **Unpaid public delivery cleanup:** Ops can cancel abandoned unpaid Satisfecho Delivery guest checkouts past a 2h TTL (`python -m app.seeds.cleanup_unpaid_public_delivery`); staff-created delivery orders are never touched, and kitchen is not re-notified.

### Changed

- **Security review:** Residual risk for unpaid public delivery orders now documents the TTL cleanup seed and how to run it.

## [2.1.26] - 2026-07-23

### Added

- **Platform operator Delivery link:** Tenant detail Public pages now include a deep-link to Satisfecho Delivery checkout (`/delivery/{tenantId}`), with i18n labels and docs; the platform-operator smoke asserts the link.

## [2.1.25] - 2026-07-23

### Fixed

- **Demo tables seed:** Tenants with a partial T01-T10 set (especially tenant 1) are repaired on seed - missing names are created and wrong seat counts corrected - so `check_demo_tables`, Take Away, and demo/book smokes stay green (#305).

## [2.1.24] - 2026-07-22

### Added

- **Public Satisfecho Delivery checkout:** Guests can order delivery at `/delivery/{tenantId}` (menu → cart → address → pay) via `POST /public/tenants/{id}/satisfecho-delivery`; kitchen notify waits until Stripe/Revolut payment with `public_order_token` (#302). Follow-up: catalog menu IDs (`TenantProduct`) still need mapping on create (#304).
- **Daily demo data reset:** Documented amvara9 host cron (`0 4 * * *` UTC) and made `scripts/reset-demo-data-on-server.sh` executable so tenant 1 orders/reservations can refresh automatically.
- **Restaurant groups guide:** Documented multi-location restaurant groups (create/join/leave, share customers/products, Settings tab) in `docs/0054-restaurant-groups.md` and indexed it under Feature guides.

### Changed

- **Rate limiting ops doc:** `docs/0020` now lists waiting-list, public Satisfecho Delivery create, and marketplace delivery webhook limits (shared public-menu IP bucket) plus related env vars.

### Fixed

- **Demo data reset:** Clearing tenant 1 orders no longer fails on fiscal invoice / inventory FK rows; child rows are deleted before orders.
- **Delivery webhook:** `POST /public/webhooks/delivery/{token}` is rate-limited with the public-menu IP bucket and returns SlowAPI headers.

## [2.1.23] - 2026-07-22

### Added

- **SaaS signup paywall:** New restaurant signups can be required to start a free trial or subscribe before using the staff app (`/paywall`, 402 lock when enabled). Existing tenants stay grandfathered; paywall stays **off** by default (`SAAS_PAYWALL_ENABLED`) (#296).
- **SaaS Stripe webhook:** `POST /saas/webhook` verifies Stripe signatures and syncs trial/active/`past_due`/cancel without relying only on browser `confirm-checkout` (#296).
- **Paywall smoke test:** `npm run test:paywall` covers register → `/paywall` → trial → dashboard (skips cleanly when paywall is off).

### Changed

- **Security review:** Documented SaaS paywall middleware, platform Checkout, and signed billing webhook; residual risk is ops readiness before enabling the paywall in production (#296).

## [2.1.22] - 2026-07-21

### Fixed

- **ws-bridge build:** Pin Compose images to `pos-back` / `pos-ws-bridge` and build the bridge `FROM pos-back` via Compose `additional_contexts`, so clones named `pos` (not `pos2`) no longer fail resolving `pos2-back`; CMD remains `uvicorn main:app` on **8021** (#303).

## [2.1.21] - 2026-07-21

### Added

- **Courier status actions:** On `/courier/orders/{id}`, couriers can **accept**, **reject**, **mark picked up** (`out_for_delivery`), and **mark delivered**; `POST /courier/orders/{id}/actions` keeps Order/OrderItem status aligned with kitchen (#301).

## [2.1.20] - 2026-07-21

### Added

- **Courier Mine tab:** Couriers see staff-assigned deliveries on `/courier` (**Mine**) with address, customer, phone, and totals; **Available** shows unassigned open orders; list API includes assignment fields; refresh control on the courier home (#300).

## [2.1.19] - 2026-07-21

### Added

- **Staff Satisfecho Delivery UI:** On `/staff/orders`, staff can create delivery orders (address required, optional courier), filter a **Delivery** tab with channel badges, and edit address/courier via the existing delivery API; `GET /users/couriers` feeds the assign dropdown (#299).

## [2.1.18] - 2026-07-21

### Removed

- **Marketing / Gustazo:** Stopped serving and syncing the Gustazo marketing SPA from POS - removed from **`config/marketing-sites.json`**, deleted **`front/sites/gustazo/`**, dropped Gustazo-only deploy smoke and legacy fetch wrappers; remaining marketing sites continue via the generic sync (#298).

## [2.1.17] - 2026-07-20

### Added

- **Satisfecho Delivery orders:** Staff can create and update first-party delivery orders (channel, address, phone, optional courier) via the API; kitchen/order lists distinguish them from table orders, and courier list/detail return the real delivery address and phone instead of nulls (#297).

## [2.1.16] - 2026-07-14

### Added

- **Platform operator portal:** Tenant list and detail pages for operators - owner/staff contact emails, activity stats (products, tables, users, orders, reservations), and links to each tenant's public menu, booking, and waitlist pages at **`/platform/tenants/{id}`** (#292).

### Changed

- **Platform operator dashboard:** All-tenants table with owner contact and public-menu shortcuts; recent logins show user email and tenant name with links to tenant detail (#292).

## [2.1.15] - 2026-07-13

### Fixed

- **Deploy to amvara9 (GitHub Actions):** CI now connects over SSH port **60022** (amvara9 default) instead of port 22 - `ssh-keyscan`, `ssh`, and marketing-site `rsync` all honor optional repository Variable **`DEPLOY_SSH_PORT`**; restores checkout, bundle sync, and post-deploy smoke after the server moved SSH off port 22 (#294).

### Changed

- **Reservation user guide:** `docs/0011-table-reservation-user-guide.md` now documents the waiting list - guest flow at **`/waitlist/:tenantId`**, the link from **`/book/:tenantId`**, staff queue actions on **`/reservations`**, and local/production URL examples; **`README.md`** pointers updated to match (#282).
- **Release / production:** Promoted **`development` → `master`** and deployed to amvara9 (**satisfecho.de**) - live **2.1.15** (#295).

## [2.1.14] - 2026-07-12

### Added

- **Platform operator portal:** SaaS operators sign in at **`/platform/login`** (platform auth scope) and view a read-only dashboard - tenant count, sign-ups in the last 30 days, login activity (24h and 7d), and tables of recent tenants and logins; accounts use the **`platform_operator`** role and are provisioned via **`ensure_platform_operator`** seed + env (#292).

### Changed

- **Staff sidebar:** **Customers (Invoice)** (`/customers`) now appears under **Operations** alongside tables and kitchen/bar displays instead of under Catalog & inventory - the Operations group also shows when customers is the only visible sub-item (#290).
- **Agent loop:** Weekly **enhancement reviewer** (agent **008**) scans docs/changelog drift, demo seed health, and the task queue - emits preflight signals and creates up to three **`FEAT-0-*`** / **`NEW-0-*`** follow-up tasks; **`pos-cursor-loop.sh`** adds an **`enhancement`** step (#291).
- **Release / production:** Promoted **`development` → `master`** and deployed to amvara9 (**satisfecho.de**) - live **2.1.14** (#293).

## [2.1.13] - 2026-07-12

### Added

- **Restaurant groups:** Multi-location operators can create a restaurant group with a join code and optionally share billing customers and products across linked tenants - sibling locations see shared data read-only; Settings includes a **Restaurant group** tab for owners (#283).
- **Staff sidebar:** Grouped navigation with collapsible sections (**Operations**, **Planning**, **Catalog & inventory**, **Administration**) - primary links (Home, My shift, Orders) stay top-level; groups hide when all child modules are disabled (#287).

### Changed

- **New signups:** Fresh restaurants get a tighter default navigation - **Tables**, **Reservations**, and **Kitchen & bar** on; **Working plan**, **Product catalog**, **Inventory**, **Contracts**, and **Users** off - existing tenants are unchanged (#288).
- **Release / production:** Promoted **`development` → `master`** and deployed to amvara9 (**satisfecho.de**) - live **2.1.13** at **`a8bfe7f9`** via manual SSH after GitHub Actions **deploy-amvara9** could not reach the server (SSH refused from runners); post-deploy smoke passed for waitlist, signup wizard, order comments, and **`/api/health`** (#285, #289).

## [2.1.12] - 2026-07-12

### Added

- **Order comments:** Guests can add optional free-text notes per cart line and for the whole order on the table menu - comments appear on the current-order tracker, kitchen and bar displays (highlighted), and staff order cards with inline edit (#284).
- **Guided signup:** New multi-step restaurant onboarding at **`/register`** and **`/signup`** - collect address, phone, and maps link; confirm default starter beverages (coffee, Coca Cola, water) with prices; optional product photos; finish with a QR code for the public menu (#286).

## [2.1.11] - 2026-07-12

### Added

- **Waiting list:** Guests can join a tenant waiting queue with name, party size, and phone - public form at **`/waitlist/:tenantId`** and a link from **`/book/:tenantId`** when no table is available; staff manage the queue on **`/reservations`** (Waiting list tab) with mark notified, book table, seated, and cancel actions (#282).

## [2.1.10] - 2026-07-07

### Fixed

- **Demo Take Away menu:** Beverages no longer show wrong catalog images and descriptions (e.g. Coca Cola with a beer photo) - demo product linking now matches catalog names only, repairs mismatched links from prior round-robin runs, and clears stale `Product` image/description backfills when no catalog link remains (#280).

### Changed

- **Release / production:** Promoted **`development` → `master`** (including hotfix for stale demo product backfills) and confirmed green **Deploy to amvara9** on production (**satisfecho.de**) - live **2.1.10** at **`f0433b5a`** (#281).

## [2.1.9] - 2026-07-06

### Fixed

- **Table menu:** Guests opening the ordering menu via table QR or the landing **Take Away** demo no longer see each dish twice - `GET /menu/{table_token}` now skips legacy `Product` rows already represented by linked `TenantProduct` entries, matching the public-menu dedup from #258 (#278).

### Changed

- **Release / production:** Promoted **`development` → `master`** and confirmed green **Deploy to amvara9** on production (**satisfecho.de**) - live **2.1.9** includes the table-menu dedup fix (#279).

## [2.1.8] - 2026-07-02

### Added

- **Features page:** New public **`/features`** route lists Satisfecho capabilities in four groups (guest experience, operations, business, platform) - QR menu, kitchen and bar displays, shift planning, online payments, inventory, courier portal, and more - with navigation from the landing page and localized copy in all locale files.
- **Marketing / Ariba Döner:** Registered **satisfecho.de/ariba-doner/es/** - manifest entry for **`090_aribakebab`** (slug **`ariba-doner`** matches SPA **`baseHref`**; artifact **`ariba-doner-satisfecho-deploy`**; **`deploySubpath`** **`es`**).
- **Marketing / Amigo Kebab:** Registered **satisfecho.de/amigo-kebab/es/** - manifest entry for **`089_amigokebab`** (slug **`amigo-kebab`** matches SPA **`baseHref`**; artifact **`amigo-kebab-satisfecho-deploy`**; **`deploySubpath`** **`es`**).
- **Marketing / La Bella Toscana:** Registered **satisfecho.de/labellatoscana/es/** - manifest entry for **`060_labellatoscana`** (slug **`labellatoscana`** matches SPA **`baseHref`**; artifact **`labellatoscana-satisfecho-deploy`**; **`deploySubpath`** **`es`**).
- **Marketing / Pizza Luna:** Registered **satisfecho.de/pizzaluna/es/** - manifest entry for **`087_pizzalluna`** (slug **`pizzaluna`** matches SPA **`baseHref`**; artifact **`pizzaluna-satisfecho-deploy`**; **`deploySubpath`** **`es`**).
- **Marketing / Rico Kebab:** Registered **satisfecho.de/rico-kebab/** - manifest entry for **`088_ricokebab`** (slug matches SPA **`baseHref`** `/rico-kebab/`; artifact **`rico-kebab-satisfecho-deploy`**).
- **Demo tables:** **`seed_demo_tables`** idempotently ensures a **Take Away** table on tenant 1 so visitors can try guest ordering from the public landing demo without a physical table QR.

### Fixed

- **Products / categories:** Translated category strings (e.g. **Entrantes**, **Plat principal**, **Vorspeisen**) are normalized to canonical English keys on product create/update, bulk import, and catalog merge - staff no longer see duplicate category options for the same logical category; existing data is repaired idempotently on migrate (#265).
- **Products / categories:** Staff **Products** category dropdowns and **Product categories** now always list all five standard categories (Starters, Main Course, Desserts, Beverages, Sides) even when the tenant has no products yet - `GET /catalog/categories` seeds empty subcategory lists for missing standard keys in fixed order (#263).
- **Marketing / Rico Kebab:** Corrected manifest and **`front/sites/`** slug from **`ricokebab`** to **`rico-kebab`** so paths match production **`/rico-kebab/`** and the SPA **`baseHref`** (`088_ricokebab`).
- **Marketing / Rico Kebab:** Sync **`rico-kebab-satisfecho-deploy`** into **`front/sites/rico-kebab/es/`** (manifest **`deploySubpath`**) so **`/rico-kebab/es/`** serves the current bundle instead of a stale root-only sync (`088_ricokebab` #2).
- **Marketing / Boss Kebab:** Restored **satisfecho.de/bosskebabypizzeria/** - `baseHref` and deploy paths now match the live slug so Angular scripts and styles load instead of 404 (blank page) after marketing build and amvara9 sync (`085_Bosskebabypizzeria` #1).

### Changed

- **Landing and features pages:** Extracted the dark marketing footer (bottom CTA, account/partners/support links, version bar) into a shared component - **`/features`** now shows the same footer as the home page instead of a minimal back-home strip.
- **Landing page:** Hero headline now leads with **“Reduce your application costs by 50%”** and a subtitle about replacing multiple single-purpose apps with one open-source platform; the features preview section links to the full **`/features`** page.
- **Landing page:** Restructured the site footer - bottom CTA, grouped **Account / Partners / Support** link columns, and version bar now share one dark footer block (no fixed overlay); QR demo card keeps a single **Open menu** action; new footer section labels in all locale files.
- **Landing page:** Redesigned the **For guests** section with a dark two-column layout - clearer table-name label, **Try demo: Take Away** one-click ordering, and new localized strings in all locale files; table lookup and multi-restaurant picker behaviour unchanged.
- **Contact us:** **Contact us** mailto links on login, register, and provider auth pages now use **hello@satisfecho.de**, matching the landing footer and current support address.
- **Landing page:** Redesigned the public home with a dark gradient hero, navigation bar, feature cards, and a dedicated **QR demo** section - scannable code for tenant 1's live public menu with step-by-step copy, Book/Login actions, and localized strings in all locale files; guest table lookup and footer links unchanged.
- **Repository:** Removed a committed diagnostics zip archive from the repo root and added **`diagnostics_*.zip`** to **`.gitignore`** so local diagnostics dumps are not tracked in version control (#267).
- **Marketing / Wimpi:** Removed carta and booking CTAs from **satisfecho.de/wimpi/es/** per venue request after marketing build and amvara9 deploy (`083_wimpi`).
- **Public menu API:** `GET /public/tenants/{id}/menu` groups sections by **subcategory** when set (e.g. Carta principal, Ensaladas); otherwise by the **localized** standard category label (Desserts → Postres for `lang=es`) - marketing sites and `/public-menu/:id` show restaurant-style section titles instead of raw English category keys.
- **Marketing / Wimpi:** Updated Google reviews copy on **satisfecho.de/wimpi/es/** - **4,8 / 5 · 239 valoraciones** (was 4,7 / 102) to match the current Google listing after marketing build and amvara9 deploy (`083_wimpi` #2).
- **Agent loop:** Per-step wall-clock limits on **`cursor-agent`** in **`agents2/pos-cursor-loop.sh`** (default **25** minutes; tester **32** minutes for deploy polling) so a hung step does not block the whole cycle - on timeout the orchestrator logs and continues; **`TESTING-`** / **`WIP-`** tasks are retried on the next pass. Disable with **`AGENT_CURSOR_TIMEOUT=0`**.
- **Marketing / Gustazo:** Removed gallery image **`local-04`** from live **satisfecho.de/gustazo/** after **`gustazo-dist`** bundle sync (`040_gustazo` #1).
- **Agent tasks:** **`move-agent-task-to-done.sh`** now parses **`CLOSED-MKT-<repo>-<issue>-…`** filenames when archiving marketing tasks to **`agents2/tasks/done/`**.
- **Marketing / Wimpi:** Mobile opening-hours layout on **satisfecho.de/wimpi/es/** - short weekday labels (LUN-DOM), wrapped rows on narrow viewports, full names from 720px up (`083_wimpi` #1).
- **Agent loop:** Added **005 marketing repos reviewer** - preflight scans **`satisfecho/NNN_slug`** org repos for new sites, bundle updates, and untracked issues; registers **`config/marketing-sites.json`** and **`front/sites/<slug>/`**, can trigger **Deploy to amvara9**, and queues **`FEAT-MKT-*`** tasks for the feature coder. Wired into **`agents2/pos-cursor-loop.sh`** with gating env vars; **`010-feature-coder.md`** documents marketing-repo work.
- **Release / production:** Promoted **`development` → `master`** and confirmed green **Deploy to amvara9** on production (**satisfecho.de**) - live **2.1.8** at merge **`de9faf4f`**.

## [2.1.7] - 2026-06-29

### Added

- **Courier portal (Phase 2):** Couriers see a mobile-friendly delivery order list after login - **Available**, **Mine**, and **Completed** tabs with status badges and item summaries; tap an order for detail (customer, pickup context, notes, line items, total). New **`GET /courier/orders`** and **`GET /courier/orders/{id}`** APIs are tenant-scoped for delivery orders; **Mine** stays empty until assignment ships in a later phase (#275).

### Changed

- **Landing page:** Public home now shows a single **Restaurant Demo** card for tenant 1 instead of listing every registered restaurant - localized title via **`LANDING.RESTAURANT_DEMO_NAME`**; Book, login, and public-menu QR links still target tenant 1 (#276).
- **Release / production:** Promoted **`development` → `master`** and confirmed green **Deploy to amvara9** on production (**satisfecho.de**) - live **2.1.7** at merge **`34e1eed4`** (#277; includes courier order list #275 and landing demo filter #276).

## [2.1.6] - 2026-06-22

### Fixed

- **Courier / auth:** Aligned production **`user.role`** column from legacy PostgreSQL enum **`userrole`** to **`user_role`** so **`courier`** role queries succeed - **`POST /api/token?scope=courier`** no longer returns **500** after migrate (#273).

## [2.1.5] - 2026-06-21

### Added

- **Courier portal (Phase 1):** New **Courier** role for tenant-scoped delivery drivers - owners/admins assign it in **Users**; couriers sign in at **`/courier/login`**, land on a placeholder **`/courier`** home, and use **`GET /courier/me`** for profile and tenant context; route guards keep couriers off staff pages and staff off courier routes (#270).
- **Pricing helper:** Optional per-serving ice, lemon, and other garnish costs in a visible **Garnishes** section - amounts combine with **Extra fixed cost** before pour-cost or margin calculation (#269).

### Fixed

- **Working plan / schedule:** Staff with `schedule:write` who are not owner or admin can create, edit, delete, and bulk-assign **only their own** shifts - cross-user writes return 403 on the API and edit/delete controls are hidden for others' shifts in **Working plan** (#271).

### Changed

- **Release / production:** Promoted **`development` → `master`** and deployed to amvara9 (**satisfecho.de**) - live **2.1.5** (#272; includes courier portal #270, pricing helper #269, schedule write auth #271).

## [2.1.4] - 2026-06-01

### Fixed

- **Products / subcategories:** Custom subcategories added on **Products → Categories** now persist after reload and appear in the product add/edit and bulk-import subcategory dropdowns for that category (#260).

## [2.1.3] - 2026-06-01

### Fixed

- **Products:** Image upload failures (e.g. file too large) now show an inline error in the add/edit form instead of only in the browser network tab (#259).
- **Settings / tenant purge:** **Delete restaurant permanently** now commits the database transaction - previously the API returned success but the tenant was rolled back and remained in the database.

### Changed

- **Image uploads:** Raised server and client upload limit from 2MB to **5MB** for product images and tenant logos; larger files are still compressed after upload via existing Pillow optimization (#259).

## [2.1.2] - 2026-06-01

### Changed

- **Public menu:** Category sections on **`/public-menu/:tenantId`** collapse and expand via an accessible accordion (keyboard-friendly toggle, **`aria-expanded`**) (#258).
- **Public menu:** Category headings follow the selected UI language (e.g. **Bebidas** in Spanish instead of raw API English) using existing product category i18n keys and new **`PUBLIC_MENU.*`** strings in all nine locales (#258).

### Fixed

- **Public menu:** Each product appears once when it is linked both as an active tenant product and a legacy **`Product`** row - public menu API dedupes before grouping (#258).

## [2.1.1] - 2026-06-01

### Added

- **Users / support access:** Owners and admins can grant temporary Administrator access to **`support@satisfecho.de`** from **Users** via **Add Satisfecho support** - pre-filled create or edit modal, **Support** badge on the user card, and guidance hints in all locales (#257).

## [2.1.0] - 2026-06-01

### Added

- **Landing / public menu:** Scannable QR code on each restaurant card on **`/`** opens a read-only **`/public-menu/:tenantId`** page (grouped menu, language picker, tenant branding) via the public menu API (#254).
- **Public API / marketing:** Read-only **`GET /public/tenants/{tenant_id}/menu`** for external marketing sites - grouped categories, optional **`lang`** query, tenant currency and price formatting, product images; no auth (#250).

### Changed

- **Landing / public menu:** Each tenant QR on **`/`** is now a link - desktop visitors can click through to **`/public-menu/:tenantId`** (same URL as scan); hint copy mentions scan or click and the link has a localized accessible name in all nine locales (#255).
- **Release / production:** Promoted **`development` → `master`** and confirmed green **Deploy to amvara9** on production (**satisfecho.de**) (#253). Closes the pending promotion noted for #252.

### Fixed

- **CI / amvara9 deploy:** **Deploy to amvara9** uses forced checkout and **`git clean -fd`** on the server so a dirty working tree (e.g. local edits to **`front/nginx.conf`** or marketing bundles) no longer blocks branch reset during CI (#253).
- **Staff UI / sidebar:** Mobile nav scroll no longer jumps back to the top after changing staff routes (#215).

## [2.0.87] - 2026-06-01

### Added

- **Landing / public menu:** Added a scannable QR code on each restaurant card on **`/`** that opens a read-only **`/public-menu/:tenantId`** page (grouped menu, language picker, tenant branding) using the existing public menu API (#254).

## [2.0.86] - 2026-05-29

### Added

- **Public API / marketing:** read-only **`GET /public/tenants/{tenant_id}/menu`** for external marketing sites - grouped categories, optional **`lang`** query, tenant currency and price formatting, product images; no auth; same product visibility rules as the table menu (#250).

### Fixed

- **Staff UI / sidebar:** mobile nav scroll no longer jumps back to the top after changing staff routes - **`ngOnDestroy`** no longer overwrites the saved scroll position with zero when the drawer closes (#215).

## [2.0.85] - 2026-05-28

### Added

- **Products / pricing helper:** modal from **Calculate ideal price** on the product form - **recipe/cost** flow (`GET /api/pricing/product/{id}/suggest`) using recipe cost via `calculate_product_cost` or `Product.cost_cents`, and **container simulator** (`POST /api/pricing/simulate`) with unit conversion; pour cost / margin / markup targets, waste, fixed extra, rounding; **Use this price** fills the price field only. Backend **`pricing_service.suggest_price`**, **`pricing_routes`**, pytest **`tests/test_pricing_service.py`**. New **`PRICING.*`** strings in all nine locale files (#209).
- **Login / tenant picker:** staff login now shows the selected restaurant name and logo when opened from `/login?tenant=…`, with a link back to choose a different restaurant (#206).
- **Fiscal invoicing (Spain / VeriFactu preparation):** per-tenant **`fiscal_mode`** (off / test / live), **`fiscal_invoice`** table with series and sequential numbering, **POST/GET `/orders/{id}/fiscal-invoice`** (stub AEAT payloads; no production AEAT HTTP call), **Settings → Payments** fiscal section, and **Print Factura** / edit-order print with **QR + disclaimer** when fiscal mode is on (#203).
- **Kitchen / bar displays:** header control to enter **browser fullscreen** (Fullscreen API with `webkit` / `moz` / `ms` fallbacks); exit via the same control, Escape, or leaving the page. Shared **`/kitchen`** and **`/bar`** view (`KitchenDisplayComponent`) (#202).
- **Settings / marketing - social posts (admin):** **Social posts** tab - compose **image + caption**, **Meta OAuth** (tokens encrypted server-side), **Facebook Page** and **Instagram Business** channels (IG needs **`PUBLIC_APP_BASE_URL`** for Graph image URL), **publish now / schedule**, **history** with per-channel status; background worker publishes due posts (#199).
- **Settings / delivery marketplaces (admin):** **Integrations** tab for third-party delivery brands; per-tenant **encrypted** API credentials, **test connection** (stub adapters for Uber Eats, Glovo, Deliveroo + sandbox), **catalog mapping** (external item id → POS product), **event log**, and **webhook ingest** URL. Ingested orders use the same **Order** / kitchen flow (no `table_id`); list as **Delivery** in the orders UI (#198).
- **Products / bulk import:** staff **JSON** bulk import (paste or file) with a read-only **preview** and explicit **confirm** before any rows are saved; optional menu-photo **vision** path feeds the same preview. Preview rows use **category** and **subcategory** dropdowns aligned with the single-product form (#242, #244).
- **Inventory:** **centiliter (cl)** volume unit - migration, API enum, unit pickers in inventory, purchase orders, and pricing helper (#214).

### Fixed

- **Public API / tenant discovery:** **`GET /public/tenants`** returned **500** on production when migration **`20260501120000_fiscal_invoice_verifactu`** was pending (ORM loaded **`tenant.fiscal_mode`** before columns existed). Migration SQL is now idempotent (**`IF NOT EXISTS`**); repair partial DBs with **`python -m app.migrate --sync-idempotent`** if needed (#211).
- **Products / bulk import:** **`POST /products/bulk-import/preview-json`** returned **500** under **`@admin_user_limit()`** because slowapi could not inject rate-limit headers on async handlers without a Starlette **`Response`** parameter (#243).

### Changed

- **Security / HTTP headers (production):** nginx **`server_tokens off`** in **`front/nginx.conf`** (prod image) and HAProxy **`http-response del-header Server`** on the public prod frontend so responses no longer expose **`Server: nginx/1.x`** (#210).
- **Dashboard / sidebar:** the home **Settings** card and the sidebar **Settings** entry now use the **same gear icon** and the **same translated title** in every locale (aligned `DASHBOARD.SETTINGS_TITLE` with `NAV.SETTINGS` where they differed) (#208).
- **Frontend / dependencies:** aligned **`@angular/cli`**, **`@angular/build`**, and **`@angular/ssr`** to **21.0.6** and refreshed **`front/package-lock.json`** so the **`@angular/build`** peer dependency **`@angular/ssr@^21.0.6`** is satisfied (previously **21.0.5**).
- **Settings / marketing - Social posts:** compose area uses a **secondary button + filename** (hidden file input) and preview below, matching other image pickers; **Publish immediately** is a standard inline checkbox row without the global full-width input styling on the control (#201).
- **Settings / marketing - Social posts:** section cards (**Connected networks**, **Compose**, **History**), image preview with remove, taller caption field, helper text under controls, disabled-state hint for publish/schedule, and responsive history table (#200).
- **Staff UI / sidebar:** tenant **Settings → name** shows on its **own line below** version and commit hash (muted, slightly smaller than version); top logo line is **POS** only; long names ellipsis with full text in `title`. Mobile header stacks **POS** then org name (#197).
- **API / rate limiting:** centralized SlowAPI helpers in **`back/app/rate_limits.py`**; **`admin_user_limit`** on included routers (**`/inventory`**, **`/reports`** (incl. attendance Excel), **`/staff-contracts`**, **`/staff-contract-templates`**, **`/tenant/data-export`**, **`/tenant/purge`**); **`public_menu_ip_limit`** on public tenant discovery (**`/public/tenants*`**, **`/public/legal-urls`**) and **`GET /internal/validate-table/{table_token}`**. **`docs/0020-rate-limiting-production.md`** updated (#193).
- Repository: ignored **`claude-session.log`** and **`agents2/001-gh-reviewer/time-of-last-review.txt`** (001 reviewer local stamp) so routine agent runs do not produce recurring diffs; stopped tracking the stamp file in Git.
- Agents: **`agents2/pos-cursor-loop.sh`** committer defaults **`AGENT_COMMITTER_USE_CURSOR=1`** - **`040-committer.md`** via **`cursor-agent`** commits finished work with a human-readable **`CHANGELOG.md`**, **`Refs #N`** in the message, and **`scripts/link-commit-to-github-issues.sh`** comments on linked issues after push; stamp-only **`agents2/001-gh-reviewer/time-of-last-review.txt`** still commits locally (**`AGENT_COMMITTER_LOCAL`**).
- Agents: **`AGENT_001_LOCAL_LOG_REVIEWER`** (default on): **`agents2/pos-cursor-loop.sh`** skips **`cursor-agent`** for **001** when only Docker log heuristics fire and **`G001_GH_OK=1`** with zero untracked issues; appends a stamp to **`agents2/001-gh-reviewer/time-of-last-review.txt`**; digest and Ollama triage stay local. **`AGENT_001_LOCAL_LOG_REVIEWER=0`** restores **`cursor-agent`** for that case. **`have_cursor_agent`** is checked only when the gate would invoke **`cursor-agent`**.
- Agents: 001 log triage (**`scripts/agent-ollama-log-triage.sh`**): **Ollama first** by default, then llama.cpp (**`AGENT_001_LLAMA_CPP_FIRST=1`** restores llama-first); one **alternate-backend** attempt if the primary reply is ambiguous; stricter **SKIP**/**ESCALATE** prompt and last-word parse; default **`OLLAMA_MODEL`** **`Gemma4:latest`** (loop passes it explicitly); optional **`AGENT_001_LOG_TRIAGE_DEBUG=1`**; **`docs/agent-loop.md`** updated for triage order and when **`cursor-agent`** still runs for **001**.
- Agents: GitHub reviewer (001) recorded latest preflight run in `agents2/001-gh-reviewer/time-of-last-review.txt`.
- Tables floor plan: payment chip on the SVG aligned with the bottom of the table shape; pill and label scale on very small shapes (#188).
- **Products / pricing helper:** modal restyled with design tokens and labeled sections; **plain labels** with **`field-hint`** copy, dynamic strategy hints, and **More options** for advanced fields; container **quantity + unit** paired on one row (#213, #232, #233).
- **Products:** price fields use a flex currency cell so the symbol no longer overlaps digits in narrow columns or at high zoom (#231).
- **Products:** standard subcategory codes (e.g. Fish, Meat) show translated labels in filters, forms, and menu; custom tenant subcategory names stay unchanged (#234).
- **Inventory / purchase orders:** status **help panel** (ⓘ) on list and detail describing all six statuses, with a **44×44** toggle and partial-receipt hint in the receive modal (#225, #226).
- **Inventory:** corrected and added i18n for PO placeholders, expected delivery column, detail labels, unit/category dropdowns, friendlier reorder copy, and transaction-type badges in **Recent transactions** (#216-#220, #228).
- **Inventory / purchase orders:** create modal **Order total** updates live with line edits; **Submit → Approve → Receive** and **cancel** wired on list and detail; status badges share one stylesheet (#223, #224, #229).
- **Inventory:** amounts format with the tenant **`currency_code`** via **`Intl`** instead of a hardcoded **`$`** (#222).
- **Inventory:** adjust-stock modal uses segmented controls instead of stretched native radios (#221).
- **Tables / floor plan:** new tables get non-overlapping default positions with an **overlap** hint on the canvas; **zoom** controls moved clear of the shape palette; palette shape names translated; long seat labels ellipsis inside the sidebar (#238-#240).
- **Tables / tiles:** equal-height cards with side-by-side session actions; **joined** groups use compact collapsible member rows with per-table QR (#236, #237).
- **Tables / floor plan:** failed **table-join** API restores the pre-drag layout instead of leaving tables stacked (#235).
- **Kitchen / bar display:** background poll and WebSocket refresh no longer show full-page loading or close open item-status dropdowns (#230).
- **Reservations / public book:** choosing **today** defaults to the **next bookable** quarter-hour, not a past morning slot; same-day hint in all locales (#241).
- **Staff UI:** data-entry modals no longer close on accidental backdrop click; lightweight confirmation dialogs still dismiss on backdrop (#227).
- **Staff UI / sidebar:** sidebar navigation scroll position preserved across staff route changes (#215).

### Fixed

- **Login (staff):** sign-in is no longer blocked when **iOS Safari / Keychain** autofills email and password without updating the reactive form; values are synced from the inputs on submit before validation, the submit button stays available when the form is not loading, and invalid empty submit shows field hints instead of a silent no-op (#204).

- **Landing / mobile:** public **`/`** layout on narrow viewports - language picker sits in the hero toolbar, value bullets stack at a consistent width, and the table-code input row no longer overflows (~320px+); wide desktop layout unchanged (#207).

- **Delivery integrations / webhooks:** creating order lines from marketplace payloads resolved **`Product`** via **`exec(select(...)).first()`**, which could return a SQLAlchemy **`Row`** and broke **`price_cents`** access; loading by primary key restores webhook ingest (**#198**).

- Tables / payments: `GET /tables/with-status` preserves **`payment_status: pending`** when kitchen orders are ready or completed and a bill was still relevant; improved detection of active order and `bill_requested_at` (#189).
- Orders / tables: staff **mark paid** and **finish order** no longer cleared `bill_requested_at`, so after **unmark paid** the floor plan still showed **payment pending** when a bill had been requested (#190).

## [2.0.84] - 2026-04-21

### Added

- **Reservations / opening hours:** database-backed **planned weekly patterns** (effective from a date) and **date-range overrides** (closed or alternate weekly-style hours); staff manage entries under **Settings → Opening hours**. Public `/reservations/book-*` endpoints and reservation validation resolve **effective hours per calendar date** (#194).

## [2.0.83] - 2026-04-21

### Fixed

- **Marketing deploy:** **`sync-all-marketing-sites.sh`** honors **`MARKETING_VERIFY_NO_PLACEHOLDERS=1`** (set in **`deploy-amvara9`** fetch step): if any **`config/marketing-sites.json`** slug still has **`bundle not loaded`** after sync, the workflow **fails** instead of deploying placeholders. Typical cause: PAT scoped only to **`040_gustazo`** while **`010_antillana`** and other repos need **Actions** artifact access.

### Changed

- **Documentation:** **`config.env.example`** - PAT must cover **every** listed marketing repo, not Gustazo alone.

## [2.0.82] - 2026-04-21

### Changed

- **CI / amvara9:** **`deploy-amvara9`** runs on **push to `master`** only (**`workflow_dispatch`** unchanged); **removed** **`development`** from **`on.push`** so commits to **`development`** no longer trigger deploy or front/back builds.

## [2.0.81] - 2026-04-21

### Fixed

- **Deploy (amvara9) / marketing:** **rsync** of **`front/sites/`** now runs **after** **`git reset --hard`** on the server. Previously, reset restored committed **placeholders** and **overwrote** the CI-fetched bundles, so production (e.g. **`/gustazo/`**) served the stub page. **Deploy** still needs **`GUSTAZO_ARTIFACT_TOKEN`** (or **`MARKETING_ARTIFACT_TOKEN`**) in GitHub for the “Fetch marketing” step. **Smoke** warns if Gustazo HTML still contains **“bundle not loaded”**.

## [2.0.80] - 2026-04-21

### Fixed

- **Production nginx:** **`marketing-sites.generated.conf`** is written to **`/etc/nginx/snippets/`**, not **`conf.d/`**. Files under **`conf.d/*.conf`** are merged at **`http`** context; **`location`** blocks there are invalid (**`directive is not allowed here`**). **`default.conf`** now **`include`**s the snippets file only inside the **`server`** block.

## [2.0.79] - 2026-04-21

### Fixed

- **Production nginx:** **`include`** for marketing static sites now uses an absolute path (see **2.0.80** for **`conf.d`** vs **`snippets`**). The previous relative **`include marketing-sites.generated.conf`** resolved to **`/etc/nginx/marketing-sites.generated.conf`** and nginx failed to start (**`open() … failed (2: No such file or directory)`**), **`pos-front`** restarted in a loop, HAProxy **`frontend_backend`** returned **503** on **`/`**.

## [2.0.78] - 2026-04-21

### Changed

- **Production (amvara9):** Promotes the current **`development`** line, including multi-repo **marketing** static sites (**`front/sites/<slug>/`**, generated nginx locations, deploy-time **`sync-all-marketing-sites.sh`** with **`MARKETING_ARTIFACT_TOKEN`**) as documented in **2.0.76** and **2.0.77**.

## [2.0.77] - 2026-04-21

### Changed

- **Marketing:** **`config/marketing-sites.json`** aligned with **satisfecho** GitHub org repos **`010_antillana`**, **`020_dilruba`**, **`030_flamanapolitana`**, **`040_gustazo`**, **`050_hakone`** (paths **`/antillana/`** … **`/hakone/`**); **`040_gustazo`** artifact **`gustazo-dist`**, branch **`main`**. Placeholder **`front/sites/<slug>/`** trees for packaging and nginx generation.

## [2.0.76] - 2026-04-20

### Added

- **Marketing SPAs** (repos named **`NNN_slug`**, three digits + underscore): **`config/marketing-sites.json`** lists **`slug`**, **`repo`**, **`branch`**, **`artifact`**, optional **`cloneDir`**, and **`autoDiscoverSiblingRepos`** to scan **`POS_REPO_ROOT/../*`** for **`^[0-9]{3}_*/package.json`**. **`scripts/sync-all-marketing-sites.sh`** fills **`front/sites/<slug>/`** from GitHub Actions artifacts (**`curl`/`jq`**, token **`MARKETING_ARTIFACT_TOKEN`** with fallbacks **`GUSTAZO_ARTIFACT_TOKEN`** / **`GH_TOKEN`**) or runs **`ng build`** in a sibling clone with **`--base-href /<slug>/`**. **`flatten-marketing-for-angular.sh`** mirrors into **`front/marketing-flat/<slug>/`** for **`development-no-ssr`**; **`front/scripts/generate-marketing-nginx-include.sh`** emits nginx **`location`** blocks at **prod image** build.
- **`scripts/fetch-marketing-artifact.sh`** - generic artifact download; **`scripts/fetch-gustazo-artifact.sh`** remains a thin wrapper for **`front/sites/gustazo`**. **`scripts/sync-gustazo-for-dev.sh`** delegates to **`sync-all-marketing-sites.sh`**.
- **Local dev**: optional sync on **`pos-front` start** via **`SYNC_MARKETING_ON_START`** (fallback **`SYNC_GUSTAZO_ON_START`**). **`docker-compose.dev.yml`** continues to mount **`./scripts`** and **`.:/repo`** with **`POS_REPO_ROOT=/repo`**.

### Changed

- **Deploy (amvara9)**: workflow runs **`sync-all-marketing-sites.sh`** and **rsync**’s **`front/sites/`** to the server before build; **`Dockerfile.prod`** copies **`front/sites`** to **`/usr/share/nginx/html/sites/`** and includes generated per-slug nginx config; **`nginx.conf`** no longer hard-codes Gustazo-only locations.
- **`docker-compose.yml`**: documents **`MARKETING_ARTIFACT_TOKEN`**; **`config.env.example`** comments updated accordingly.
- **`.gitignore`**: **`front/marketing-flat/`**.

## [2.0.75] - 2026-04-14

### Changed

- Tables floor plan: **`GET /tables/with-status`** exposes **`payment_status`** (`none` | `pending` | `paid`) and keeps **`operational_status`** for **kitchen / service** only. Table fill and legend reflect service state; **payment** uses a **bottom chip** on each table SVG. **`bill_requested_at`** drives **`pending`**; a still-referenced **paid** order can show **`paid`**. Joined groups merge **`payment_status`** like **`operational_status`**. Frontend `CanvasTable.payment_status`, i18n **`TABLES.PAYMENT_*`** / **`TABLES.LEGEND_PAYMENT_*`**. Tests: **`back/tests/test_tables_with_status_operational.py`** (#187).

## [2.0.74] - 2026-04-13

### Changed

- Landing: removed the **For restaurant staff** block and **Create staff account** CTA; **For guests** card centered with a max width (#183).
- Tables floor plan: **Ready to serve** vs **payment pending**; `bill_requested_at` drives pending state (#186). Legend **Ready to serve** for bill issued (#185).
- Tables / reservations: **POST /tables/{id}/close** marks **seated** reservations **finished** like the finish-reservation flow, so tables are not shown occupied only due to an old seated booking (#184).

## [2.0.73] - 2026-04-07

### Added

- Reports: Spanish **registro horario** monthly Excel export (#170).
- Google Review settings: i18n strings for public review description and instructions; settings screen uses clearer labels (#176).

### Changed

- Public booking page: stronger frosted hero panel; **Website** link gets a normalized `https://` URL and hostname as link text (#173).
- Tables canvas: on load and when switching floors, the view **fit and centered** tables with padding; **Reset** uses the same logic; repeat refreshes no longer reset pan/zoom (#172).
- Staff tables: joined groups appear as **one list row** and **one tile**; **Activate** / **Open menu** warn when another group member has a session or order; optional activity badges and floor-plan dot (#174).
- Orders: while a **line-item** status menu is open, the order card uses the same elevation as the order-level menu so dropdowns are not covered by the next card (#179).
- Landing: hero inner container widened for large viewports (#181). Staff panel hint merged into main copy; removed redundant hint key (#182).

### Fixed

- Tables: **DELETE /tables/{id}** no longer blocked after orders were soft-deleted; soft-delete clears `order.table_id` (migration + canvas queries ignore soft-deleted orders for “open order” checks) (#180).
- API: when PostgreSQL is unreachable, DB-backed endpoints return **503** with JSON **`detail`** instead of a generic **500**.
- English locale: restored full `front/public/i18n/en.json` after a fragment had broken the UI (#178).
- Frontend: `TenantSummary` in `api.service.ts` extended to match the backend (`take_away_table_token`, reservation fields), fixing template compile errors on book and reservation views.
- Reports: monthly attendance Excel - staff filter hint appears above the dropdown (#171).

## [2.0.72] - 2026-04-06

### Fixed

- Reports: monthly attendance Excel with **`staff_ids`** no longer returned 500 (Excel styling no longer shadowed `sqlmodel.col`) (#168).
