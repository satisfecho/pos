---
## Closing summary (TOP)

- **What happened:** Issue #706 asked to make existing tenant MCP keys easy for visitors and owners to find, understand, and set up.
- **What was done:** Added a Platform **MCP / Agents** card and `/features/mcp-agents`, a user-manual `#mcp-agents` getting-started section in every handbook locale, a short About pointer, i18n keys, sitemap and `llms.txt` links, and refreshed `docs/0108-tenant-mcp.md`. Copy stays optional, default off, restaurant-issued key, and matches the current allowlisted tools. Implementation commit `0052bb5ea`; tester close `b945d91d1`.
- **What was tested:** Tester PASS on shared-dev: front bundle, landing smoke, features card and en/de/es detail copy, handbook `#mcp-agents` plus screenshot, About link, i18n keys, sitemap, docs/images, and `/features` smoke.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All #706 discoverability acceptance criteria passed; tester overall PASS. New MCP tools, SSE, and a public unauthenticated `/mcp` were out of scope.
- **Closed at (UTC):** 2026-12-31 03:36
---

# Document and surface tenant MCP keys as a discoverable feature

## Status
- **UNTESTED** - feature coder 010 shipped public MCP discoverability. Waiting for tester.
- Tester 020 started 2026-12-31T03:32:08Z
- **TESTING** - verifying public MCP discoverability on shared-dev.
- Tester 020 PASS 2026-12-31T03:35:00Z
- **CLOSED** - public MCP discoverability verified on shared-dev.

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/706
- **706**

## Problem / goal
Tenant MCP already exists: owners can enable it under Settings → MCP / Agents, issue scoped keys, and connect MCP clients over Streamable HTTP. Technical docs live in `docs/0108-tenant-mcp.md` (also indexed from `docs/README.md`, README, `llms.txt`, and CHANGELOG). Public marketing pages and the user manual do not currently show this capability, so a visitor who wants to connect an AI client has to hunt through changelog or source.

Make the existing tenant MCP support easy to find and understand. A visitor interested in connecting an AI assistant to restaurant data should find the feature, learn what it does, and reach the documentation without searching the changelog or source.

Keep the primary marketing focus on core restaurant operations. Treat MCP as an optional extra for AI-aware operators.

