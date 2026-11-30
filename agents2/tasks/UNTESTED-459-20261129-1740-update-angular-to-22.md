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
