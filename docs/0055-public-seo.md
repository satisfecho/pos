# Public SEO and discoverability (satisfecho.de)

Short note for marketing / public surfaces of the Angular SPA (`front/`). Brand search tip: prefer **"Satisfecho POS"** / **"open-source restaurant POS"** (Spanish "satisfecho" is a common word and unrelated).

Related issues: [#307](https://github.com/satisfecho/pos/issues/307), [#501](https://github.com/satisfecho/pos/issues/501).

## What we ship

| Asset / behaviour | Location |
|-------------------|----------|
| Default document title, meta description, Open Graph / Twitter tags, canonical | `front/src/index.html` (static shell) |
| JSON-LD `Organization` + `SoftwareApplication` (AGPL, offer, sameAs GitHub) | `front/src/index.html` |
| Per-route titles, descriptions, robots, canonical, OG updates | `front/src/app/services/seo.service.ts` (started from `App`) |
| Share image (1200x630) | `front/public/og-image.png` |
| Crawler rules | `front/public/robots.txt` |
| Marketing URL list | `front/public/sitemap.xml` |
| Agent / LLM listing | `front/public/llms.txt` (also `/.well-known/llms.txt` via nginx) |
| Prod nginx: serve robots/sitemap/llms as real files (no SPA fallback) | `front/nginx.conf` |

Note: Angular `ng serve` serves `/llms.txt` from `public/` but often **404s** on `/.well-known/*` (dot directories). Production nginx aliases `/.well-known/llms.txt` to the same `llms.txt` file.

English meta copy is intentional for crawlers; guest flows (`/book/:id`, `/delivery/:id`, etc.) still set their own document titles in-component.

Staff and auth shells get `noindex,nofollow` via the SEO service (and matching `Disallow` lines in `robots.txt`).

## Verify

After deploy (or locally with the front container / HAProxy):

```bash
# Content-Type must be text/plain or xml - not text/html (SPA fallback)
curl -sI http://127.0.0.1:4202/robots.txt
curl -sI http://127.0.0.1:4202/sitemap.xml
curl -sI http://127.0.0.1:4202/llms.txt
curl -sI http://127.0.0.1:4202/.well-known/llms.txt

curl -s http://127.0.0.1:4202/sitemap.xml | grep -E 'pricing|/news'
curl -s http://127.0.0.1:4202/llms.txt | head -n 20
curl -s http://127.0.0.1:4202/ | head -n 80   # title, meta description, application/ld+json
```

Chrome DevTools → Lighthouse → SEO (or PageSpeed Insights) on `https://satisfecho.de` and `/features`. Expect meta-description and robots.txt audits to pass.

Production smoke:

```bash
curl -sI https://satisfecho.de/llms.txt | grep -i content-type
curl -s https://satisfecho.de/sitemap.xml | grep pricing
```

## Directory / webmaster checklist (human submits)

Agents do **not** create third-party accounts or buy backlinks. Humans may submit when ready:

| Channel | Notes |
|---------|--------|
| Google Search Console | Property for `satisfecho.de`; submit `https://satisfecho.de/sitemap.xml` |
| Bing Webmaster Tools | Same sitemap URL |
| AlternativeTo | Product: Satisfecho POS / open-source restaurant POS |
| Product Hunt | Launch when messaging is ready |
| OpenAlternative | Open-source alternatives directory |
| SaaSHub | SaaS / POS listing |

Always brand the query and listing name as **Satisfecho POS** (or "open-source restaurant POS"), not bare "Satisfecho".

## GitHub surface

Repo homepage URL should be `https://satisfecho.de`. Topics stay useful (`restaurant-pos`, `point-of-sale`, `self-hosted`, etc.). Assistants can start from [`llms.txt`](https://satisfecho.de/llms.txt) and the GitHub README.
