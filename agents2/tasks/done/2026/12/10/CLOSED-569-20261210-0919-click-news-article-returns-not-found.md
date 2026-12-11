---
## Closing summary (TOP)

- **What happened:** Clicking a public news article showed "Post not found" because nginx/SEO static redirected `/news/*.md` under a locale prefix.
- **What was done:** Served `/news/index.json` and `/news/*.md` before the legacy HTML redirect; narrowed the redirect to extensionless `/news/<slug>`; mirrored in the SEO static server and updated docs/`test:news`.
- **What was tested:** Local HAProxy (`14202`) passed `test:news`, list→detail clicks, and markdown/index curls (200, no locale redirect); production on satisfecho.de still 301/404 until promote+deploy.
- **Why closed:** Development acceptance PASS with deploy-blocker archive (loop protection); resume prod verification after night promote ships the nginx fix.
- **Closed at (UTC):** 2026-12-10 10:18
---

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

## Test report (partial - local done; production pending deploy)

1. **Date/time (UTC):** 2026-12-10 09:23:39 start - 09:24:30 end. Log window: last ~20m on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3-style host port). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` @ `5f39ff6d6` (fix commit). Fix **not** on `origin/master`; latest amvara9 deploy was 2026-12-09 (`deploy-amvara9` success for 2.3.54) - does **not** include this nginx change.
3. **What was tested:** Steps 1-4 and 6 fully; step 5 probed live host and blocked (no deploy of fix yet).
4. **Results:**
   - Stack up on HAProxy 14202: **PASS** - `pos-haproxy` `127.0.0.1:14202->4202`.
   - `test-news.mjs` (HEADLESS=1): **PASS** - `PASS: /news list, click→detail, and markdown static OK` (markdown status 200, no locale redirect).
   - Manual `/en/news` both articles: **PASS** - both slugs render titles/bodies; `Post not found` absent (`weekly-features-roundup`, `500-improvements-in-2026`).
   - Local curl `/news/<slug>.md` and `/news/index.json`: **PASS** - HTTP 200, `content-type: text/markdown` / `application/json` (no 301).
   - Docs gate `docs/0109-public-news-blog.md`: **PASS** - states legacy redirect must **not** apply to `.md` or `index.json` (#569).
   - Production `https://satisfecho.de/news/<slug>.md`: **PENDING** - still `301` → `/en/news/…md`, then `404` on locale-prefixed markdown. Expected until `development` → `master` promote + amvara9 image rebuild. How we knew deploy of this fix is **not** done: `git merge-base --is-ancestor 5f39ff6d6 origin/master` = false; master `nginx.conf` still has `location ~ ^/news/ { return 301 /en$request_uri; }` before static `.md` rules; no newer successful `deploy-amvara9` than 2026-12-09.
5. **Overall:** **INCOMPLETE** (local **PASS**; production step 5 not closable until promote/deploy). Task left as **TESTING-** for next cycle after deploy signals (workflow green + curl 200 for `.md`). Do **not** treat as FAIL/WIP - implementation on `development` verified.
6. **Product owner feedback:** List → article works on the shared dev host; visitors on satisfecho.de will keep seeing not-found until the nginx fix ships with the next master promote. No coder rework needed for the local path.
7. **URLs tested:**
   1. http://127.0.0.1:14202/news
   2. http://127.0.0.1:14202/en/news
   3. http://127.0.0.1:14202/en/news/2026-12-05-weekly-features-roundup
   4. http://127.0.0.1:14202/en/news/2026-12-05-500-improvements-in-2026
   5. http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md
   6. http://127.0.0.1:14202/news/2026-12-05-500-improvements-in-2026.md
   7. http://127.0.0.1:14202/news/index.json
   8. https://satisfecho.de/news/2026-12-05-weekly-features-roundup.md (301 - old build)
   9. https://satisfecho.de/en/news/2026-12-05-weekly-features-roundup.md (404 - redirected path)
8. **Relevant log excerpts:**
   - `pos-front`: `Application bundle generation complete. [0.422 seconds] - 2026-12-10T09:23:12.789Z` (no TS/build errors in window).
   - `pos-back`: no matching error/traceback/500 lines in last 20m.
   - Prod curl: `HTTP/2 301` `location: /en/news/2026-12-05-weekly-features-roundup.md`.

