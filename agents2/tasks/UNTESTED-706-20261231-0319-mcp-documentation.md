# Document and surface tenant MCP keys as a discoverable feature

## Status
- **UNTESTED** - feature coder 010 shipped public MCP discoverability. Waiting for tester.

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
