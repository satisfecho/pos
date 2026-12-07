/** Tenant staff landing after login / brand home (#510, #523). */

export type StaffHomeMode = 'dashboard' | 'tables_canvas' | 'waiter_floor';

const FLOOR_SERVICE_ROLES = new Set(['waiter', 'receptionist']);

export function normalizeStaffHomeMode(raw: string | null | undefined): StaffHomeMode {
  const mode = String(raw || '')
    .trim()
    .toLowerCase();
  if (mode === 'tables_canvas') return 'tables_canvas';
  if (mode === 'waiter_floor') return 'waiter_floor';
  return 'dashboard';
}

function canUseTableHome(opts: {
  tablesModuleEnabled?: boolean;
  canAccessTables?: boolean;
}): boolean {
  return opts.tablesModuleEnabled !== false && opts.canAccessTables === true;
}

/**
 * Resolve post-login / brand-home path.
 * Accountants always land on Reports.
 * - waiter_floor → /waiter when tables are available (else dashboard).
 * - tables_canvas → /tables/canvas for owners/admins; waiter/receptionist get
 *   /waiter as the sensible service home (#523) when the Waiter floor route is
 *   available; fallback dashboard if tables module/role blocks access.
 */
export function resolveStaffHomePath(opts: {
  role?: string | null;
  staffHomeMode?: string | null;
  tablesModuleEnabled?: boolean;
  canAccessTables?: boolean;
}): string {
  const role = String(opts.role || '').toLowerCase();
  if (role === 'accountant') {
    return '/reports';
  }
  if (!canUseTableHome(opts)) {
    return '/dashboard';
  }
  const mode = normalizeStaffHomeMode(opts.staffHomeMode);
  if (mode === 'waiter_floor') {
    return '/waiter';
  }
  if (mode === 'tables_canvas') {
    // Floor service roles: Waiter floor; setup roles keep the editable canvas.
    if (FLOOR_SERVICE_ROLES.has(role)) {
      return '/waiter';
    }
    return '/tables/canvas';
  }
  return '/dashboard';
}
