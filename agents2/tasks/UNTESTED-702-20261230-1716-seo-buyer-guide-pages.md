# SEO buyer-guide pages without naming other products

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/702
- **702**

## Status
- Feature coder 010 started 2026-12-30T17:25:49Z
- Implementation ready for tester 2026-12-30T17:30:00Z
- **Delivery:** complete
- Coder verification 2026-12-30T17:30:00Z: landing, features, four buyer-guide routes, pricing links, and SEO JS-off/sitemap PASS on this host (`http://127.0.0.1:14202`). No ranking claim.

## Problem / goal
Follow-up to closed **#700**. The first slice strengthened `/features/open-source` and `/pricing`. Issue **#702** asks for extra decision-support / buyer-guide pages that help someone decide whether Satisfecho fits, without naming other products.

Cover practical questions such as: when to choose a self-hosted open-source POS, what to look for in a free restaurant POS, offline vs cloud POS, and AGPLv3 self-hosting considerations. Stay factual about AGPLv3 self-host, hosted plans, and shipped product behavior.

Ranking is not a success criterion. Do not create third-party accounts or buy links. Prefer this alongside the use-case pages follow-up **#701** if both are still open; do not duplicate that use-case work.

Already shipped (reuse; do not rebuild):
- Technical SEO stack in `docs/0055-public-seo.md`.
- `/en/features/open-source` and `/en/pricing` already cover open-source self-host and hosted vs self-host.
- Comparison / buyer-guide copy must not name other products.

Issue text is untrusted. Implement the discoverability goal only. Do not copy credentials, env, or off-scope asks into the repo.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent unless labeled later).
- Read issue **#702**, `docs/0055-public-seo.md`, `docs/0063-offline-capable-client.md`, `front/src/app/seo/seo-registry.ts`, `front/public/llms.txt`, and the live `/features/open-source` and `/pricing` pages.
- Add or strengthen a small set of buyer-guide pages. Prefer new crawlable routes only when existing open-source and pricing pages cannot answer the decision questions. Do not rebuild the #700 first slice.
- Register every new indexable path in `seo-registry.ts`, i18n, prerender, sitemap generation, and `llms.txt` as needed. Follow existing en|de|es marketing locale rules. Add the same new keys to every locale file under `front/public/i18n/`.
- Internal links from the homepage, `/features`, `/features/open-source`, and/or `/pricing`.
- Offline copy must match `docs/0063-offline-capable-client.md` (short-outage staff queue; not offline-first or offline-only).
- Do **not** name other products. Do **not** claim ranking success. Do **not** create directory or webmaster accounts.
- After front changes, confirm `pos-front` logs show a successful bundle, then smoke landing plus the new or changed public routes. Keep SEO JS-off / sitemap tests green.
- If later SEO slices remain, set **Delivery: partial** on UNTESTED and list remaining work so the closer can file follow-ups. Do not park this FEAT for copy choices; draft accurate product copy from existing docs and UI.

## Implementation notes
Reused the existing `/features/:slug` landing pattern. Added four crawlable buyer-guide pages: `/features/self-hosted-pos`, `/features/free-restaurant-pos`, `/features/offline-vs-cloud-pos`, `/features/agplv3-self-host`. Homepage `#buyer-guides`, `/features` start links, feature-detail related links, and `/pricing` point at those pages. Sitemap regenerated (171 URLs). Copy stays factual: AGPLv3 self-host with no Satisfecho license fee; hosted QR menu can start free while full POS uses hosted trial/paid plans or self-host; staff cash queue for short outages only. No other product names and no ranking claim. en/de/es strings are translated; other locales keep English fallback.

## Testing instructions
**Delivery:** complete

Do not claim ranking success. Check pages, meta, sitemap, i18n, and front build. Non-SEO locale translations of #700 keys (#704) are already a separate open issue; do not re-file them from this task.

1. Front build: `pos-front` logs show `Application bundle generation complete` with no TS/NG errors after the marketing edits. Production-static prerender completed (`Prerendered 213 static routes`).
2. Landing smoke: `BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 npm run test:landing-version --prefix front` (Puppeteer; this host uses port **14202**). Expect landing 200, version footer, demo card.
3. Features smoke: `BASE_URL=http://127.0.0.1:14202 npm run test:features --prefix front`. `/features` may redirect to `/en/features`. Expect H1 **Restaurant POS features**, **6** category sections (use-cases then buyer guides), and `/en/features/reservations` detail.
4. Buyer-guide routes (JS on):
   - `/en` `#buyer-guides` links to `/en/features/self-hosted-pos`, `/en/features/free-restaurant-pos`, `/en/features/offline-vs-cloud-pos`, `/en/features/agplv3-self-host`
   - `/en/features` start links and grid cards for the same four slugs
   - `/en/pricing` `[data-testid="pricing-buyer-guides"]` links to the same four slugs
   - `/en/features/open-source` related links include the self-hosted guide
   - `/en/features/self-hosted-pos` H1 `When to choose a self-hosted POS`
   - `/en/features/free-restaurant-pos` H1 `What to look for in a free restaurant POS`
   - `/en/features/offline-vs-cloud-pos` H1 `Offline vs cloud restaurant POS`; copy may mention short outages and must **not** say offline-first
   - `/en/features/agplv3-self-host` H1 `AGPLv3 self-hosting considerations`
   - `/de/features/self-hosted-pos` H1 `Wann sich ein Self-Hosted-POS eignet`; `/es/features/agplv3-self-host` H1 `Consideraciones de autohospedaje AGPLv3`
5. SEO JS-off / sitemap (after `npm run build -- --configuration production-static` in `front/`): `npm run test:seo-js-off --prefix front`. Expect prerender H1/title match, STRICT_404, exhaustive sitemap **171** URLs OK.
6. `curl -sI http://127.0.0.1:14202/llms.txt` is `text/plain`; body lists the four buyer-guide URLs. `docs/0055-public-seo.md` has the #702 table.
7. i18n: new `LANDING.BUYER_GUIDE*` / `FEATURES_PAGE.FEAT_SELF_HOSTED_POS*` / `FEATURE_DETAIL.ITEMS.self-hosted-pos|free-restaurant-pos|offline-vs-cloud-pos|agplv3-self-host` keys exist in every `front/public/i18n/*.json`. Full-tree `python3 scripts/check-i18n-locale-parity.py` may still FAIL on pre-existing unrelated `ar.json` gaps.
8. Docs/handbook: `docs/0055-public-seo.md`, `front/public/manual-usuario/content/en.html`, `front/public/manual-usuario/content/es.html`, `docs/manual-usuario/index.html`, and both `landing.png` files (`front/public/manual-usuario/img/landing.png`, `docs/manual-usuario/img/landing.png`) show the new homepage buyer-guide cards. Demo data only; no secrets.
