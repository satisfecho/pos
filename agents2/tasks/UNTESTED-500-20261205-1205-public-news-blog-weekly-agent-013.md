# Public news/blog + weekly blog agent (013)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/500
- **500**

## Problem / goal
Ship a public **News / Blog** on the marketing site (`/news` list + `/news/:slug` detail; `/blog` alias OK) and a **weekly agent** (suggested **`013-weekly-blog`**) in `agents2` / `pos-cursor-loop.sh` that digests the past week from `CHANGELOG.md` and closed issues/tasks into a post. If there is nothing material to announce, **do not invent filler** - open a `needs-human` GitHub issue and ask on Discord when `POS_NEWS_DISCORD_WEBHOOK_URL` (or documented Maestro/Luipy fallback) is configured.

**First ship (seed content):** two English posts - (1) weekly features roundup from real CHANGELOG / closed work (MCP, dish-ready alerts, QR labels, menu product detail, etc.; no Redmine or customer names), (2) milestone **500+ features/enhancements in 2026** with honest counts (>1 per day pace). Prefer **repo content** (e.g. `front/public/news/*.md`) so agents can add posts without a DB CMS.

Out of scope: tenant restaurant blogs, email blast (`docs/0093`), auto-posting customer/PII stories.

## High-level instructions for coder
- Add public `/news` (+ detail) with landing nav/footer links consistent with `/features`, `/about`, `/pricing`; SEO basics; newest first; no login.
- Store posts as repo markdown (or equivalent compiled content); English first; i18n stubs OK.
- Wire agent **013** (name may vary): role prompt, stamp dir, ~7-day preflight script, `pos-cursor-loop.sh` step + CLI, document in `docs/agent-loop.md` and a short `docs/0xxx-public-news-blog.md`.
- Empty week: GitHub `needs-human` ask (+ Discord when webhook set); stamp last run; max one automated weekly post unless a human asks for more. Skip in prod-ops mode.
- Publish the two seed posts as part of first acceptance.
- Smoke: `/news` and one post URL return 200 (Puppeteer or curl). Work on **`development`**; normal promote cadence (not security-urgent unless labeled later).
- Do not paste secrets, webhook URLs with tokens, customer names, or Redmine links into public posts, Discord, commits, or task files.

## Status
- Restored by Agent 001: issue already had `agent:planned` and a comment pointing at this path, but the file was missing from `agents2/tasks/`.
- **Implemented by Agent 010 (2026-12-05):** public `/news` + `/blog` alias; seed posts; agent **013** + preflight + loop wiring; docs `0109`.
- **Re-restored by Agent 010 (2026-12-05T12:40Z):** cherry-picked `origin/wip/agent-host-autoshelve-20261205T1230Z` onto `development` after host autoshelve cleared the tree; `test:news` PASS on amvara3 `14202`; 013 preflight skips (weekly not due). Handed off as **UNTESTED**.

## What changed (coder notes)
- `front/public/news/index.json` + two EN markdown posts (weekly roundup + 500+ milestones with honest CHANGELOG/CLOSED counts).
- Angular `NewsPageComponent` / `NewsDetailComponent`; routes; nav/footer; SEO; sitemap; nginx static for `.md` / `index.json`.
- Shared `markdown-to-html.ts` (changelog modal reuses it).
- Agent `013-weekly-blog.md`, `scripts/weekly-blog-preflight.sh`, stamp dir, `pos-cursor-loop.sh blog|013`, `docs/0109-public-news-blog.md`, `config.env.example` `POS_NEWS_DISCORD_WEBHOOK_URL`.
- Smoke: `npm run test:news` (PASS on amvara3 `14202`).

## Testing instructions

### What to verify
1. `/news` loads without login, shows translated title and both seed posts (newest first).
2. `/news/2026-12-05-weekly-features-roundup` and `/news/2026-12-05-500-improvements-in-2026` render body content.
3. `/blog` redirects to `/news`; landing/footer News links work.
4. Static `GET /news/index.json` and `GET /news/<slug>.md` return 200 (not SPA HTML).
5. Agent loop: `./agents2/pos-cursor-loop.sh blog` skips when weekly not due; help lists `013`.
6. No Angular compile errors in `pos-front` logs.

### How to test
```bash
BASE_URL=http://127.0.0.1:14202 npm run test:news --prefix front
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:14202/news
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:14202/news/index.json
./agents2/pos-cursor-loop.sh blog
docker logs --since 10m pos-front | grep -iE 'error|TS[0-9]' | tail -20
```

### Pass-fail criteria
- **Pass:** `test:news` PASS; news list + detail 200; index.json is JSON; no new front compile errors; 013 step skips cleanly when not due.
- **Fail:** blank list, missing seed posts, SPA shell for `.md`/`index.json`, or compile errors from news components.
