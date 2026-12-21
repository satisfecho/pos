---
## Closing summary (TOP)

- **What happened:** Issue #657 asked to stop the platform All tenants Client logins cell from smashing login count and last-login date into one unreadable token, and to keep Menu/Details action links visually separate.
- **What was done:** Scoped grid styles now stack the count above the muted last-login date and separate the action links; platform operator smoke asserts the stack and Actions gap (`a78fc943c`).
- **What was tested:** Tester PASS — stacked readable Client logins at 1280×800, Actions gap 16px, #619 navigation intact, platform-operator and landing smokes passed, docs/screenshot gate passed.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-21 09:32
---

# Platform overview: Client logins count and date smash together in tenant grid

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/657
- **657**

## Status
- Implementation started 2026-12-21. Agent 010.
- Shipped: AG Grid Client logins stack + Actions gap. Ready for tester.

## Problem / goal
On the authenticated platform overview (`/platform`), the **All tenants** AG Grid **Client logins** column shows login count and last-login date as one smashed token instead of a stacked count plus muted date. The date is also ellipsized, so the cell is hard to read. Related: **Actions** links **Menu** and **Details** sit too close and read as one phrase. Header labels such as **Client logins** / **Signup source** may ellipsize; that is secondary.

Expected: count on one line, last-login date on the next (muted, smaller), fully readable at desktop width; action links stay visually separate. Do not redesign the overview.

Docs: `docs/0059-platform-operator-portal.md`, `docs/0092-platform-operator-insights.md`. Prior grid click work: #619.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules.
- Read issue #657. Repro: platform operator sign-in at `/platform/login`, open `/platform`, scroll to **All tenants**. Desktop about 1280×800.
- Component: `front/src/app/platform/platform-dashboard.component.ts` (AG Grid `cellRenderer` for `tenant_login_count` and actions; intended styles `.activity-count` / `.activity-last` / `.action-link`). Top-10 active clients already stack count and date in the template; the grid cells are HTML strings, so component CSS may not apply inside `.tenants-grid`.
- Make the Client logins cell show count and last-login date on separate lines and keep the date readable. Keep Menu / Details action links visually separate. Prefer a small layout fix in the renderer or a style pierce scoped to the grid; do not add Angular Material or restyle the whole dashboard.
- Keep existing tenant name / owner / actions navigation behavior from #619.
- Extend `front/scripts/test-platform-operator.mjs` (or a small assertion on the tenant grid) if practical so count and date are not concatenated. After front edits, confirm `pos-front` logs show a clean bundle and run `npm run test:platform-operator` plus landing smoke.
- Keep the change small; no unrelated platform insights work.

## Testing instructions

**Delivery:** complete

### What changed
- `front/src/app/platform/platform-dashboard.component.ts`: AG Grid cell HTML is outside Angular emulated encapsulation, so `.activity-count` / `.activity-last` / `.action-link + .action-link` did not apply. Scoped `:host ::ng-deep` rules now stack the Client logins count above the muted last-login date, keep the date un-ellipsized, and separate **Menu** / **Details**. Grid row height 48; Client logins column width 148.
- `front/scripts/test-platform-operator.mjs`: desktop 1280x800; assert stacked count/date and Actions gap >= 8px. Existing #619 navigation checks stay.
- Docs: `docs/0059-platform-operator-portal.md`, `docs/0092-platform-operator-insights.md`, `docs/screenshots/README.md`, `docs/screenshots/platform-tenants-grid.png`.
- Handbook: not updated (platform operator surface, not restaurant staff `/manual-usuario`).

### How to test
1. Confirm `pos-front` logs show a clean Angular bundle (no `TS` / `NG` build errors).
2. On this host the app is `http://127.0.0.1:14202`. Sign in at `/platform/login`, open `/platform`, scroll to **All tenants**, desktop 1280x800.
3. **Client logins** shows the count on the first line and the muted last-login date on the next line. Date is fully readable (not smashed like `849Dec 20, …`).
4. **Actions** **Menu** and **Details** are visually separate. Name / owner / Menu / Details navigation still matches #619.
5. Run:
   ```bash
   BASE_URL=http://127.0.0.1:14202 CHROME_PATH=/snap/bin/chromium npm run test:platform-operator --prefix front
   BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/snap/bin/chromium npm run test:landing-version --prefix front
   ```
   Expect `OK: All tenants shows tenant login count (...) stacked above ...` and `OK: Actions Menu/Details gap ...`.