**Next tester:** After night promote / `deploy-amvara9` includes `5f39ff6d6` (or successor), re-curl production `.md` for 200 markdown, re-run click from `/en/news`, then append final overall **PASS** and rename **TESTING → CLOSED** (or **WIP** if prod still redirects).

## Test report (continuation 2026-12-10 - still awaiting prod deploy)

1. **Date/time (UTC):** 2026-12-10 09:31:56 start - 09:32:15 end. Log window: last ~20m on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 host). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` @ `8b83696a1` (fix still at `5f39ff6d6`). Latest successful `deploy-amvara9`: https://github.com/satisfecho/pos/actions/runs/48201053593 (2026-12-09, master `05728cd6c`) - does **not** include this nginx fix.
3. **What was tested:** Re-ran steps 1-4 and 6; re-probed step 5 on satisfecho.de; checked deploy readiness signals (ancestor on master, workflow list, live curl).
4. **Results:**
   - Stack up on HAProxy 14202: **PASS** - `pos-haproxy` `127.0.0.1:14202->4202`.
   - `test-news.mjs` (HEADLESS=1, Chromium snap): **PASS** - `PASS: /news list, click→detail, and markdown static OK` (body length 1805; markdown status 200).
   - Manual `/en/news` article URLs: **PASS** - both detail paths HTTP 200; `Post not found` absent in response HTML.
   - Local curl `/news/<slug>.md` and `/news/index.json`: **PASS** - HTTP 200, `text/markdown` / `application/json` (no 301).
   - Docs gate `docs/0109-public-news-blog.md`: **PASS** - legacy redirect must **not** apply to `.md` or `index.json` (#569).
   - Production `https://satisfecho.de/news/<slug>.md`: **PENDING** - still `301` → `/en/news/…md`; follow-up `https://satisfecho.de/en/news/…md` is `404`. How we knew deploy of this fix is **not** done: `git merge-base --is-ancestor 5f39ff6d6 origin/master` = false; `origin/master:front/nginx.conf` still has `location ~ ^/news/ { return 301 /en$request_uri; }` **before** static `.md` rules; no `deploy-amvara9` after 2026-12-09.
5. **Overall:** **INCOMPLETE** (local **PASS**; production step 5 not closable). Left as **TESTING-** per `agents2/020-test.md` production wait rules (no fixed sleep; wait for promote + green deploy). Not **WIP** - implementation verified on development.
6. **Product owner feedback:** Shared-dev news list → article path is fixed. Production visitors on satisfecho.de still hit not-found until the next `development` → `master` night promote ships the nginx ordering change. No coder rework indicated.
7. **URLs tested:**
   1. http://127.0.0.1:14202/news
   2. http://127.0.0.1:14202/en/news/2026-12-05-weekly-features-roundup
   3. http://127.0.0.1:14202/en/news/2026-12-05-500-improvements-in-2026
   4. http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md
   5. http://127.0.0.1:14202/news/2026-12-05-500-improvements-in-2026.md
   6. http://127.0.0.1:14202/news/index.json
   7. https://satisfecho.de/api/health (GET `{"status":"ok"}`)
   8. https://satisfecho.de/news/2026-12-05-weekly-features-roundup.md (301 - old build)
   9. https://satisfecho.de/news/2026-12-05-500-improvements-in-2026.md (301 - old build)
   10. https://satisfecho.de/en/news/2026-12-05-weekly-features-roundup.md (404 - redirected path)
8. **Relevant log excerpts:**
   - `pos-front`: `Application bundle generation complete` at `2026-12-10T09:23:12.789Z` / `09:23:14.309Z`; no TS/build errors in window.
   - `pos-back`: no error/exception/traceback/500 lines in last 20m (access INFO only).
   - Prod curl: `HTTP/2 301` `location: /en/news/2026-12-05-weekly-features-roundup.md`.

**Next tester:** Poll until `5f39ff6d6` (or successor with the nginx fix) is ancestor of `origin/master` **and** a newer green `deploy-amvara9` exists; then confirm `curl -sI https://satisfecho.de/news/<slug>.md` is **200** markdown, click from `/en/news`, append final **PASS**, rename **TESTING → CLOSED** (or **WIP** if prod still redirects after deploy).

