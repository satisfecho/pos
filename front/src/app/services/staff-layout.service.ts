import { Injectable, signal } from '@angular/core';

/** Top-level staff sidebar groups plus nested inventory under Catalog. */
export type StaffNavOpenGroup = 'operations' | 'planning' | 'catalog' | 'admin' | 'inventory';

const STAFF_NAV_OPEN_GROUPS: ReadonlySet<string> = new Set([
  'operations',
  'planning',
  'catalog',
  'admin',
  'inventory',
]);

/**
 * Tablet-oriented layout: collapse the main nav sidebar and toggle browser fullscreen
 * for Orders / Tables flows.
 */
@Injectable({ providedIn: 'root' })
export class StaffLayoutService {
  private static readonly NAV_SCROLL_PREFIX = 'pos-staff-nav-scroll:';
  private static readonly NAV_OPEN_PREFIX = 'pos-staff-nav-open:';

  /** When true, main sidebar is hidden (desktop/tablet) so content uses full width. */
  readonly sidebarCollapsed = signal(false);

  readonly fullscreenActive = signal(false);

  constructor() {
    if (typeof document !== 'undefined') {
      document.addEventListener('fullscreenchange', () => {
        this.fullscreenActive.set(!!document.fullscreenElement);
      });
    }
  }

  toggleSidebarCollapsed(): void {
    this.sidebarCollapsed.update(v => !v);
  }

  toggleFullscreen(): void {
    if (typeof document === 'undefined') return;
    const el = document.documentElement;
    if (!document.fullscreenElement) {
      void el.requestFullscreen?.().catch(() => {});
    } else {
      void document.exitFullscreen?.().catch(() => {});
    }
  }

  /** Persist main nav list scroll position across staff route changes (per tenant/user). */
  getNavScrollTop(storageKey: string): number | null {
    if (typeof sessionStorage === 'undefined') return null;
    const raw = sessionStorage.getItem(StaffLayoutService.NAV_SCROLL_PREFIX + storageKey);
    if (raw == null) return null;
    const value = Number(raw);
    return Number.isFinite(value) ? value : null;
  }

  setNavScrollTop(storageKey: string, top: number): void {
    if (typeof sessionStorage === 'undefined') return;
    sessionStorage.setItem(
      StaffLayoutService.NAV_SCROLL_PREFIX + storageKey,
      String(Math.max(0, Math.round(top)))
    );
  }

  /** Last open sidebar submenu groups (survives full page reload; per tenant/user). */
  getOpenNavGroups(storageKey: string): StaffNavOpenGroup[] {
    if (typeof localStorage === 'undefined') return [];
    try {
      const raw = localStorage.getItem(StaffLayoutService.NAV_OPEN_PREFIX + storageKey);
      if (!raw) return [];
      const parsed = JSON.parse(raw) as unknown;
      if (!Array.isArray(parsed)) return [];
      return parsed.filter(
        (g): g is StaffNavOpenGroup => typeof g === 'string' && STAFF_NAV_OPEN_GROUPS.has(g)
      );
    } catch {
      return [];
    }
  }

  setOpenNavGroups(storageKey: string, groups: StaffNavOpenGroup[]): void {
    if (typeof localStorage === 'undefined') return;
    const unique = [...new Set(groups.filter(g => STAFF_NAV_OPEN_GROUPS.has(g)))];
    localStorage.setItem(StaffLayoutService.NAV_OPEN_PREFIX + storageKey, JSON.stringify(unique));
  }
}
