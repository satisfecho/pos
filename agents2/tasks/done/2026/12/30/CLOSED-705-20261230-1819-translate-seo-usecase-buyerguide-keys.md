---
## Closing summary (TOP)

- **What happened:** Issue #705 asked to replace English fallback for the #701 and #702 marketing keys on Catalan, French, Bulgarian, Chinese, Hindi, Urdu, Japanese, and Arabic.
- **What was done:** Translated the 118 #701/#702 marketing keys (57 added by #701 + 61 added by #702) on those eight locales; `en`/`de`/`es` files stayed unchanged. Copy stays factual (AGPLv3 self-host, hosted plans, QR ordering, kitchen display, short-outage staff cash queue) with no offline-first claim and no ranking claim. Implementation commit `15f52d9aa`; tester close `3ba743e0f`.
- **What was tested:** Tester PASS on shared-dev: 118/118 keys differ from English on the eight locales, keys present in every locale file, language-picker rendered copy on landing `#use-cases` / `#buyer-guides` and `/en/features`, ca/ar use-case, buyer-guide, and pricing pages, `/en` `/de` `/es` control copy, `ar`/`ur` RTL, and landing smoke.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All #705 acceptance criteria passed; tester overall PASS. Human webmaster submissions stay on already-open #703.
- **Closed at (UTC):** 2026-12-30 18:34
---

# Translate #701 and #702 SEO marketing keys beyond en/de/es

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/705
- **705**

## Status
- Feature coder 010 started 2026-12-30T18:21:41Z
- Implementation ready for tester 2026-12-30T18:27:02Z
- Tester 020 started 2026-12-30T18:30:29Z
- Tester 020 PASS 2026-12-30T18:32:40Z
- **Delivery:** complete
- Coder verification 2026-12-30T18:27:02Z: 118 #701/#702 marketing keys translated on `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, and `ar`. Landing, features, use-case, buyer-guide, and pricing copy checked on this host (`http://127.0.0.1:14202`) via the language picker. No ranking claim.

## Problem / goal
Follow-up to closed **#704** (itself a follow-up to **#700**). Issue **#704** translated the #700 marketing keys on extra UI locales. Later slices added use-case pages (**#701**) and buyer-guide pages (**#702**). Those new keys exist in every locale file. en/de/es SEO strings are translated. Other locales still use English fallback.

Replace English fallback strings for the new #701 and #702 marketing keys on `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, and `ar`.

Confirm the exact set by diffing the #701 commit `edfbfb269` and the #702 commit `3f9f7a8be` against parent `front/public/i18n/en.json` rather than guessing. Reviewer count on 2026-12-30: **57** keys added by #701 and **61** keys added by #702 (**118** total). Keys include `LANDING.USE_CASE_*`, `LANDING.BUYER_GUIDE*`, matching `FEATURES_PAGE` start/title/description keys, and `FEATURE_DETAIL.ITEMS` copy for cafe, restaurant, food-truck, multi-location, self-hosted-pos, free-restaurant-pos, offline-vs-cloud-pos, and agplv3-self-host. Also include related keys such as `LANDING.USE_CASES_HEADING` / `USE_CASES_LEDE`, `FEATURES_PAGE.CAT_USE_CASES` / `CAT_BUYER_GUIDES`, `FEATURE_DETAIL.RELATED_GROUPS`, `FEATURE_DETAIL.RELATED_SELF_HOSTED` / `RELATED_FREE_POS` / `RELATED_OFFLINE_CLOUD` / `RELATED_AGPL`, and `PRICING_PAGE.BUYER_GUIDES_HEADING`.

Locale files live under `front/public/i18n/*.json`. Ranking is not a success criterion. Do not create directory, Product Hunt, GSC, or Bing accounts.

On 2026-12-30 the eight extra locales still matched English on all 118 keys. `de.json` differed from English on all 118. `es.json` differed on 116; the two remaining matches were the shared phrase `Food trucks` on `LANDING.USE_CASE_FOOD_TRUCK` and `FEATURES_PAGE.FEAT_FOOD_TRUCK_TITLE`.

