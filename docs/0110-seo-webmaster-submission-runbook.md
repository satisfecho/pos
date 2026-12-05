# SEO: webmaster submission runbook (#507)

Operator guide for **Google Search Console**, **Bing Webmaster Tools**, optional **IndexNow**, and **Brave** crawler access on `satisfecho.de`. Epic: [#502](https://github.com/satisfecho/pos/issues/502). Issue: [#507](https://github.com/satisfecho/pos/issues/507).

Agents do **not** claim verification, create third-party accounts, or store IndexNow keys in git. Secrets stay on the deploy host / local env (`INDEXNOW_KEY` / key file). See also [0055-public-seo.md](0055-public-seo.md).

## Prerequisites (code already in repo)

| Asset | URL / path |
|-------|------------|
| Sitemap | `https://satisfecho.de/sitemap.xml` (registry-driven; `npm run generate:sitemap`) |
| Robots | `https://satisfecho.de/robots.txt` |
| LLM listing | `https://satisfecho.de/llms.txt` and `/.well-known/llms.txt` |
| Marketing HTML | Prerendered routes (JS-off smoke: `npm run test:seo-js-off`) |

Confirm Content-Type is **not** HTML before submitting:

```bash
curl -sI https://satisfecho.de/robots.txt | head -n 5
curl -sI https://satisfecho.de/sitemap.xml | head -n 5
curl -s https://satisfecho.de/sitemap.xml | grep -E 'pricing|/news' | head
```

## Human-only checklist (do not mark done without operator access)

Copy to the GitHub issue and check off when finished:

1. [ ] Verify domain ownership in **Google Search Console** for `satisfecho.de` (DNS TXT or HTML file as GSC offers).
2. [ ] Submit sitemap `https://satisfecho.de/sitemap.xml` in GSC.
3. [ ] Spot-check **URL Inspection** on `/en`, `/en/features`, `/en/pricing`, and one `/news/...` post (indexed or queued; HTML has real H1).
4. [ ] Verify / import the same host in **Bing Webmaster Tools**; submit the same sitemap.
5. [ ] (Optional) Generate an IndexNow key; host it on the deploy host (see below); run bounded notify for **changed** URLs only.
6. [ ] Confirm **Brave Search** / Brave crawler can fetch `robots.txt`, `sitemap.xml`, and a marketing page without a bot wall (no Cloudflare challenge that blocks non-browser UAs on those paths).

## Google Search Console

1. Open [Google Search Console](https://search.google.com/search-console) with an account that owns the property.
2. Add URL-prefix or domain property for `satisfecho.de` (prefer domain + DNS if you control DNS).
3. Complete the verification challenge GSC shows (DNS TXT, HTML meta, or HTML file). **Do not** commit verification tokens into this repo.
4. Sitemaps → add `https://satisfecho.de/sitemap.xml` → Submit.
5. URL Inspection → test live URL for the paths in the checklist. Prefer apex `https://satisfecho.de/...` (canonical origin).

Re-submit the sitemap only after meaningful sitemap changes (new indexable routes), not on every deploy.

## Bing Webmaster Tools

1. Open [Bing Webmaster Tools](https://www.bing.com/webmasters).
2. Add / import `satisfecho.de` (Bing can import from GSC if already verified).
3. Complete Bing verification if prompted (again: no tokens in git).
4. Sitemaps → submit `https://satisfecho.de/sitemap.xml`.
5. Optional: enable IndexNow in Bing UI once the key file is live.

## IndexNow (optional, bounded)

IndexNow notifies participating engines (Bing and others) about **changed** URLs. Do **not** POST the full sitemap on every deploy.

### Key (never in git)

1. Generate a key: 8-128 chars, `A-Za-z0-9-` only (e.g. `uuidgen | tr -d '-' | tr 'A-F' 'a-f'`).
2. Put the key string alone in a UTF-8 text file on the **deploy host** (not committed):
   - Preferred stable path: document root `/.well-known/indexnow-key.txt` (contents = the key only).
   - Or IndexNow default: `/{key}.txt` at site root (filename = key, contents = key).
3. Set env for operators / CI secrets store: `INDEXNOW_KEY=<key>` (see `config.env.example`). Optional: `INDEXNOW_KEY_FILE=/path/to/file`, `INDEXNOW_KEY_LOCATION=https://satisfecho.de/.well-known/indexnow-key.txt`.

Prod nginx serves `text/plain` for `/.well-known/indexnow-key.txt` and for root `/{key}.txt` when those files exist under the front document root (files are deploy-host only).

### Bounded helper

From `front/` (or `npm run indexnow:submit --prefix front`):

```bash
# Dry-run (no POST): prints payload
INDEXNOW_KEY=your-key DRY_RUN=1 npm run indexnow:submit -- \
  https://satisfecho.de/en https://satisfecho.de/en/features https://satisfecho.de/en/pricing

# Live notify (max 50 URLs, deduped, retries)
INDEXNOW_KEY=your-key npm run indexnow:submit -- \
  https://satisfecho.de/news/some-slug
```

Rules enforced by `front/scripts/indexnow-submit.mjs`:

- Explicit URL args only (no auto full-sitemap dump).
- Host must match `SEO_CANONICAL_ORIGIN` host (default `satisfecho.de`).
- Dedupe; reject > 50 URLs per run.
- Retries with backoff on 429 / 5xx; treat 200 / 202 as success.

## Brave crawler accessibility

Brave Search uses its own crawler. No separate "submit sitemap" API is required for this runbook beyond making public assets reachable:

1. `curl -sI -A "Mozilla/5.0 (compatible; Brave Bot)" https://satisfecho.de/robots.txt` → expect `200` and `text/plain`.
2. Same for `sitemap.xml` and `/en/features` (HTML with an H1, not an empty SPA shell).
3. If a WAF / bot challenge blocks non-browser UAs on marketing paths, allowlist crawlers for `/`, `/en/`, `/en/features`, `/en/pricing`, `/en/news`, `/robots.txt`, `/sitemap.xml`, `/llms.txt` - do not cloak different HTML by UA.

## Out of scope / anti-patterns

- Claiming GSC/Bing verification "done" without operator screenshots or issue checkmarks.
- Committing IndexNow keys, GSC HTML verification files, or DNS tokens.
- Spamming IndexNow with the entire sitemap every deploy.
- Locale/hreflang (#506) shipped in repo; expanding into directory listings or directory listings (AlternativeTo, etc.) - those stay in [0055-public-seo.md](0055-public-seo.md).

## Related smoke

```bash
BASE_URL=https://satisfecho.de STRICT_404=1 npm run test:seo-prerender --prefix front
# or local: npm run test:seo-js-off --prefix front
```
