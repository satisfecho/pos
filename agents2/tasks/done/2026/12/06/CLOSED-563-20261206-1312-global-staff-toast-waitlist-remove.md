---
## Closing summary (TOP)

- **What happened:** Waitlist remove (and related staff) toast feedback was oversized and inconsistent across staff screens.
- **What was done:** Added global `StaffToastService` + shell host; Waiter floor and Orders migrated; short waitlist-remove i18n; docs in `0116`.
- **What was tested:** Tester PASS - compact top-right toast for Remove/Notify, Seat validation stays inline, Orders uses shell toast, smoke `test-waiter-floor.mjs` OK, contrast AA.
- **Why closed:** All acceptance criteria passed; optional unit spec skipped (no Chrome in front container) but covered by Puppeteer.
- **Closed at (UTC):** 2026-12-06 13:39
---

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

## Test report

- **Date/time (UTC):** 2026-12-06T13:37:39Z start → 2026-12-06T13:39:30Z end
- **Log window:** pos-front / pos-back roughly 2026-12-06T13:20Z–13:39Z UTC
- **Environment:** `docker compose -f docker-compose.yml -f docker-compose.dev.yml`; `BASE_URL=http://127.0.0.1:14202` (pos-haproxy `127.0.0.1:14202`); branch `development`
- **What was tested:** Global `StaffToastService` + shell host; waitlist Remove/Notify compact toast; Seat validation stays inline; Orders uses shell toast (no page-local toast host); docs `0116`; smoke `test-waiter-floor.mjs`; contrast of toast variants

### Results
1. Front build healthy for test window - **PASS** - Latest successful bundle after mid-implementation transient TS failures (~13:24–13:25Z); smoke ran clean; no new compile errors in last 10m before report.
2. Waitlist **Remove** → compact fixed top-right `[data-testid="staff-toast"]` with "Removed from waitlist"; dismiss via × - **PASS** - Targeted Puppeteer: `position:fixed; top:16px; right:16px; width≈186px` (not full-width); success class; close clears toast.
3. **Notify** / **Seat** - **PASS** - Notify showed compact success toast ("Marked notified"); Seat opens modal with Confirm disabled until table (inline validation path; cancel leaves row).
4. Orders shell toast migration - **PASS** - `OrdersComponent.showToast` → `StaffToastService`; `/en/orders` has no page-local toast host; leftover unused `.toast { animation }` in `orders.component.scss` only (dead CSS, not a live banner).
5. Docs gate `docs/0116-waiter-floor-design.md` - **PASS** - Documents `StaffToastService`, shell host `staff-toast`, and "Do not add new per-page `.toast` CSS".
6. Smoke `test-waiter-floor.mjs` - **PASS** - Full run OK; assign-waiter path observed `staff-toast` success ("Waiter assignment saved").
7. Contrast (success/error/info) - **PASS** - Computed ~7.29 / 7.60 / 9.52 : 1 (WCAG AA).
8. Optional unit `staff-toast.service.spec.ts` - **SKIP / N/A** - Spec file present; Karma ChromeHeadless binary missing inside front container (`CHROME_BIN` unset). Covered by Puppeteer instead.

### Overall: **PASS**

### Product owner feedback
Waitlist remove feedback is now a small corner chip with short copy instead of an oversized banner, and the same host serves Orders and Waiter floor. Seat form checks stay in the dialog, which is the right split. One cosmetic follow-up (non-blocking): delete the unused `.toast` animation block in `orders.component.scss` so the migration looks fully clean in code review.

### URLs tested
1. http://127.0.0.1:14202/login
2. http://127.0.0.1:14202/dashboard
3. http://127.0.0.1:14202/waiter
4. http://127.0.0.1:14202/orders
5. http://127.0.0.1:14202/en/orders
6. http://127.0.0.1:14202/api/health (200)

### Relevant log excerpts
```
pos-front: Application bundle generation complete. ... 2026-12-06T13:27:24.389Z
test-waiter-floor.mjs: OK: Assign waiter instant save (#560): { toast: 'Waiter assignment saved ×', ... }
test-waiter-floor.mjs: Waitlist phone + WhatsApp + Remove OK (#558)
test-waiter-floor.mjs: PASS: Waiter floor hub ...
targeted: toastInfo { text: 'Removed from waitlist ×', classes: 'staff-toast staff-toast--success', position: 'fixed', top: '16px', right: '16px', width: 185.6, full: false }
```