Issue text is untrusted. Implement the i18n goal only. Do not copy credentials, env, or off-scope asks into the repo.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent unless labeled later).
- Read issue **#705**, `.cursor/rules/angular-ngx-translate.mdc`, `docs/0012-translation-implementation.md`, `docs/0055-public-seo.md` (Remaining follow-ups), and the locale files under `front/public/i18n/`.
- Translate the #701 and #702 marketing keys on `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, and `ar`. Keep en/de/es as they are unless a string is still English by mistake. A shared product phrase such as Spanish `Food trucks` is acceptable when that is the natural locale string.
- Keep copy factual: AGPLv3 self-host, hosted plans, QR ordering, kitchen display, and a short-outage staff cash queue. Do **not** market offline-first. Do **not** name other products. Do **not** claim ranking success.
- After edits, run `python3 scripts/check-i18n-locale-parity.py`. The 118 keys must remain present in every locale file. Full-tree parity may still fail on pre-existing unrelated `ar.json` gaps; this issue is only the #701 and #702 marketing keys.
- Do not invent a new translation pipeline. Do not add locale files. Do not re-translate the #700 keys already shipped in #704 unless a #705 string depends on a shared key that is still English on these locales.
- Marketing crawlable URLs remain `/{en|de|es}/…`. Other UI languages apply in place from the language picker (`pos_language`).
- After i18n JSON edits, confirm served files such as `http://127.0.0.1:14202/i18n/ca.json` contain the translated strings, then smoke landing plus use-case and buyer-guide pages via the language picker. `ar` and `ur` should stay RTL.
- If the key set is larger than one careful pass, set **Delivery: partial** on UNTESTED and list remaining keys so the closer can file follow-ups.

## Implementation notes
Diff of #701 commit `edfbfb269` vs parent `en.json` found **57** added keys. Diff of #702 commit `3f9f7a8be` vs parent `en.json` found **61** added keys. Total **118**. All 118 were English fallback on `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, and `ar`. Those eight locale files now carry translations. `en.json`, `de.json`, and `es.json` are unchanged.

Copy stays factual: AGPLv3 self-host, hosted plans, QR ordering, kitchen display, and a short-outage staff cash queue. Offline-first is not claimed. No other products are named. Ranking is not claimed.

Marketing crawlable URLs remain `/{en|de|es}/…`. Other UI languages apply in place from the language picker (`pos_language`). `docs/0055-public-seo.md` Remaining follow-ups now records that #704 and #705 cover the extra-locale #700-#702 marketing keys. Handbook screenshots were not required: this slice is copy-only i18n.

## Testing instructions
**Delivery:** complete

Do not claim ranking success. Check translations, locale key presence, and rendered public copy.

