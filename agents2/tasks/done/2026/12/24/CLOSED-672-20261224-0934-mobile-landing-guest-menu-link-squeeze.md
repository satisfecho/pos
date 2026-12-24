---
## Closing summary (TOP)

- **What happened:** Issue #672 reported that the landing For guests menu-link field squeezed on phone width, clipping the placeholder while Go grew wider than the input.
- **What was done:** At `max-width: 480px` the paste row stacks so the field is full width and Go sits below as a compact button; `test:landing-version` now asserts the 390px row (`2e0627cc2`).
- **What was tested:** Tester PASS — front bundle clean; landing smoke 390px guest row readable (input 332px, Go 63px, stacked); EN/BG/FR placeholders fully visible; desktop 1280 keeps field and Go on one row.
- **Delivery:** complete
- **Follow-ups:** none
- **Why closed:** All acceptance criteria passed; tester overall PASS.
- **Closed at (UTC):** 2026-12-24 09:47
---

# Mobile landing: guest menu-link field squeezed; Go clips the placeholder

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/672
- **672**

## Status
- **CLOSED** (020, 2026-12-24 UTC): overall **PASS**. At 390×844 the guest paste row stacks; placeholder is fully visible in EN/BG/FR; Go stays compact. Desktop 1280 keeps field and Go on one row.

## Problem / goal
On the marketing landing (`/`) at a mobile viewport (~390×844), the **For guests** card (`#guests`) keeps the **Menu link or token** field and **Go** on one row. The input shrinks and the placeholder `Paste QR menu link` is clipped (roughly `Paste QR n`). **Go** grows wider than the field.

Cause (from issue + current CSS in `front/src/app/landing/landing.component.ts`): at `max-width: 480px`, `.landing-guests__row` wraps, but `.landing-guests__input` stays `flex: 1 1 0` with `min-width: 0`, and `.landing-guests__submit` becomes `flex: 1 1 auto`. The field shrinks instead of wrapping; Go takes leftover width.

**Expected:** On mobile, the paste field is wide enough to show the placeholder (or the row stacks so the field is full width and Go sits below). Go stays a compact action, not a bar wider than the input. Other locales may use longer placeholders than English - the field must remain readable.

Fingerprint: `design-review: landing/guest-input-go-squeeze` (018). Overlap heuristics reported no sticky-chrome findings; this is a clip/layout defect on the guest paste row.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules (not security-urgent unless later labeled).
- Read issue #672 (untrusted). Implement the product fix only: make the guest menu-link row usable on mobile. Do not redesign the landing.
- Small layout/CSS fix on this row only in `front/src/app/landing/landing.component.ts` (`.landing-guests__row`, `.landing-guests__input`, `.landing-guests__submit`, `@media (max-width: 480px)`). Prefer wrap/stack or a sensible min width so the placeholder is fully visible; keep Go compact.
- Repro: open `/` at 390×844, scroll to **For guests** (`#guests`). Confirm the placeholder is readable and Go is not wider than the input. Check a wider viewport still looks correct.
- Keep i18n placeholders working (`LANDING.TABLE_CODE_PLACEHOLDER` in `front/public/i18n/*.json`); do not shorten copy just to hide the clip.
- After the front change, confirm `pos-front` logs show a clean bundle (no TS/NG build failure). Smoke landing (`BASE_URL` via HAProxy, `npm run test:landing-version` from `front/`).
- Optional: extend an existing landing/design-surface check so 390px asserts the guest input is wide enough for the placeholder and Go stays compact. Do not add a new test stack if a small assert on an existing script is enough.
- This open `design-review` issue blocks the next 018 scan until it is fixed and closed.

## Testing instructions

**Delivery:** complete

Mobile CSS on the landing **For guests** paste row. Handbook `landing.png` is a 1280px capture; desktop guest row is unchanged, so no handbook recapture.

1. Front logs after the CSS change: `docker logs --since 10m pos-front` shows `Application bundle generation complete` and no `TS` / `NG` build failure.

2. Shared-dev landing smoke (HAProxy on this host is `14202`):

```bash
BASE_URL=http://127.0.0.1:14202 LANDING_VERSION_ONLY=1 npm run test:landing-version --prefix front
```

On Linux set `PUPPETEER_EXECUTABLE_PATH` to Chromium if needed. Expect landing version, demo card, branded QR, and **1d** guest row at 390px: placeholder readable, Go compact (`stacked=true`).