### Pass / fail
- **Pass:** stacked readable Client logins cells, separate action links, platform smoke + landing smoke pass, docs/screenshot paths above exist and describe the stacked layout.
- **Fail:** count and date still render as one token, date ellipsized at desktop width, MenuDetails still reads as one phrase, #619 navigation broken, or required doc/screenshot paths missing.

### Docs and images to gate
- `docs/0059-platform-operator-portal.md`
- `docs/0092-platform-operator-insights.md`
- `docs/screenshots/README.md`
- `docs/screenshots/platform-tenants-grid.png`

## Test report

1. **Date/time (UTC):** start 2026-12-21T09:26:39Z; end 2026-12-21T09:31:05Z. Log window: `docker logs --since 2026-12-21T09:26:00Z` / last 30m (`pos-front`, `pos-back`, `pos-haproxy`).
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `a78fc943c`; desktop 1280×800; `CHROME_PATH=/snap/bin/chromium`; `HEADLESS=1`. Platform operator seeded with `ensure_platform_operator` from host `config.env` after the first login 401. Host has no `npm`; ran the same scripts via existing Node (`node front/scripts/test-platform-operator.mjs` and `node front/scripts/test-landing-version.mjs`).
3. **What was tested:** Clean Angular bundle; signed-in `/platform` All tenants Client logins stack and muted date; Actions Menu/Details gap; #619 name/owner/Menu/Details navigation; platform + landing smokes; docs/screenshot gate; contrast of stacked count/date.
4. **Results:**
   - Front bundle (no TS/NG build errors): **PASS** — last rebuild `Application bundle generation complete` at 2026-12-21T09:25:49Z; 30m error/TS fail count 0 (NG8113 unused-import warnings only).
   - Client logins stacked and date readable at 1280×800: **PASS** — live cell `851` above muted `Dec 21, 26`; `display:block`; date `scrollWidth` 116 = `clientWidth` 116. Smoke: `OK: All tenants shows tenant login count (851) stacked above Dec 21, 26`.
   - Actions Menu / Details visually separate: **PASS** — gap 16px; labels `Menu` and `Details` fully in the actions cell. Smoke: `OK: Actions Menu/Details gap 16px`.
   - #619 navigation: **PASS** — owner mailto without route change; Menu new tab `/public-menu/1`; Name and Details → `/platform/tenants/1`.
   - `test:platform-operator`: **PASS** — exit 0; stacked login cell + Actions gap + existing dashboard/detail checks.
   - Landing smoke: **PASS** — `RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=1) OK; sidebar nav OK.`
   - Docs/screenshot gate: **PASS** — listed paths exist; 0059/0092/README describe stacked Client logins (#657); screenshot shows count above date and Menu/Details. No secrets/tokens/guest PII in the capture.
   - Contrast: **PASS** — count `rgb(28,25,23)` on white 17.49:1; muted date `rgb(120,113,108)` on white 4.80:1.
5. **Overall:** **PASS**
6. **Delivery:** **complete**
7. **Product owner feedback:** All tenants Client logins now read as a count over a muted last-login date instead of one smashed token, and Menu/Details stay separate. Platform smoke covers the stack and the #619 clicks. Ready for closer archive.
8. **URLs tested:**
   1. http://127.0.0.1:14202/platform/login
   2. http://127.0.0.1:14202/platform
   3. http://127.0.0.1:14202/public-menu/1
   4. http://127.0.0.1:14202/platform/tenants/1
   5. http://127.0.0.1:14202/delivery/1
   6. http://127.0.0.1:14202/platform/feature-digest
   7. http://127.0.0.1:14202/
   8. http://127.0.0.1:14202/login?tenant=1
   9. http://127.0.0.1:14202/dashboard
   10. http://127.0.0.1:14202/my-shift
   11. http://127.0.0.1:14202/talk
   12. http://127.0.0.1:14202/staff/orders
   13. http://127.0.0.1:14202/waiter
   14. http://127.0.0.1:14202/tables
   15. http://127.0.0.1:14202/kitchen
   16. http://127.0.0.1:14202/bar
   17. http://127.0.0.1:14202/customers
9. **Relevant log excerpts:**
   - Puppeteer: `OK: All tenants shows tenant login count (851) stacked above Dec 21, 26`; `OK: Actions Menu/Details gap 16px`; `OK: Name href /platform/tenants/1; Actions Details navigates to tenant detail`; landing `RESULT: Landing version OK; …`
   - `pos-front`: `Application bundle generation complete. [1.240 seconds] - 2026-12-21T09:25:49.249Z` (no TS/bundle-fail lines in 30m).
   - HAProxy: `POST /api/token?scope=platform` 200; `GET /api/platform/tenants` 200; `GET /api/platform/metrics?usage_days=30` 200.
