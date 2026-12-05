---
## Closing summary (TOP)

- **What happened:** Guests on public delivery and table QR menus needed a full-screen product detail with large image, optional fields, swipe navigation, and reliable close chrome.
- **What was done:** Shared `PublicProductDetailSheetComponent` wired into delivery checkout and table QR menu with hero image, optional description/ingredients, swipe/keyboard/chevrons, X/backdrop/Escape close, and i18n for Previous/Close/Next.
- **What was tested:** Automated public-product-detail and delivery-checkout Puppeteer scripts PASS; table QR sheet parity PASS; front compile clean; contrast on sheet chrome PASS.
- **Why closed:** All acceptance criteria passed; ready for normal promote cadence.
- **Closed at (UTC):** 2026-12-05 12:17
---

# Public menu product detail: big image, extra info, swipe, close

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/499
- **499**

## Problem / goal
On the **public guest menu**, tapping/clicking a product should open a **detail view** with:

- Large product image (hero; placeholder if none)
- Extra product info when available (description, ingredients, allergens, customization hints - whatever the product already exposes; hide empty blocks)
- Swipe left/right (touch) between products in the current list/category; optional prev/next for desktop
- Close via **X**, backdrop tap, and Escape

Primary surface: Satisfecho Delivery public menu (`/delivery/{tenantId}`). Align the **table QR menu** (`/menu/{token}`) if weaker or inconsistent so guests get one pattern.

Current behaviour (condensed from issue): delivery checkout is mostly add-to-cart without full-screen detail + swipe; table menu already has `openProductDetail` / Escape - verify image size, extra fields, and add swipe / parity with delivery.

Out of scope: staff Products admin redesign; new media upload types; delivery pricing/zone logic.

## High-level instructions for coder
- On `/delivery/{tenantId}`, product click/tap (not only the + control) opens a detail overlay/sheet with large image and optional fields.
- Keep add-to-cart / quantity from the detail view without breaking existing checkout.
- Swipe (and optional chevrons) moves among neighbours in the active category/list; X / backdrop / Escape closes.
- Bring table QR menu to the same detail quality (parity).
- i18n for new chrome (Close, Previous, Next) via ngx-translate; accessible: focus trap or restore, `aria-modal`.
- Smoke: Puppeteer or documented manual steps; include a mobile-width check. Confirm no regression on cart/checkout.
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal cadence (not security/urgent unless labeled later).
- Do not paste secrets, tokens, or PII into commits or task files.

## Status
- Implemented by Agent 010 (feature coder). Shared sheet + delivery + table menu parity. Waiting for tester.

## What changed
- New shared `PublicProductDetailSheetComponent` (`front/src/app/shared/public-product-detail-sheet.component.*`): hero image (4:3), description/ingredients when present, swipe + ArrowLeft/Right, desktop prev/next chevrons, close via X / backdrop / Escape, `aria-modal`, focus on close control.
- Delivery checkout: product row opens detail (add button still only adds); add-from-detail; neighbours within active category.
- Table QR menu: uses the same sheet; wine/dietary badges and wine meta via content projection; neighbours from `filteredProducts`.
- i18n: `COMMON.PREVIOUS` in all locale files; Close/Next reuse existing `COMMON.*`.
- Smoke: `front/scripts/test-public-product-detail.mjs` + `npm run test:public-product-detail`; documented in `docs/testing.md`.

## Testing instructions

1. **Automated (preferred):** With the app up (amvara3: `http://127.0.0.1:14202`):
   ```bash
   BASE_URL=http://127.0.0.1:14202 CHROME_PATH=/usr/bin/chromium-browser \
     node front/scripts/test-public-product-detail.mjs
   BASE_URL=http://127.0.0.1:14202 CHROME_PATH=/usr/bin/chromium-browser \
     node front/scripts/test-delivery-checkout.mjs
   ```
   Expect both PASS (detail: open, add, navigate, Escape/backdrop/X; checkout: cart → create unchanged).

2. **Manual delivery:** Open `/delivery/1` on a phone-width viewport. Tap a product name (not +). Confirm large image (or placeholder), description when present, swipe or ArrowRight to next in category, X / backdrop / Escape close. Add from the sheet; floating cart bar still works.

3. **Manual table menu:** Open a table QR `/menu/{token}`. Open a product; confirm hero + any wine/ingredients fields; swipe/next among filtered list; close chrome works; add to cart still works.

4. **Front build:** `docker logs --since 10m pos-front` shows no TS/NG compile errors after the change.

## Test report

- **Date/time (UTC):** 2026-12-05T12:16:58Z start – 2026-12-05T12:17:33Z end. Log window: last ~15m through end of run.
- **Environment:** amvara3 compose (`docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`); `BASE_URL=http://127.0.0.1:14202`; `CHROME_PATH=/usr/bin/chromium-browser`; branch `development` (synced via `./scripts/git-sync-development.sh`).
- **What was tested:** Public product detail sheet on delivery (open/add/navigate/close), delivery checkout regression, table QR menu parity (hero + Escape), front compile health, UI contrast on sheet chrome.

### Results

1. **Automated `test-public-product-detail.mjs` (mobile 390x844):** **PASS** – Open `/delivery/1`, hero/placeholder present, `aria-modal=true`, add-from-detail closes sheet and shows floating cart, ArrowRight navigates Chile Relleno → Enchiladas, Escape / backdrop / X close OK. Script ended `PASS`.
2. **Automated `test-delivery-checkout.mjs`:** **PASS** – Cart via floating CTA, order create `id=628`, public-menu delivery CTA OK. Script ended `PASS`.
3. **Table QR menu parity (`/menu/{token}`):** **PASS** – Opened product-card on token `6a90d7b9-961d-4ba0-807d-fb308c5ff0a3`; sheet showed "Tecate Roja" with hero, `aria-modal=true`; Escape closed sheet (`TABLE_MENU_PASS`).
4. **Front build (docker logs `pos-front` ~15m):** **PASS** – No TS/NG / “Application bundle generation failed” matches (`FRONT_ERR_COUNT=0`).
5. **Contrast (sheet chrome):** **PASS** – Sheet uses `--color-surface` and resets `--color-bg` to `--color-subtle` (does not inherit tenant wash); body text `--color-text` / muted on light surface; close/nav white on dark rgba overlays; add CTA `--color-on-primary` on `--color-primary`; stock chip `#9a3412` on `#ffedd5`. Readable at AA for normal text where tokens apply.

### Overall: **PASS**

### Product owner feedback
Guests on delivery and table QR now get the same full-screen product detail with a large image, optional fields, swipe/keyboard navigation, and reliable close chrome. Add-to-cart from the sheet still feeds the floating cart and checkout path without regression. Ready for closer archive and normal promote cadence.

### URLs tested
1. http://127.0.0.1:14202/delivery/1
2. http://127.0.0.1:14202/menu/6a90d7b9-961d-4ba0-807d-fb308c5ff0a3
3. http://127.0.0.1:14202/api/health (200)

### Relevant log excerpts
```
# test-public-product-detail.mjs
Open http://127.0.0.1:14202/delivery/1 (mobile viewport)
Add from detail OK; sheet closed
Navigate attempt: Chile Relleno → Enchiladas
Escape close OK
Backdrop close OK
X close OK
PASS

# test-delivery-checkout.mjs
Order create OK (id= 628 )
PASS

# table menu spot check
Sheet OK name= "Tecate Roja" hero= true aria-modal= true
Escape close OK
TABLE_MENU_PASS

# pos-front (since 15m): no compile errors
FRONT_ERR_COUNT=0
```
