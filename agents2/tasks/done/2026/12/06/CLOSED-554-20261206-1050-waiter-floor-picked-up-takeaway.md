---
## Closing summary (TOP)

- **What happened:** Waiter floor needed a takeaway-only **Picked up** action so counter orders could leave the ready strip without using dine-in Delivered or the courier path.
- **What was done:** Added `/waiter` **Picked up** (`waiter-floor-picked-up`) for Take away / counter handoff via `PUT /orders/{id}/status` → `completed`; hid it on dine-in; updated docs `0116`/`0053` and i18n.
- **What was tested:** Puppeteer `test-waiter-floor.mjs` API + UI checks PASS (order 696 completed; Take Away visible, dine-in hidden); courier login unchanged; docs/i18n/front build PASS.
- **Why closed:** All acceptance criteria passed.
- **Closed at (UTC):** 2026-12-06 15:53
---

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

## Test report

- **Date/time (UTC):** 2026-12-06T15:49:58Z start; finished 2026-12-06T15:53:10Z. Log window ~15:46-15:53 UTC.
- **Environment:** `docker-compose.yml` + `docker-compose.dev.yml` on amvara3-style host; `BASE_URL=http://127.0.0.1:14202`; branch `development`; `HEADLESS=1`; demo login from `config.env`.
- **What was tested:** Takeaway **Picked up** on `/waiter` (#554): Puppeteer `test-waiter-floor.mjs` API complete path; UI visibility on Take Away vs dine-in + tap; `/courier/login` still reachable; docs `0116`/`0053`; i18n keys; front build health.

### Results
1. Stack up on 14202 + demo credentials - **PASS** (HTTP 200 on `/`).
2. `HEADLESS=1 node front/scripts/test-waiter-floor.mjs` - **PASS** (`Picked-up API OK (#554): order 696 → completed`; `pickedUpApiOk: true`). First run soft-WARN without seed; after seeding Take Away open ready order, API path green.
3. Manual/UI Take Away ready order shows `data-testid="waiter-floor-picked-up"`; tap completes with success cue; button clears - **PASS** (focused Puppeteer UI check).
4. Dine-in table (T05/T01) hides **Picked up** - **PASS**.
5. `/courier/login` still loads (courier ownership unchanged) - **PASS**.
6. Docs gate `docs/0116-waiter-floor-design.md` + `docs/0053-satisfecho-delivery-order-channel.md` mention #554 / counter Picked up vs courier - **PASS**. No new handbook screenshots required.
7. Front build: transient TS errors at 15:46 UTC for unrelated #564 `canFreeNow` mid-edit; subsequent builds **Application bundle generation complete** (last 15:49:10Z) with no waiter-floor #554 errors during test window - **PASS**.
8. i18n `WAITER_FLOOR.PICKED_UP` / `PICKING_UP` / `PICKED_UP_OK` / `PICKED_UP_FAIL` present in all locale JSON files - **PASS**.

- **Overall:** **PASS**
- **Product owner feedback:** Counter handoff is clear: **Picked up** appears only on Take Away when ready, completes via the same staff Orders status API, and stays off dine-in and courier flows. Seeding a ready Take Away order was needed for full smoke; consider a durable demo takeaway open-order seed so the suite does not soft-skip.
- **URLs tested:**
  1. http://127.0.0.1:14202/login?tenant=1
  2. http://127.0.0.1:14202/dashboard
  3. http://127.0.0.1:14202/waiter
  4. http://127.0.0.1:14202/courier/login
  5. http://127.0.0.1:14202/api/token (staff API seed/login)
  6. http://127.0.0.1:14202/api/orders (list / status)

### Relevant log excerpts
```
Picked-up API OK (#554): order 696 → completed
pickedUpApiOk: true
PASS: Waiter floor hub ... takeaway picked-up (#554) ...
Take Away Picked up visible: true
Dine-in Picked up visible: false
Toast/body success cue: true
Picked up still visible: false
PASS: #554 UI checks
pos-back: PUT /orders/696/status status=200 (15:52:14Z API; 15:53:04Z UI tap)
pos-front: Application bundle generation complete ... 2026-12-06T15:49:10.948Z
```
