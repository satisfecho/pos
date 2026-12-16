---
## Closing summary (TOP)

- **What happened:** pos-front failed to compile because the anonymous Docker `node_modules` volume still had ngx-translate 16.x while the lockfile already pinned 18.1.0.
- **What was done:** Ran `npm ci --ignore-scripts` in `pos-front` and added a lockfile-stamp check in `front/docker-entrypoint.sh` so future lockfile bumps refresh stale volumes; no call-site or pin changes needed.
- **What was tested:** Container packages 18.1.0/18.1.0; clean `Application bundle generation complete` with no translate API TS errors; landing smoke PASS on `:14202` (HTTP 200 + version footer).
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All pass criteria met; tester overall PASS; delivery complete.
- **Closed at (UTC):** 2026-12-16 17:12
---

# pos-front: ngx-translate API mismatch — Application bundle generation failed

## Source
- **Docker:** `pos-front` (amvara3 / local compose; HAProxy `:14202`)
- **Observed:** 2026-12-16T16:53:03Z–16:53:20Z UTC (and still last compile output; no successful rebuild after)
- **GitHub issue:** none (issue `0`)

## Problem / goal
Standing Angular compile failure in `pos-front`: `Application bundle generation failed` with TypeScript errors against `@ngx-translate/core` / `@ngx-translate/http-loader` APIs (`fallbackLang`, `setFallbackLang`, `onFallbackLangChange`, `provideTranslateHttpLoader`). Hot reload cannot ship new front changes until this compiles clean. HAProxy still returns HTTP 200 on `:14202` from the last good in-memory bundle — do not treat that as “build healthy.”

NG8113 unused-`TranslateDirective` warnings are noise; do not expand scope to mass-clean those unless needed for a clean compile.

## High-level instructions for coder
- Work on **`development`**. Sync before editing.
- Align front ngx-translate usage (notably `front/src/app/app.config.ts` and any `TranslateService` fallback-lang call sites) with the **installed** package APIs / versions in `front/package.json` + lockfile — either adapt call sites to the installed API or pin compatible exact versions (no `^`/`~`; `npm ci --ignore-scripts` only; run `python3 scripts/check-npm-exact-pins.py` if deps change).
- Prefer the smallest fix that restores `Application bundle generation complete` in `docker logs pos-front`.
- Verify: `docker logs --since 10m pos-front` has no `Application bundle generation failed` / `✘ [ERROR]` / `error TS`; landing smoke on the HAProxy host port (e.g. `BASE_URL=http://127.0.0.1:14202` / `npm run test:landing-version`).
- Follow `.cursor/rules/angular-ngx-translate.mdc` and exact-pin npm rules. No app feature work in this task.

## Status
- **WIP** started 2026-12-16 (coder)
- **Root cause:** `front/package.json` + lockfile already pin `@ngx-translate/core` / `http-loader` **18.1.0** and app code already uses the v18 API (`fallbackLang`, `provideTranslateHttpLoader`, etc.). The anonymous Docker volume `/app/node_modules` still had **16.0.x**, so the compiler saw the old types.
- **Fix:**
  1. Ran `npm ci --ignore-scripts` inside `pos-front` so volume matches lockfile (**18.1.0**).
  2. Added lockfile-stamp check in `front/docker-entrypoint.sh`: when `package-lock.json` SHA differs from `node_modules/.pos-lockfile-sha256`, run `npm ci --ignore-scripts` so future lockfile bumps do not leave stale anonymous volumes.
- No call-site or pin changes required (already correct for v18).
- **Delivery:** complete

## Testing instructions

### What to verify
1. `pos-front` compiles clean: `Application bundle generation complete` and no ngx-translate / `provideTranslateHttpLoader` / `fallbackLang` TypeScript errors.
2. Installed packages in the container are **18.1.0** for both `@ngx-translate/core` and `@ngx-translate/http-loader`.
3. Landing still loads via HAProxy on amvara3 (`:14202`) with version footer.

### How to test
```bash
# From repo root (amvara3 compose)
docker exec pos-front sh -c 'node -p "require(\"@ngx-translate/core/package.json\").version+\" \"+require(\"@ngx-translate/http-loader/package.json\").version"'
# Expect: 18.1.0 18.1.0

docker logs --since 10m pos-front 2>&1 | grep -iE 'bundle generation failed|✘ \[ERROR\]|error TS|fallbackLang|provideTranslateHttpLoader' || true
# Expect: no matches for those errors (NG8113 TranslateDirective warnings OK)

docker logs --since 10m pos-front 2>&1 | grep -i 'Application bundle generation complete' | tail -3
# Expect: at least one "complete" line

curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:14202/
# Expect: 200

cd front && BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 npm run test:landing-version
# Or: BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 node scripts/test-landing-version.mjs
```

### Pass/fail criteria
- **Pass:** Container ngx-translate **18.1.0**; recent front logs show **bundle generation complete** without `✘ [ERROR]` / `error TS` for translate APIs; landing smoke **PASS** (or HTTP 200 + version footer visible).
- **Fail:** Still on 16.x in `node_modules`, or `Application bundle generation failed` / missing `provideTranslateHttpLoader` / `fallbackLang` TS errors return.

## Test report

- **Date/time (UTC):** start 2026-12-16T17:10:57Z — end 2026-12-16T17:11:56Z
- **Log window:** `docker logs --since 5m` / `--since 2m` on `pos-front` (UTC)
- **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`); `BASE_URL=http://127.0.0.1:14202`; branch `development` @ `2a5763372`
- **What was tested:** ngx-translate package versions in container; clean Angular bundle after lockfile/`npm ci` fix; landing smoke (version footer) via HAProxy `:14202`

### Results
1. **Container ngx-translate 18.1.0** — **PASS** — `docker exec pos-front …` → `18.1.0 18.1.0`; lock stamp `/app/node_modules/.pos-lockfile-sha256` present (mtime 17:08 UTC).
2. **Clean bundle (no translate API TS errors)** — **PASS** — `Application bundle generation complete` at 17:08:12Z and 17:09:04Z; `--since 2m` has **0** `✘ [ERROR]` lines. Earlier 17:06–17:07 failures (incl. `fallbackLang` / `setFallbackLang` / `onFallbackLangChange`) are pre-`npm ci` noise while volume still mismatched; post-complete watch logs show only NG8113 unused-`TranslateDirective` warnings (in-scope as OK).
3. **Landing via HAProxy** — **PASS** — `curl` → HTTP **200**; `LANDING_VERSION_ONLY=1` Puppeteer → version text `2.3.141 …`, demo restaurant card + branded QR OK (`RESULT: Landing page shows version…`).

### Overall: **PASS**
### Delivery: **complete**

### Product owner feedback
The standing front compile break was the anonymous `node_modules` volume stuck on ngx-translate 16.x while the lockfile already pinned 18.1.0 — not an app API mistake. After `npm ci` and the entrypoint lockfile stamp, the bundle completes again and the landing footer still shows a real version. No further coder work needed on this slice.

### URLs tested
1. http://127.0.0.1:14202/
2. http://127.0.0.1:14202/ (Puppeteer landing / version smoke)

### Relevant log excerpts
```
18.1.0 18.1.0
Application bundle generation complete. [8.647 seconds] - 2026-12-16T17:08:12.474Z
Application bundle generation complete. [8.807 seconds] - 2026-12-16T17:09:04.263Z
# --since 2m: 0 × ✘ [ERROR]
curl → 200
>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.
```
