# Global staff toast: one compact look (fix waitlist remove feedback)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/563
- **563**

## Status
Implemented on `development`. Global `StaffToastService` + shell host; Waiter floor + Orders migrated. Ready for tester.

## Problem / goal
Toast / feedback when removing guests from the waiting list (and related floor actions) looks oversized and inconsistent with other staff screens. Deliver one **global staff toast** with a single compact look, and use it for waitlist remove/seat/notify (and migrate other staff pages over time). Parent epic #519; related waitlist Remove #558. Docs: `docs/0116-waiter-floor-design.md`.

## High-level instructions for coder
- Add a shared **ToastService** (or equivalent) + one presentational toast at the staff app shell (e.g. next to sidebar layout). Visual contract: compact fixed corner (e.g. top-right), max-width ~20-22rem, short copy (1-2 lines), success/error (+ optional info), auto-dismiss ~3-4s + close control - not a full-width banner.
- Waiter floor: replace local `.toast` and prefer global toast over large inline `waitlist-action-error` for transient remove/seat/notify results (keep inline only for persistent form validation if needed).
- Waitlist **Remove**: short i18n success string (e.g. "Removed from waitlist"); never dump raw API JSON / long detail into the toast.
- Document the pattern so new features reuse the global toast (no new per-page toast CSS). Migrate at least one other staff surface or shell-wide host so the look is shared.
- Out of scope: redesigning modals; multi-toast queues of many stacked messages (v1: one or replace-in-place).
- Brief note in `0116` or front UI notes; optional smoke assert on toast testid.
- Work on `development`.

## What was implemented
- `StaffToastService` (`front/src/app/services/staff-toast.service.ts`): replace-in-place, ~3.5s auto-dismiss, success/error/info, message sanitizer (caps length; rejects JSON dumps).
- Shell host `app-staff-toast` on `app-sidebar` (`data-testid="staff-toast"` / `staff-toast-close`).
- Waiter floor: removed local `.toast` + inline `waitlist-action-error`; remove/notify/seat success and remove/notify errors use global toast; seat form validation stays inline.
- Orders: migrated off local toast CSS to `StaffToastService`.
- Shortened `WAITER_FLOOR.WAITLIST_REMOVED_OK` (e.g. en: "Removed from waitlist") in all locales.
- Docs: `docs/0116-waiter-floor-design.md` pattern section + shipped markers.
- Smoke: `front/scripts/test-waiter-floor.mjs` asserts `staff-toast` (assign-waiter path).

## Testing instructions
1. App up on shared dev (`http://127.0.0.1:14202` or `https://pos-dev.157.90.66.148.sslip.io/`). Confirm front build has no TS errors (`docker logs --since 10m pos-front`).
2. Staff login → `/waiter`. Open waitlist; **Remove** a guest → compact top-right toast (`[data-testid="staff-toast"]`) with short success copy (not a full-width banner, not raw JSON). Dismiss via × or wait ~3.5s.
3. **Notify** / **Seat** success still show the same compact toast. Seat dialog validation errors stay inline in the modal.
4. `/staff/orders`: trigger any existing success/error toast path (e.g. update item) → same shell toast look (no bottom-right page-local toast).
5. Docs gate: `docs/0116-waiter-floor-design.md` describes `StaffToastService` + shell host; no new per-page toast CSS guidance.
6. Smoke: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser LOGIN_EMAIL=… LOGIN_PASSWORD=… node front/scripts/test-waiter-floor.mjs` (expects assign-waiter toast via `staff-toast`).
7. Optional unit: `StaffToastService` spec under `front/src/app/services/staff-toast.service.spec.ts`.

### Docs / handbook paths touched
- `docs/0116-waiter-floor-design.md`
- (No handbook screenshot update: transient corner toast, not a static screen layout.)