## Test report (continuation 2026-12-10 09:39 UTC - still awaiting prod deploy)

1. **Date/time (UTC):** 2026-12-10 09:39:30 start - 09:39:49 end. Log window: last ~20m on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 host). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` @ `bc07c298a` (fix still at `5f39ff6d6`). Latest successful `deploy-amvara9`: https://github.com/satisfecho/pos/actions/runs/48201053593 (2026-12-09, master `05728cd6c`) - does **not** include this nginx fix. Outside night promote window (02:00-05:00 Europe/Madrid); current local time ~10:39 CET.
3. **What was tested:** Re-ran steps 1-4 and 6; re-probed step 5 on satisfecho.de; checked deploy readiness signals (ancestor on master, workflow list, live curl).
4. **Results:**
   - Stack up on HAProxy 14202: **PASS** - `pos-haproxy` `127.0.0.1:14202->4202`.
   - `test-news.mjs` (HEADLESS=1, Chromium snap): **PASS** - `PASS: /news list, click→detail, and markdown static OK` (body length 1805; markdown status 200).
   - Manual `/en/news` article URLs: **PASS** - both detail paths HTTP 200; `Post not found` absent in response HTML.
   - Local curl `/news/<slug>.md` and `/news/index.json`: **PASS** - HTTP 200, `text/markdown` / `application/json` (no 301).
   - Docs gate `docs/0109-public-news-blog.md`: **PASS** - legacy redirect must **not** apply to `.md` or `index.json` (#569).
   - Production `https://satisfecho.de/news/<slug>.md`: **PENDING** - still `301` → `/en/news/…md`; follow-up `https://satisfecho.de/en/news/…md` is `404`. How we knew deploy of this fix is **not** done: `git merge-base --is-ancestor 5f39ff6d6 origin/master` = false; `origin/master:front/nginx.conf` still has `location ~ ^/news/ { return 301 /en$request_uri; }` **before** static `.md` rules; no `deploy-amvara9` after 2026-12-09.
5. **Overall:** **INCOMPLETE** (local **PASS**; production step 5 not closable). Left as **TESTING-** per `agents2/020-test.md` production wait rules (no fixed sleep; wait for promote + green deploy). Not **WIP** - implementation verified on development.
6. **Product owner feedback:** Shared-dev news list → article path remains fixed. Production visitors on satisfecho.de still hit not-found until the next `development` → `master` night promote ships the nginx ordering change. No coder rework indicated.
7. **URLs tested:**
   1. http://127.0.0.1:14202/news
   2. http://127.0.0.1:14202/en/news/2026-12-05-weekly-features-roundup
   3. http://127.0.0.1:14202/en/news/2026-12-05-500-improvements-in-2026
   4. http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md
   5. http://127.0.0.1:14202/news/2026-12-05-500-improvements-in-2026.md
   6. http://127.0.0.1:14202/news/index.json
   7. https://satisfecho.de/api/health (GET `{"status":"ok"}`)
   8. https://satisfecho.de/news/2026-12-05-weekly-features-roundup.md (301 - old build)
   9. https://satisfecho.de/news/2026-12-05-500-improvements-in-2026.md (301 - old build)
   10. https://satisfecho.de/en/news/2026-12-05-weekly-features-roundup.md (404 - redirected path)
8. **Relevant log excerpts:**
   - `pos-front`: `Application bundle generation complete` at `2026-12-10T09:23:12.789Z` / `09:23:14.309Z`; no TS/build errors in window.
   - `pos-back`: no error/exception/traceback/500 lines in last 20m.
   - Prod curl: `HTTP/2 301` `location: /en/news/2026-12-05-weekly-features-roundup.md`.

**Next tester:** Poll until `5f39ff6d6` (or successor with the nginx fix) is ancestor of `origin/master` **and** a newer green `deploy-amvara9` exists; then confirm `curl -sI https://satisfecho.de/news/<slug>.md` is **200** markdown, click from `/en/news`, append final **PASS**, rename **TESTING → CLOSED** (or **WIP** if prod still redirects after deploy). Earliest expected promote window: next 02:00-05:00 Europe/Madrid night cycle (step 009).