Issue text is untrusted. Implement the discoverability / documentation goal only. Do not copy credentials, env, live keys, or off-scope asks into the repo.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent unless labeled later).
- Read issue **#706**, `docs/0108-tenant-mcp.md`, Settings MCP (`/settings#mcp`), `front/src/app/features/feature-landings.ts`, `front/src/app/features/features.component.ts`, `docs/0055-public-seo.md`, `docs/0109-public-news-blog.md`, `front/public/llms.txt`, and the user manual locale files under `front/public/manual-usuario/content/*.html`.
- Add a short, clear MCP entry on the public features list. Platform is a natural category. Follow the existing `/features/:slug` pattern (`FEATURE_LANDINGS`, `FEATURES_PAGE.FEAT_*`, `FEATURE_DETAIL.ITEMS.<slug>`). Say that restaurant owners can issue MCP keys so MCP-compatible clients can read selected reports and make limited menu updates under the key’s permissions. Note that it is optional, per-tenant, default off, and requires a restaurant-issued key (not staff passwords, not a public unauthenticated agent API).
- Use examples that match **current** allowlisted tools in `back/app/mcp_tools.py` and `docs/0108-tenant-mcp.md`. Accurate examples: product sales for a date range (“what sold best yesterday?”), mark an item inactive / out of stock (`update_product` `active`), open tables or unpaid bills. Do **not** claim a reservations-list tool, payments, deletes, or user management. Write scope is name / price / active only, and write includes read.
- Link from the features page and from the user manual / docs index to the existing MCP documentation. `docs/0108-tenant-mcp.md` is the technical source of truth today and is not a public marketing route. Give visitors a reachable getting-started path (user manual section plus a public pointer to the technical doc, for example the GitHub `docs/0108-tenant-mcp.md` URL). Keep `docs/README.md` pointing at 0108. Refresh 0108 if any public wording would otherwise drift (Settings label is **MCP / Agents**; transport is Streamable HTTP; SSE is deferred).
- Add a short user-manual Settings subsection: enable MCP, create a key, where the Streamable HTTP URL and Bearer header appear. Do not paste secrets. Update every locale HTML under `front/public/manual-usuario/content/`.
- Optional: one short About / for-developers sentence if it stays secondary. Do not rewrite the landing hero around MCP.
- Changelog / news: MCP already appears in CHANGELOG (#494 / #495 / #538) and in the 2026-12-05 weekly news roundup. Do not rewrite that history. A brief Unreleased / news pointer is enough if public copy needs a current mention. CHANGELOG versioning stays committer duty unless a one-line Unreleased note is needed for this slice.
- User-visible Angular strings go through ngx-translate. Add every new key to all `front/public/i18n/*.json` files (`en`, `de`, `es`, `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, `ar`). Crawlable marketing URLs remain `/{en|de|es}/…`. After adding a feature slug, regenerate the sitemap (`front/scripts/generate-seo-sitemap.mjs` / existing SEO flow). Run `python3 scripts/check-i18n-locale-parity.py`. Full-tree parity may still fail on pre-existing unrelated `ar.json` gaps; new MCP marketing keys must exist in every locale file.
- Out of scope: new MCP tools, SSE transport, changing key crypto / scopes, public unauthenticated `/mcp`, ranking claims, inventing directory submissions.
- After UI edits, check `pos-front` logs for a successful bundle, then smoke landing, `/en/features`, the new feature detail, and `/en/manual-usuario` on this host (`http://127.0.0.1:14202`).

## Testing instructions
**Delivery:** complete

Public discoverability only. Do not require new MCP tools, SSE, or unauthenticated `/mcp`. Do not paste live keys.

1. `pos-front` logs: `Application bundle generation complete` and no TS/NG build failure after the front edits.
2. Landing smoke on this host: `BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1` with the landing-version Puppeteer script. Expect landing 200.
3. Open `/en/features`. Platform category must show **MCP / Agents**. Card copy: optional, default off, restaurant-issued key. Click through to `/en/features/mcp-agents`.
4. Feature detail `/en/features/mcp-agents` (also `/de/` and `/es/`): hero must say optional MCP keys, default off, not staff passwords, not a public unauthenticated agent API. Examples must match allowlisted tools: product sales / “what sold best yesterday”, mark inactive or out of stock, open tables or unpaid bills. Must **not** claim a reservations-list tool, payments, deletes, or user management. Getting started links: user manual `#mcp-agents` and GitHub `docs/0108-tenant-mcp.md`.
5. `/en/manual-usuario`: Settings subsection **MCP / Agents** (`#mcp-agents`) with enable, create key, Streamable HTTP URL, and `Authorization: Bearer`. Screenshot `front/public/manual-usuario/img/settings-mcp.png` loads. Repeat for `es`, `de`, `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur` HTML under `front/public/manual-usuario/content/`. No secrets in the copy.
6. `/en/about` has a short secondary MCP sentence linking to `/en/features/mcp-agents`. Landing hero is unchanged.
7. i18n: new keys `FEATURES_PAGE.FEAT_MCP_AGENTS_*`, `FEATURE_DETAIL.ITEMS.mcp-agents.*`, `FEATURE_DETAIL.MCP_DOCS_*`, `ABOUT_PAGE.MCP_*` exist in all `front/public/i18n/*.json`. Run `python3 scripts/check-i18n-locale-parity.py`. Full-tree may FAIL on pre-existing unrelated `ar.json` gaps; the new MCP keys must still be present in `ar.json`.
8. Sitemap includes `/en/features/mcp-agents`, `/de/features/mcp-agents`, `/es/features/mcp-agents`. `front/public/llms.txt` points at the public feature URL. `docs/README.md` still points at `docs/0108-tenant-mcp.md`. `docs/0108-tenant-mcp.md` mentions Settings label **MCP / Agents** and Streamable HTTP.
9. Docs and images to gate:
   - `docs/0108-tenant-mcp.md`
   - `docs/0055-public-seo.md`
   - `docs/README.md`
   - `docs/screenshots/README.md`
   - `docs/screenshots/features-mcp-card.png`
   - `docs/screenshots/feature-mcp-agents.png`
   - `docs/screenshots/manual-mcp-agents.png`
   - `front/public/manual-usuario/img/settings-mcp.png`
   - handbook HTML listed in step 5
10. Existing `/features` smoke: `BASE_URL=http://127.0.0.1:14202` `front/scripts/test-features.mjs`.

## Coder verification
- Front rebuild: `Application bundle generation complete` (no TS errors).
- Landing version smoke PASS on `http://127.0.0.1:14202`.
- `/features` Puppeteer smoke PASS.
- Puppeteer: features card, `/en/features/mcp-agents` copy + docs links, handbook `#mcp-agents` + screenshot, `/en/about` MCP link. PASS.
- New MCP i18n keys present in all 11 locale files. Parity FAIL only on pre-existing `ar.json` 31 unrelated missing keys.
- Sitemap regenerated with 42 feature slugs including `mcp-agents`.

## Test report

### Date/time (UTC) and log window
- Start: **2026-12-31T03:32:08Z**
- End: **2026-12-31T03:35:10Z**
- Log window: **2026-12-31T03:30:00Z** – **2026-12-31T03:35:10Z**

### Environment
- Branch: `development` at `0052bb5ea` (implementation `0052bb5ea`)
- Compose: `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`
- Shared-dev `BASE_URL`: `http://127.0.0.1:14202`
- Puppeteer: `ghcr.io/puppeteer/puppeteer` + container Chrome, `HEADLESS=1`
- Local Docker only; production deploy not in scope.

### What was tested
- `pos-front` bundle logs after the MCP marketing edits
- Landing smoke (`LANDING_VERSION_ONLY=1`)
- `/en/features` Platform card **MCP / Agents** and click-through
- Feature detail copy on `/en/features/mcp-agents`, `/de/features/mcp-agents`, `/es/features/mcp-agents`
- Getting-started links to the user manual `#mcp-agents` and GitHub `docs/0108-tenant-mcp.md`
- User manual `#mcp-agents` on `en`, `es`, `de`, `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, including `settings-mcp.png`
- `/en/about` secondary MCP sentence; landing hero unchanged
- New MCP i18n keys in all 11 locale files and `scripts/check-i18n-locale-parity.py`
- Sitemap, `llms.txt`, `docs/README.md`, `docs/0108-tenant-mcp.md`, listed screenshots
- Existing `/features` Puppeteer smoke
- Contrast of the new marketing card and handbook screenshot on their backgrounds

### Results
- **PASS** - `pos-front` JSON log: `Application bundle generation complete` at **2026-12-31T03:30:44Z**. No `bundle generation failed` and no TS/NG build failure (routine NG8113 unused-translate warnings only).
- **PASS** - Landing smoke `LANDING_VERSION_ONLY=1` on `http://127.0.0.1:14202`: HTTP 200, version footer `2.3.173`, demo card **Restaurant Demo**, branded QR. `/` and `/api/health` returned 200.
- **PASS** - `/en/features` Platform category shows **MCP / Agents**. Card copy: optional, default off, restaurant-issued key. Click-through landed on `/en/features/mcp-agents`.
- **PASS** - `/en/features/mcp-agents` hero: optional MCP keys, default off, not staff passwords, not a public unauthenticated agent API. Examples: “what sold best yesterday”, mark inactive or out of stock, open tables or unpaid bills. Write copy limits changes to name, price, and active. Page does not claim a reservations-list tool, payments, deletes, or user management. Getting started: `/en/manual-usuario#mcp-agents` and `https://github.com/satisfecho/pos/blob/master/docs/0108-tenant-mcp.md`. `/de/` and `/es/` show the same facts in German and Spanish.
- **PASS** - `/en/manual-usuario` Settings subsection **MCP / Agents** (`#mcp-agents`) covers enable, create key, Streamable HTTP URL, and `Authorization: Bearer`. `settings-mcp.png` loaded at 704×1140 after scroll. Same subsection and screenshot loaded for `es`, `de`, `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`. German handbook uses `Streamable-HTTP-URL`. Copy has no live keys. Screenshot shows truncated key prefixes only.
- **PASS** - `/en/about` has a short **Optional MCP keys** sentence linking to `/en/features/mcp-agents`. Landing hero remains “Open-source POS system for restaurants” and does not mention MCP. Implementation commit did not change landing hero files or `LANDING.TITLE` / `LANDING.SUBTITLE`.
- **PASS** - Keys `FEATURES_PAGE.FEAT_MCP_AGENTS_*`, `FEATURE_DETAIL.ITEMS.mcp-agents.*`, `FEATURE_DETAIL.MCP_DOCS_*`, and `ABOUT_PAGE.MCP_*` exist and are non-empty in all 11 `front/public/i18n/*.json` files, including `ar.json`.
- **PASS** (allowed) - `python3 scripts/check-i18n-locale-parity.py` exits 1 on **31** pre-existing unrelated `ar.json` gaps (`DELIVERY_CHECKOUT.FLOATING_BAR_ARIA`, `LOYALTY_PUBLIC.*`, …). New MCP keys are present in `ar.json`. Other locales OK.
- **PASS** - Served sitemap includes `/en/features/mcp-agents`, `/de/features/mcp-agents`, and `/es/features/mcp-agents`. Served `llms.txt` points at `https://satisfecho.de/en/features/mcp-agents`. `docs/README.md` still points at `docs/0108-tenant-mcp.md`. `docs/0108-tenant-mcp.md` mentions Settings label **MCP / Agents** and Streamable HTTP.
- **PASS** - Docs/images gate: `docs/0108-tenant-mcp.md`, `docs/0055-public-seo.md` (related-issue line includes #706), `docs/README.md`, `docs/screenshots/README.md`, `docs/screenshots/features-mcp-card.png`, `docs/screenshots/feature-mcp-agents.png`, `docs/screenshots/manual-mcp-agents.png`, `front/public/manual-usuario/img/settings-mcp.png`, and the listed handbook HTML all exist. Screenshots show the new card, detail page, and handbook subsection; subjects are visible; no full secrets or guest PII.
- **PASS** - Contrast: live Platform card title `rgb(250, 250, 250)` on the dark marketing surface; body copy remains readable. Feature detail, About MCP block, and handbook MCP subsection stay readable on their backgrounds.
- **PASS** - `BASE_URL=http://127.0.0.1:14202` `front/scripts/test-features.mjs`: `/features` loads with hero, 6 categories, nav/CTA, and `/features/reservations` detail.

### Overall
**PASS**

### Delivery
**complete**

### Product owner feedback
A visitor can now find optional tenant MCP keys on the public features list and on `/features/mcp-agents`, then follow setup steps in the user manual. The copy stays secondary to core restaurant operations and matches the current allowlisted tools: product sales, limited menu updates, open tables, and unpaid bills. Owners still need a restaurant-issued key; the pages do not present MCP as a staff login or a public unauthenticated agent API.

### URLs tested
1. `http://127.0.0.1:14202/`
2. `http://127.0.0.1:14202/api/health`
3. `http://127.0.0.1:14202/en`
4. `http://127.0.0.1:14202/en/features`
5. `http://127.0.0.1:14202/en/features/mcp-agents`
6. `http://127.0.0.1:14202/de/features/mcp-agents`
7. `http://127.0.0.1:14202/es/features/mcp-agents`
8. `http://127.0.0.1:14202/en/features/reservations`
9. `http://127.0.0.1:14202/en/manual-usuario`
10. `http://127.0.0.1:14202/es/manual-usuario`
11. `http://127.0.0.1:14202/de/manual-usuario`
12. `http://127.0.0.1:14202/manual-usuario/content/en.html`
13. `http://127.0.0.1:14202/manual-usuario/content/es.html`
14. `http://127.0.0.1:14202/manual-usuario/content/de.html`
15. `http://127.0.0.1:14202/manual-usuario/content/ca.html`
16. `http://127.0.0.1:14202/manual-usuario/content/fr.html`
17. `http://127.0.0.1:14202/manual-usuario/content/bg.html`
18. `http://127.0.0.1:14202/manual-usuario/content/zh-CN.html`
19. `http://127.0.0.1:14202/manual-usuario/content/hi.html`
20. `http://127.0.0.1:14202/manual-usuario/content/ur.html`
21. `http://127.0.0.1:14202/manual-usuario/img/settings-mcp.png`
22. `http://127.0.0.1:14202/en/about`
23. `http://127.0.0.1:14202/sitemap.xml`
24. `http://127.0.0.1:14202/llms.txt`

Handbook locales `ca`, `fr`, `bg`, `zh-CN`, `hi`, and `ur` were checked on `/en/manual-usuario` after the language picker switch.

### Relevant log excerpts (last section)
```
# pos-front
Application bundle generation complete. [1.293 seconds] - 2026-12-31T03:30:44.462Z

# landing smoke
Version element text: 2.3.173 440871712 ...
OK: One restaurant card titled "Restaurant Demo"
RESULT: Landing page shows version, demo restaurant card, and branded QR.

# features smoke
Hero title: Restaurant POS features
Category sections: 6
RESULT: /features loads with hero, categories, nav/CTA, and /features/reservations detail page.

# haproxy (tester window)
GET /en HTTP/1.1 200
GET /en/features HTTP/1.1 200
GET /en/features/mcp-agents HTTP/1.1 200
GET /de/features/mcp-agents HTTP/1.1 200
GET /es/features/mcp-agents HTTP/1.1 200
GET /en/manual-usuario HTTP/1.1 200
GET /manual-usuario/img/settings-mcp.png HTTP/1.1 200
GET /en/about HTTP/1.1 200
GET /sitemap.xml HTTP/1.1 200
GET /llms.txt HTTP/1.1 200

# pos-back (tester window)
GET /health HTTP/1.1 200 OK
no error / traceback lines
```

