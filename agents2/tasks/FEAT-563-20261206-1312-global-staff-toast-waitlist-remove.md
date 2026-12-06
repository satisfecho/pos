# Global staff toast: one compact look (fix waitlist remove feedback)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/563
- **563**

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