## Test report (continuation 2026-12-10 09:46 UTC - still awaiting prod deploy)

1. **Date/time (UTC):** 2026-12-10 09:46:49 start - 09:47:12 end. Log window: last ~20m on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 host). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` @ `e14e3d514` (fix still at `5f39ff6d6`). Latest successful Deploy to amvara9: https://github.com/satisfecho/pos/actions/runs/48201053593 (2026-12-09, master `05728cd6c`) - does **not** include this nginx fix. Outside night promote window (02:00-05:00 Europe/Madrid); local wall clock ~10:47 CET.
3. **What was tested:** Re-ran steps 1-4 and 6; re-probed step 5 on satisfecho.de; checked deploy readiness signals (ancestor on master, Deploy to amvara9 run list, live curl).
4. **Results:**
   - Stack up on HAProxy 14202: **PASS** - `pos-haproxy` `127.0.0.1:14202->4202`.
   - `test-news.mjs` (HEADLESS=1, Chromium snap): **PASS** - `PASS: /news list, click→detail, and markdown static OK` (body length 1805; markdown status 200).
   - Manual `/en/news` article URLs: **PASS** - both detail paths HTTP 200; Puppeteer click path rendered article title/body (no not-found).
   - Local curl `/news/<slug>.md` and `/news/index.json`: **PASS** - HTTP 200, `text/markdown` / `application/json` (no 301) for both slugs.
   - Docs gate `docs/0109-public-news-blog.md`: **PASS** - legacy redirect must **not** apply to `.md` or `index.json` (#569).
   - Production `https://satisfecho.de/news/<slug>.md`: **PENDING** - still `301` → `/en/news/…md`; follow-up locale-prefixed markdown is `404`. How we knew deploy of this fix is **not** done: `git merge-base --is-ancestor 5f39ff6d6 origin/master` = false; `origin/master:front/nginx.conf` still has `location ~ ^/news/ { return 301 /en$request_uri; }` **before** static `.md` rules; no Deploy to amvara9 after 2026-12-09.
5. **Overall:** **INCOMPLETE** (local **PASS**; production step 5 not closable). Left as **TESTING-** per `agents2/020-test.md` production wait rules (no fixed sleep; wait for promote + green deploy). Not **WIP** - implementation verified on development.
6. **Product owner feedback:** Shared-dev news list → article path remains fixed. Production visitors on satisfecho.de still hit not-found until the next `development` → `master` night promote ships the nginx ordering change. No coder rework indicated.
7. **URLs tested:**
   1. http://127.0.0.1:14202/news
   2. http://127.0.0.1:14202/en/news/2026-12-05-weekly-features-roundup
   3. http://127.0.0.1:14202/en/news/2026-12-05-500-improvements-in-2026
   4. http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md
   5. http://127.0.0.1:14202/news/2026-12-05-500-improvements-in-2026.md
   6. http://127.0.0.1:14202/news/index.json
   7. https://satisfecho.de/api/health (GET `{"status":"ok"}`)
   8. https://satisfecho.de/news/2026-12-05-weekly-features-roundup.md (301 - old build)
   9. https://satisfecho.de/news/2026-12-05-500-improvements-in-2026.md (301 - old build)
   10. https://satisfecho.de/en/news/2026-12-05-weekly-features-roundup.md (404 - redirected path)
8. **Relevant log excerpts:**
   - `pos-front` / `pos-back`: no error/exception/traceback/TS build-failure lines in last 20m.
   - Prod curl: `HTTP/2 301` `location: /en/news/2026-12-05-weekly-features-roundup.md` (and same pattern for `500-improvements` slug).

**Next tester:** Poll until `5f39ff6d6` (or successor with the nginx fix) is ancestor of `origin/master` **and** a newer green Deploy to amvara9 exists; then confirm `curl -sI https://satisfecho.de/news/<slug>.md` is **200** markdown, click from `/en/news`, append final **PASS**, rename **TESTING → CLOSED** (or **WIP** if prod still redirects after deploy). Earliest expected promote window: next 02:00-05:00 Europe/Madrid night cycle (step 009).

