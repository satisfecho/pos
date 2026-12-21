# Platform overview: Client logins count and date smash together in tenant grid

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/657
- **657**

## Problem / goal
On the authenticated platform overview (`/platform`), the **All tenants** AG Grid **Client logins** column shows login count and last-login date as one smashed token instead of a stacked count plus muted date. The date is also ellipsized, so the cell is hard to read. Related: **Actions** links **Menu** and **Details** sit too close and read as one phrase. Header labels such as **Client logins** / **Signup source** may ellipsize; that is secondary.

Expected: count on one line, last-login date on the next (muted, smaller), fully readable at desktop width; action links stay visually separate. Do not redesign the overview.

Docs: `docs/0059-platform-operator-portal.md`, `docs/0092-platform-operator-insights.md`. Prior grid click work: #619.

## High-level instructions for coder
- Work on **`development`**. After tester PASS and closer CLOSED, promote follows normal rules.
- Read issue #657. Repro: platform operator sign-in at `/platform/login`, open `/platform`, scroll to **All tenants**. Desktop about 1280×800.
- Component: `front/src/app/platform/platform-dashboard.component.ts` (AG Grid `cellRenderer` for `tenant_login_count` and actions; intended styles `.activity-count` / `.activity-last` / `.action-link`). Top-10 active clients already stack count and date in the template; the grid cells are HTML strings, so component CSS may not apply inside `.tenants-grid`.
- Make the Client logins cell show count and last-login date on separate lines and keep the date readable. Keep Menu / Details action links visually separate. Prefer a small layout fix in the renderer or a style pierce scoped to the grid; do not add Angular Material or restyle the whole dashboard.
- Keep existing tenant name / owner / actions navigation behavior from #619.
- Extend `front/scripts/test-platform-operator.mjs` (or a small assertion on the tenant grid) if practical so count and date are not concatenated. After front edits, confirm `pos-front` logs show a clean bundle and run `npm run test:platform-operator` plus landing smoke.
- Keep the change small; no unrelated platform insights work.
