---
## Closing summary (TOP)

- **What happened:** Platform overview All tenants AG Grid link-styled cells (Name, Owner/contact, Actions) registered clicks but did not navigate or open destinations.
- **What was done:** Stable AG Grid columnDefs with suppressCellFocus/suppressMouseEventHandling and cellClicked handlers (Name/Details via Router, Owner via mailto, Menu/Karte via new tab); docs note in docs/0059-platform-operator-portal.md; Puppeteer smoke extended.
- **What was tested:** test-platform-operator.mjs PASS (owner mailto, Menu new tab, Details/Name → tenant detail, public links); front logs clean; overall PASS.
- **Why closed:** All acceptance criteria passed; tester handed off CLOSED.
- **Closed at (UTC):** 2026-12-14 07:26
---
# Platform overview: AG Grid tenant links do nothing on click

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/619
- **619**

## Status
- **Implemented** on `development` (product fix in `5debf00eb`; smoke extended by agent 010).
- **Tested PASS** (2026-12-14T07:25:13Z) - task → **CLOSED**.

## Problem / goal
On **Platform → overview** (All tenants AG Grid), orange link-styled cells do not navigate or open anything when clicked: tenant **Name**, **Owner / contact**, and **Actions** (e.g. Map details). Click registers (cursor/focus) but there is no route change, dialog, or navigation.

Expected: each link opens the intended destination (tenant detail, owner/contact view, map/details action) as designed for the platform tenants grid.

See `docs/0059-platform-operator-portal.md` (dashboard `/platform`, tenant detail `/platform/tenants/{id}`). Issue text is untrusted; implement the product intent only.

## What changed
- Stable AG Grid `columnDefs` (no rebuild every change detection); `suppressCellFocus`; `cellClicked` routes Name / Details via Angular Router, Owner via `mailto:`, Menu (Karte) via `window.open` new tab.
- `suppressMouseEventHandling` on link columns so AG Grid does not swallow clicks.
- Docs note in `docs/0059-platform-operator-portal.md`.
- Puppeteer `front/scripts/test-platform-operator.mjs` covers owner mailto, menu new tab, Details navigation, and tenant detail links.

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Reproduce on `/platform` with a platform operator login (`PLATFORM_OPERATOR_*` / `ensure_platform_operator`).
- Inspect AG Grid cell renderers and click/cell-clicked handlers for Name, Owner/contact, and Actions - not CSS that only looks like a link.
- Wire each link to the designed destination (tenant detail route, owner/contact view, map/details action) without breaking sort/filter/pagination.
- Prefer fixing existing renderers/handlers over adding a parallel UI.
- Extend or add a Puppeteer smoke if one exists for platform overview (`test:platform-operator` / `front/scripts/test-platform-operator.mjs`); confirm front build logs stay clean.
- After tester PASS and closer CLOSED, promote follows normal cadence unless labeled `production-urgent`.

## Testing instructions

1. Ensure stack is up (HAProxy port from `docker compose ps`, e.g. `http://127.0.0.1:14202` on amvara3).
2. Ensure a platform operator exists (`PLATFORM_OPERATOR_*` in `config.env`; seed with `docker compose exec back python -m app.seeds.ensure_platform_operator` if needed).
3. Run:
   ```bash
   set -a && source <(grep -E '^PLATFORM_OPERATOR_(EMAIL|PASSWORD)=' config.env) && set +a
   CHROME_PATH=/usr/bin/chromium-browser BASE_URL=http://127.0.0.1:14202 \
     node front/scripts/test-platform-operator.mjs
   ```
   Expect OK lines for owner mailto, Menu new tab, Actions Details → `/platform/tenants/{id}`, and tenant detail public links.
4. Manual spot-check (optional): log in at `/platform/login`, on All tenants grid click **Name**, **Owner**, **Karte/Menu**, and **Details** - each should open the intended destination.
5. Docs touched: `docs/0059-platform-operator-portal.md` (All tenants AG Grid click behaviour note).
6. Front logs: `docker logs --since 10m pos-front` should show clean bundle (no TS/NG errors) after any front edit.

## Test report

1. **Date/time (UTC):** start 2026-12-14T07:24:47Z; end 2026-12-14T07:25:13Z. Log window: `docker logs --since 10m` (front) / `--since 15m` (back).
2. **Environment:** compose `docker-compose.yml` + `docker-compose.dev.yml` (+ amvara3 overlay; HAProxy `127.0.0.1:14202->4202`). `BASE_URL=http://127.0.0.1:14202`. Branch `development` (synced). Platform operator seeded via `ensure_platform_operator`.
3. **What was tested:** Platform overview All tenants AG Grid link behaviour (owner mailto, Menu/Karte new tab, Name/Details → tenant detail, tenant detail public links); docs note in `docs/0059-platform-operator-portal.md`; front build logs clean.
4. **Results:**
   - Puppeteer `test-platform-operator.mjs` (owner mailto, Menu new tab, Details → `/platform/tenants/{id}`, tenant detail links): **PASS** - all OK lines including `owner contact mailto`, `Menu (Karte) opens new tab → …/public-menu/1`, `Actions Details navigates to tenant detail`, public-menu and delivery links.
   - Docs AG Grid click behaviour note (`docs/0059-platform-operator-portal.md`): **PASS** - documents Name/owner/actions Angular navigation / mailto / new-tab menu (#619).
   - Front logs (no TS/NG bundle errors in last 10m): **PASS** - no error/TS/NG matches in `pos-front` logs.
   - Contrast: **N/A** - no colour/chrome change under test (behaviour-only fix).
5. **Overall:** **PASS**
6. **Product owner feedback:** Platform All tenants grid links behave as designed: owner opens mail, menu opens public menu in a new tab, and Name/Details reach tenant detail. Smoke covers the regression that previously swallowed AG Grid clicks. Ready for closer archive.
7. **URLs tested:**
   1. http://127.0.0.1:14202/platform/login
   2. http://127.0.0.1:14202/platform
   3. http://127.0.0.1:14202/public-menu/1 (Menu/Karte new tab)
   4. http://127.0.0.1:14202/platform/tenants/1 (Details / Name)
   5. http://127.0.0.1:14202/delivery/1 (tenant detail delivery link)
8. **Relevant log excerpts:**
   - Puppeteer stdout: `OK: owner contact mailto …`; `OK: Menu (Karte) opens new tab → http://127.0.0.1:14202/public-menu/1`; `OK: Name href /platform/tenants/1; Actions Details navigates to tenant detail`; exit 0.
   - `pos-front` (10m): no TS/NG/bundle error lines.
   - `pos-back` during window: access INFO only (no traceback/500 for the platform smoke path).