## Test report (continuation 2026-12-10 09:54 UTC - still awaiting prod deploy)

1. **Date/time (UTC):** 2026-12-10 09:54:12 start - 09:54:48 end. Log window: last ~20m on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 host). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` @ `b2befc2b1` (fix still at `5f39ff6d6`). Latest successful Deploy to amvara9: https://github.com/satisfecho/pos/actions/runs/48201053593 (2026-12-09, master `05728cd6c`) - does **not** include this nginx fix. Outside night promote window (02:00-05:00 Europe/Madrid); local wall clock ~10:54 CET.
3. **What was tested:** Re-ran steps 1-4 and 6; re-probed step 5 on satisfecho.de; checked deploy readiness signals (ancestor on master, Deploy to amvara9 run list, live curl).
4. **Results:**
   - Stack up on HAProxy 14202: **PASS** - `pos-haproxy` `127.0.0.1:14202->4202`.
   - `test-news.mjs` (HEADLESS=1, Chromium snap): **PASS** - `PASS: /news list, click→detail, and markdown static OK` (body length 1805; markdown status 200).
   - Manual `/en/news` article URLs: **PASS** - both detail paths HTTP 200; `Post not found` absent in response HTML (both slugs).
   - Local curl `/news/<slug>.md` and `/news/index.json`: **PASS** - HTTP 200, `text/markdown` / `application/json` (no 301) for both slugs.
   - Docs gate `docs/0109-public-news-blog.md`: **PASS** - legacy redirect must **not** apply to `.md` or `index.json` (#569).
   - Production `https://satisfecho.de/news/<slug>.md`: **PENDING** - still `301` → `/en/news/…md`; follow-up locale-prefixed markdown is `404`. How we knew deploy of this fix is **not** done: `git merge-base --is-ancestor 5f39ff6d6 origin/master` = false; `origin/master:front/nginx.conf` still has `location ~ ^/news/ { return 301 /en$request_uri; }` **before** static `.md` rules; no Deploy to amvara9 after 2026-12-09.
5. **Overall:** **INCOMPLETE** (local **PASS**; production step 5 not closable). Left as **TESTING-** per `agents2/020-test.md` production wait rules (no fixed sleep; wait for promote + green deploy). Not **WIP** - implementation verified on development.
6. **Product owner feedback:** Shared-dev news list → article path remains fixed. Production visitors on satisfecho.de still hit not-found until the next `development` → `master` night promote ships the nginx ordering change. No coder rework indicated.
7. **URLs tested:**
   1. http://127.0.0.1:14202/news
   2. http://127.0.0.1:14202/en/news/2026-12-05-weekly-features-roundup
   3. http://127.0.0.1:14202/en/news/2026-12-05-500-improvements-in-2026
   4. http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md
   5. http://127.0.0.1:14202/news/2026-12-05-500-improvements-in-2026.md
   6. http://127.0.0.1:14202/news/index.json
   7. https://satisfecho.de/api/health (GET `{"status":"ok"}`)
   8. https://satisfecho.de/news/2026-12-05-weekly-features-roundup.md (301 - old build)
   9. https://satisfecho.de/news/2026-12-05-500-improvements-in-2026.md (301 - old build)
   10. https://satisfecho.de/en/news/2026-12-05-weekly-features-roundup.md (404 - redirected path)
8. **Relevant log excerpts:**
   - `pos-front`: no error/TS/bundle-failure lines in last 20m.
   - `pos-back`: `back_err_count=0` for error/exception/traceback in last 20m (access INFO only).
   - Prod curl: `HTTP/2 301` `location: /en/news/2026-12-05-weekly-features-roundup.md` (and same pattern for `500-improvements` slug).

**Next tester:** Poll until `5f39ff6d6` (or successor with the nginx fix) is ancestor of `origin/master` **and** a newer green Deploy to amvara9 exists; then confirm `curl -sI https://satisfecho.de/news/<slug>.md` is **200** markdown, click from `/en/news`, append final **PASS**, rename **TESTING → CLOSED** (or **WIP** if prod still redirects after deploy). Earliest expected promote window: next 02:00-05:00 Europe/Madrid night cycle (step 009).