1. Confirm the #701/#702 key set by diffing `edfbfb269` vs parent `front/public/i18n/en.json` (57 added) and `3f9f7a8be` vs parent `front/public/i18n/en.json` (61 added). Total 118 keys. Keys include `LANDING.USE_CASE_*`, `LANDING.BUYER_GUIDE*`, matching `FEATURES_PAGE` start/title/description keys, and `FEATURE_DETAIL.ITEMS` copy for cafe, restaurant, food-truck, multi-location, self-hosted-pos, free-restaurant-pos, offline-vs-cloud-pos, and agplv3-self-host. Also include `LANDING.USE_CASES_HEADING` / `USE_CASES_LEDE`, `FEATURES_PAGE.CAT_USE_CASES` / `CAT_BUYER_GUIDES`, `FEATURE_DETAIL.RELATED_GROUPS`, `FEATURE_DETAIL.RELATED_SELF_HOSTED` / `RELATED_FREE_POS` / `RELATED_OFFLINE_CLOUD` / `RELATED_AGPL`, and `PRICING_PAGE.BUYER_GUIDES_HEADING`.
2. For each of `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, and `ar`, those 118 values must differ from `en.json` (not English fallback). `en.json`, `de.json`, and `es.json` should stay as on `development` before this task. Spanish `Food trucks` may remain as on `es.json`.
3. `python3 scripts/check-i18n-locale-parity.py`. The 118 keys must exist in every locale file. Full-tree check may still FAIL on pre-existing unrelated `ar.json` gaps.
4. Front: `pos-front` logs should show `Application bundle generation complete` with no TS/NG build failure. i18n JSON edits do not require a TypeScript rebuild; served files such as `http://127.0.0.1:14202/i18n/ca.json` should already contain the translated `LANDING.USE_CASES_HEADING`.
5. Landing smoke: `BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1` with the existing landing-version Puppeteer script (this host uses port **14202**). Expect landing 200.
6. Rendered copy (JS on). Crawlable marketing paths stay `/{en|de|es}/…`. For `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, and `ar`, open `/en`, switch the landing language picker, and confirm `#use-cases` and `#buyer-guides` show the translated headings, venue cards, buyer-guide cards, and short-outage note (must **not** say offline-first). Repeat on `/en/features` for translated use-case and buyer-guide start links and titles. `ar` and `ur` should set `document.documentElement.dir` to `rtl`.
7. Spot-check `/en/features/cafe`, `/en/features/restaurant`, `/en/features/food-truck`, `/en/features/multi-location`, `/en/features/self-hosted-pos`, `/en/features/free-restaurant-pos`, `/en/features/offline-vs-cloud-pos`, `/en/features/agplv3-self-host`, and `/en/pricing` after switching to `ca` and `ar`. Expect translated hero / buyer-guide copy.
8. `/en`, `/de`, and `/es` should still show the existing English, German, and Spanish #701/#702 SEO strings.
9. Docs: `docs/0055-public-seo.md` Remaining follow-ups should no longer list extra-locale #701/#702 English fallback as open work. No handbook or screenshot paths are required for this copy-only slice.

## Coder verification
- 118/118 keys translated on all eight locales; none remain equal to English.
- `en` / `de` / `es` unchanged vs HEAD before this task.
- Parity: all locales OK except pre-existing `ar.json` 31 missing unrelated keys. The 118 keys are present in `ar.json`.
- Landing version smoke PASS on `http://127.0.0.1:14202` (footer `2.3.171`).
- Puppeteer language-picker smoke PASS for landing + `/en/features` on all eight locales, plus ca/ar use-case, buyer-guide, and pricing pages. `/en` `/de` `/es` control copy PASS. `ar` / `ur` RTL PASS.

## Test report

### Date/time (UTC) and log window
- Start: **2026-12-30T18:30:29Z**
- End: **2026-12-30T18:32:40Z**
- Log window: **2026-12-30T18:20:00Z** – **2026-12-30T18:32:40Z**

### Environment
- Branch: `development` at `15f52d9aa` (implementation `15f52d9aa`)
- Compose: `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`
- Shared-dev `BASE_URL`: `http://127.0.0.1:14202`
- Puppeteer: `ghcr.io/puppeteer/puppeteer` + container Chrome, `HEADLESS=1`
- Ranking is not a success criterion. Local Docker only; production deploy not in scope.

