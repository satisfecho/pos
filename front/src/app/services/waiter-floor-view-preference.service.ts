import { Injectable } from '@angular/core';

/** Saved canvas view for one floor on Waiter floor (#530). */
export interface WaiterFloorViewState {
  panX: number;
  panY: number;
  zoom: number;
}

/** Side-rail collapse prefs on Waiter floor (#528/#539). */
export interface WaiterFloorPanelState {
  reservationsCollapsed: boolean;
  stripCollapsed: boolean;
}

/** Floor canvas atmosphere themes (#531). Status colours stay separate. */
export type WaiterFloorThemeId = 'night' | 'day' | 'grid' | 'soft';

const STORAGE_PREFIX = 'waiter-floor.view.v1';
const PANELS_PREFIX = 'waiter-floor.panels.v1';
const THEME_PREFIX = 'waiter-floor.theme.v1';
/** Legacy unscoped keys from #528 (migrated once into tenant-scoped prefs). */
const LEGACY_RESERVATIONS_COLLAPSED = 'waiter-floor.reservationsCollapsed';
const LEGACY_STRIP_COLLAPSED = 'waiter-floor.stripCollapsed';

const DEFAULT_VIEW: WaiterFloorViewState = { panX: 0, panY: 0, zoom: 1 };
/** First visit (#539): reservations open, kitchen/orders collapsed. */
const DEFAULT_PANELS: WaiterFloorPanelState = {
  reservationsCollapsed: false,
  stripCollapsed: true,
};
/** Default matches the original dark canvas (#531). */
const DEFAULT_THEME: WaiterFloorThemeId = 'night';
const THEME_IDS: readonly WaiterFloorThemeId[] = ['night', 'day', 'grid', 'soft'];
const ZOOM_MIN = 0.5;
const ZOOM_MAX = 2.5;

/**
 * Per-browser local prefs for Waiter floor pan/zoom (and last floor),
 * side-rail panel collapse (#530/#539), and floor theme (#531).
 * Scoped by tenant_id (+ optional user_id).
 */
@Injectable({ providedIn: 'root' })
export class WaiterFloorViewPreferenceService {
  defaultView(): WaiterFloorViewState {
    return { ...DEFAULT_VIEW };
  }

  defaultPanels(): WaiterFloorPanelState {
    return { ...DEFAULT_PANELS };
  }

  defaultTheme(): WaiterFloorThemeId {
    return DEFAULT_THEME;
  }

  themeIds(): readonly WaiterFloorThemeId[] {
    return THEME_IDS;
  }

  /** Storage key for one tenant/user/floor. Exported shape for tests. */
  viewKey(tenantId: number, userId: number | null | undefined, floorId: number): string {
    const userPart = userId != null && userId > 0 ? `u${userId}` : 'uanon';
    return `${STORAGE_PREFIX}.t${tenantId}.${userPart}.f${floorId}`;
  }

  lastFloorKey(tenantId: number, userId: number | null | undefined): string {
    const userPart = userId != null && userId > 0 ? `u${userId}` : 'uanon';
    return `${STORAGE_PREFIX}.t${tenantId}.${userPart}.lastFloor`;
  }

  panelsKey(tenantId: number, userId: number | null | undefined): string {
    const userPart = userId != null && userId > 0 ? `u${userId}` : 'uanon';
    return `${PANELS_PREFIX}.t${tenantId}.${userPart}`;
  }

  themeKey(tenantId: number, userId: number | null | undefined): string {
    const userPart = userId != null && userId > 0 ? `u${userId}` : 'uanon';
    return `${THEME_PREFIX}.t${tenantId}.${userPart}`;
  }

  readView(
    tenantId: number | null | undefined,
    userId: number | null | undefined,
    floorId: number | null | undefined
  ): WaiterFloorViewState | null {
    if (tenantId == null || floorId == null) return null;
    try {
      if (typeof localStorage === 'undefined') return null;
      const raw = localStorage.getItem(this.viewKey(tenantId, userId, floorId));
      if (!raw) return null;
      const parsed = JSON.parse(raw) as Partial<WaiterFloorViewState>;
      return this.normalize(parsed);
    } catch {
      return null;
    }
  }

  writeView(
    tenantId: number | null | undefined,
    userId: number | null | undefined,
    floorId: number | null | undefined,
    view: WaiterFloorViewState
  ): void {
    if (tenantId == null || floorId == null) return;
    try {
      if (typeof localStorage === 'undefined') return;
      const normalized = this.normalize(view);
      if (!normalized) return;
      localStorage.setItem(this.viewKey(tenantId, userId, floorId), JSON.stringify(normalized));
    } catch {
      /* ignore quota / private mode */
    }
  }

  clearView(
    tenantId: number | null | undefined,
    userId: number | null | undefined,
    floorId: number | null | undefined
  ): void {
    if (tenantId == null || floorId == null) return;
    try {
      if (typeof localStorage === 'undefined') return;
      localStorage.removeItem(this.viewKey(tenantId, userId, floorId));
    } catch {
      /* ignore */
    }
  }

