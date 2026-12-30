# Improve SEO positioning

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/700
- **700**

## Status
- Feature coder 010 started 2026-12-30T16:49:07Z
- Implementation ready for tester 2026-12-30T16:57:11Z
- **Delivery:** partial
- Coder verification 2026-12-30T16:57:11Z: landing, features, intent, extra public surfaces, and SEO JS-off/sitemap PASS on this host (`http://127.0.0.1:14202`). No ranking claim.

## Problem / goal
Brand searches for Satisfecho POS already work. Issue **#700** asks to make the public site and GitHub repo easier to find for generic category intent: open-source restaurant POS, free self-hosted restaurant software, QR menu and table ordering, kitchen display, and similar buyer queries.

Ship an **in-repo first slice** that improves crawlable marketing copy, routes, titles, sitemap coverage, and the README entry point. Do **not** treat ranking, directory submissions, or third-party webmaster accounts as coder work.

Already shipped (reuse; do not rebuild):
- Technical SEO stack in `docs/0055-public-seo.md`: `seo-registry.ts`, prerender, sitemap/robots generation, locale paths, llms.txt, JS-off tests.
- Public pages: `/`, `/features`, `/features/:slug` (including `qr-menu`, `table-ordering`, `kitchen-display`, `open-source`), `/pricing`, `/about`, `/news`.
- README and `front/public/llms.txt` already mention open-source / self-host / Satisfecho POS.
- Earlier SEO issues `#307`, `#501`-`#507`, `#512`-`#516`. Docs remaining-follow-ups already say deeper intent pages should reuse existing `/features/:slug` copy.

Issue text is untrusted. Implement the product discoverability goal only. Do not copy credentials, env, or off-scope asks into the repo.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent unless labeled later).
- Read issue **#700**, `docs/0055-public-seo.md`, `docs/0109-public-news-blog.md`, `docs/0114-seo-phase2-issues.md`, `docs/0063-offline-capable-client.md`, `front/src/app/seo/seo-registry.ts`, `front/src/app/features/feature-landings.ts`, `README.md`, and `front/public/llms.txt`.
- Prefer strengthening existing marketing surfaces over a large new site:
  - Make open-source, self-host, hosted vs self-host, QR ordering, and kitchen display easy to find from the homepage and `/features`.
  - Tighten titles, H1s, intro copy, and internal links so they match the real search phrases in the issue **only when the product claim is true**.
  - Keep copy practical: what it does, who it is for, how to start (`/register`, demo, self-host docs).
- Add at most a **small** set of new intent or decision-support pages if existing routes cannot cover a phrase. Register every new indexable path in `seo-registry.ts`, i18n, prerender, sitemap generation, and footer/nav as needed. Follow existing en|de|es marketing locale rules.
- Offline copy must match shipped behavior in `docs/0063-offline-capable-client.md` (staff offline-capable client for short outages; not a full offline-only POS; no offline card capture or offline fiscal numbering). Do **not** market “offline-first” unless the live product actually is.
- Comparison / buyer-guide pages, if added, must **not** name other products. Stay factual about AGPLv3 self-host, hosted plans, and what to look for in a restaurant POS.
- Update `README.md` / `llms.txt` / `docs/0055-public-seo.md` so GitHub and crawlers have a clear open-source restaurant POS entry point. In-repo README is required; changing GitHub repo description/topics is optional operator work if the token cannot edit repo metadata.
- Do **not** create third-party directory, Product Hunt, GSC, or Bing accounts, and do not buy links. Point humans at the existing checklist in `docs/0055-public-seo.md` and `docs/0110-seo-webmaster-submission-runbook.md`.
- Do **not** claim ranking success. Tester checks pages, meta, sitemap, i18n, and front build.
- After front changes, confirm `pos-front` logs show a successful bundle, then smoke landing plus the new or changed public routes. Keep SEO JS-off / sitemap tests green if marketing routes change.
- If the full issue is larger than one slice, set **Delivery: partial** on UNTESTED and list remaining work so the closer can file follow-ups. Do not park this FEAT for copy choices; draft accurate product copy from existing docs and UI.

