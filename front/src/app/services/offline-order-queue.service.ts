import { Injectable, computed, inject, signal, PLATFORM_ID } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { firstValueFrom } from 'rxjs';
import { ApiService, Order, Product, Table } from './api.service';
import { ConnectivityService } from './connectivity.service';
import { computeOrderFingerprint } from './offline-order-fingerprint';
import {
  OfflineMenuCacheRecord,
  OfflineOpenOrderCache,
  readOfflineMenuCache,
  writeOfflineMenuCache,
} from './offline-menu-idb';

const QUEUE_KEY = 'pos_offline_cash_queue_v1';
/** Legacy localStorage mirror; IndexedDB is the durable source of truth (#461). */
const CACHE_KEY = 'pos_offline_cache_v1';

/** Soft UI hint when cache is older than target offline window (~2h). */
export const OFFLINE_CACHE_STALE_MS = 2 * 60 * 60 * 1000;

export type OfflinePaymentIntent = 'cash' | 'card';

export type OfflineQueueItemStatus = 'pending' | 'syncing' | 'synced' | 'failed' | 'conflict';

export interface OfflineConflictDetail {
  code?: string;
  message?: string;
  order_id?: number;
  order_status?: string;
  paid?: boolean;
  current_fingerprint?: string;
  items_summary?: { id?: number; product_name?: string; quantity?: number; status?: string }[];
}

export interface OfflineCashQueueItem {
  op?: 'cash_sale';
  idempotency_key: string;
  table_id: number;
  items: { product_id: number; quantity: number; notes?: string }[];
  customer_name?: string;
  notes?: string;
  /** cash = paid on sync; card = unpaid ticket, collect card online (#333). */
  payment_intent: OfflinePaymentIntent;
  /** Cash-only tip in cents; omitted/0 for card (#591). */
  tip_amount_cents?: number;
  client_created_at: string;
  product_names?: string[];
  status: OfflineQueueItemStatus;
  error?: string;
  order_id?: number;
  needs_payment?: boolean;
}

export interface OfflineAddItemQueueItem {
  op: 'add_item';
  idempotency_key: string;
  order_id: number;
  table_id: number;
  table_name?: string;
  items: { product_id: number; quantity: number; notes?: string }[];
  expected_fingerprint: string;
  client_created_at: string;
  product_names?: string[];
  status: OfflineQueueItemStatus;
  error?: string;
  conflict_detail?: OfflineConflictDetail;
  /** After staff chooses Apply anyway; sent on next flush. */
  force?: boolean;
}

export type OfflineQueueItem = OfflineCashQueueItem | OfflineAddItemQueueItem;

export type OfflineCache = OfflineMenuCacheRecord;

function isAddItem(q: OfflineQueueItem): q is OfflineAddItemQueueItem {
  return q.op === 'add_item';
}

/**
 * Local queue + IndexedDB product/table cache for offline sales
 * (#319 cash, #333 deferred card, #461 durable menu cache, #590 add-item).
 */
