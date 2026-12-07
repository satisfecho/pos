/**
 * Quick-range date presets for Sales Reports (#541).
 * All ranges use local calendar dates (browser local TZ; same as the Reports date inputs).
 *
 * Choices:
 * - YTD: 1 Jan of current year → today (inclusive).
 * - This year / Last year: full calendar years (1 Jan → 31 Dec).
 * - This quarter / Previous quarter: full calendar quarters Q1-Q4
 *   (Jan-Mar, Apr-Jun, Jul-Sep, Oct-Dec). Fiscal-year start is out of scope.
 */

export type ReportsDatePreset =
  | 'today'
  | 'yesterday'
  | 'last7'
  | 'last30'
  | 'thisWeek'
  | 'thisMonth'
  | 'previousMonth'
  | 'ytd'
  | 'thisQuarter'
  | 'previousQuarter'
  | 'thisYear'
  | 'lastYear';

export interface ReportsDateRange {
  from: Date;
  to: Date;
}

function startOfLocalDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

function addLocalDays(d: Date, delta: number): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + delta);
}

/** Monday (local) as first day of the ISO-style week containing `ref`. */
function mondayOfWeekContaining(ref: Date): Date {
  const s = startOfLocalDay(ref);
  const dow = s.getDay();
  const delta = dow === 0 ? -6 : 1 - dow;
  return addLocalDays(s, delta);
}

/** Calendar quarter index 0-3 for the month of `ref`. */
export function calendarQuarterIndex(ref: Date): number {
  return Math.floor(ref.getMonth() / 3);
}

/** First day of the calendar quarter containing `ref` (local). */
export function startOfCalendarQuarter(ref: Date): Date {
  const q = calendarQuarterIndex(ref);
  return new Date(ref.getFullYear(), q * 3, 1);
}

/** Last day of the calendar quarter containing `ref` (local). */
export function endOfCalendarQuarter(ref: Date): Date {
  const q = calendarQuarterIndex(ref);
  return new Date(ref.getFullYear(), q * 3 + 3, 0);
}

/**
 * Resolve from/to for a Reports quick-range preset relative to `ref` (defaults to now).
 * Returns local calendar Dates at midnight for from/to inclusive.
 */
export function computeReportsDatePresetRange(
  preset: ReportsDatePreset,
  ref: Date = new Date(),
): ReportsDateRange | null {
  const today = startOfLocalDay(ref);
  let from: Date;
  let to: Date;
  switch (preset) {
    case 'today':
      from = today;
      to = today;
      break;
    case 'yesterday': {
      const y = addLocalDays(today, -1);
      from = y;
      to = y;
      break;
    }
    case 'last7':
      from = addLocalDays(today, -6);
      to = today;
      break;
    case 'last30':
      from = addLocalDays(today, -29);
      to = today;
      break;
    case 'thisWeek': {
      const mon = mondayOfWeekContaining(today);
      from = mon;
      to = addLocalDays(mon, 6);
      break;
    }
    case 'thisMonth':
      from = new Date(today.getFullYear(), today.getMonth(), 1);
      to = new Date(today.getFullYear(), today.getMonth() + 1, 0);
      break;
    case 'previousMonth': {
      const firstThisMonth = new Date(today.getFullYear(), today.getMonth(), 1);
      const lastPrev = addLocalDays(firstThisMonth, -1);
      from = new Date(lastPrev.getFullYear(), lastPrev.getMonth(), 1);
      to = lastPrev;
      break;
    }
    case 'ytd':
      from = new Date(today.getFullYear(), 0, 1);
      to = today;
      break;
    case 'thisQuarter':
      from = startOfCalendarQuarter(today);
      to = endOfCalendarQuarter(today);
      break;
    case 'previousQuarter': {
      // Day before start of current quarter lands in the previous quarter.
      const prevRef = addLocalDays(startOfCalendarQuarter(today), -1);
      from = startOfCalendarQuarter(prevRef);
      to = endOfCalendarQuarter(prevRef);
      break;
    }
    case 'thisYear':
      from = new Date(today.getFullYear(), 0, 1);
      to = new Date(today.getFullYear(), 11, 31);
      break;
    case 'lastYear': {
      const y = today.getFullYear() - 1;
      from = new Date(y, 0, 1);
      to = new Date(y, 11, 31);
      break;
    }
    default:
      return null;
  }
  return { from, to };
}

/** Format local calendar date as `YYYY-MM-DD` (not UTC midnight from `toISOString`). */
export function formatLocalDateYmd(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}
