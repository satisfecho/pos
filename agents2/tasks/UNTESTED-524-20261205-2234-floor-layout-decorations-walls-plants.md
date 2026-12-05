# Floor layout decorations - walls and plants

## Status
- **WIP → UNTESTED** (implementation complete)
- **Issue:** https://github.com/satisfecho/pos/issues/524

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/524
- **524**

## Problem / goal
Owners editing a floor layout need non-table décor (**walls**, **plants**) so the plan matches the room and staff can orient on the canvas and Waiter floor. Decorations are visual only: not seats, not orderable, no PIN/QR/orders.

Related: Waiter floor epic #519; existing floor canvas table palette.

## High-level instructions for coder
- Add a second class of **floor decorations** (obstacles/décor) on the layout canvas: at least **wall** (segment or thick rectangle) and **plant** (compact icon/shape).
- Palette on floor layout edit: place, move, resize, rotate if tables already support rotation; delete.
- Persist per floor with the simplest tenant-scoped schema (new model or JSON décor list on floor).
- Show decorations on Waiter floor / read-only service views without edit handles; do not count as vacant seats or join targets.
- i18n for new UI strings; smoke that decorations survive reload and cannot open orders/QR.
- Update docs + CHANGELOG; work on **development**.
- Out of scope: full CAD/import, photo floor backgrounds, bookable/joinable décor.

## What was implemented
- `floor.decorations` JSONB column + `PUT /floors/{id}` validation (`wall`|`plant`, max 80).
- Tables canvas: décor palette, place/move/resize (width/height)/rotate 15°/delete; autosave with layout.
- Waiter floor: read-only décor behind tables (`pointer-events: none`).
- Docs: `docs/0118-floor-decorations.md`; CHANGELOG; i18n all locales.
- Tests: `back/tests/test_floor_decorations.py`; `npm run test:floor-decorations`.

## Testing instructions

1. **Migrate:** ensure `back/migrations/20261205233323_floor_decorations.sql` applied (`docker compose exec back python -m app.migrate --check`).
2. **API unit:** `docker compose exec back python3 -m pytest tests/test_floor_decorations.py -q` (expect 4 passed).
3. **Smoke (preferred):** with app up and demo credentials in `.env`:
   ```bash
   BASE_URL=http://127.0.0.1:14202 HEADLESS=1 npm run test:floor-decorations --prefix front
   ```
   Expect: API save wall+plant, décor on Tables canvas + Waiter floor, PASS.
4. **Manual (optional):**
   - Login as owner → `/tables/canvas` → **Add décor** → place Wall and Plant → drag, rotate, resize in panel → refresh → still present.
   - Confirm selecting décor does not open orders / no PIN/QR.
   - Open `/waiter` → décor visible, not tappable as tables.
5. **Regression:** `npm run test:waiter-floor --prefix front` still passes.