@Injectable({ providedIn: 'root' })
export class OfflineOrderQueueService {
  private readonly api = inject(ApiService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly platformId = inject(PLATFORM_ID);

  private readonly queueSignal = signal<OfflineQueueItem[]>([]);
  private readonly cacheSignal = signal<OfflineCache | null>(null);
  private flushing = false;

  readonly queue = this.queueSignal.asReadonly();
  readonly pendingCount = computed(
    () =>
      this.queueSignal().filter(
        (q) => q.status === 'pending' || q.status === 'failed' || q.status === 'conflict'
      ).length
  );
  readonly conflictCount = computed(
    () => this.queueSignal().filter((q) => q.status === 'conflict').length
  );
  readonly cache = this.cacheSignal.asReadonly();
  readonly cacheIsStale = computed(() => {
    const c = this.cacheSignal();
    if (!c?.updated_at) return false;
    const t = Date.parse(c.updated_at);
    if (!Number.isFinite(t)) return false;
    return Date.now() - t > OFFLINE_CACHE_STALE_MS;
  });
  readonly openOrders = computed(() => this.cacheSignal()?.open_orders ?? []);

  constructor() {
    if (!isPlatformBrowser(this.platformId)) return;
    this.loadFromStorage();
    void this.hydrateCacheFromIdb();
    window.addEventListener('online', () => void this.flush());
    setInterval(() => {
      if (this.connectivity.isOnline() && this.pendingCount() > 0) {
        void this.flush();
      }
    }, 15_000);
  }

  refreshCacheFromServer(): void {
    if (!isPlatformBrowser(this.platformId)) return;
    const user = this.api.getCurrentUser();
    if (!user?.tenant_id) return;
    this.api.getProducts().subscribe({
      next: (products: Product[]) => {
        this.api.getTables().subscribe({
          next: (tables: Table[]) => {
            this.api.getOrders().subscribe({
              next: (orders: Order[]) => {
                void this.buildAndPersistCache(user.tenant_id ?? null, products, tables, orders);
              },
              error: () => {
                void this.buildAndPersistCache(user.tenant_id ?? null, products, tables, []);
              },
            });
          },
        });
      },
    });
  }

  private async buildAndPersistCache(
    tenantId: number | null,
    products: Product[],
    tables: Table[],
    orders: Order[]
  ): Promise<void> {
    const takeAway = tables.find((t) => this.isTakeAwayName(t.name));
    const openOrders: OfflineOpenOrderCache[] = [];
    for (const t of tables) {
      if (!t.active_order_id || !t.id) continue;
      const order = orders.find((o) => o.id === t.active_order_id);
      if (!order || order.paid_at) continue;
      if (order.status === 'cancelled' || order.status === 'completed' || order.status === 'paid') {
        continue;
      }
      try {
        const fingerprint = await computeOrderFingerprint(order);
        openOrders.push({
          order_id: order.id,
          table_id: t.id,
          table_name: t.name,
          status: order.status,
          fingerprint,
          items_summary: (order.items || [])
            .filter((it) => !it.removed_by_customer && it.status !== 'cancelled')
            .map((it) => ({
              product_name: it.product_name,
              quantity: it.quantity,
            })),
        });
      } catch {
        /* skip order if fingerprint unavailable */
      }
    }
    const cache: OfflineCache = {
      tenant_id: tenantId,
      products: (products || [])
        .filter((p) => p.id != null)
        .map((p) => ({
          id: p.id as number,
          name: p.name,
          price_cents: p.price_cents,
        })),
      take_away_table: takeAway?.id ? { id: takeAway.id, name: takeAway.name } : null,
      open_orders: openOrders,
      updated_at: new Date().toISOString(),
    };
    this.persistCache(cache);
  }

  enqueueCashSale(opts: {
    productId: number;
    quantity: number;
    customerName?: string;
    paymentIntent?: OfflinePaymentIntent;
    /** Cash-only; ignored for card (#591). */
    tipAmountCents?: number;
  }): OfflineCashQueueItem | null {
    const cache = this.cacheSignal();
    const table = cache?.take_away_table;
    if (!table) return null;
    const product = cache?.products.find((p) => p.id === opts.productId);
    if (!product || opts.quantity < 1) return null;

    const intent: OfflinePaymentIntent = opts.paymentIntent === 'card' ? 'card' : 'cash';
    let tipCents: number | undefined;
    if (intent === 'cash' && opts.tipAmountCents != null) {
      const t = Math.floor(Number(opts.tipAmountCents));
      if (Number.isFinite(t) && t > 0) tipCents = t;
    }
    const item: OfflineCashQueueItem = {
      op: 'cash_sale',
      idempotency_key: this.newKey(),
      table_id: table.id,
      items: [{ product_id: opts.productId, quantity: opts.quantity }],
      customer_name: opts.customerName?.trim() || undefined,
      payment_intent: intent,
      tip_amount_cents: tipCents,
      client_created_at: new Date().toISOString(),
      product_names: [product.name],
      status: 'pending',
    };
    const next = [...this.queueSignal(), item];
    this.queueSignal.set(next);
    this.persistQueue(next);
    if (this.connectivity.isOnline()) {
      void this.flush();
    }
    return item;
  }

  /**
   * Queue add-item for an already-open table order while offline (#590).
   * Uses fingerprint from cache at enqueue time for conflict detection on sync.
   */
  async enqueueAddItem(opts: {
    orderId: number;
    productId: number;
    quantity: number;
  }): Promise<OfflineAddItemQueueItem | null> {
    const cache = this.cacheSignal();
    const open = cache?.open_orders?.find((o) => o.order_id === opts.orderId);
    const product = cache?.products.find((p) => p.id === opts.productId);
    if (!open || !product || opts.quantity < 1) return null;

    const item: OfflineAddItemQueueItem = {
      op: 'add_item',
      idempotency_key: this.newKey(),
      order_id: open.order_id,
      table_id: open.table_id,
      table_name: open.table_name,
      items: [{ product_id: opts.productId, quantity: opts.quantity }],
      expected_fingerprint: open.fingerprint,
      client_created_at: new Date().toISOString(),
      product_names: [product.name],
      status: 'pending',
    };
    const next = [...this.queueSignal(), item];
    this.queueSignal.set(next);
    this.persistQueue(next);
    if (this.connectivity.isOnline()) {
      void this.flush();
    }
    return item;
  }

  /** Discard a conflicted (or failed) queue item without applying. */
  discardQueueItem(idempotencyKey: string): void {
    const next = this.queueSignal().filter((q) => q.idempotency_key !== idempotencyKey);
    this.queueSignal.set(next);
    this.persistQueue(next);
  }

  /** Mark conflict item to force-apply on next flush (same idempotency key). */
  forceApplyConflict(idempotencyKey: string): void {
    const items = [...this.queueSignal()];
    const i = items.findIndex((q) => q.idempotency_key === idempotencyKey);
    if (i < 0) return;
    const q = items[i];
    if (!isAddItem(q) || q.status !== 'conflict') return;
    items[i] = {
      ...q,
      status: 'pending',
      force: true,
      error: undefined,
      conflict_detail: undefined,
    };
    this.queueSignal.set(items);
    this.persistQueue(items);
    if (this.connectivity.isOnline()) {
      void this.flush();
    }
  }

  async flush(): Promise<void> {
    if (this.flushing || !isPlatformBrowser(this.platformId)) return;
    if (!this.connectivity.isOnline()) return;
    const user = this.api.getCurrentUser();
    if (!user) return;

    this.flushing = true;
    try {
      const items = [...this.queueSignal()];
      for (let i = 0; i < items.length; i++) {
        const q = items[i];
        if (q.status === 'synced' || q.status === 'conflict') continue;
        if (q.status !== 'pending' && q.status !== 'failed' && q.status !== 'syncing') continue;

        items[i] = { ...q, status: 'syncing', error: undefined };
        this.queueSignal.set([...items]);
        this.persistQueue(items);

        try {
          if (isAddItem(q)) {
            const res = await firstValueFrom(
              this.api.syncOfflineAddItems({
                idempotency_key: q.idempotency_key,
                order_id: q.order_id,
                table_id: q.table_id,
                items: q.items,
                expected_fingerprint: q.expected_fingerprint,
                force: !!q.force,
                client_created_at: q.client_created_at,
              })
            );
            const syncedAdd: OfflineAddItemQueueItem = {
              ...q,
              status: 'synced',
              order_id: res.order_id,
              error: undefined,
              conflict_detail: undefined,
              force: undefined,
            };
            items[i] = syncedAdd;
          } else {
            const cash = q as OfflineCashQueueItem;
            const syncBody: Parameters<ApiService['syncOfflineCashOrder']>[0] = {
              idempotency_key: cash.idempotency_key,
              table_id: cash.table_id,
              items: cash.items,
              customer_name: cash.customer_name,
              notes: cash.notes,
              client_created_at: cash.client_created_at,
              payment_intent: cash.payment_intent || 'cash',
            };
            if (
              syncBody.payment_intent === 'cash' &&
              cash.tip_amount_cents != null &&
              cash.tip_amount_cents > 0
            ) {
              syncBody.tip_amount_cents = cash.tip_amount_cents;
            }
            const res = await firstValueFrom(this.api.syncOfflineCashOrder(syncBody));
            const syncedCash: OfflineCashQueueItem = {
              ...cash,
              status: 'synced',
              order_id: res.order_id,
              needs_payment: !!res.needs_payment,
              error: undefined,
            };
            items[i] = syncedCash;
          }
        } catch (err: unknown) {
          if (isAddItem(q) && this.isConflict(err)) {
            const conflicted: OfflineAddItemQueueItem = {
              ...q,
              status: 'conflict',
              error: this.conflictMessage(err),
              conflict_detail: this.conflictDetail(err),
            };
            items[i] = conflicted;
          } else {
            const detail = this.errorDetail(err);
            const retryable = this.isRetryable(err);
            items[i] = {
              ...q,
              status: retryable ? 'pending' : 'failed',
              error: detail,
            };
            if (retryable) {
              this.queueSignal.set([...items]);
              this.persistQueue(items);
              break; // stop flush on network blip; resume later
            }
          }
        }
        this.queueSignal.set([...items]);
        this.persistQueue(items);
      }
      // Drop synced items older than keep window (keep last few for UI feedback)
      const trimmed = this.queueSignal().filter(
        (q) => q.status !== 'synced' || this.recentSynced(q)
      );
      // Keep at most 5 synced for toast history
      let syncedKept = 0;
      const cleaned = trimmed.filter((q) => {
        if (q.status !== 'synced') return true;
        syncedKept += 1;
        return syncedKept <= 5;
      });
      this.queueSignal.set(cleaned);
      this.persistQueue(cleaned);
    } finally {
      this.flushing = false;
    }
  }

  private recentSynced(q: OfflineQueueItem): boolean {
    try {
      const t = Date.parse(q.client_created_at);
      return Number.isFinite(t) && Date.now() - t < 3600_000;
    } catch {
      return false;
    }
  }

  private loadFromStorage(): void {
    try {
      const rawQ = localStorage.getItem(QUEUE_KEY);
      if (rawQ) {
        const parsed = JSON.parse(rawQ) as OfflineQueueItem[];
        if (Array.isArray(parsed)) {
          // Backfill payment_intent / op for queue items written before #333 / #590.
          this.queueSignal.set(
            parsed.map((q) => {
              if (isAddItem(q)) return q;
              return {
                ...q,
                op: q.op || 'cash_sale',
                payment_intent: q.payment_intent === 'card' ? 'card' : 'cash',
              };
            })
          );
        }
      }
      const rawC = localStorage.getItem(CACHE_KEY);
      if (rawC) {
        const parsed = JSON.parse(rawC) as OfflineCache;
        if (parsed && typeof parsed === 'object') this.cacheSignal.set(parsed);
      }
    } catch {
      /* ignore corrupt */
    }
  }

  /** Prefer IndexedDB when present; migrate legacy localStorage cache into IDB. */
  private async hydrateCacheFromIdb(): Promise<void> {
    const fromIdb = await readOfflineMenuCache();
    const fromLs = this.cacheSignal();
    if (fromIdb) {
      if (!fromLs || this.isNewerOrEqual(fromIdb.updated_at, fromLs.updated_at)) {
        this.cacheSignal.set(fromIdb);
        this.mirrorCacheToLocalStorage(fromIdb);
      }
      return;
    }
    if (fromLs) {
      await writeOfflineMenuCache(fromLs);
    }
  }

  private isNewerOrEqual(a: string, b: string): boolean {
    const ta = Date.parse(a);
    const tb = Date.parse(b);
    if (!Number.isFinite(ta)) return false;
    if (!Number.isFinite(tb)) return true;
    return ta >= tb;
  }

  private persistCache(cache: OfflineCache): void {
    this.cacheSignal.set(cache);
    this.mirrorCacheToLocalStorage(cache);
    void writeOfflineMenuCache(cache);
  }

  private mirrorCacheToLocalStorage(cache: OfflineCache): void {
    try {
      localStorage.setItem(CACHE_KEY, JSON.stringify(cache));
    } catch {
      /* ignore quota */
    }
  }

  private persistQueue(items: OfflineQueueItem[]): void {
    try {
      localStorage.setItem(QUEUE_KEY, JSON.stringify(items));
    } catch {
      /* ignore */
    }
  }

  private newKey(): string {
    if (typeof crypto !== 'undefined' && crypto.randomUUID) {
      return crypto.randomUUID().replace(/-/g, '').slice(0, 32);
    }
    return `offline${Date.now()}${Math.random().toString(36).slice(2, 10)}`;
  }

  private isTakeAwayName(name: string | undefined): boolean {
    const n = (name || '').trim().toLowerCase();
    return n === 'take away' || n === 'home ordering' || n === 'takeaway' || n === 'take-away';
  }

  private errorDetail(err: unknown): string {
    const e = err as { error?: { detail?: unknown }; message?: string; status?: number };
    const d = e?.error?.detail;
    if (typeof d === 'string') return d;
    if (d && typeof d === 'object' && 'message' in d && typeof (d as { message: unknown }).message === 'string') {
      return (d as { message: string }).message;
    }
    if (e?.message) return e.message;
    return 'Sync failed';
  }

  private isRetryable(err: unknown): boolean {
    const status = (err as { status?: number })?.status;
    if (status == null) return true;
    return status >= 500 || status === 0;
  }

  private isConflict(err: unknown): boolean {
    const status = (err as { status?: number })?.status;
    if (status !== 409) return false;
    const d = (err as { error?: { detail?: unknown } })?.error?.detail;
    if (d && typeof d === 'object' && 'code' in d) {
      const code = (d as { code?: string }).code;
      return code === 'order_changed' || code === 'order_not_open';
    }
    // Structured detail without code still treated as conflict for add-item 409
    return d != null && typeof d === 'object';
  }

  private conflictDetail(err: unknown): OfflineConflictDetail | undefined {
    const d = (err as { error?: { detail?: unknown } })?.error?.detail;
    if (d && typeof d === 'object') {
      return d as OfflineConflictDetail;
    }
    return { message: this.errorDetail(err) };
  }

  private conflictMessage(err: unknown): string {
    const d = this.conflictDetail(err);
    return d?.message || this.errorDetail(err);
  }
}
