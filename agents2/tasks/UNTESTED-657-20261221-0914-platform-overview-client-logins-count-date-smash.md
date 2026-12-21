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
