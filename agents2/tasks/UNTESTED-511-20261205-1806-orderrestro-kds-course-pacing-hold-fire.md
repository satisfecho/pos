# OrderRestro: KDS course pacing hold/fire

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/511
- **511**

## Status
- **Implemented:** 2026-12-05T18:15:28Z (UTC)
- Opt-in `course_pacing_enabled` (default **false**). Product `course` 1-9; later courses auto-hold when pacing on. KDS Hold/Fire + APIs. Docs `docs/0112-course-pacing-hold-fire.md`.

## Problem / goal
Upstream inspiration (OrderRestro): add kitchen **course pacing** with **hold** and **fire** controls so multi-course tickets can be staged and released deliberately instead of sending every course to prep at once.

Adaptation goal only - do not copy upstream code. Fit existing kitchen / bar display, item status, and station routing (`docs/0015-kitchen-display.md`, related smoke tests in `docs/testing.md`). Build on current order-item status and KDS card UX rather than a separate parallel KDS product.

## High-level instructions for coder
- Read issue #511 and `docs/0015-kitchen-display.md` plus kitchen display / order-item status code before designing.
- Propose a minimal slice: allow staff (or kitchen) to **hold** later courses and **fire** them when ready, with clear KDS visibility of held vs active lines.
- Prefer tenant-scoped settings or light product/course metadata; keep defaults non-breaking for tenants that do not use multi-course pacing.
- Preserve existing station filters, SLA visuals, skip-kitchen / ready-made behaviour, and WebSocket refresh paths.
- Keep multi-tenant isolation; authorize hold/fire with existing kitchen/order permissions; no secrets in code.
- Work on **`development`**. Add or extend API and/or kitchen Puppeteer coverage for hold → fire on a multi-course ticket.
- If course-model design needs a hard human gate, post **one** waiting comment on #511 and park per `agents2/TASKS-README.md`; otherwise prefer a small configurable default.
- Do not paste upstream diffs, secrets, or PII into the task file or commits.

## What was implemented
- Migration `20261205183000_course_pacing_hold_fire.sql`: `tenant.course_pacing_enabled`, `product.course`, `orderitem.course` + `held`.
- Helpers `back/app/course_pacing.py`; kitchen-display-settings field; product course on create/update.
- New order lines snapshot course; course > 1 starts held when pacing enabled (skip-kitchen never held).
- `PUT /orders/{id}/items/{item_id}/hold` and `.../fire` (`order:item_status`); status changes blocked while held.
- Kitchen/bar UI: Timer settings toggle; course/held badges; Hold/Fire buttons; held lines dimmed.
- Products form: serving course 1-9.
- Docs + i18n + pytest + Puppeteer `test:course-pacing`.

## Testing instructions
1. **Migrate:** `docker compose exec back python -m app.migrate` (expects `20261205183000`).
2. **Backend:** `docker compose exec back python3 -m pytest tests/test_course_pacing.py -q` (expect 3 passed).
3. **Smoke (kitchen):** with app up (e.g. `BASE_URL=http://127.0.0.1:14202` on amvara3):
   ```bash
   LOGIN_EMAIL=... LOGIN_PASSWORD=... HEADLESS=1 PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium-browser \
     npm run test:course-pacing --prefix front
   ```
   Expect: Timer settings course-pacing checkbox persists; Hold → Fire when open lines exist.
4. **Manual (optional):** Enable pacing; set a product course to 2; place order with course-1 + course-2 items; confirm course-2 starts Held on `/kitchen` until Fire.
5. **Regression:** `npm run test:kitchen-timer --prefix front` and/or landing smoke if convenient.
