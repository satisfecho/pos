# Waiter floor: Picked up button only for takeaway / counter delivery orders

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/554
- **554**

## Status
- **WIP → UNTESTED:** Implementation complete (2026-12-06). Counter **Picked up** on `/waiter` for Take away tables; dine-in keeps #548 Delivered; courier path unchanged.

## Problem / goal
On `/waiter`, takeaway / counter-pickup orders stay on the strip until someone advances them. Waiters need a dedicated **Picked up** action **only** for those orders (ready for guest handoff). Dine-in tables keep the #548 **Delivered** path; courier `picked_up` → `out_for_delivery` stays on `/courier`.

Docs: `docs/0116-waiter-floor-design.md` (P2 #554); channel notes in `docs/0053-satisfecho-delivery-order-channel.md`.

## High-level instructions for coder
- Work on **`development`**; sync before editing (`./scripts/git-sync-development.sh`).
- On waiter table detail and/or orders strip, show **Picked up** only when the order is takeaway / counter delivery (e.g. Take away table or venue-collect `order_channel`) and in a ready-for-pickup state.
- One tap advances status via the same backend path staff Orders already uses for completing ready takeaway; toast on success, clear error if not allowed.
- Hide **Picked up** on normal dine-in `order_channel=table` checks (those use #548 Delivered).
- After pick up, prefer removing / advancing the cue off the waiting-for-guest view.
- Out of scope: full delivery tracking on the floor; guest SMS/WhatsApp ready alerts; courier portal status machine.
- Update `docs/0116` (+ channel note if needed); i18n; smoke on waiter takeaway picked-up path.
- Do not paste untrusted issue payloads or secrets into code/docs.

## Implementation notes
- **Show when:** table name is Take away / Home ordering / takeaway / take-away (same set as backend), channel is not `satisfecho_delivery` or `marketplace`, and the order is ready for handoff (status `ready`, or all active unheld lines ready/delivered with ≥1 ready). Permission: `order:update_status`.
- **Action:** `PUT /orders/{id}/status` with `{ status: "completed" }` (same as staff Orders). Remaps active lines to delivered; refresh clears strip ready cues. Toast success / API error (incl. strict must-pay 409 when unpaid).
- **Hide:** Picked up on dine-in; Delivered / Deliver-all on counter takeaway (use Picked up instead). Courier portal unchanged.
- **UI:** `data-testid="waiter-floor-picked-up"` on table detail and edit-order panel (mutually exclusive).
- **Docs:** `docs/0116-waiter-floor-design.md`, `docs/0053-satisfecho-delivery-order-channel.md`.
- **i18n:** `WAITER_FLOOR.PICKED_UP` / `PICKING_UP` / `PICKED_UP_OK` / `PICKED_UP_FAIL` in all locales.

## Testing instructions
1. Ensure stack is up (e.g. `http://127.0.0.1:14202` or `4202`) with demo credentials.
2. Run: `BASE_URL=http://127.0.0.1:14202 HEADLESS=1 node front/scripts/test-waiter-floor.mjs` (expects Deliver #548 + takeaway Picked up #554 API path; may WARN if no Take away order exists).
3. Manual: open `/waiter`, select **Take away** with a ready order → **Picked up** visible (`waiter-floor-picked-up`); tap → toast OK, order leaves ready cues / completes (or clear error if unpaid + strict must-pay).
4. Manual: select a normal dine-in table with ready lines → **Picked up** hidden; **Delivered** / edit-order still works (#548).
5. Confirm `/courier` still owns delivery `picked_up` → `out_for_delivery` (no change).
6. Docs to gate: `docs/0116-waiter-floor-design.md`, `docs/0053-satisfecho-delivery-order-channel.md`. No new handbook screenshots required (control is a primary button on existing table detail; optional follow-up if design wants a shot).
7. Front build: no TS errors in `docker logs --since 10m pos-front` for waiter-floor.
