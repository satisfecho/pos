# Click news article returns not found

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/569
- **569**

## Status
- **Implemented** (010 feature coder) - 2026-12-10
- Root cause: production nginx and `serve-seo-static.mjs` redirected **all** `/news/*` to `/en/news/…`, including `/news/<slug>.md`. Detail pages fetch absolute `/news/<slug>.md`; after the 301 the locale-prefixed markdown 404s and the UI shows "Post not found". List still worked because `location = /news/index.json` is an exact match (wins over the redirect regex).
- Fix: serve `/news/index.json` and `/news/*.md` **before** the legacy HTML redirect; narrow redirect to extensionless `/news/<slug>` only. Mirror in SEO static server. Docs + `test:news` updated (click from list + markdown no-locale-redirect check).

## Problem / goal
On the public News list (`/news` or locale-prefixed `/en/news`, etc.), clicking an article shows a not-found / empty post state instead of the article body. Public news is documented in `docs/0109-public-news-blog.md`: list + detail routes, markdown under `front/public/news/`, index in `front/public/news/index.json`.

Restore working navigation from the news list to each published article so visitors can read the post.

## High-level instructions for coder
- Work on **`development`**. Sync with `./scripts/git-sync-development.sh` before editing.
- Reproduce first: open `/news` (and a locale path such as `/en/news`), click each listed article, note the URL and whether the UI shows "Post not found" or a failed markdown fetch.
- Read `docs/0109-public-news-blog.md` and the news Angular pieces: `NewsPageComponent`, `NewsDetailComponent`, `news-index.ts` (`newsBodyUrl`), `app.routes.ts` (locale children vs legacy `/news` redirects), production nginx static rules for `/news/*.md` and `/news/index.json`.
- Likely failure modes to check (fix only what is broken):
  - List links via `mktLink` / locale prefix vs how the detail route reads `slug`.
  - HTTP fetch of `/news/<slug>.md` returning SPA HTML or 404 under nginx / HAProxy / locale base href.
  - Slug mismatch between `index.json` and `front/public/news/<slug>.md` (current posts: `2026-12-05-weekly-features-roundup`, `2026-12-05-500-improvements-in-2026`).
  - SSR / prerender paths in `app.routes.server.ts` if detail fails only in some environments.
- Prefer the smallest fix that makes list → detail work on local HAProxy and matches documented public URLs; do not redesign the news CMS.
- After the fix: run `BASE_URL=http://127.0.0.1:4202 npm run test:news --prefix front` (or the host port from `docker compose ps`), and confirm `docker logs` for `pos-front` show a clean rebuild. Update `docs/0109-public-news-blog.md` only if behaviour or URLs change.
- Append **Testing instructions** when moving to **UNTESTED**.

## Notes
- Issue body is minimal ("Can we fix that?"); treat title as the product intent. No secrets in scope.
- Existing smoke: `npm run test:news` / curl `/news` per docs.

## Files changed
- `front/nginx.conf` - news static locations before legacy redirect; extensionless-only redirect
- `front/scripts/serve-seo-static.mjs` - do not locale-redirect news `.md` / `index.json`
- `front/scripts/test-news.mjs` - click from list + markdown redirect guard
- `docs/0109-public-news-blog.md` - document redirect vs static assets (#569)

## Testing instructions
1. Sync / ensure stack is up on HAProxy (e.g. `http://127.0.0.1:14202`).
2. Run: `PUPPETEER_EXECUTABLE_PATH=/snap/bin/chromium BASE_URL=http://127.0.0.1:14202 node front/scripts/test-news.mjs` (or `npm run test:news --prefix front` with Chromium available). Expect PASS including click→detail and markdown not locale-redirected.
3. Manual: open `/en/news`, click each listed article - body must render (not "Post not found").
4. Curl: `curl -sI http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md` must be **200** (not 301 to `/en/news/…md`). Same for `/news/index.json`.
5. Production / nginx image: after deploy, repeat curl against the live host for `/news/<slug>.md` (200 markdown) and click from `/en/news`.
6. Docs gate: `docs/0109-public-news-blog.md` mentions that `.md` / `index.json` must not follow the legacy locale redirect.
