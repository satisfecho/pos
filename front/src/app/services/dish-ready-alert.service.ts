import { Injectable, inject, OnDestroy, PLATFORM_ID } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { Subscription } from 'rxjs';
import { ApiService, User } from './api.service';
import { AudioService } from './audio.service';

const DEBOUNCE_MS = 1200;
const USER_VIBRATE_KEY = 'dish-ready-vibrate';

const FLOOR_ROLES = new Set(['waiter', 'receptionist', 'owner', 'admin']);

export type DishReadySoundPreset = 'chime' | 'bell' | 'double';

interface DishReadyUpdate {
  type?: string;
  order_id?: number;
  assigned_waiter_id?: number | null;
  actor_user_id?: number | null;
  sound?: string;
  vibrate?: boolean;
  /** When true, alert all floor roles (#497). Default false = assigned + managers. */
  broadcast?: boolean;
}

/**
 * Global dish-ready / pickup-notice alerts for floor staff on any staff route (#496 / #497).
 * Listens to WebSocket item_ready / items_ready / pickup_notice.
 */
@Injectable({ providedIn: 'root' })
export class DishReadyAlertService implements OnDestroy {
  private api = inject(ApiService);
  private audio = inject(AudioService);
  private readonly platformId = inject(PLATFORM_ID);

  private started = false;
  private userSub?: Subscription;
  private wsSub?: Subscription;
  private unlockHandler?: () => void;
  private debounceTimers = new Map<number, ReturnType<typeof setTimeout>>();
  private pendingByOrder = new Map<number, DishReadyUpdate>();

  /** Call once from app shell; safe to call repeatedly. */
  start(): void {
    if (this.started || !isPlatformBrowser(this.platformId)) return;
    this.started = true;

    this.unlockHandler = () => void this.audio.unlock();
    document.addEventListener('pointerdown', this.unlockHandler, { passive: true });
    document.addEventListener('keydown', this.unlockHandler, { passive: true });

    this.userSub = this.api.user$.subscribe((user) => {
      if (user?.tenant_id != null) {
        this.ensureWs(user);
      } else {
        this.tearDownWs();
      }
    });
  }

  ngOnDestroy(): void {
    this.tearDownWs();
    this.userSub?.unsubscribe();
    if (this.unlockHandler) {
      document.removeEventListener('pointerdown', this.unlockHandler);
      document.removeEventListener('keydown', this.unlockHandler);
    }
    for (const t of this.debounceTimers.values()) {
      clearTimeout(t);
    }
    this.debounceTimers.clear();
  }

  /** Per-device override; tenant must also allow vibrate. */
  isUserVibrateEnabled(): boolean {
    try {
      const v = localStorage.getItem(USER_VIBRATE_KEY);
      if (v === null) return true;
      return v !== '0' && v !== 'false';
    } catch {
      return true;
    }
  }

  setUserVibrateEnabled(on: boolean): void {
    try {
      localStorage.setItem(USER_VIBRATE_KEY, on ? '1' : '0');
    } catch {
      /* ignore */
    }
  }

  private ensureWs(user: User): void {
    if (this.wsSub) return;
    try {
      this.api.connectWebSocket();
    } catch {
      /* continue; HTTP still works */
    }
    this.wsSub = this.api.orderUpdates$.subscribe((update: unknown) => {
      this.onUpdate(update, user);
    });
  }

  private tearDownWs(): void {
    this.wsSub?.unsubscribe();
    this.wsSub = undefined;
  }

  private onUpdate(raw: unknown, userSnapshot: User): void {
    if (!raw || typeof raw !== 'object') return;
    const update = raw as DishReadyUpdate;
    const isReady = update.type === 'item_ready' || update.type === 'items_ready';
    const isPickup = update.type === 'pickup_notice';
    if (!isReady && !isPickup) return;

    const user = this.api.getCurrentUser() || userSnapshot;
    if (!user || !this.isFloorRole(user)) return;

    // Skip alert for the staff member who just marked ready / sent notice
    if (update.actor_user_id != null && user.id === update.actor_user_id) return;

    if (
      !this.shouldTargetUser(
        user,
        update.assigned_waiter_id ?? null,
        !!update.broadcast
      )
    ) {
      return;
    }

    // Deliberate kitchen re-ping: fire immediately (no debounce spam coalesce)
    if (isPickup) {
      this.fire(update);
      return;
    }

    const orderId = Number(update.order_id) || 0;
    this.pendingByOrder.set(orderId, update);
    const existing = this.debounceTimers.get(orderId);
    if (existing) clearTimeout(existing);
    this.debounceTimers.set(
      orderId,
      setTimeout(() => {
        this.debounceTimers.delete(orderId);
        const pending = this.pendingByOrder.get(orderId);
        this.pendingByOrder.delete(orderId);
        if (pending) this.fire(pending);
      }, DEBOUNCE_MS)
    );
  }

  private fire(update: DishReadyUpdate): void {
    const preset = (update.sound || 'chime') as DishReadySoundPreset;
    this.audio.playDishReadyAlert(preset);
    if (update.vibrate !== false && this.isUserVibrateEnabled()) {
      this.tryVibrate();
    }
  }

  private tryVibrate(): void {
    try {
      const nav = navigator as Navigator & { vibrate?: (pattern: number | number[]) => boolean };
      if (typeof nav.vibrate === 'function') {
        nav.vibrate([80, 40, 80]);
      }
    } catch {
      /* unsupported (common on iOS Safari) */
    }
  }

  private isFloorRole(user: User): boolean {
    const role = String(user.role || '').toLowerCase();
    return FLOOR_ROLES.has(role);
  }

  /**
   * Targeting (#496 / #497):
   * - broadcast on: all floor roles
   * - broadcast off + assigned: that waiter + owner/admin
   * - broadcast off + unassigned: owner/admin only
   */
  private shouldTargetUser(
    user: User,
    assignedWaiterId: number | null,
    broadcast: boolean
  ): boolean {
    const role = String(user.role || '').toLowerCase();
    const isManager = role === 'owner' || role === 'admin';
    if (broadcast) return true;
    if (assignedWaiterId != null && assignedWaiterId > 0) {
      return user.id === assignedWaiterId || isManager;
    }
    return isManager;
  }
}
