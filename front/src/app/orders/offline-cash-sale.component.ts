import { Component, OnInit, inject, signal, computed, ChangeDetectionStrategy } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { ConnectivityService } from '../services/connectivity.service';
import {
  OfflineOrderQueueService,
  OfflinePaymentIntent,
  OfflineAddItemQueueItem,
  OfflineQueueItem,
} from '../services/offline-order-queue.service';
import { PermissionService } from '../services/permission.service';
import { ApiService } from '../services/api.service';

@Component({
  selector: 'app-offline-cash-sale',
  standalone: true,
  imports: [FormsModule, TranslatePipe, TranslateDirective],
  template: `
    <section class="offline-cash" [class.offline-cash--warn]="!connectivity.isOnline()">
      <div class="offline-cash-head">
        <h2>{{ 'OFFLINE.CASH_SALE_TITLE' | translate }}</h2>
        <span
          class="offline-status"
          [class.offline-status--ok]="connectivity.isOnline()"
          [class.offline-status--bad]="!connectivity.isOnline()"
          role="status"
        >
          @if (connectivity.status() === 'online') {
            {{ 'OFFLINE.STATUS_ONLINE' | translate }}
          } @else if (connectivity.status() === 'degraded') {
            {{ 'OFFLINE.STATUS_DEGRADED' | translate }}
          } @else {
            {{ 'OFFLINE.STATUS_OFFLINE' | translate }}
          }
        </span>
        @if (queue.pendingCount() > 0) {
          <span class="offline-pending">{{ 'OFFLINE.PENDING_SYNC' | translate: { count: queue.pendingCount() } }}</span>
        }
        @if (queue.conflictCount() > 0) {
          <span class="offline-conflict-badge">{{ 'OFFLINE.CONFLICT_COUNT' | translate: { count: queue.conflictCount() } }}</span>
        }
      </div>
      <p class="offline-cash-hint">{{ 'OFFLINE.CASH_SALE_HINT' | translate }}</p>
      <p class="offline-cash-hint offline-cash-hint--secondary">{{ 'OFFLINE.CARD_DEFERRED_HINT' | translate }}</p>
      @if (cacheUpdatedLabel()) {
        <p class="offline-cache-meta">{{ 'OFFLINE.CACHE_UPDATED_AT' | translate: { time: cacheUpdatedLabel() } }}</p>
      }
      @if (queue.cacheIsStale() && cacheProducts().length > 0) {
        <p class="offline-cache-stale">{{ 'OFFLINE.CACHE_STALE_HINT' | translate }}</p>
      }
      @if (!hasTakeAway()) {
        <p class="offline-cash-error">{{ 'OFFLINE.NO_TAKE_AWAY' | translate }}</p>
        @if (!connectivity.isOnline()) {
          <p class="offline-cash-error">{{ 'OFFLINE.CANNOT_SELL_OFFLINE' | translate }}</p>
        }
      } @else if ((cacheProducts().length === 0)) {
        <p class="offline-cash-error">{{ 'OFFLINE.NO_PRODUCT_CACHE' | translate }}</p>
        @if (!connectivity.isOnline()) {
          <p class="offline-cash-error">{{ 'OFFLINE.CANNOT_SELL_OFFLINE' | translate }}</p>
        }
        @if (connectivity.isOnline()) {
          <button type="button" class="btn btn-secondary btn-sm" (click)="refreshCache()">
            {{ 'OFFLINE.REFRESH_CACHE' | translate }}
          </button>
        }
      } @else {
        <div class="offline-cash-form">
          <label>
            <span>{{ 'OFFLINE.PRODUCT' | translate }}</span>
            <select [(ngModel)]="productId">
              <option [ngValue]="null">{{ 'OFFLINE.SELECT_PRODUCT' | translate }}</option>
              @for (p of cacheProducts(); track p.id) {
                <option [ngValue]="p.id">{{ p.name }} ({{ formatPrice(p.price_cents) }})</option>
              }
            </select>
          </label>
          <label>
            <span>{{ 'OFFLINE.QTY' | translate }}</span>
            <input type="number" min="1" max="99" [(ngModel)]="quantity" />
          </label>
          <label>
            <span>{{ 'OFFLINE.CUSTOMER' | translate }}</span>
            <input type="text" [(ngModel)]="customerName" [placeholder]="'OFFLINE.CUSTOMER_PH' | translate" />
          </label>
          <label>
            <span>{{ 'OFFLINE.PAYMENT' | translate }}</span>
            <select [(ngModel)]="paymentIntent" (ngModelChange)="onPaymentIntentChange($event)">
              <option value="cash">{{ 'OFFLINE.PAYMENT_CASH' | translate }}</option>
              <option value="card">{{ 'OFFLINE.PAYMENT_CARD_DEFERRED' | translate }}</option>
            </select>
          </label>
          @if (paymentIntent === 'cash') {
            <label>
              <span>{{ 'OFFLINE.TIP_AMOUNT' | translate }}</span>
              <input
                type="number"
                min="0"
                step="0.01"
                [(ngModel)]="tipAmountEuros"
                [placeholder]="'OFFLINE.TIP_AMOUNT_PH' | translate"
              />
            </label>
            <p class="offline-cash-hint offline-cash-hint--secondary">{{ 'OFFLINE.TIP_CASH_ONLY_HINT' | translate }}</p>
          }
          <button
            type="button"
            class="btn btn-primary"
            [disabled]="!canSubmit() || submitting()"
            (click)="submit()"
          >
            {{ submitLabelKey() | translate }}
          </button>
        </div>
      }

      <div class="offline-add-item">
        <h3>{{ 'OFFLINE.ADD_ITEM_TITLE' | translate }}</h3>
        <p class="offline-cash-hint">{{ 'OFFLINE.ADD_ITEM_HINT' | translate }}</p>
        @if (openOrders().length === 0) {
          <p class="offline-cash-error">{{ 'OFFLINE.NO_OPEN_ORDERS' | translate }}</p>
        } @else if (cacheProducts().length === 0) {
          <p class="offline-cash-error">{{ 'OFFLINE.NO_PRODUCT_CACHE' | translate }}</p>
        } @else {
          <div class="offline-cash-form">
            <label>
              <span>{{ 'OFFLINE.OPEN_ORDER' | translate }}</span>
              <select [(ngModel)]="addOrderId">
                <option [ngValue]="null">{{ 'OFFLINE.SELECT_OPEN_ORDER' | translate }}</option>
                @for (o of openOrders(); track o.order_id) {
                  <option [ngValue]="o.order_id">
                    {{ o.table_name }} · #{{ o.order_id }}
                  </option>
                }
              </select>
            </label>
            <label>
              <span>{{ 'OFFLINE.PRODUCT' | translate }}</span>
              <select [(ngModel)]="addProductId">
                <option [ngValue]="null">{{ 'OFFLINE.SELECT_PRODUCT' | translate }}</option>
                @for (p of cacheProducts(); track p.id) {
                  <option [ngValue]="p.id">{{ p.name }} ({{ formatPrice(p.price_cents) }})</option>
                }
              </select>
            </label>
            <label>
              <span>{{ 'OFFLINE.QTY' | translate }}</span>
              <input type="number" min="1" max="99" [(ngModel)]="addQuantity" />
            </label>
            <button
              type="button"
              class="btn btn-primary"
              [disabled]="!canSubmitAdd() || submittingAdd()"
              (click)="submitAdd()"
            >
              {{ addSubmitLabelKey() | translate }}
            </button>
          </div>
        }
      </div>

      @if (conflicts().length > 0) {
        <div class="offline-conflicts" role="region" [attr.aria-label]="'OFFLINE.CONFLICT_TITLE' | translate">
          <h3>{{ 'OFFLINE.CONFLICT_TITLE' | translate }}</h3>
          <p class="offline-cash-hint">{{ 'OFFLINE.CONFLICT_HINT' | translate }}</p>
          @for (c of conflicts(); track c.idempotency_key) {
            <div class="offline-conflict-card">
              <p class="offline-conflict-local">
                {{ 'OFFLINE.CONFLICT_LOCAL' | translate }}:
                {{ c.table_name || ('#' + c.order_id) }} —
                {{ c.product_names?.join(', ') || '—' }} ×{{ c.items[0]?.quantity || 1 }}
              </p>
              @if (c.conflict_detail?.items_summary?.length) {
                <p class="offline-conflict-server">
                  {{ 'OFFLINE.CONFLICT_SERVER' | translate }}:
                  @for (s of c.conflict_detail!.items_summary!; track $index; let last = $last) {
                    {{ s.product_name || '?' }} ×{{ s.quantity }}{{ last ? '' : ', ' }}
                  }
                </p>
              }
              @if (c.error) {
                <p class="offline-conflict-err">{{ c.error }}</p>
              }
              <div class="offline-conflict-actions">
                <button type="button" class="btn btn-secondary btn-sm" (click)="discardConflict(c)">
                  {{ 'OFFLINE.CONFLICT_DISCARD' | translate }}
                </button>
                @if (c.conflict_detail?.code !== 'order_not_open') {
                  <button type="button" class="btn btn-primary btn-sm" (click)="forceConflict(c)">
                    {{ 'OFFLINE.CONFLICT_APPLY' | translate }}
                  </button>
                }
              </div>
            </div>
          }
        </div>
      }

      @if (messageKey()) {
        <p class="offline-cash-msg" role="status">{{ messageKey()! | translate }}</p>
      }
      @if (recent().length > 0) {
        <ul class="offline-queue-list">
          @for (q of recent(); track q.idempotency_key) {
            <li [class]="'st-' + q.status">
              {{ queueLineLabel(q) }}
              — {{ q.status }}
              @if (q.error) { — {{ q.error }} }
            </li>
          }
        </ul>
      }
    </section>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: `
    .offline-cash {
      margin-bottom: 1rem;
      padding: 0.75rem 1rem;
      border: 1px solid var(--color-border, #e5e7eb);
      border-radius: 6px;
      background: var(--color-surface, #fff);
    }
    .offline-cash--warn {
      border-color: #d97706;
      background: #fffbeb;
    }
    .offline-cash-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.5rem 0.75rem;
    }
    .offline-cash-head h2 {
      margin: 0;
      font-size: 1rem;
      font-weight: 600;
    }
    .offline-status {
      font-size: 0.75rem;
      font-weight: 600;
      padding: 0.15rem 0.5rem;
      border-radius: 4px;
    }
    .offline-status--ok {
      background: #d1fae5;
      color: #065f46;
    }
    .offline-status--bad {
      background: #fee2e2;
      color: #991b1b;
    }
    .offline-pending {
      font-size: 0.75rem;
      color: #92400e;
    }
    .offline-conflict-badge {
      font-size: 0.75rem;
      font-weight: 600;
      color: #9a3412;
      background: #ffedd5;
      padding: 0.15rem 0.5rem;
      border-radius: 4px;
    }
    .offline-cash-hint {
      margin: 0.35rem 0 0.35rem;
      font-size: 0.8125rem;
      color: var(--color-text-muted, #6b7280);
    }
    .offline-cash-hint--secondary {
      margin-top: 0;
      margin-bottom: 0.35rem;
    }
    .offline-cache-meta {
      margin: 0 0 0.35rem;
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .offline-cache-stale {
      margin: 0 0 0.5rem;
      font-size: 0.75rem;
      color: #92400e;
    }
    .offline-cash-error {
      color: #991b1b;
      font-size: 0.875rem;
    }
    .offline-cash-form {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      align-items: flex-end;
    }
    .offline-cash-form label {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      font-size: 0.75rem;
    }
    .offline-cash-form select,
    .offline-cash-form input[type='text'],
    .offline-cash-form input[type='number'] {
      min-width: 8rem;
      padding: 0.35rem 0.5rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 4px;
    }
    .offline-add-item {
      margin-top: 1rem;
      padding-top: 0.75rem;
      border-top: 1px solid var(--color-border, #e5e7eb);
    }
    .offline-add-item h3,
    .offline-conflicts h3 {
      margin: 0 0 0.35rem;
      font-size: 0.9375rem;
      font-weight: 600;
    }
    .offline-conflicts {
      margin-top: 0.75rem;
      padding: 0.75rem;
      border: 1px solid #fdba74;
      border-radius: 6px;
      background: #fff7ed;
    }
    .offline-conflict-card {
      margin-top: 0.5rem;
      padding: 0.5rem 0;
      border-top: 1px dashed #fdba74;
    }
    .offline-conflict-card:first-of-type {
      border-top: none;
    }
    .offline-conflict-local,
    .offline-conflict-server,
    .offline-conflict-err {
      margin: 0.2rem 0;
      font-size: 0.8125rem;
    }
    .offline-conflict-err {
      color: #9a3412;
    }
    .offline-conflict-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      margin-top: 0.4rem;
    }
    .offline-cash-msg {
      margin: 0.5rem 0 0;
      font-size: 0.875rem;
      color: #065f46;
    }
    .offline-queue-list {
      margin: 0.5rem 0 0;
      padding-left: 1.1rem;
      font-size: 0.75rem;
      color: #4b5563;
    }
    .offline-queue-list .st-failed,
    .offline-queue-list .st-conflict {
      color: #991b1b;
    }
    .offline-queue-list .st-synced {
      color: #065f46;
    }
    .btn-sm {
      font-size: 0.8125rem;
      padding: 0.25rem 0.5rem;
    }
  `,
})
export class OfflineCashSaleComponent implements OnInit {
  readonly connectivity = inject(ConnectivityService);
  readonly queue = inject(OfflineOrderQueueService);
  private readonly permissions = inject(PermissionService);
  private readonly api = inject(ApiService);

  productId: number | null = null;
  quantity = 1;
  customerName = '';
  paymentIntent: OfflinePaymentIntent = 'cash';
  /** Tip in euros for the cash form; converted to cents on enqueue (#591). */
  tipAmountEuros: number | null = null;
  readonly submitting = signal(false);
  readonly messageKey = signal<string | null>(null);

  addOrderId: number | null = null;
  addProductId: number | null = null;
  addQuantity = 1;
  readonly submittingAdd = signal(false);

  readonly cacheProducts = computed(() => this.queue.cache()?.products ?? []);
  readonly hasTakeAway = computed(() => !!this.queue.cache()?.take_away_table);
  readonly openOrders = computed(() => this.queue.openOrders());
  readonly recent = computed(() => [...this.queue.queue()].slice(-8).reverse());
  readonly conflicts = computed(() =>
    this.queue.queue().filter((q): q is OfflineAddItemQueueItem => q.op === 'add_item' && q.status === 'conflict')
  );
  readonly cacheUpdatedLabel = computed(() => {
    const raw = this.queue.cache()?.updated_at;
    if (!raw) return null;
    const t = Date.parse(raw);
    if (!Number.isFinite(t)) return null;
    try {
      return new Date(t).toLocaleString();
    } catch {
      return raw;
    }
  });

  ngOnInit(): void {
    if (!this.canUse()) return;
    this.queue.refreshCacheFromServer();
  }

  isAddItem(q: OfflineQueueItem): q is OfflineAddItemQueueItem {
    return q.op === 'add_item';
  }

  queueLineLabel(q: OfflineQueueItem): string {
    const names = q.product_names?.join(', ') || '—';
    const qty = q.items[0]?.quantity || 1;
    if (q.op === 'add_item') {
      const where = q.table_name || `#${q.order_id}`;
      return `add · ${where} · ${names} ×${qty}`;
    }
    const intent = q.payment_intent === 'card' ? 'card' : 'cash';
    const oid = q.order_id ? ` (#${q.order_id})` : '';
    const needs = q.needs_payment ? ' · needs card' : '';
    const tip =
      intent === 'cash' && q.tip_amount_cents != null && q.tip_amount_cents > 0
        ? ` · tip ${this.formatPrice(q.tip_amount_cents)}`
        : '';
    return `${names} ×${qty} · ${intent}${tip}${oid}${needs}`;
  }

  onPaymentIntentChange(intent: OfflinePaymentIntent): void {
    if (intent === 'card') {
      this.tipAmountEuros = null;
    }
  }

  private tipAmountCentsFromForm(): number | undefined {
    if (this.paymentIntent !== 'cash' || this.tipAmountEuros == null) return undefined;
    const euros = Number(this.tipAmountEuros);
    if (!Number.isFinite(euros) || euros <= 0) return undefined;
    return Math.round(euros * 100);
  }

  canUse(): boolean {
    const u = this.api.getCurrentUser();
    return (
      this.permissions.hasPermission(u, 'order:update_status') &&
      this.permissions.hasPermission(u, 'order:mark_paid')
    );
  }

  canAddItem(): boolean {
    const u = this.api.getCurrentUser();
    return this.permissions.hasPermission(u, 'order:update_status');
  }

  canSubmit(): boolean {
    return this.canUse() && this.productId != null && this.quantity >= 1 && this.hasTakeAway();
  }

  canSubmitAdd(): boolean {
    return (
      this.canAddItem() &&
      this.addOrderId != null &&
      this.addProductId != null &&
      this.addQuantity >= 1 &&
      this.openOrders().length > 0
    );
  }

  submitLabelKey(): string {
    const online = this.connectivity.isOnline();
    if (this.paymentIntent === 'card') {
      return online ? 'OFFLINE.RECORD_CARD' : 'OFFLINE.QUEUE_CARD';
    }
    return online ? 'OFFLINE.RECORD_CASH' : 'OFFLINE.QUEUE_CASH';
  }

  addSubmitLabelKey(): string {
    return this.connectivity.isOnline() ? 'OFFLINE.RECORD_ADD_ITEM' : 'OFFLINE.QUEUE_ADD_ITEM';
  }

  refreshCache(): void {
    this.queue.refreshCacheFromServer();
  }

  formatPrice(cents: number): string {
    return (cents / 100).toFixed(2);
  }

  submit(): void {
    if (!this.canSubmit() || this.productId == null) return;
    this.submitting.set(true);
    this.messageKey.set(null);
    const item = this.queue.enqueueCashSale({
      productId: this.productId,
      quantity: this.quantity,
      customerName: this.customerName,
      paymentIntent: this.paymentIntent,
      tipAmountCents: this.tipAmountCentsFromForm(),
    });
    this.submitting.set(false);
    if (!item) {
      this.messageKey.set('OFFLINE.ENQUEUE_FAILED');
      return;
    }
    if (this.paymentIntent === 'card') {
      this.messageKey.set(
        this.connectivity.isOnline() ? 'OFFLINE.QUEUED_CARD_ONLINE' : 'OFFLINE.QUEUED_CARD_OFFLINE'
      );
    } else {
      this.messageKey.set(
        this.connectivity.isOnline() ? 'OFFLINE.QUEUED_ONLINE' : 'OFFLINE.QUEUED_OFFLINE'
      );
    }
    this.quantity = 1;
    this.customerName = '';
    this.tipAmountEuros = null;
  }

  async submitAdd(): Promise<void> {
    if (!this.canSubmitAdd() || this.addOrderId == null || this.addProductId == null) return;
    this.submittingAdd.set(true);
    this.messageKey.set(null);
    const item = await this.queue.enqueueAddItem({
      orderId: this.addOrderId,
      productId: this.addProductId,
      quantity: this.addQuantity,
    });
    this.submittingAdd.set(false);
    if (!item) {
      this.messageKey.set('OFFLINE.ENQUEUE_ADD_FAILED');
      return;
    }
    this.messageKey.set(
      this.connectivity.isOnline() ? 'OFFLINE.QUEUED_ADD_ONLINE' : 'OFFLINE.QUEUED_ADD_OFFLINE'
    );
    this.addQuantity = 1;
  }

  discardConflict(c: OfflineAddItemQueueItem): void {
    this.queue.discardQueueItem(c.idempotency_key);
    this.messageKey.set('OFFLINE.CONFLICT_DISCARDED');
  }

  forceConflict(c: OfflineAddItemQueueItem): void {
    this.queue.forceApplyConflict(c.idempotency_key);
    this.messageKey.set('OFFLINE.CONFLICT_APPLYING');
  }
}