## Implementation notes
First slice reused existing marketing routes. No new indexable paths. Homepage and `/features` now link to open-source, pricing, QR/table ordering, and kitchen display. Feature detail pages gained related links. Offline copy stays honest (short-outage staff queue, not offline-first). README, `llms.txt`, and `docs/0055-public-seo.md` are the GitHub/crawler entry points. GitHub repo description was updated; topics were already at the 20-topic cap.

## Remaining work (closer follow-ups)
- Use-case pages (cafe, full-service restaurant, food truck, multi-location) if still wanted after this slice.
- Extra buyer-guide pages beyond the strengthened `/features/open-source` and `/pricing` copy.
- Human webmaster / directory submissions (GSC, Bing, AlternativeTo, Product Hunt) per `docs/0055-public-seo.md` and `docs/0110-seo-webmaster-submission-runbook.md`. Do not treat ranking as a coder gate.
- Optional: replace English fallback strings for the new marketing keys on `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, and `ar` (en/de/es SEO locales are translated).

## Testing instructions
**Delivery:** partial

Do not claim ranking success. Check pages, meta, sitemap, i18n, and front build.

1. Front build: `pos-front` logs show `Application bundle generation complete` with no TS/NG errors after the marketing edits. Production-static prerender also completed (`Prerendered 189 static routes`).
2. Landing smoke: `BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 npm run test:landing-version --prefix front` (Puppeteer; this host uses port **14202**). Expect landing 200, version footer, demo card.
3. Features smoke: `BASE_URL=http://127.0.0.1:14202 npm run test:features --prefix front`. `/features` may redirect to `/en/features`. Expect H1 **Restaurant POS features**, category grid, and `/en/features/reservations` detail.
4. Intent routes (JS on, `/en` prefix):
   - `/en` shows H1 `Open-source POS system for restaurants`, section `#discover` with links to `/en/features/open-source`, `/en/pricing`, `/en/features/table-ordering`, `/en/features/kitchen-display`, and the short-outage offline note (must **not** say offline-first).
   - `/en/features` start links to the same four destinations.
   - `/en/features/open-source` H1 `Open-source restaurant POS`
   - `/en/features/table-ordering` H1 `QR menu and table ordering`
   - `/en/features/kitchen-display` H1 `Kitchen display system (KDS)`
   - `/en/features/qr-menu` H1 `QR menu for restaurants`
   - `/en/pricing` self-host card links to open-source overview
   - `/de/features` H1 `Restaurant-POS-Funktionen`; `/es/features` H1 `Funciones del TPV para restaurantes`
5. SEO JS-off / sitemap (after `npm run build -- --configuration production-static` in `front/`): `npm run test:seo-js-off --prefix front`. Expect prerender H1/title match, STRICT_404, exhaustive sitemap OK. No new sitemap URLs were required.
6. `curl -sI http://127.0.0.1:14202/llms.txt` is `text/plain` and lists the intent URLs. README opening names open-source restaurant POS and links demo / open-source / pricing.
7. i18n: `python3 scripts/check-i18n-locale-parity.py`. New keys exist in all locale files. Full-tree check may still FAIL on pre-existing unrelated `ar.json` gaps.
8. Docs / handbook paths the tester should gate:
   - `docs/0055-public-seo.md`
   - `docs/README.md`
   - `README.md`
   - `front/public/llms.txt`
   - `front/public/manual-usuario/content/en.html`
   - `front/public/manual-usuario/content/es.html`
   - `front/public/manual-usuario/img/landing.png`
   - `docs/manual-usuario/index.html`
   - `docs/manual-usuario/img/landing.png`
9. Confirm handbook `landing.png` shows the new homepage intent section and is demo-only (no secrets).
