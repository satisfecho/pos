# SEO audit baseline (public marketing)

Recorded **2026-12-05** for issue **#502**. Compare live production to repo expectations before prerender / registry work. Do not assume deploy matches `development`.

Related: `docs/0055-public-seo.md`, `front/src/app/seo/seo-registry.ts`.

## Method

- `curl` against `https://satisfecho.de` (normal UA and Googlebot UA)
- Same checks against shared dev HAProxy `http://127.0.0.1:14202` (amvara3)
- Inspect status, `Content-Type`, document title, meta description, canonical, `<h1>`, and `<app-root>` inner HTML length (JS-off content)

## Production (`satisfecho.de`) - 2026-12-05

| Path | HTTP | Initial title | Page-specific meta | H1 in HTML | `app-root` body | Notes |
|------|------|---------------|--------------------|------------|-----------------|-------|
| `/` | 200 | Generic shell title | Shell defaults only | None | Empty (0 chars) | CSR shell; SEO service runs only after JS |
| `/features` | 200 | Same shell | Same shell | None | Empty | Soft same document as home |
| `/pricing` | 200 | Same shell | Same shell | None | Empty | |
| `/about` | 200 | Same shell | Same shell | None | Empty | |
| `/register` | 200 | Same shell | Same shell | None | Empty | |
| `/terms`, `/privacy` | 200 | Same shell | Same shell | None | Empty | |
| `/login` | 200 | Same shell | Same shell | None | Empty | Should be noindex after JS |
| `/this-page-definitely-missing-seo-502` | **200** | Same shell | Same shell | None | Empty | **Soft-404** (SPA `**` → home) |
| `/` (Googlebot UA) | 200 | Same | Same | None | Empty | No cloaking; still empty shell |

Crawl assets (production):

| Asset | HTTP | Content-Type | Notes |
|-------|------|--------------|-------|
| `/robots.txt` | 200 | `text/plain` | OK (not SPA HTML) |
| `/sitemap.xml` | 200 | `text/xml` | OK; ~38 `<loc>` entries; last-modified stamp can lag git |

## Shared dev (`127.0.0.1:14202`) - same day

Same pattern: marketing paths return **200** with the SPA shell (`app-root` empty), shared default title/meta, soft-404 for unknown paths. `/robots.txt` is real `text/plain`.

## Repo vs live gaps (accepted for #502)

1. **No prerender / SSR HTML** for marketing routes - crawlers without JS execution see empty `app-root` and non-page-specific meta.
2. **Soft-404** - unknown paths return 200 + home shell (`app.routes.ts` `**` → `''`; nginx `try_files` → `/index.html`).
3. **Sitemap / meta lists** were hand-maintained (`sitemap.xml` + `seo.service.ts`) - drift risk vs feature landings / news.
4. **Locale URL SEO** (`/de/`, `/en/`, `/es/` + hreflang) - shipped in repo (#506); prod image/promote still needed for nginx 302/301.
5. **Webmaster submission** (Search Console / Bing / IndexNow) remains human-only - see `docs/0110-seo-webmaster-submission-runbook.md` (#507) and `docs/0055-public-seo.md`.

## Target after #502 milestone

- Indexable marketing URLs: meaningful HTML (H1 + copy) + page title/description/canonical in the **first** response.
- Unknown marketing-like paths: real **404**.
- Registry-driven sitemap + prerender route list.
- Staff/auth routes stay CSR with `noindex`; no UA cloaking.

## #503 harden (repo; prod image pending promote)

- Static `front/public/404.html` (noindex) + nginx `error_page 404`.
- `/blog` → `/news` 301 on nginx / `serve:seo-static`.
- Local check without Docker prod rebuild: `production-static` dist + `npm run serve:seo-static` + `STRICT_404=1 npm run test:seo-prerender`.
- Live `satisfecho.de` may still show the empty SPA shell until the prod front image is rebuilt from `development`.

## Post-prerender production check (2026-12-05, #513)

Direct `curl` to `/en/` on apex and www shows prerendered title, H1, and non-empty `app-root`. HTML is `no-cache`. Empty-shell rows above are historical. Use `./scripts/seo-production-acceptance.sh` as the ongoing gate; see `docs/0055-public-seo.md` (*Stale title / empty body*).
