import {
  Component,
  ChangeDetectionStrategy,
  Input,
  Output,
  EventEmitter,
  OnChanges,
  SimpleChanges,
  inject,
  signal,
  computed,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import {
  ApiService,
  Order,
  OrderItem,
  OrderGuestSessionGroup,
  TenantSettings,
} from '../services/api.service';
import { PermissionService } from '../services/permission.service';
import { FocusFirstInputDirective } from '../shared/focus-first-input.directive';
import { intlLocaleFromTranslate } from '../shared/intl-locale';

export type OrderPaymentToast = { message: string; type: 'success' | 'error' };

/**
 * Shared staff mark-as-paid / finish payment dialog (#559).
 * Used by Orders and Waiter floor so settle APIs stay one product.
 */
@Component({
  selector: 'app-order-payment-modal',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, TranslatePipe, TranslateDirective, FocusFirstInputDirective],
  template: `
    <div class="modal-overlay" data-testid="payment-modal-overlay">
      <div
        class="modal modal-payment"
        (click)="$event.stopPropagation()"
        appFocusFirstInput
        data-testid="payment-modal"
        role="dialog"
        aria-modal="true"
      >
        <div class="modal-header">
          <h3>
            {{
              finishMode
                ? ('ORDERS.FINISH_ORDER_TITLE' | translate)
                : ('ORDERS.MARK_ORDER_AS_PAID' | translate)
            }}
          </h3>
          <button type="button" class="icon-btn" (click)="requestClose()" [attr.aria-label]="'COMMON.CLOSE' | translate">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 6L6 18M6 6l12 12" />
            </svg>
          </button>
        </div>
        <div class="modal-body">
          <p>{{ 'ORDERS.ORDER_ID' | translate }}{{ workingOrder().id }}</p>
          <p class="payment-amount-line">
            {{ 'ORDERS.SUBTOTAL' | translate }}: {{ formatPrice(orderPaymentSubtotal(workingOrder())) }}
          </p>
          @if ((workingOrder().delivery_fee_cents || 0) > 0) {
            <p class="payment-amount-line" data-testid="delivery-fee-line">
              {{ 'ORDERS.DELIVERY_FEE' | translate }}:
              {{ formatPrice(workingOrder().delivery_fee_cents || 0) }}
            </p>
          }
          @if ((workingOrder().floor_surcharge_cents || 0) > 0) {
            <p class="payment-amount-line" data-testid="floor-surcharge-line">
              {{
                'ORDERS.FLOOR_SURCHARGE'
                  | translate
                    : {
                        percent:
                          workingOrder().floor_surcharge_percent != null
                            ? workingOrder().floor_surcharge_percent
                            : ''
                      }
              }}:
              {{ formatPrice(workingOrder().floor_surcharge_cents || 0) }}
            </p>
          }
          @if ((workingOrder().loyalty_discount_cents || 0) > 0) {
            <p class="payment-amount-line" data-testid="loyalty-discount-line">
              {{ 'ORDERS.LOYALTY_DISCOUNT' | translate }}:
              −{{ formatPrice(workingOrder().loyalty_discount_cents || 0) }}
            </p>
          }
          @if (canRedeemLoyalty() && !(workingOrder().loyalty_units_redeemed)) {
            <div class="form-group" data-testid="loyalty-redeem-block">
              <label for="loyalty-member-token">{{ 'ORDERS.LOYALTY_MEMBER_TOKEN' | translate }}</label>
              <input
                id="loyalty-member-token"
                type="text"
                class="form-control"
                [(ngModel)]="loyaltyRedeemToken"
                name="loyaltyRedeemToken"
                [placeholder]="'ORDERS.LOYALTY_MEMBER_TOKEN_HINT' | translate"
              />
              <button
                type="button"
                class="btn btn-secondary"
                style="margin-top: 0.5rem"
                [disabled]="!loyaltyRedeemToken.trim() || loyaltyRedeeming()"
                (click)="redeemLoyaltyForPaymentOrder()"
              >
                {{ 'ORDERS.LOYALTY_REDEEM' | translate }}
              </button>
              @if (loyaltyRedeemError()) {
                <p class="modal-hint" style="color:#b00020">{{ loyaltyRedeemError() }}</p>
              }
            </div>
          }
          @if (tipEntryModeOverpayment()) {
            <p class="modal-hint">{{ 'ORDERS.OVERPAYMENT_PAYMENT_HINT' | translate }}</p>
            <div class="form-group">
              <label for="payment-amount-charged">{{ 'ORDERS.AMOUNT_CHARGED' | translate }}</label>
              <input
                id="payment-amount-charged"
                type="text"
                inputmode="decimal"
                class="form-control"
                [(ngModel)]="paymentAmountPaidInput"
                (ngModelChange)="onPaymentAmountPaidChange()"
                name="paymentAmountPaid"
              />
            </div>
            <div class="form-group">
              <label for="payment-tip-amount">{{ 'ORDERS.TIP_AMOUNT_EDIT' | translate }}</label>
              <input
                id="payment-tip-amount"
                type="text"
                inputmode="decimal"
                class="form-control"
                [(ngModel)]="paymentTipAmountInput"
                name="paymentTipAmount"
              />
            </div>
            <p class="modal-hint payment-tip-preview">
              {{ 'ORDERS.TIP_AMOUNT' | translate }}: {{ formatPrice(paymentTipAmountDisplayCents()) }}
              — {{ 'ORDERS.AMOUNT_DUE' | translate }}: {{ formatPrice(paymentOverpaymentGrandTotalCents()) }}
            </p>
          } @else if (tipPresetsForPayment().length > 0) {
            <div class="form-group payment-tip-group">
              <span class="form-label-text">{{ 'ORDERS.TIP' | translate }}</span>
              <div class="tip-preset-buttons">
                <button
                  type="button"
                  class="btn btn-sm"
                  [class.btn-primary]="paymentTipPercent === 0"
                  [class.btn-secondary]="paymentTipPercent !== 0"
                  (click)="paymentTipPercent = 0"
                >
                  {{ 'ORDERS.TIP_NONE' | translate }}
                </button>
                @for (p of tipPresetsForPayment(); track p) {
                  <button
                    type="button"
                    class="btn btn-sm"
                    [class.btn-primary]="paymentTipPercent === p"
                    [class.btn-secondary]="paymentTipPercent !== p"
                    (click)="paymentTipPercent = p"
                  >
                    {{ p }}%
                  </button>
                }
              </div>
              @if (paymentTipPercent > 0) {
                <p class="modal-hint payment-tip-preview">
                  {{ 'ORDERS.TIP_AMOUNT' | translate }}: {{ formatPrice(paymentTipPreviewCents(workingOrder())) }}
                  — {{ 'ORDERS.AMOUNT_DUE' | translate }}: {{ formatPrice(paymentGrandTotalCents(workingOrder())) }}
                </p>
              }
            </div>
          }
          @if (finishMode) {
            <p class="modal-hint">{{ 'ORDERS.FINISH_ORDER_HELP' | translate }}</p>
          } @else {
            <p class="modal-hint">{{ 'ORDERS.PAY_NOW_HELP' | translate }}</p>
          }
          @if (workingOrder(); as payOrder) {
            <div class="split-pay-summary" data-testid="split-pay-summary">
              <p class="modal-hint">
                {{ 'ORDERS.AMOUNT_DUE' | translate }}: {{ formatPrice(paymentAmountDueCents(payOrder)) }}
                @if ((payOrder.amount_paid_cents || 0) > 0) {
                  — {{ 'ORDERS.AMOUNT_PAID' | translate }}: {{ formatPrice(payOrder.amount_paid_cents || 0) }}
                  — {{ 'ORDERS.AMOUNT_REMAINING' | translate }}: {{ formatPrice(paymentAmountRemainingCents(payOrder)) }}
                }
              </p>
              @if (payOrder.payments && payOrder.payments.length > 0) {
                <ul class="split-pay-list" data-testid="split-pay-list">
                  @for (p of payOrder.payments; track p.id) {
                    <li>
                      {{ formatPrice(p.amount_cents) }} · {{ p.payment_method }}
                      @if (p.payer_label) {
                        ({{ p.payer_label }})
                      }
                      @if (payOrder.paid_at && fiscalInvoicingEnabled()) {
                        <button
                          type="button"
                          class="btn btn-sm btn-secondary"
                          style="margin-left: 0.5rem"
                          [attr.data-testid]="'issue-payer-factura-' + p.id"
                          (click)="issuePayerFactura(payOrder, p.id)"
                          [disabled]="processingPayment()"
                        >
                          {{ 'ORDERS.ISSUE_PAYER_FACTURA' | translate }}
                        </button>
                      }
                    </li>
                  }
                </ul>
              }
              @if (!finishMode && paymentAmountRemainingCents(payOrder) > 0) {
                @if (guestSessionGroups(payOrder).length > 0) {
                  <div class="form-group" data-testid="split-by-guest-session">
                    <label>{{ 'ORDERS.SPLIT_BY_GUEST_SESSION' | translate }}</label>
                    <p class="modal-hint">{{ 'ORDERS.SPLIT_BY_GUEST_SESSION_HINT' | translate }}</p>
                    <ul class="split-line-list">
                      @for (g of guestSessionGroups(payOrder); track guestSessionTrack(g)) {
                        <li class="split-line-row" style="justify-content: space-between; gap: 0.5rem">
                          <span>
                            {{ guestSessionLabel(g) }}
                            — {{ formatPrice(g.amount_cents) }}
                            ({{ g.item_count }})
                          </span>
                          <button
                            type="button"
                            class="btn btn-sm btn-secondary"
                            [attr.data-testid]="'pay-guest-session-' + guestSessionTrack(g)"
                            (click)="confirmGuestSessionPayment(g)"
                            [disabled]="processingPayment()"
                          >
                            {{ 'ORDERS.PAY_GUEST_SESSION' | translate }}
                          </button>
                        </li>
                      }
                    </ul>
                  </div>
                }
                <div class="form-group" data-testid="split-by-line">
                  <label>{{ 'ORDERS.SPLIT_BY_LINE' | translate }}</label>
                  <p class="modal-hint">{{ 'ORDERS.SPLIT_BY_LINE_HINT' | translate }}</p>
                  <ul class="split-line-list">
                    @for (item of payableSplitLines(payOrder); track item.id) {
                      <li>
                        <label class="split-line-row">
                          <input
                            type="checkbox"
                            [checked]="isSplitLineSelected(item.id)"
                            (change)="toggleSplitLine(item.id)"
                            [attr.data-testid]="'split-line-' + item.id"
                          />
                          <span>
                            {{ item.quantity }}× {{ item.product_name }}
                            — {{ formatPrice((item.price_cents || 0) * (item.quantity || 0)) }}
                          </span>
                        </label>
                      </li>
                    }
                  </ul>
                  @if (selectedSplitLineTotalCents(payOrder) > 0) {
                    <p class="modal-hint" data-testid="split-line-total">
                      {{ 'ORDERS.SPLIT_LINE_TOTAL' | translate }}:
                      {{ formatPrice(selectedSplitLineTotalCents(payOrder)) }}
                    </p>
                  }
                </div>
                <div class="form-group">
                  <label for="partial-pay-amount">{{ 'ORDERS.PARTIAL_PAYMENT_AMOUNT' | translate }}</label>
                  <input
                    id="partial-pay-amount"
                    type="text"
                    inputmode="decimal"
                    class="form-control"
                    [(ngModel)]="partialPaymentAmountInput"
                    name="partialPaymentAmount"
                    data-testid="partial-pay-amount"
                    [disabled]="selectedSplitLineIds.size > 0"
                  />
                </div>
                <div class="form-group">
                  <label for="partial-pay-label">{{ 'ORDERS.PAYER_LABEL' | translate }}</label>
                  <input
                    id="partial-pay-label"
                    type="text"
                    class="form-control"
                    [(ngModel)]="partialPaymentPayerLabel"
                    name="partialPaymentPayerLabel"
                    data-testid="partial-pay-label"
                    [placeholder]="'ORDERS.PAYER_LABEL_HINT' | translate"
                  />
                </div>
                <button
                  type="button"
                  class="btn btn-secondary"
                  data-testid="record-partial-payment"
                  (click)="confirmPartialPayment()"
                  [disabled]="processingPayment()"
                >
                  {{ 'ORDERS.RECORD_PARTIAL_PAYMENT' | translate }}
                </button>
              }
            </div>
          }
          <div class="form-group">
            <label for="payment-method">{{ 'ORDERS.PAYMENT_METHOD' | translate }}</label>
            <select id="payment-method" [(ngModel)]="paymentMethod" class="form-select" name="paymentMethod">
              <option value="cash">{{ 'ORDERS.CASH' | translate }}</option>
              <option value="terminal">{{ 'ORDERS.CARD_TERMINAL' | translate }}</option>
              <option value="stripe">{{ 'ORDERS.STRIPE_ONLINE' | translate }}</option>
              <option value="other">{{ 'ORDERS.OTHER' | translate }}</option>
            </select>
          </div>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-secondary" (click)="requestClose()">
            {{ 'ORDERS.CANCEL' | translate }}
          </button>
          <button
            type="button"
            class="btn btn-primary"
            (click)="confirmMarkAsPaid()"
            [disabled]="processingPayment()"
            data-testid="payment-modal-confirm"
          >
            @if (processingPayment()) {
              {{ 'ORDERS.PROCESSING' | translate }}
            } @else if (finishMode) {
              {{ 'ORDERS.FINISH_ORDER_CONFIRM' | translate }}
            } @else {
              {{ 'ORDERS.MARK_AS_PAID' | translate }}
            }
          </button>
        </div>
      </div>
    </div>
  `,
  styles: [
    `
      .modal-overlay {
        position: fixed;
        inset: 0;
        background: rgba(0, 0, 0, 0.45);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1200;
        padding: var(--space-3, 0.75rem);
      }
      .modal {
        background: var(--color-surface, #fff);
        border-radius: var(--radius-lg, 0.75rem);
        width: 90%;
        max-width: 400px;
        overflow: hidden;
        box-shadow: var(--shadow-lg, 0 12px 40px rgba(0, 0, 0, 0.2));
      }
      .modal-payment {
        max-width: min(560px, 96vw);
        width: min(560px, 96vw);
        max-height: min(92vh, 920px);
        display: flex;
        flex-direction: column;
      }
      .modal-payment .modal-header,
      .modal-payment .modal-actions {
        flex: 0 0 auto;
      }
      .modal-payment .modal-body {
        flex: 1 1 auto;
        min-height: 0;
        overflow-y: auto;
        -webkit-overflow-scrolling: touch;
        overscroll-behavior: contain;
        touch-action: pan-y;
      }
      .modal-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: var(--space-4, 1rem);
        border-bottom: 1px solid var(--color-border, #e5e5e5);
      }
      .modal-header h3 {
        margin: 0;
        font-size: 1.125rem;
        font-weight: 600;
        color: var(--color-text, #111);
      }
      .icon-btn {
        background: none;
        border: none;
        color: var(--color-text-muted, #666);
        cursor: pointer;
        padding: var(--space-2, 0.5rem);
        display: flex;
        align-items: center;
      }
      .icon-btn:hover {
        color: var(--color-text, #111);
      }
      .modal-body {
        padding: var(--space-4, 1rem);
      }
      .modal-body p {
        margin: 0 0 var(--space-4, 1rem);
        color: var(--color-text, #111);
        font-weight: 500;
      }
      .modal-body p.modal-hint {
        margin-top: calc(-1 * var(--space-3, 0.75rem));
        font-weight: 400;
        font-size: 0.875rem;
        color: var(--color-text-muted, #666);
      }
      .payment-amount-line {
        margin-bottom: var(--space-3, 0.75rem);
      }
      .payment-tip-group .form-label-text {
        display: block;
        font-size: 0.875rem;
        font-weight: 600;
        margin-bottom: var(--space-2, 0.5rem);
      }
      .tip-preset-buttons {
        display: flex;
        flex-wrap: wrap;
        gap: var(--space-2, 0.5rem);
        margin-bottom: var(--space-2, 0.5rem);
      }
      .tip-preset-buttons .btn-sm {
        padding: var(--space-2, 0.5rem) var(--space-3, 0.75rem);
        font-size: 0.8125rem;
      }
      .payment-tip-preview {
        margin-top: var(--space-2, 0.5rem);
        margin-bottom: 0;
      }
      .form-group {
        margin-bottom: var(--space-3, 0.75rem);
      }
      .form-control,
      .form-select {
        width: 100%;
        box-sizing: border-box;
        padding: 0.5rem 0.65rem;
        border: 1px solid var(--color-border, #ccc);
        border-radius: var(--radius-sm, 0.35rem);
        background: var(--color-bg, #fff);
        color: var(--color-text, #111);
      }
      .modal-actions {
        display: flex;
        justify-content: flex-end;
        gap: var(--space-2, 0.5rem);
        padding: var(--space-4, 1rem);
        border-top: 1px solid var(--color-border, #e5e5e5);
      }
      .split-pay-summary {
        margin: var(--space-3, 0.75rem) 0;
        padding: var(--space-3, 0.75rem) 0;
        border-top: 1px solid var(--color-border, #e5e5e5);
      }
      .split-pay-list {
        margin: 0.5rem 0 0.75rem;
        padding-left: 1.25rem;
        font-size: 0.875rem;
        color: var(--color-text-muted, #666);
      }
      .split-line-list {
        list-style: none;
        margin: 0.35rem 0 0.5rem;
        padding: 0;
        max-height: 10rem;
        overflow: auto;
      }
      .split-line-row {
        display: flex;
        align-items: flex-start;
        gap: 0.5rem;
        margin-bottom: 0.35rem;
        cursor: pointer;
        font-size: 0.875rem;
      }
      .split-pay-summary .btn {
        margin-bottom: var(--space-3, 0.75rem);
      }
    `,
  ],
})
export class OrderPaymentModalComponent implements OnChanges {
  private api = inject(ApiService);
  private translate = inject(TranslateService);
  private permissions = inject(PermissionService);

