# SEO buyer-guide pages without naming other products

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/702
- **702**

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
