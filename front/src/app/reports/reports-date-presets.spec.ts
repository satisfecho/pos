import {
  calendarQuarterIndex,
  computeReportsDatePresetRange,
  formatLocalDateYmd,
  startOfCalendarQuarter,
  endOfCalendarQuarter,
} from './reports-date-presets';

describe('reports-date-presets', () => {
  it('YTD is 1 Jan → today', () => {
    const ref = new Date(2026, 3, 15); // 15 Apr 2026
    const range = computeReportsDatePresetRange('ytd', ref);
    expect(range).not.toBeNull();
    expect(formatLocalDateYmd(range!.from)).toBe('2026-01-01');
    expect(formatLocalDateYmd(range!.to)).toBe('2026-04-15');
  });

  it('April date maps to Q2 (this quarter full Apr-Jun)', () => {
    const ref = new Date(2026, 3, 15); // 15 Apr 2026
    expect(calendarQuarterIndex(ref)).toBe(1);
    expect(formatLocalDateYmd(startOfCalendarQuarter(ref))).toBe('2026-04-01');
    expect(formatLocalDateYmd(endOfCalendarQuarter(ref))).toBe('2026-06-30');

    const range = computeReportsDatePresetRange('thisQuarter', ref);
    expect(range).not.toBeNull();
    expect(formatLocalDateYmd(range!.from)).toBe('2026-04-01');
    expect(formatLocalDateYmd(range!.to)).toBe('2026-06-30');
  });

  it('previous quarter from April is Q1 Jan-Mar', () => {
    const ref = new Date(2026, 3, 15);
    const range = computeReportsDatePresetRange('previousQuarter', ref);
    expect(range).not.toBeNull();
    expect(formatLocalDateYmd(range!.from)).toBe('2026-01-01');
    expect(formatLocalDateYmd(range!.to)).toBe('2026-03-31');
  });

  it('previous quarter from January crosses year boundary', () => {
    const ref = new Date(2026, 0, 10); // 10 Jan 2026
    const range = computeReportsDatePresetRange('previousQuarter', ref);
    expect(range).not.toBeNull();
    expect(formatLocalDateYmd(range!.from)).toBe('2025-10-01');
    expect(formatLocalDateYmd(range!.to)).toBe('2025-12-31');
  });

  it('this year / last year are full calendar years', () => {
    const ref = new Date(2026, 5, 1);
    const thisYear = computeReportsDatePresetRange('thisYear', ref)!;
    expect(formatLocalDateYmd(thisYear.from)).toBe('2026-01-01');
    expect(formatLocalDateYmd(thisYear.to)).toBe('2026-12-31');

    const lastYear = computeReportsDatePresetRange('lastYear', ref)!;
    expect(formatLocalDateYmd(lastYear.from)).toBe('2025-01-01');
    expect(formatLocalDateYmd(lastYear.to)).toBe('2025-12-31');
  });

  it('yesterday and last30 use inclusive local days', () => {
    const ref = new Date(2026, 2, 10); // 10 Mar 2026
    const yesterday = computeReportsDatePresetRange('yesterday', ref)!;
    expect(formatLocalDateYmd(yesterday.from)).toBe('2026-03-09');
    expect(formatLocalDateYmd(yesterday.to)).toBe('2026-03-09');

    const last30 = computeReportsDatePresetRange('last30', ref)!;
    expect(formatLocalDateYmd(last30.from)).toBe('2026-02-09');
    expect(formatLocalDateYmd(last30.to)).toBe('2026-03-10');
  });
});
