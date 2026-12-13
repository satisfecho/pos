# Floor layout decorations (walls and plants)

**Status:** shipped (#524)  
**Surfaces:** Tables canvas (edit), Waiter floor (read-only)

Owners can place **walls** and **plants** on a floor plan so staff can orient (entrance, bar edge, terrace). Decorations are **visual only**: no seats, PIN, QR, join targets, or orders.

## Schema

| Field | Where | Meaning |
|-------|--------|---------|
| `floor.decorations` | `GET/POST/PUT /floors` | JSON array of décor objects (default `[]`) |

Each item:

```json
{
  "id": "client-uuid",
  "kind": "wall",
  "x": 120,
  "y": 40,
  "width": 200,
  "height": 16,
  "rotation": 0
}
```

- `kind`: `wall` | `plant`
- `x` / `y`: center on the floor canvas
- `rotation`: degrees (walls may be angled; tables still do not rotate in the UI)
- Max **80** items per floor; width/height **4-800**

## Edit (Tables canvas)

- Palette section **Add décor** under table shapes.
- Place by drag/drop or tap-to-place; move by drag; select for rotate (15°) or delete.
- Saved with layout autosave via `PUT /floors/{id}` `{ "decorations": [...] }` alongside table position updates.
- **Edge clamp (#527):** décor and tables share footprint clamping with a small inset (`CANVAS_EDGE_INSET` in `table-floor-layout.util.ts`, currently 8 SVG units) so centers can sit near the black floor edges while the shape stays inside the viewBox.
- **Soft snap (#534):** décor drag on the setup canvas uses the same optional magnetic snap as tables (toggle + grid size in canvas chrome; Alt disables for the drag).

## Waiter floor

- Decorations render behind tables with `pointer-events: none` (no edit chrome, not tappable as tables).
- Place and edit décor only on Tables canvas (`/tables/canvas`). Waiter floor does not host layout tools (#580; `docs/0116-waiter-floor-design.md`).

## Out of scope

- CAD import, photo floor backgrounds, bookable/joinable décor.

## Related

- Waiter floor design: `docs/0116-waiter-floor-design.md`
- Issue: [#524](https://github.com/satisfecho/pos/issues/524)
