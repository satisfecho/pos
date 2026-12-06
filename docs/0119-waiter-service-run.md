# Waiter service run (configurable checklist)

**Status:** design / issue tracking  
**GitHub:** [#555](https://github.com/satisfecho/pos/issues/555); epic [#519](https://github.com/satisfecho/pos/issues/519)  
**Related:** Waiter floor [`0116`](0116-waiter-floor-design.md); course pacing [`0112`](0112-course-pacing-hold-fire.md); loyalty VIP [`0066`](0066-club-loyalty.md); reservation allergies (book / seat flow).

## Goal

Help waiters run a **consistent, fast service path** at each table without a long script. One screen shows the **next step**, house reminders, guest name / allergies when known, and a single **Done** tap. Every fulfillment is stored with **timestamp + waiter** so the restaurant can improve pacing and training.

## Default dinner flow

| # | Key | Prompt | Reminder chips |
|---|-----|--------|----------------|
| 1 | `welcome` | Welcome the guests. Bring cards. Offer the special of the day. Ask for a first drink. | Menus clean; greet by name if known |
| 2 | `settle` | Ask about allergies if not on file. Offer water / bread / snack if the house uses them. | Write allergies on the check |
| 3 | `take_order` | Take the order. Repeat it back. Send / fire courses when the table is ready. | Allergen and spice call-outs |
| 4 | `check_back` | Ask if everything is good. Fix anything missing. | Clear empty starter plates when natural |
| 5 | `beverage_round` | Offer more wine, beer, or water. Check the table is comfortable. | Bottle label faces the guest; clean / full glasses |
| 6 | `dessert` | Offer postre, dessert specials, coffee, digestif, or cocktail. | Clear mains before dessert menus |
| 7 | `close` | When they ask, present the bill path. Thank them. | Final crumb and glass pass |

Tenants edit labels, hide steps, reorder, and clone flows (Lunch, Terrace, VIP).

## Configuration

| Level | What |
|-------|------|
| Tenant | Feature on/off; default flow |
| Flow | Ordered steps: instruction text, reminders, optional/required, trigger hint |
| Table (or floor) | Optional flow override (e.g. VIP table uses VIP flow) |

Owner edits stay in Settings - plain list, not code.

## Waiter floor UX

- Table detail: **Service run** card with current step only (large).
- **Done** records fulfillment; **Skip** allowed on optional steps (still logged).
- Soft guide in v1: do not hard-block ordering if a step is late.
- Guest strip: name (reservation / VIP / frequent), allergy badge when `allergies_has` or profile notes exist.
- Floor chip may show a short guest name when space allows.

## Fulfillment log

Append-only events (tenant-scoped), for example:

- `table_id`, optional `order_id`, `flow_id`, `step_key`
- `status`: `done` or `skipped`
- `fulfilled_at`, `fulfilled_by_user_id`
- optional short `note`

UI state for the open visit = latest event per step. Ops reports (averages, skip rates) can follow in a later slice.

## Non-goals (v1)

- Guest-facing checklist on the QR menu
- Auto penalties for late steps
- Replacing KDS / course Fire
- Full training LMS

## Ship checklist (when building)

- [ ] Seed default dinner flow when the feature is enabled
- [ ] Staff API: get run state for table; post Done/Skip
- [ ] Settings editor for flows / table override
- [ ] Waiter floor UI + i18n
- [ ] Smoke: Done writes event with waiter id