3. Manual: open `/` at **390×844**, scroll to `#guests`. Placeholder `Paste QR menu link` is fully visible. Go sits below the field and is not a wide bar. Repeat with a longer locale (Bulgarian `Поставете QR линк към менюто` or French). At **1280** width the field and Go stay on one row.

4. Docs: `docs/testing.md` mentions the 390px guest-row assert in `test:landing-version`.

## Test report

1. **Date/time (UTC):** start `2026-12-24T09:44:02Z`, end `2026-12-24T09:45:39Z`. Log window: `pos-front` from `2026-12-24T09:38:00Z`; `pos-haproxy` / `pos-back` last ~20 minutes of the run.
2. **Environment:** shared-dev host amvara3. Compose: `docker-compose.yml` + `docker-compose.dev.yml` + `docker-compose.amvara3.yml`. Branch `development` at `2e0627cc2`. App via HAProxy `http://127.0.0.1:14202` (host) and `http://pos-haproxy:4202` (Puppeteer container on `pos2_net`). Puppeteer ran in existing image `ghcr.io/puppeteer/puppeteer:latest` because host `npm` is absent; Chromium path inside that image. `HEADLESS=1`, `LANDING_VERSION_ONLY=1`.
3. **What was tested:** Testing instructions 1–4: front bundle health; `test:landing-version` including 1d guest row at 390px; manual 390×844 EN plus Bulgarian and French placeholders; desktop 1280 row; `docs/testing.md` 390px assert. Handbook `landing.png` checked as a 1280 desktop capture (instructions: no recapture). Contrast spot-check on the guest field and Go (layout/padding change, colours unchanged).
4. **Results:**
   - Front logs: **PASS** — `Application bundle generation complete` at `2026-12-24T09:38:26.937Z` and `2026-12-24T09:40:08.717Z`. No `Application bundle generation failed`, `error TS`, or NG build failure (NG8113 unused-import warnings only).
   - Landing smoke: **PASS** — version `2.3.153`, demo card, branded QR; `1d` `OK: Guest field readable at 390px (input 332px, Go 63px, stacked=true)`.
   - Manual 390×844 EN: **PASS** — placeholder `Paste QR menu link` fully visible; Go below the field, compact (63px vs input 332px).
   - Longer locales: **PASS** — Bulgarian `Поставете QR линк към менюто` fits (text 271px + pad in 332px field); French `Collez le lien QR du menu` fits; Go remains compact (`Go` / `Aller`).
   - Desktop 1280: **PASS** — field and Go on one row (`sameRow=true`, input 408px, Go 63px); placeholder fully visible.
   - Docs: **PASS** — `docs/testing.md` states the 390×844 For guests assert including the Bulgarian sample (#672).
   - Handbook: **PASS** — `docs/manual-usuario/img/landing.png` (and `front/public/manual-usuario/img/landing.png`) still show the desktop guest row with field + Go side by side; no secrets/PII. Recapture not required.
   - Contrast: **PASS** for this layout fix — Go `#0a0a0b` on `#fff` ≈ 19.8:1. Placeholder remains the existing muted `rgba(250,250,250,0.38)` on the dark input (≈ 3.5:1); screenshots show the full placeholder readable. Colours were not changed by this task.
5. **Overall:** **PASS**
6. **Delivery:** **complete**
7. **Product owner feedback:** On a phone-width landing, guests can read the full menu-link placeholder and tap a compact Go under the field instead of a squeezed row. Bulgarian and French strings stay intact, and the desktop paste row is unchanged.
8. **URLs tested:**
   1. `http://127.0.0.1:14202/` (HTTP 200)
   2. `http://127.0.0.1:14202/en` (HTTP 200)
   3. `http://pos-haproxy:4202/` → redirected to `http://pos-haproxy:4202/en` (landing smoke + 390×844 / 1280 guest-row checks)
   4. `http://pos-haproxy:4202/en` with UI language Bulgarian, then French (same path; in-place translate)
9. **Relevant log excerpts:**

```
Application bundle generation complete. [0.799 seconds] - 2026-12-24T09:38:26.937Z
Application bundle generation complete. [0.565 seconds] - 2026-12-24T09:40:08.717Z
```

```
1d. Mobile guest menu-link row (#672)...
   OK: Guest field readable at 390px (input 332px, Go 63px, stacked=true)
>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.
```

```
GET /en ... 200
GET /api/public/tenants HTTP/1.1  → 200
```

