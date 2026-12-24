# Mobile landing: guest menu-link field squeezed; Go clips the placeholder

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/672
- **672**

## Status
- **UNTESTED** (010, 2026-12-24 UTC): at `max-width: 480px` the guest paste row stacks (full-width field, compact Go below). Guests card padding tightens so longer locale placeholders stay readable. Desktop row stays side by side.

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
