import { Injectable } from '@angular/core';

/** Saved canvas view for one floor on Waiter floor (#530). */
export interface WaiterFloorViewState {
  panX: number;
  panY: number;
  zoom: number;
}

const STORAGE_PREFIX = 'waiter-floor.view.v1';
const DEFAULT_VIEW: WaiterFloorViewState = { panX: 0, panY: 0, zoom: 1 };
const ZOOM_MIN = 0.5;
const ZOOM_MAX = 2.5;

/**
 * Per-browser local prefs for Waiter floor pan/zoom (and last floor).
 * Scoped by tenant_id (+ optional user_id) so tenants never share views.
 */
@Injectable({ providedIn: 'root' })
export class WaiterFloorViewPreferenceService {
  defaultView(): WaiterFloorViewState {
    return { ...DEFAULT_VIEW };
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
}
