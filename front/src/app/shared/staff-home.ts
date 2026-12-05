/** Tenant staff landing after login / brand home (#510). */

export type StaffHomeMode = 'dashboard' | 'tables_canvas';

export function normalizeStaffHomeMode(raw: string | null | undefined): StaffHomeMode {
  return String(raw || '')
    .trim()
    .toLowerCase() === 'tables_canvas'
    ? 'tables_canvas'
    : 'dashboard';
}

/**
 * Resolve post-login / brand-home path.
 * Accountants always land on Reports. Table-first only when the tables module
 * is enabled and the role can open `/tables`.
 */
export function resolveStaffHomePath(opts: {
  role?: string | null;
  staffHomeMode?: string | null;
  tablesModuleEnabled?: boolean;
  canAccessTables?: boolean;
}): string {
  if (String(opts.role || '').toLowerCase() === 'accountant') {
    return '/reports';
  }
  const mode = normalizeStaffHomeMode(opts.staffHomeMode);
  if (
    mode === 'tables_canvas' &&
    opts.tablesModuleEnabled !== false &&
    opts.canAccessTables === true
  ) {
    return '/tables/canvas';
  }
  return '/dashboard';
}