## Test report (continuation 2026-12-10 10:02 UTC - still awaiting prod deploy)

1. **Date/time (UTC):** 2026-12-10 10:02:28 start - 10:02:43 end. Log window: last ~20m on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 host). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` @ `70c55fbbb` (fix still at `5f39ff6d6`). Latest successful Deploy to amvara9: https://github.com/satisfecho/pos/actions/runs/48201053593 (2026-12-09, master `05728cd6c`) - does **not** include this nginx fix. Outside night promote window (02:00-05:00 Europe/Madrid); local wall clock ~11:02 CET.
3. **What was tested:** Re-ran steps 1-4 and 6; re-probed step 5 on satisfecho.de; checked deploy readiness signals (ancestor on master, Deploy to amvara9 run list, live curl).
4. **Results:**
   - Stack up on HAProxy 14202: **PASS** - `pos-haproxy` `127.0.0.1:14202->4202`.
   - `test-news.mjs` (HEADLESS=1, Chromium snap): **PASS** - `PASS: /news list, click→detail, and markdown static OK` (body length 1805; markdown status 200).
   - Manual `/en/news` article URLs: **PASS** - both detail paths HTTP 200; `Post not found` absent in response HTML (both slugs).
   - Local curl `/news/<slug>.md` and `/news/index.json`: **PASS** - HTTP 200, `text/markdown` / `application/json` (no 301) for both slugs.
   - Docs gate `docs/0109-public-news-blog.md`: **PASS** - legacy redirect must **not** apply to `.md` or `index.json` (#569).
   - Production `https://satisfecho.de/news/<slug>.md`: **PENDING** - still `301` → `/en/news/…md`; follow-up locale-prefixed markdown is `404`. How we knew deploy of this fix is **not** done: `git merge-base --is-ancestor 5f39ff6d6 origin/master` = false; `origin/master:front/nginx.conf` still has `location ~ ^/news/ { return 301 /en$request_uri; }` **before** static `.md` rules; no Deploy to amvara9 after 2026-12-09.
5. **Overall:** **INCOMPLETE** (local **PASS**; production step 5 not closable). Left as **TESTING-** per `agents2/020-test.md` production wait rules (no fixed sleep; wait for promote + green deploy). Not **WIP** - implementation verified on development. Not **CLOSED** - Testing instructions step 5 still open.
6. **Product owner feedback:** Shared-dev news list → article path remains fixed. Production visitors on satisfecho.de still hit not-found until the next `development` → `master` night promote ships the nginx ordering change. No coder rework indicated.
7. **URLs tested:**
   1. http://127.0.0.1:14202/news
   2. http://127.0.0.1:14202/en/news/2026-12-05-weekly-features-roundup
   3. http://127.0.0.1:14202/en/news/2026-12-05-500-improvements-in-2026
   4. http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md
   5. http://127.0.0.1:14202/news/2026-12-05-500-improvements-in-2026.md
   6. http://127.0.0.1:14202/news/index.json
   7. https://satisfecho.de/api/health (GET `{"status":"ok"}`)
   8. https://satisfecho.de/news/2026-12-05-weekly-features-roundup.md (301 - old build)
   9. https://satisfecho.de/news/2026-12-05-500-improvements-in-2026.md (301 - old build)
   10. https://satisfecho.de/en/news/2026-12-05-weekly-features-roundup.md (404 - redirected path)
8. **Relevant log excerpts:**
   - `pos-front`: `front_err=0` for error/TS/bundle-failure lines in last 20m.
   - `pos-back`: `back_err=0` for error/exception/traceback/500 in last 20m.
   - Prod curl: `HTTP/2 301` `location: /en/news/2026-12-05-weekly-features-roundup.md` (and same pattern for `500-improvements` slug).

**Next tester:** Poll until `5f39ff6d6` (or successor with the nginx fix) is ancestor of `origin/master` **and** a newer green Deploy to amvara9 exists; then confirm `curl -sI https://satisfecho.de/news/<slug>.md` is **200** markdown, click from `/en/news`, append final **PASS**, rename **TESTING → CLOSED** (or **WIP** if prod still redirects after deploy). Earliest expected promote window: next 02:00-05:00 Europe/Madrid night cycle (step 009).


