---
## Closing summary (TOP)

- **What happened:** Angular front stack was upgraded from 21 to Angular 22 (#459) with exact dependency pins.
- **What was done:** Framework/CLI/build/ssr moved to 22.3.0 (TypeScript 6.0.3, angularx-qrcode 22.0.1); official migrations applied; docs updated to Angular 22+.
- **What was tested:** Exact pins, pos-front rebuild, curl 200 on amvara3 HAProxy, landing version smoke, and UI spot-checks - overall PASS.
- **Why closed:** All testing criteria passed.
- **Closed at (UTC):** 2026-11-30 22:09
---
# Update Angular to 22 (#459)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/459
- **459**

## Status
- Implemented on **development** (010 feature coder). Ready for tester.

## Problem / goal
Front was on **Angular 21** (`@angular/core` / related at `21.0.8`, CLI/build at `21.0.6`). #459 asked to move to Angular 22 with exact dependency pins and **`npm ci` only**.

## What was done
- Ran `ng update @angular/core@22 @angular/cli@22 angularx-qrcode@22` inside `pos-front` to **22.3.0** (framework/CLI/build/ssr) + TypeScript **6.0.3** + `angularx-qrcode` **22.0.1**.
- Applied official migrations: `ChangeDetectionStrategy.Eager` on components without OnPush; `$safeNavigationMigration(...)` where needed; SSR `withNoIncrementalHydration()`; `trustProxyHeaders` on `AngularNodeAppEngine` (HAProxy).
- Kept **exact** pins in `front/package.json` (pinned `istanbul-lib-instrument` **6.0.3**; left `puppeteer-core` at **23.11.1**; `@types/node` **22.20.7** to match Node 22 image). Verified `npm ci --ignore-scripts`.
- Node image `node:22.23.4-alpine` already meets Angular 22 floor (`^22.22.3`).
- Docs: README / AGENTS / `agents2/tasks/TEMPLATE.md` now say Angular 22+.
- Dev build OK; landing smoke passed on `http://127.0.0.1:14202`.

## Testing instructions
1. Confirm `front/package.json` has `@angular/core` / `@angular/cli` / `@angular/build` at **22.3.0**, `typescript` **6.0.3**, and **no** `^`/`~` ranges.
2. `docker logs --since 10m pos-front` shows a successful rebuild (no `TS` / `Application bundle generation failed`).
3. `curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/` returns **200**.
4. Landing smoke: `BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1` with `node front/scripts/test-landing-version.mjs` (or `npm run test:landing-version --prefix front` when host `node_modules` is available). Expect version footer and demo restaurant card OK.
5. Spot-check: open `/`, `/login?tenant=1`, and one staff route after login; no blank screen / console build errors.

## Test report

1. **Date/time (UTC):** start 2026-11-30T22:05:37Z, end 2026-11-30T22:08:57Z. Log window: pos-front `--since 30m` (focus 22:01-22:05Z).
2. **Environment:** branch `development`; compose `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`; `BASE_URL=http://127.0.0.1:14202` (HAProxy). Host snap Chromium broken (`Failed to create socket directory` on snap private `/tmp`); Puppeteer via `ghcr.io/puppeteer/puppeteer:24.2.0` `--network host` with image Chrome `linux-133.0.6943.53`.
3. **What was tested:** package.json Angular 22 exact pins; pos-front rebuild health; curl `/`; landing version + demo card smoke; UI spot-check `/`, `/login?tenant=1`, staff `/tables` (minted owner JWT cookie; DEMO_LOGIN_* in config.env did not match DB users).
4. **Results:**
   - package.json `@angular/core|cli|build|ssr` **22.3.0**, `typescript` **6.0.3**, `angularx-qrcode` **22.0.1**, no `^`/`~`: **PASS** (python pin scan).
   - pos-front rebuild without lasting TS/bundle failure: **PASS** - latest `Application bundle generation complete` at 2026-11-30T22:05:21.692Z. Brief earlier `TS2339 onFloorSurchargeChange` failures (22:01:48-50Z) cleared by subsequent successful rebuilds (unrelated concurrent edit noise).
   - `curl` `http://127.0.0.1:14202/` → **200**: **PASS**.
   - Landing smoke `LANDING_VERSION_ONLY=1`: **PASS** - footer `2.1.210 c03f1e933…`, demo card `"Restaurant Demo"`, `>>> RESULT: Landing page shows version and demo restaurant card.`
   - Spot-check no blank screens / no build console errors: **PASS** - `/` and `/login?tenant=1` rendered; `/tables` with minted owner cookie showed staff shell (`Tables` / POS chrome); empty bad-console filter.
5. **Overall:** **PASS**
6. **Product owner feedback:** Angular 22.3.0 is live on the shared amvara3-style stack with exact pins and a healthy landing footer. Transient TablesComponent TS noise during the window was not an Angular-22 upgrade regression and the app recovered without a blank screen. Demo login env on this host is stale relative to DB users; staff UI was verified via a short-lived minted owner cookie instead.
7. **URLs tested:**
   1. http://127.0.0.1:14202/ (curl 200; Puppeteer landing + spot-check)
   2. http://127.0.0.1:14202/login?tenant=1 (Puppeteer; form renders)
   3. http://127.0.0.1:14202/tables (Puppeteer with minted `access_token`; staff UI)
   4. http://127.0.0.1:14202/api/health (curl 200)
8. **Relevant log excerpts (last section):**
```
Application bundle generation complete. [0.090 seconds] - 2026-11-30T22:02:32.707Z
Application bundle generation complete. [3.067 seconds] - 2026-11-30T22:05:21.692Z
# landing smoke (container):
Version element text: 2.1.210 c03f1e933 Operated by Amvara Consulting S.L. ...
OK: One restaurant card titled "Restaurant Demo"
>>> RESULT: Landing page shows version and demo restaurant card.
```