  readLastFloorId(
    tenantId: number | null | undefined,
    userId: number | null | undefined
  ): number | null {
    if (tenantId == null) return null;
    try {
      if (typeof localStorage === 'undefined') return null;
      const raw = localStorage.getItem(this.lastFloorKey(tenantId, userId));
      if (raw == null || raw === '') return null;
      const id = Number(raw);
      return Number.isFinite(id) && id > 0 ? id : null;
    } catch {
      return null;
    }
  }

  writeLastFloorId(
    tenantId: number | null | undefined,
    userId: number | null | undefined,
    floorId: number | null | undefined
  ): void {
    if (tenantId == null || floorId == null) return;
    try {
      if (typeof localStorage === 'undefined') return;
      localStorage.setItem(this.lastFloorKey(tenantId, userId), String(floorId));
    } catch {
      /* ignore */
    }
  }

  normalize(view: Partial<WaiterFloorViewState> | null | undefined): WaiterFloorViewState | null {
    if (!view) return null;
    const panX = Number(view.panX);
    const panY = Number(view.panY);
    const zoom = Number(view.zoom);
    if (![panX, panY, zoom].every((n) => Number.isFinite(n))) return null;
    return {
      panX,
      panY,
      zoom: Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, zoom)),
    };
  }

  /**
   * Read side-rail collapse prefs. Falls back to legacy unscoped keys once,
   * then returns first-visit defaults (reservations open, strip collapsed).
   */
  readPanels(
    tenantId: number | null | undefined,
    userId: number | null | undefined
  ): WaiterFloorPanelState {
    const defaults = this.defaultPanels();
    if (tenantId == null) return defaults;
    try {
      if (typeof localStorage === 'undefined') return defaults;
      const raw = localStorage.getItem(this.panelsKey(tenantId, userId));
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<WaiterFloorPanelState>;
        return {
          reservationsCollapsed: !!parsed.reservationsCollapsed,
          stripCollapsed: parsed.stripCollapsed !== undefined ? !!parsed.stripCollapsed : defaults.stripCollapsed,
        };
      }
      const legacyRes = this.readLegacyBool(LEGACY_RESERVATIONS_COLLAPSED);
      const legacyStrip = this.readLegacyBool(LEGACY_STRIP_COLLAPSED);
      if (legacyRes !== null || legacyStrip !== null) {
        const migrated: WaiterFloorPanelState = {
          reservationsCollapsed: legacyRes ?? defaults.reservationsCollapsed,
          stripCollapsed: legacyStrip ?? defaults.stripCollapsed,
        };
        this.writePanels(tenantId, userId, migrated);
        return migrated;
      }
    } catch {
      /* ignore */
    }
    return defaults;
  }

  writePanels(
    tenantId: number | null | undefined,
    userId: number | null | undefined,
    panels: WaiterFloorPanelState
  ): void {
    if (tenantId == null) return;
    try {
      if (typeof localStorage === 'undefined') return;
      localStorage.setItem(
        this.panelsKey(tenantId, userId),
        JSON.stringify({
          reservationsCollapsed: !!panels.reservationsCollapsed,
          stripCollapsed: !!panels.stripCollapsed,
        })
      );
    } catch {
      /* ignore quota / private mode */
    }
  }

  readTheme(
    tenantId: number | null | undefined,
    userId: number | null | undefined
  ): WaiterFloorThemeId {
    const fallback = this.defaultTheme();
    if (tenantId == null) return fallback;
    try {
      if (typeof localStorage === 'undefined') return fallback;
      const raw = localStorage.getItem(this.themeKey(tenantId, userId));
      return this.normalizeTheme(raw) ?? fallback;
    } catch {
      return fallback;
    }
  }

  writeTheme(
    tenantId: number | null | undefined,
    userId: number | null | undefined,
    theme: WaiterFloorThemeId
  ): void {
    if (tenantId == null) return;
    const normalized = this.normalizeTheme(theme);
    if (!normalized) return;
    try {
      if (typeof localStorage === 'undefined') return;
      localStorage.setItem(this.themeKey(tenantId, userId), normalized);
    } catch {
      /* ignore quota / private mode */
    }
  }

  normalizeTheme(value: string | null | undefined): WaiterFloorThemeId | null {
    if (!value) return null;
    return (THEME_IDS as readonly string[]).includes(value)
      ? (value as WaiterFloorThemeId)
      : null;
  }

  private readLegacyBool(key: string): boolean | null {
    try {
      if (typeof localStorage === 'undefined') return null;
      const v = localStorage.getItem(key);
      if (v === '1' || v === 'true') return true;
      if (v === '0' || v === 'false') return false;
    } catch {
      /* ignore */
    }
    return null;
  }
}
