# Mobile landing: guest menu-link field squeezed; Go clips the placeholder

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/672
- **672**

## Problem / goal
On the marketing landing (`/`) at a mobile viewport (~390×844), the **For guests** card (`#guests`) keeps the **Menu link or token** field and **Go** on one row. The input shrinks and the placeholder `Paste QR menu link` is clipped (roughly `Paste QR n`). **Go** grows wider than the field.

Cause (from issue + current CSS in `front/src/app/landing/landing.component.ts`): at `max-width: 480px`, `.landing-guests__row` wraps, but `.landing-guests__input` stays `flex: 1 1 0` with `min-width: 0`, and `.landing-guests__submit` becomes `flex: 1 1 auto`. The field shrinks instead of wrapping; Go takes leftover width.

**Expected:** On mobile, the paste field is wide enough to show the placeholder (or the row stacks so the field is full width and Go sits below). Go stays a compact action, not a bar wider than the input. Other locales may use longer placeholders than English — the field must remain readable.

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
