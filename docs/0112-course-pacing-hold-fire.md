# KDS course pacing (hold / fire) (#511)

## Goal

Stage multi-course tickets on kitchen and bar displays: later courses can start **held** and are released with **Fire** when the floor is ready, instead of sending every course to prep at once.

## Defaults (non-breaking)

| Setting | Default | Effect |
|---------|---------|--------|
| `tenant.course_pacing_enabled` | `false` | Hold/Fire UI and APIs off; all lines behave as before |
| `product.course` | `1` | First course; never auto-held |
| `orderitem.course` / `held` | snapshot / `false` | Snapshotted at order time |

When pacing is **on**, new lines for products with `course` 2-9 start `held=true` (except ready-made / skip-kitchen). Course 1 stays active. Staff can also **Hold** an active pending/preparing line and **Fire** a held line.

## Configure

1. **Kitchen / Bar → Timer settings** - checkbox **Enable course pacing (hold / fire)**.
2. **Products** - set **Serving course** (1-9). Use 2+ for mains/desserts you want staged.

API: `GET`/`PUT /tenant/kitchen-display-settings` field `course_pacing_enabled`.

## Staff actions

| Action | Endpoint | Permission |
|--------|----------|------------|
| Hold | `PUT /orders/{id}/items/{item_id}/hold` | `order:item_status` |
| Fire | `PUT /orders/{id}/items/{item_id}/fire` | `order:item_status` |

Held lines cannot advance item status until fired. WebSocket events: `item_hold`, `item_fire`. Station filters, skip-kitchen, SLA card chrome, and dish-ready alerts are unchanged; SLA expected-prep aggregation ignores held lines.

## Tests

- Backend: `back/tests/test_course_pacing.py`
- Smoke: `npm run test:course-pacing --prefix front`
