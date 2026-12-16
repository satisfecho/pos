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
