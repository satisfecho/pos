# Reports: more Quick Range presets (YTD, year, quarter, …)

## GitHub Issues
- **Issue:** https://github.com/satisfecho/pos/issues/541
- **541**

## Status
- **Implemented** on `development` (agent 010). Ready for tester.

## Problem / goal
Reports already has a **Quick Range** preset bar (`data-testid="reports-date-presets"`): Today, Last 7 days, This week, This month, Previous month. Add restaurant-owner presets so common periods do not require typing custom from/to: **YTD**, **This year** / **Last year**, **This quarter** / **Previous quarter**, plus sensible extras (**Last 30 days**, **Yesterday**).

Docs: `docs/0016-reports.md`.

## High-level instructions for coder
- Work on **`development`**. Sync before edits.
- Extend `ReportsDatePreset` + `applyDatePreset()` in `front/src/app/reports/reports.component.ts` / `.html`; reuse existing date helpers / tenant timezone used for week/month presets.
- Calendar quarters are Q1-Q4 (Jan-Mar … Oct-Dec) for v1; fiscal-year start is out of scope.
- Clarify labels: **YTD** = 1 Jan → today; **This year** / **Last year** = full calendar years; quarters = full quarter (or → today for current quarter - document choice in code/docs).
- UX: add buttons to the existing presets bar (wrap on small screens); selecting fills from/to and reloads like today; keep existing presets behaviour.
- i18n for all new labels (`REPORTS.PRESET_*`); short note in reports docs if useful.
- Smoke or unit covering at least YTD and one quarter boundary (e.g. date in April → Q2).
- Acceptance mirrors issue #541 checkboxes.

## Implementation notes
- Pure helper: `front/src/app/reports/reports-date-presets.ts` (+ Jasmine spec).
- **This quarter / Previous quarter:** full calendar quarter (same pattern as this/previous month).
- **YTD:** 1 Jan → today. **This/Last year:** full calendar years.
- Preset bar now has 12 buttons; smoke expects ≥12.

## Testing instructions
1. Login as owner/admin with `report:read`. Open `/reports`.
2. Confirm Quick range bar (`data-testid="reports-date-presets"`) shows 12 presets including Yesterday, Last 30 days, This/Previous quarter, YTD, This/Last year (plus existing five).
3. Click **YTD**: From = `YYYY-01-01`, To = today; report reloads.
4. Click **This quarter** on a date in April (or set system/local date mentally): From = Apr 1, To = Jun 30 of that year; **Previous quarter** = Jan 1-Mar 31.
5. Click **This year** / **Last year**: full Jan 1-Dec 31 ranges; existing Today / Last 7 / week / month presets still behave as before.
6. Unit: `npx ng test --include=src/app/reports/reports-date-presets.spec.ts` (needs Chrome in the environment).
7. Smoke: `BASE_URL=http://127.0.0.1:14202 PUPPETEER_EXECUTABLE_PATH=… npm run test:reports --prefix front` (or host equivalent) - expects ≥12 preset buttons.
8. Docs updated: `docs/0016-reports.md` (Quick range presets row). i18n: `REPORTS.PRESET_*` in all `front/public/i18n/*.json`.