## Test report (continuation 2026-12-10 10:09 UTC - still awaiting prod deploy)

1. **Date/time (UTC):** 2026-12-10 10:09:55 start - 10:09:58 end. Log window: last ~20m on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 host). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` @ `79a5d0355` (fix still at `5f39ff6d6`). Latest successful Deploy to amvara9: https://github.com/satisfecho/pos/actions/runs/48201053593 (2026-12-09, master `05728cd6c`) - does **not** include this nginx fix. Outside night promote window (02:00-05:00 Europe/Madrid); wall clock ~11:10 CET.
3. **What was tested:** Re-ran steps 1-4 and 6; re-probed step 5 on satisfecho.de; checked deploy readiness signals (ancestor on master, Deploy to amvara9 run list, live curl).
4. **Results:**
   - Stack up on HAProxy 14202: **PASS** - `pos-haproxy` `127.0.0.1:14202->4202`.
   - `test-news.mjs` (HEADLESS=1, Chromium snap): **PASS** - `PASS: /news list, click→detail, and markdown static OK` (body length 1805; markdown status 200).
   - Manual `/en/news` article URLs: **PASS** - both detail paths HTTP 200; `Post not found` absent in response HTML (both slugs).
   - Local curl `/news/<slug>.md` and `/news/index.json`: **PASS** - HTTP 200, `text/markdown` / `application/json` (no 301) for both slugs.
   - Docs gate `docs/0109-public-news-blog.md`: **PASS** - legacy redirect must **not** apply to `.md` or `index.json` (#569).
   - Production `https://satisfecho.de/news/<slug>.md`: **PENDING** - still `301` → `/en/news/…md`; follow-up locale-prefixed markdown is `404`. How we knew deploy of this fix is **not** done: `git merge-base --is-ancestor 5f39ff6d6 origin/master` = false; `origin/master:front/nginx.conf` still has `location ~ ^/news/ { return 301 /en$request_uri; }` **before** static `.md` rules; no Deploy to amvara9 after 2026-12-09.
5. **Overall:** **INCOMPLETE** (local **PASS**; production step 5 not closable). Left as **TESTING-** per `agents2/020-test.md` production wait rules (no fixed sleep; wait for promote + green deploy). Not **WIP** - implementation verified on development. Not **CLOSED** - Testing instructions step 5 still open.
6. **Product owner feedback:** Shared-dev news list → article path remains fixed. Production visitors on satisfecho.de still hit not-found until the next `development` → `master` night promote ships the nginx ordering change. No coder rework indicated.
7. **URLs tested:**
   1. http://127.0.0.1:14202/news
   2. http://127.0.0.1:14202/en/news/2026-12-05-weekly-features-roundup
   3. http://127.0.0.1:14202/en/news/2026-12-05-500-improvements-in-2026
   4. http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md
   5. http://127.0.0.1:14202/news/2026-12-05-500-improvements-in-2026.md
   6. http://127.0.0.1:14202/news/index.json
   7. https://satisfecho.de/api/health (GET `{"status":"ok"}`)
   8. https://satisfecho.de/news/2026-12-05-weekly-features-roundup.md (301 - old build)
   9. https://satisfecho.de/news/2026-12-05-500-improvements-in-2026.md (301 - old build)
   10. https://satisfecho.de/en/news/2026-12-05-weekly-features-roundup.md (404 - redirected path)
8. **Relevant log excerpts:**
   - `pos-front`: no error/TS/bundle-failure lines in last 20m during this run.
   - `pos-back`: `back_err_count=0` for error/exception/traceback in last 20m.
   - Prod curl: `HTTP/2 301` `location: /en/news/2026-12-05-weekly-features-roundup.md` (and same pattern for `500-improvements` slug).

**Next tester:** Poll until `5f39ff6d6` (or successor with the nginx fix) is ancestor of `origin/master` **and** a newer green Deploy to amvara9 exists; then confirm `curl -sI https://satisfecho.de/news/<slug>.md` is **200** markdown, click from `/en/news`, append final **PASS**, rename **TESTING → CLOSED** (or **WIP** if prod still redirects after deploy). Earliest expected promote window: next 02:00-05:00 Europe/Madrid night cycle (step 009).

