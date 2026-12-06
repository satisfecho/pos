# Waiter floor table detail: New order CTA + recent order history

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/547
- **547**

## Problem / goal
On `/waiter`, when a table is selected and there is **no open order**, staff need a primary **New order** action without leaving the floor. Also show **recent order history** for that table (default last **5** rows), with a **tenant setting** for how many rows to show (clamp e.g. 0-20; 0 hides history).

Part of Waiter floor hub (epic #519). Docs: `docs/0116-waiter-floor-design.md`, `docs/testing.md`.

## High-level instructions for coder
- Work on **`development`**. Sync before edits (`./scripts/git-sync-development.sh`).
- Empty open-order state: show primary **New order** that reuses the existing create-order-for-table flow; prefer staying on `/waiter` if cheap.
- Below current/open order (or alone if none): **Recent orders** list, newest first; each row shows time, status, short amount/summary; tap opens detail or edit path (coordinate with edit-popover work from related waiter issues).
- Add tenant setting for history row count (Settings under waiter/floor or orders section); default **5**; persist per tenant; clamp 0-20.
- Out of scope: full CRM/customer history; changing paid-order audit rules.
- Docs + i18n for new copy and setting; smoke covers empty-table CTA presence (or API+UI as practical).
- Acceptance mirrors issue #547 checkboxes.