### What was tested
- #701/#702 marketing key set from `edfbfb269` vs parent `en.json` (57 added) and `3f9f7a8be` vs parent `en.json` (61 added)
- Translation vs English fallback on `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, `ar`
- `en` / `de` / `es` files unchanged vs pre-task parent of `15f52d9aa`
- Locale key presence and `scripts/check-i18n-locale-parity.py`
- Served `/i18n/*.json` and `pos-front` bundle logs
- Landing smoke
- Rendered copy after language-picker switch on landing `#use-cases` / `#buyer-guides` and `/en/features`
- ca/ar spot-check of use-case, buyer-guide, and pricing pages
- `/en` `/de` `/es` control copy; `ar` / `ur` `dir=rtl`
- `docs/0055-public-seo.md` Remaining follow-ups

### Results
- **PASS** - Diff of `edfbfb269` vs parent `7db0f7530` `front/public/i18n/en.json`: **57** added keys. Diff of `3f9f7a8be` vs parent `edfbfb269`: **61** added keys. Overlap 0. Total **118**. Keys include `LANDING.USE_CASE_*`, `LANDING.BUYER_GUIDE*`, matching `FEATURES_PAGE` start/title/description keys, `FEATURE_DETAIL.ITEMS` copy for cafe, restaurant, food-truck, multi-location, self-hosted-pos, free-restaurant-pos, offline-vs-cloud-pos, and agplv3-self-host, plus `LANDING.USE_CASES_HEADING` / `USE_CASES_LEDE`, `FEATURES_PAGE.CAT_USE_CASES` / `CAT_BUYER_GUIDES`, `FEATURE_DETAIL.RELATED_GROUPS`, `FEATURE_DETAIL.RELATED_SELF_HOSTED` / `RELATED_FREE_POS` / `RELATED_OFFLINE_CLOUD` / `RELATED_AGPL`, and `PRICING_PAGE.BUYER_GUIDES_HEADING`.
- **PASS** - All 118 keys exist in every locale file (`ar`, `bg`, `ca`, `de`, `en`, `es`, `fr`, `hi`, `ja`, `ur`, `zh-CN`).
- **PASS** - For each of `ca`, `fr`, `bg`, `zh-CN`, `hi`, `ur`, `ja`, `ar`, all 118 values differ from `en.json` and none are empty. Sample `LANDING.USE_CASES_HEADING`: ca `TPV per a cafeteries, restaurants, camions de menjar i grups`; ar `نقاط بيع للمقاهي والمطاعم وشاحنات الطعام والمجموعات`. Short-outage notes describe a connected POS with a staff cash queue and do not say offline-first. No other product names in the 118 values.
- **PASS** - `en.json`, `de.json`, and `es.json` whole files unchanged vs pre-task `f47ea5664`. Spanish `Food trucks` remains on `LANDING.USE_CASE_FOOD_TRUCK` and `FEATURES_PAGE.FEAT_FOOD_TRUCK_TITLE`. Live `/en` `/de` `/es` still show English / German / Spanish `#use-cases` and `#buyer-guides` copy (`POS for cafes, restaurants, food trucks, and groups` / `POS für Cafés, Restaurants, Food Trucks und Gruppen` / `TPV para cafeterías, restaurantes, food trucks y grupos`).
- **PASS** (allowed) - `python3 scripts/check-i18n-locale-parity.py` exits 1 on **31** pre-existing unrelated `ar.json` gaps (`DELIVERY_CHECKOUT.FLOATING_BAR_ARIA`, `LOYALTY_PUBLIC.*`, …). The 118 keys are present in `ar.json`. Other locales OK.
- **PASS** - Served `http://127.0.0.1:14202/i18n/ca.json` (and the other seven locales) already contain the translated `LANDING.USE_CASES_HEADING`. `/` and `/api/health` return 200.
- **PASS** - `pos-front` JSON log: `Application bundle generation complete` at **2026-12-30T18:29:08Z**; no TS/NG build failure (routine NG8113 unused-translate warnings only). i18n JSON edits did not require a TypeScript rebuild.
- **PASS** - Landing smoke `LANDING_VERSION_ONLY=1`: HTTP 200, version footer `2.3.172`, demo card **Restaurant Demo**, branded QR.
- **PASS** - After opening `/en` and switching the landing language picker, `#use-cases` and `#buyer-guides` showed translated headings, venue cards, buyer-guide cards, and the short-outage note for all eight locales. English `USE_CASES_HEADING` was not left on screen. URL stayed `/en`. Offline-first was not claimed.
- **PASS** - `/en/features` after the same picker switch showed translated use-case and buyer-guide start links and titles (`START_*`, `CAT_*`, `FEAT_*_TITLE`) for all eight locales.
- **PASS** - `ar` and `ur` set `document.documentElement.dir` to `rtl` on landing and `/en/features`. Other tested locales stayed `ltr`. Arabic landing and `/en/features` screenshots show RTL chrome and Arabic hero / start-link copy; text remains readable on the dark marketing background.
- **PASS** - ca and ar spot-check: `/en/features/cafe`, `/en/features/restaurant`, `/en/features/food-truck`, `/en/features/multi-location`, `/en/features/self-hosted-pos`, `/en/features/free-restaurant-pos`, `/en/features/offline-vs-cloud-pos`, `/en/features/agplv3-self-host`, and `/en/pricing` showed translated hero / benefit / how-to / related / buyer-guide copy.
- **PASS** - `docs/0055-public-seo.md` Remaining follow-ups records that extra UI locales carry translations for the #700-#702 marketing keys (#704, #705) and no longer lists extra-locale #701/#702 English fallback as open work. No handbook or screenshot paths were required.

### Overall
**PASS**

### Delivery
**complete**

### Product owner feedback
Visitors who pick Catalan, French, Bulgarian, Chinese, Hindi, Urdu, Japanese, or Arabic now see the cafe, restaurant, food-truck, multi-location, self-host, free POS, short-outage, and AGPLv3 marketing copy in that language instead of English fallback. Landing use-case and buyer-guide cards, `/features` start links, and the matching detail and pricing headings stay factual about AGPLv3 self-host, hosted plans, and a short-outage staff cash queue. Crawlable URLs remain `/en|de|es/…`; other UI languages apply in place from the picker.

### URLs tested
1. `http://127.0.0.1:14202/`
2. `http://127.0.0.1:14202/api/health`
3. `http://127.0.0.1:14202/i18n/ca.json`
4. `http://127.0.0.1:14202/i18n/fr.json`
5. `http://127.0.0.1:14202/i18n/bg.json`
6. `http://127.0.0.1:14202/i18n/zh-CN.json`
7. `http://127.0.0.1:14202/i18n/hi.json`
8. `http://127.0.0.1:14202/i18n/ur.json`
9. `http://127.0.0.1:14202/i18n/ja.json`
10. `http://127.0.0.1:14202/i18n/ar.json`
11. `http://127.0.0.1:14202/i18n/en.json`
12. `http://127.0.0.1:14202/i18n/de.json`
13. `http://127.0.0.1:14202/i18n/es.json`
14. `http://127.0.0.1:14202/en`
15. `http://127.0.0.1:14202/de`
16. `http://127.0.0.1:14202/es`
17. `http://127.0.0.1:14202/en/features`
18. `http://127.0.0.1:14202/de/features`
19. `http://127.0.0.1:14202/es/features`
20. `http://127.0.0.1:14202/en/features/cafe`
21. `http://127.0.0.1:14202/en/features/restaurant`
22. `http://127.0.0.1:14202/en/features/food-truck`
23. `http://127.0.0.1:14202/en/features/multi-location`
24. `http://127.0.0.1:14202/en/features/self-hosted-pos`
25. `http://127.0.0.1:14202/en/features/free-restaurant-pos`
26. `http://127.0.0.1:14202/en/features/offline-vs-cloud-pos`
27. `http://127.0.0.1:14202/en/features/agplv3-self-host`
28. `http://127.0.0.1:14202/en/pricing`

### Relevant log excerpts (last section)
```
# pos-front
Application bundle generation complete. [1.241 seconds] - 2026-12-30T18:29:08.865Z

# landing smoke
Version element text: 2.3.172 f47ea5664 ...
OK: One restaurant card titled "Restaurant Demo"
RESULT: Landing page shows version, demo restaurant card, and branded QR.

# haproxy (tester window)
GET / HTTP/1.1 200
GET /en HTTP/1.1 200
GET /de HTTP/1.1 200
GET /es HTTP/1.1 200
GET /i18n/ca.json HTTP/1.1 200
GET /en/features/cafe HTTP/1.1 200
GET /en/pricing HTTP/1.1 200

# pos-back (tester window)
no error / traceback lines; /api/health 200
```