## Test report (final 2026-12-10 10:18 UTC - deploy-blocker archive)

1. **Date/time (UTC):** 2026-12-10 10:17:52 start - 10:18:08 end. Log window: last ~20m on `pos-front` / `pos-back`.
2. **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` (amvara3 host). `BASE_URL=http://127.0.0.1:14202`. Branch: `development` @ `367b00e15` (fix still at `5f39ff6d6`). Latest successful Deploy to amvara9: https://github.com/satisfecho/pos/actions/runs/48201053593 (2026-12-09, master `05728cd6c`) - does **not** include this nginx fix. Outside night promote window (02:00-05:00 Europe/Madrid); wall clock ~11:18 CET.
3. **What was tested:** Steps 1-4 and 6 fully; step 5 still blocked (no promote/deploy of fix). Applied **Deploy-blocker archive** from `docs/agent-loop.md` after repeated TESTING cycles (local already proven; prod cannot pass until night promote).
4. **Results:**
   - Stack up on HAProxy 14202: **PASS** - `pos-haproxy` `127.0.0.1:14202->4202`.
   - `test-news.mjs` (HEADLESS=1, Chromium snap): **PASS** - `PASS: /news list, click→detail, and markdown static OK` (body length 1805; markdown status 200).
   - Manual `/en/news` article URLs: **PASS** - both detail paths HTTP 200; `Post not found` count 0 in response HTML (both slugs).
   - Local curl `/news/<slug>.md` and `/news/index.json`: **PASS** - HTTP 200, `text/markdown` / `application/json` (no 301) for both slugs.
   - Docs gate `docs/0109-public-news-blog.md`: **PASS** - legacy redirect must **not** apply to `.md` or `index.json` (#569).
   - Production `https://satisfecho.de/news/<slug>.md`: **N/A - deploy blocker** - still `301` → `/en/news/…md` on old build. How we knew deploy of this fix is **not** done: `git merge-base --is-ancestor 5f39ff6d6 origin/master` = false; `origin/master:front/nginx.conf` still has `location ~ ^/news/ { return 301 /en$request_uri; }` **before** static `.md` rules; no Deploy to amvara9 after 2026-12-09. Not a product-code failure.
5. **Overall:** **PASS** (development acceptance). Production step 5 is a **deploy blocker**, not a coder rework. **Loop protection / deploy-blocker archive:** stop cycling **TESTING**; rename **TESTING → CLOSED**. Resume post-promote prod curl + `/en/news` click on a new **UNTESTED** (or reopen verification) after green Deploy to amvara9 includes `5f39ff6d6` (or successor). Keep GitHub **#569** open until prod markdown is 200.
6. **Product owner feedback:** News list → article works on the shared dev host; visitors on satisfecho.de will keep seeing not-found until the next night promote ships the nginx ordering change. No further product code needed before that deploy.
7. **URLs tested:**
   1. http://127.0.0.1:14202/news
   2. http://127.0.0.1:14202/en/news/2026-12-05-weekly-features-roundup
   3. http://127.0.0.1:14202/en/news/2026-12-05-500-improvements-in-2026
   4. http://127.0.0.1:14202/news/2026-12-05-weekly-features-roundup.md
   5. http://127.0.0.1:14202/news/2026-12-05-500-improvements-in-2026.md
   6. http://127.0.0.1:14202/news/index.json
   7. https://satisfecho.de/api/health (GET `{"status":"ok"}`)
   8. https://satisfecho.de/news/2026-12-05-weekly-features-roundup.md (301 - old build; deploy blocker)
   9. https://satisfecho.de/news/index.json (200 JSON on live; list index already exact-match)
8. **Relevant log excerpts:**
   - `pos-front`: error/TS/bundle-failure count `0` in last 20m.
   - `pos-back`: error/exception/traceback/500 count `0` in last 20m.
   - Prod curl: `HTTP/2 301` `location: /en/news/2026-12-05-weekly-features-roundup.md`.
   - Puppeteer: `PASS: /news list, click→detail, and markdown static OK`.
