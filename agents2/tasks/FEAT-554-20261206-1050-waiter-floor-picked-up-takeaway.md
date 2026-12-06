# Waiter floor: Picked up button only for takeaway / counter delivery orders

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/554
- **554**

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
