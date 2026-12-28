# Public news / blog + weekly agent (013)

Public marketing **News** lives at **`/news`** (list) and **`/news/:slug`** (detail). **`/blog`** redirects to **`/news`**. No login. Posts are **repo markdown** under **`front/public/news/`** so agents can publish without a DB CMS.

## Content layout

| Path | Role |
|------|------|
| `front/public/news/index.json` | Ordered metadata (`slug`, `date`, `title`, `summary`, `seoDescription`); newest first |
| `front/public/news/<slug>.md` | English body (ASCII hyphens). First `#` title is hidden in the detail UI (page uses index title) |
| `front/public/sitemap.xml` | Include `/news` and each post URL |

Angular loads the index and bodies via `HttpClient` (`NewsPageComponent`, `NewsDetailComponent`). Shared markdown → HTML: `front/src/app/shared/markdown-to-html.ts`.

## Nav / SEO

Landing, marketing pages, and the shared footer link **News** (`LANDING.NAV_NEWS`). Clicking footer **News** opens the list from the top (hero / title), including a second click while already on `/news` or a locale path such as `/en/news` (#683). Marketing routes restore scroll to the top on navigation; in-page fragments such as landing `#guests` / `#demo` still scroll to the section. SEO: `/news` in `SeoService` `MARKETING_PAGES`; detail pages set title/description via `applyFeatureDetail`. Production nginx serves `/news/index.json` and `/news/*.md` as static files (not the SPA shell). Legacy unprefixed **HTML** article paths (`/news/<slug>`) 301 to `/en/news/<slug>`; that redirect must **not** apply to `.md` or `index.json` (detail pages fetch those absolute paths - #569). Same rule in `front/scripts/serve-seo-static.mjs`.

## Weekly agent 013

| Piece | Path |
|-------|------|
| Role prompt | `agents2/013-weekly-blog.md` |
| Stamp / scan | `agents2/013-weekly-blog/time-of-last-review.txt`, `last-scan.json` |
| Preflight | `scripts/weekly-blog-preflight.sh` → `$AGENT_LOOP_TMP/013-latest-context.txt` |
| Loop | `./agents2/pos-cursor-loop.sh blog` (aliases `weekly-blog`, `013`); full cycle after **011**; skipped in **`AGENT_LOOP_MODE=prod-ops`** |

**Behaviour:** If the past week has material Added/Changed CHANGELOG (or CLOSED tasks), publish **at most one** English post. If empty, open a GitHub issue with label **`needs-human`** and body key `weekly-blog: empty-week@YYYY-Www` - do not invent filler. Optional Discord ping when **`POS_NEWS_DISCORD_WEBHOOK_URL`** is set (never commit the URL).

Overrides: `AGENT_WEEKLY_BLOG_ALWAYS=1`, `AGENT_013_SKIP_PREFLIGHT=1`.

## Out of scope

Tenant restaurant blogs, email newsletter blasts (`docs/0079`), customer/PII stories, Redmine links in public posts.

## Smoke

```bash
BASE_URL=http://127.0.0.1:14202 npm run test:news --prefix front
# or curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:14202/news
```

See also: `docs/agent-loop.md`, `docs/0055-public-seo.md`, `docs/testing.md`.
