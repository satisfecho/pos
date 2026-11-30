# ENH: surcharge for terrasse

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/482
- **482**

## Problem / goal
Add an optional percentage surcharge for terrace (terrasse) customers. Make it configurable per floor plan so each floor can enable or set its own surcharge.

## High-level instructions for coder
- Read https://github.com/satisfecho/pos/issues/482.
- Store surcharge as floor-plan (or equivalent floor) configuration with a safe default of off / 0%. Apply the percent when orders are tied to tables on that floor (terrace).
- Keep tenant scoping; totals must stay server-authoritative. Document how the surcharge appears on order / pre-cuenta / reports.
- Prefer a Settings / floor-plan UI toggle and percent field over hard-coding.
- Work on **`development`**. Update docs + CHANGELOG. Add backend tests and a small smoke path if practical.
- Do not commit secrets.