  @Input({ required: true }) order!: Order;
  @Input() finishMode = false;
  @Input() currency = '€';
  @Input() currencyCode: string | null = null;
  /** Optional; when omitted the modal loads tenant settings once. */
  @Input() tenantSettings: TenantSettings | null = null;

  @Output() closed = new EventEmitter<void>();
  /** Full settle (mark paid / finish) succeeded. */
  @Output() settled = new EventEmitter<void>();
  /** Partial payment or loyalty redeem updated the working order. */
  @Output() orderPatched = new EventEmitter<Order>();
  @Output() toast = new EventEmitter<OrderPaymentToast>();

  workingOrder = signal<Order>({} as Order);
  processingPayment = signal(false);
  loyaltyRedeeming = signal(false);
  loyaltyRedeemError = signal('');
  private settings = signal<TenantSettings | null>(null);

  paymentMethod = 'cash';
  paymentTipPercent = 0;
  loyaltyRedeemToken = '';
  paymentAmountPaidInput = '';
  paymentTipAmountInput = '';
  partialPaymentAmountInput = '';
  partialPaymentPayerLabel = '';
  selectedSplitLineIds = new Set<number>();

  canRedeemLoyalty = computed(() =>
    this.permissions.hasPermission(this.api.getCurrentUser(), 'loyalty:redeem'),
  );

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['order'] && this.order) {
      const prev = changes['order'].previousValue as Order | undefined;
      const idChanged = !prev || prev.id !== this.order.id;
      this.workingOrder.set(this.order);
      // Reset only when opening a different order; keep form on partial-pay patches.
      if (idChanged || changes['order'].firstChange) {
        this.resetFormFields();
      }
    }
    if (changes['tenantSettings']) {
      this.settings.set(this.tenantSettings);
    }
    if (changes['order'] && changes['order'].firstChange && !this.tenantSettings) {
      this.api.getTenantSettings().subscribe({
        next: (s) => this.settings.set(s),
        error: () => this.settings.set(null),
      });
    }
  }

  private resetFormFields(): void {
    this.paymentMethod = 'cash';
    this.paymentTipPercent = 0;
    this.paymentAmountPaidInput = '';
    this.paymentTipAmountInput = '';
    this.partialPaymentAmountInput = '';
    this.partialPaymentPayerLabel = '';
    this.selectedSplitLineIds = new Set();
    this.loyaltyRedeemToken = '';
    this.loyaltyRedeemError.set('');
    this.processingPayment.set(false);
  }

  requestClose(): void {
    this.closed.emit();
  }

  formatPrice(priceCents: number): string {
    const locale = intlLocaleFromTranslate(this.translate);
    if (this.currencyCode) {
      return new Intl.NumberFormat(locale, {
        style: 'currency',
        currency: this.currencyCode,
        currencyDisplay: 'symbol',
      }).format(priceCents / 100);
    }
    return `${this.currency}${(priceCents / 100).toFixed(2)}`;
  }

  fiscalInvoicingEnabled(): boolean {
    const m = (this.tenantSettings ?? this.settings())?.fiscal_mode;
    return m === 'test' || m === 'live';
  }

  tipEntryModeOverpayment(): boolean {
    return (this.tenantSettings ?? this.settings())?.tip_entry_mode === 'overpayment';
  }

  orderPaymentSubtotal(order: Order): number {
    if (order.subtotal_cents != null && order.subtotal_cents >= 0) {
      return order.subtotal_cents;
    }
    const items = (order.items || []).filter((i) => !i.removed_by_customer && i.status !== 'cancelled');
    return items.reduce((s, i) => s + (i.price_cents || 0) * (i.quantity || 0), 0);
  }

  paymentTipAmountDisplayCents(): number {
    return this.parseMoneyMajorToCents(this.paymentTipAmountInput);
  }

  private parseMoneyMajorToCents(s: string): number {
    const t = (s || '').replace(',', '.').trim();
    if (!t) return 0;
    const n = parseFloat(t);
    if (Number.isNaN(n) || n < 0) return 0;
    return Math.round(n * 100);
  }

  onPaymentAmountPaidChange(): void {
    const order = this.workingOrder();
    if (!order) return;
    const sub = this.orderPaymentSubtotal(order);
    const paid = this.parseMoneyMajorToCents(this.paymentAmountPaidInput);
    const tip = Math.max(0, paid - sub);
    this.paymentTipAmountInput = (tip / 100).toFixed(2);
  }

  tipPresetsForPayment(): number[] {
    const s = this.tenantSettings ?? this.settings();
    const raw = s?.tip_preset_percents;
    if (raw == null) {
      return [5, 10, 15, 20];
    }
    if (raw.length === 0) {
      return [];
    }
    const seen = new Set<number>();
    const out: number[] = [];
    for (const p of raw) {
      const v = Math.floor(Number(p));
      if (v > 0 && v <= 100 && !seen.has(v)) {
        seen.add(v);
        out.push(v);
      }
      if (out.length >= 4) {
        break;
      }
    }
    return out;
  }

  paymentTipPreviewCents(order: Order | null | undefined): number {
    if (!order) return 0;
    const sub = this.orderPaymentSubtotal(order);
    const p = this.paymentTipPercent;
    if (!p || sub <= 0) return 0;
    return Math.floor((sub * p + 50) / 100);
  }

  paymentGrandTotalCents(order: Order | null | undefined): number {
    if (!order) return 0;
    const discount = Math.max(0, order.loyalty_discount_cents || 0);
    return Math.max(0, this.orderPaymentSubtotal(order) - discount) + this.paymentTipPreviewCents(order);
  }

  paymentOverpaymentGrandTotalCents(): number {
    const order = this.workingOrder();
    if (!order) return 0;
    const discount = Math.max(0, order.loyalty_discount_cents || 0);
    return (
      Math.max(0, this.orderPaymentSubtotal(order) - discount) +
      this.parseMoneyMajorToCents(this.paymentTipAmountInput)
    );
  }

  paymentAmountDueCents(order: Order): number {
    if (order.amount_due_cents != null && order.amount_due_cents >= 0) {
      return order.amount_due_cents;
    }
    return this.paymentGrandTotalCents(order);
  }

  paymentAmountRemainingCents(order: Order): number {
    if (order.amount_remaining_cents != null && order.amount_remaining_cents >= 0) {
      return order.amount_remaining_cents;
    }
    const paid = order.amount_paid_cents || 0;
    return Math.max(0, this.paymentAmountDueCents(order) - paid);
  }

  payableSplitLines(order: Order): OrderItem[] {
    const allocated = new Set<number>();
    for (const p of order.payments || []) {
      for (const id of p.order_item_ids || []) {
        allocated.add(id);
      }
    }
    return (order.items || []).filter(
      (i) =>
        i.id != null && !i.removed_by_customer && i.status !== 'cancelled' && !allocated.has(i.id),
    );
  }

  guestSessionGroups(order: Order): OrderGuestSessionGroup[] {
    return (order.guest_sessions || []).filter((g) => (g.amount_cents || 0) > 0 && (g.item_count || 0) > 0);
  }

  guestSessionTrack(g: OrderGuestSessionGroup): string {
    return g.guest_session_id || '__none__';
  }

  guestSessionLabel(g: OrderGuestSessionGroup): string {
    if (!g.guest_session_id) {
      return this.translate.instant('ORDERS.GUEST_SESSION_UNKNOWN');
    }
    return this.translate.instant('ORDERS.GUEST_SESSION_LABEL', {
      shortId: g.guest_session_id.slice(0, 8),
    });
  }

  isSplitLineSelected(itemId: number | undefined | null): boolean {
    return itemId != null && this.selectedSplitLineIds.has(itemId);
  }

  toggleSplitLine(itemId: number | undefined | null): void {
    if (itemId == null) return;
    if (this.selectedSplitLineIds.has(itemId)) {
      this.selectedSplitLineIds.delete(itemId);
    } else {
      this.selectedSplitLineIds.add(itemId);
    }
    this.selectedSplitLineIds = new Set(this.selectedSplitLineIds);
    if (this.selectedSplitLineIds.size > 0) {
      this.partialPaymentAmountInput = '';
    }
  }

  selectedSplitLineTotalCents(order: Order): number {
    const selected = this.selectedSplitLineIds;
    if (selected.size === 0) return 0;
    return this.payableSplitLines(order)
      .filter((i) => i.id != null && selected.has(i.id))
      .reduce((s, i) => s + (i.price_cents || 0) * (i.quantity || 0), 0);
  }

  private emitToast(message: string, type: 'success' | 'error'): void {
    this.toast.emit({ message, type });
  }

  confirmGuestSessionPayment(g: OrderGuestSessionGroup): void {
    const order = this.workingOrder();
    if (!order || !this.paymentMethod) return;
    const sid = g.guest_session_id || '__none__';
    this.processingPayment.set(true);
    this.api
      .recordOrderPayment(order.id, {
        guest_session_id: sid,
        payment_method: this.paymentMethod,
        payer_label: this.partialPaymentPayerLabel.trim() || null,
      })
      .subscribe({
        next: (res) => {
          this.processingPayment.set(false);
          this.partialPaymentPayerLabel = '';
          this.selectedSplitLineIds = new Set();
          if (res.status === 'paid' || res.paid_at) {
            this.emitToast(this.translate.instant('COMMON.SUCCESS'), 'success');
            this.settled.emit();
            this.closed.emit();
            return;
          }
          const updated: Order = {
            ...order,
            amount_due_cents: res.amount_due_cents,
            amount_paid_cents: res.amount_paid_cents,
            amount_remaining_cents: res.amount_remaining_cents,
            payments: res.payments,
            guest_sessions: res.guest_sessions,
          };
          this.workingOrder.set(updated);
          this.orderPatched.emit(updated);
          this.emitToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_RECORDED'), 'success');
        },
        error: (err) => {
          this.processingPayment.set(false);
          const detail = err?.error?.detail || this.translate.instant('ORDERS.FAILED_TO_MARK_PAID');
          this.emitToast(
            typeof detail === 'string' ? detail : this.translate.instant('ORDERS.FAILED_TO_MARK_PAID'),
            'error',
          );
        },
      });
  }

  issuePayerFactura(order: Order, paymentId: number): void {
    if (!order?.id || !paymentId || !this.fiscalInvoicingEnabled()) return;
    this.processingPayment.set(true);
    this.api.issuePaymentFiscalInvoice(order.id, paymentId).subscribe({
      next: (fi) => {
        this.processingPayment.set(false);
        this.emitToast(
          `${this.translate.instant('ORDERS.PAYER_FACTURA_ISSUED')} ${fi.full_number}`,
          'success',
        );
      },
      error: (err) => {
        this.processingPayment.set(false);
        const detail = err?.error?.detail || this.translate.instant('ORDERS.FAILED_TO_MARK_PAID');
        this.emitToast(typeof detail === 'string' ? detail : 'Factura error', 'error');
      },
    });
  }

  confirmPartialPayment(): void {
    const order = this.workingOrder();
    if (!order || !this.paymentMethod) return;
    const lineIds = Array.from(this.selectedSplitLineIds);
    const remaining = this.paymentAmountRemainingCents(order);
    let body: {
      amount_cents?: number;
      payment_method: string;
      payer_label?: string | null;
      order_item_ids?: number[];
    };
    if (lineIds.length > 0) {
      const lineTotal = this.selectedSplitLineTotalCents(order);
      if (lineTotal < 1) {
        this.emitToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_AMOUNT_REQUIRED'), 'error');
        return;
      }
      if (lineTotal > remaining) {
        this.emitToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_EXCEEDS'), 'error');
        return;
      }
      body = {
        order_item_ids: lineIds,
        payment_method: this.paymentMethod,
        payer_label: this.partialPaymentPayerLabel.trim() || null,
      };
    } else {
      const cents = this.parseMoneyMajorToCents(this.partialPaymentAmountInput);
      if (cents < 1) {
        this.emitToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_AMOUNT_REQUIRED'), 'error');
        return;
      }
      if (cents > remaining) {
        this.emitToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_EXCEEDS'), 'error');
        return;
      }
      body = {
        amount_cents: cents,
        payment_method: this.paymentMethod,
        payer_label: this.partialPaymentPayerLabel.trim() || null,
      };
    }
    this.processingPayment.set(true);
    this.api.recordOrderPayment(order.id, body).subscribe({
      next: (res) => {
        this.processingPayment.set(false);
        this.partialPaymentAmountInput = '';
        this.partialPaymentPayerLabel = '';
        this.selectedSplitLineIds = new Set();
        if (res.status === 'paid' || res.paid_at) {
          this.emitToast(this.translate.instant('COMMON.SUCCESS'), 'success');
          this.settled.emit();
          this.closed.emit();
          return;
        }
        const updated: Order = {
          ...order,
          amount_due_cents: res.amount_due_cents,
          amount_paid_cents: res.amount_paid_cents,
          amount_remaining_cents: res.amount_remaining_cents,
          payments: res.payments,
          guest_sessions: res.guest_sessions,
        };
        this.workingOrder.set(updated);
        this.orderPatched.emit(updated);
        this.emitToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_RECORDED'), 'success');
      },
      error: (err) => {
        this.processingPayment.set(false);
        const detail = err?.error?.detail || this.translate.instant('ORDERS.FAILED_TO_MARK_PAID');
        this.emitToast(
          typeof detail === 'string' ? detail : this.translate.instant('ORDERS.FAILED_TO_MARK_PAID'),
          'error',
        );
      },
    });
  }

  redeemLoyaltyForPaymentOrder(): void {
    const order = this.workingOrder();
    const token = this.loyaltyRedeemToken.trim();
    if (!order || !token || this.loyaltyRedeeming()) return;
    this.loyaltyRedeeming.set(true);
    this.loyaltyRedeemError.set('');
    this.api.redeemLoyaltyOnOrder(order.id, { member_token: token }).subscribe({
      next: (res) => {
        this.loyaltyRedeeming.set(false);
        const updated: Order = {
          ...order,
          loyalty_discount_cents: res.discount_cents,
          loyalty_units_redeemed: res.units_redeemed,
          loyalty_membership_id: res.membership_id,
          total_cents:
            Math.max(0, this.orderPaymentSubtotal(order) - (res.discount_cents || 0)) +
            (order.tip_amount_cents || 0),
        };
        this.loyaltyRedeemToken = '';
        this.workingOrder.set(updated);
        this.orderPatched.emit(updated);
      },
      error: (err) => {
        this.loyaltyRedeeming.set(false);
        this.loyaltyRedeemError.set(err?.error?.detail || 'Redeem failed');
      },
    });
  }

  confirmMarkAsPaid(): void {
    const order = this.workingOrder();
    if (!order || !this.paymentMethod) return;

    if (this.tipEntryModeOverpayment()) {
      const sub = this.orderPaymentSubtotal(order);
      const paid = this.parseMoneyMajorToCents(this.paymentAmountPaidInput);
      const tip = this.parseMoneyMajorToCents(this.paymentTipAmountInput);
      if (paid < sub + tip) {
        this.emitToast(
          this.translate.instant('ORDERS.OVERPAYMENT_VALIDATE') ||
            'Amount charged must cover subtotal and tip',
          'error',
        );
        return;
      }
      this.processingPayment.set(true);
      const opts = {
        tipEntryMode: 'overpayment' as const,
        tipAmountCents: tip,
        amountPaidCents: paid > 0 ? paid : undefined,
      };
      const req = this.finishMode
        ? this.api.finishOrder(order.id, this.paymentMethod, opts)
        : this.api.markOrderPaid(order.id, this.paymentMethod, opts);
      req.subscribe({
        next: () => {
          this.processingPayment.set(false);
          this.emitToast(this.translate.instant('COMMON.SUCCESS'), 'success');
          this.settled.emit();
          this.closed.emit();
        },
        error: () => {
          this.processingPayment.set(false);
          this.emitToast(
            this.translate.instant(
              this.finishMode ? 'ORDERS.FAILED_TO_FINISH' : 'ORDERS.FAILED_TO_MARK_PAID',
            ),
            'error',
          );
        },
      });
      return;
    }

    this.processingPayment.set(true);
    const tip =
      this.paymentTipPercent > 0 && this.tipPresetsForPayment().includes(this.paymentTipPercent)
        ? this.paymentTipPercent
        : null;
    const presetOpts = { tipEntryMode: 'preset' as const, tipPercent: tip };
    const req = this.finishMode
      ? this.api.finishOrder(order.id, this.paymentMethod, presetOpts)
      : this.api.markOrderPaid(order.id, this.paymentMethod, presetOpts);
    req.subscribe({
      next: () => {
        this.processingPayment.set(false);
        this.emitToast(this.translate.instant('COMMON.SUCCESS'), 'success');
        this.settled.emit();
        this.closed.emit();
      },
      error: () => {
        this.processingPayment.set(false);
        this.emitToast(
          this.translate.instant(
            this.finishMode ? 'ORDERS.FAILED_TO_FINISH' : 'ORDERS.FAILED_TO_MARK_PAID',
          ),
          'error',
        );
      },
    });
  }
}
