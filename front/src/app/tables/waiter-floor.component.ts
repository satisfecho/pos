import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  HostListener,
  OnDestroy,
  OnInit,
  ViewChild,
  computed,
  inject,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import {
  ApiService,
  BillingCustomer,
  CanvasTable,
  FiscalInvoicePublic,
  Floor,
  Order,
  OrderItem,
  Reservation,
  TableOperationalStatus,
  TablePaymentStatus,
  WaitingListEntry,
  TenantSettings,
  User,
} from '../services/api.service';
import { OrderInvoicePrintService } from '../services/order-invoice-print.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';
import { StaffToastService } from '../services/staff-toast.service';
import { contactEmailValid, contactPhoneValid } from '../shared/contact-validators';
import { PermissionService } from '../services/permission.service';
import {
  WaiterFloorThemeId,
  WaiterFloorViewPreferenceService,
  WaiterFloorViewState,
} from '../services/waiter-floor-view-preference.service';
import { SidebarComponent } from '../shared/sidebar.component';
import { StaffPosPageHeaderComponent } from '../shared/staff-pos-page-header.component';
import { FLOOR_CANVAS_HEIGHT, FLOOR_CANVAS_WIDTH, tableCenter } from './table-floor-layout.util';
import {
  FloorDecoration,
  decorationTransform,
  normalizeFloorDecorations,
} from './floor-decorations.util';
import { formatElapsedActiveDuration } from './table-active-duration.util';
import { WaiterFloorServiceRunComponent } from './waiter-floor-service-run.component';
import { OrderPaymentModalComponent } from '../orders/order-payment-modal.component';

/** Upcoming booked window on Waiter floor (#521). */
const RESERVATION_WINDOW_HOURS = 4;
const RESERVATION_LATE_MINUTES = 60;
const RESERVATION_DUE_MINUTES = 15;

/** Debounce pan/zoom writes so drag/wheel do not thrash localStorage (#530). */
const VIEW_PREF_DEBOUNCE_MS = 300;

type ReservationUrgency = 'late' | 'due' | 'soon';
type CapacityLevel = 'ok' | 'tight' | 'overbooked';

interface UpcomingReservationRow {
  reservation: Reservation;
  startMs: number;
  urgency: ReservationUrgency;
}

/** One-line empty / free-table + overbook cue under Reservations title (#550). */
interface ReservationsCue {
  state: 'loading' | 'empty' | 'summary';
  freeCount: number;
  freeNames: string;
  parties: number;
  guests: number;
  freeSeats: number;
  level: CapacityLevel | null;
}

const FREE_TABLE_NAME_PREVIEW = 4;

type StripCueKind = 'ready' | 'held' | 'open_check' | 'payment';

interface StripCue {
  id: string;
  kind: StripCueKind;
  tableId: number | null;
  /** Table name, or "—" when the cue has no table. */
  tableName: string;
  orderId: number | null;
  title: string;
  /** Compact age label (e.g. "5m", "1h 2m"); "—" when unknown. */
  waitingLabel: string;
  /** Optional secondary meta (station, open line count). */
  meta: string;
}

/** Same roles as `orderAccessGuard` — staff who may use /staff/orders */
const STAFF_ORDERS_ROLES = new Set([
  'owner',
  'admin',
  'kitchen',
  'bartender',
  'waiter',
  'receptionist',
]);

const WAITER_COLORS = [
  '#ef4444',
  '#f97316',
  '#eab308',
  '#22c55e',
  '#06b6d4',
  '#3b82f6',
  '#8b5cf6',
  '#ec4899',
];

/** Table names treated as counter / takeaway pickup (match backend TAKE_AWAY_TABLE_NAMES). */
const TAKE_AWAY_TABLE_NAMES = new Set(['take away', 'home ordering', 'takeaway', 'take-away']);

/**
 * Waiter floor hub (#520/#521/#528/#539/#547/#548/#551/#554/#531/#564): live table status, themed floor
 * canvas + overflow chrome, left canvas + right dual collapsible panels (reservations + waitlist +
 * kitchen/orders cues-only strip + Kitchen/Bar display links), table detail + New order / Free now (paid) /
 * recent history + compact edit-order / Delivered (dine-in) + Picked up (takeaway). No layout edit, shape
 * palette, QR print chrome, or KDS actions (mark ready / fire / Call pickup stay on /kitchen and /bar).
 */
@Component({
  selector: 'app-waiter-floor',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SidebarComponent,
    StaffPosPageHeaderComponent,
    RouterLink,
    TranslatePipe, TranslateDirective,
    FormsModule,
    WaiterFloorServiceRunComponent,
    OrderPaymentModalComponent,
  ],
  template: `
    <app-sidebar>
      <div class="waiter-floor" data-testid="waiter-floor-root">
        @if (recentOrderDetail(); as hist) {
          <div
            class="modal-overlay"
            data-testid="waiter-floor-recent-order-modal"
            (click)="closeRecentOrder()"
          >
            <div
              class="modal recent-order-modal"
              (click)="$event.stopPropagation()"
              role="dialog"
              aria-modal="true"
              aria-labelledby="waiter-floor-recent-order-title"
            >
              <h3 id="waiter-floor-recent-order-title">
                {{ 'WAITER_FLOOR.RECENT_ORDER_TITLE' | translate: { id: hist.id } }}
              </h3>
              <p class="recent-order-meta" data-testid="waiter-floor-recent-order-meta">
                <span>{{ formatOrderShortTime(hist.created_at) }}</span>
                <span aria-hidden="true">·</span>
                <span>{{ orderStatusLabel(hist.status) }}</span>
                <span aria-hidden="true">·</span>
                <span data-testid="waiter-floor-recent-order-total">{{ formatCents(hist.total_cents) }}</span>
              </p>
              @if (recentOrderLines(hist).length === 0) {
                <p class="hint" data-testid="waiter-floor-recent-order-empty-lines">
                  {{ 'WAITER_FLOOR.RECENT_ORDER_NO_LINES' | translate }}
                </p>
              } @else {
                <ul class="recent-order-lines" data-testid="waiter-floor-recent-order-lines">
                  @for (line of recentOrderLines(hist); track line.id ?? $index) {
                    <li>
                      <span>{{ line.quantity }}× {{ line.product_name }}</span>
                      <span>{{ formatCents((line.price_cents || 0) * (line.quantity || 1)) }}</span>
                    </li>
                  }
                </ul>
              }
              <div class="recent-order-actions">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  (click)="printRecentOrderInvoice()"
                  [disabled]="recentOrderPrinting() || hist.id == null"
                  data-testid="waiter-floor-recent-order-print"
                >
                  {{ 'ORDERS.PRINT_INVOICE' | translate }}
                </button>
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  (click)="openEmailInvoiceModal(hist)"
                  [disabled]="hist.id == null"
                  data-testid="waiter-floor-recent-order-email"
                >
                  {{ 'ORDERS.EMAIL_INVOICE' | translate }}
                </button>
                @if (canOpenStaffOrders()) {
                  <a
                    class="btn btn-secondary btn-sm"
                    [routerLink]="['/staff/orders']"
                    [queryParams]="recentOrderOrdersQuery(hist)"
                    data-testid="waiter-floor-recent-order-open-full"
                  >
                    {{ 'WAITER_FLOOR.RECENT_ORDER_OPEN_FULL' | translate }}
                  </a>
                }
                <button
                  type="button"
                  class="btn btn-ghost btn-sm"
                  (click)="closeRecentOrder()"
                  data-testid="waiter-floor-recent-order-close"
                >
                  {{ 'COMMON.CLOSE' | translate }}
                </button>
              </div>
            </div>
          </div>
        }
        @if (emailInvoiceOrder(); as emailOrder) {
          <div class="modal-overlay" data-testid="waiter-floor-email-invoice-modal" (click)="closeEmailInvoiceModal()">
            <div class="modal email-invoice-modal" (click)="$event.stopPropagation()" role="dialog" aria-modal="true">
              <h3>{{ 'ORDERS.EMAIL_INVOICE' | translate }}</h3>
              <p class="email-invoice-meta">
                {{ 'ORDERS.ORDER_ID' | translate }}{{ emailOrder.id }} · {{ formatCents(emailOrder.total_cents) }}
              </p>
              <label for="waiter-email-invoice-search">{{ 'CUSTOMERS.SEARCH_PLACEHOLDER' | translate }}</label>
              <input
                id="waiter-email-invoice-search"
                type="search"
                class="form-input"
                [(ngModel)]="emailInvoiceSearch"
                name="waiterEmailInvoiceSearch"
                autocomplete="off"
                data-testid="waiter-floor-email-invoice-search"
                (ngModelChange)="onEmailInvoiceSearchChange($event)"
                [placeholder]="'CUSTOMERS.SEARCH_PLACEHOLDER' | translate"
              />
              @if (emailInvoiceSearching()) {
                <p class="hint" data-testid="waiter-floor-email-invoice-searching">
                  {{ 'WAITER_FLOOR.EMAIL_INVOICE_SEARCHING' | translate }}
                </p>
              }
              @if (emailInvoiceSearchResults().length > 0) {
                <ul class="email-invoice-results" data-testid="waiter-floor-email-invoice-results">
                  @for (c of emailInvoiceSearchResults(); track c.id) {
                    <li>
                      <button
                        type="button"
                        class="email-invoice-result"
                        (click)="selectEmailInvoiceCustomer(c)"
                        [attr.data-testid]="'waiter-floor-email-invoice-result-' + c.id"
                      >
                        <span class="email-invoice-result-name">{{ c.name }}</span>
                        @if (c.company_name) {
                          <span class="email-invoice-result-meta">{{ c.company_name }}</span>
                        }
                        @if (emailInvoiceCustomerMeta(c); as meta) {
                          <span class="email-invoice-result-meta">{{ meta }}</span>
                        }
                      </button>
                    </li>
                  }
                </ul>
              } @else if ((emailInvoiceSearch || '').trim().length >= 2 && !emailInvoiceSearching()) {
                <p class="hint" data-testid="waiter-floor-email-invoice-no-matches">
                  {{ 'WAITER_FLOOR.EMAIL_INVOICE_NO_MATCHES' | translate }}
                </p>
              }
              @if (emailInvoiceSelectedCustomer(); as selCust) {
                <div class="email-invoice-selected" data-testid="waiter-floor-email-invoice-selected">
                  <span>{{ 'WAITER_FLOOR.EMAIL_INVOICE_SELECTED' | translate: { name: selCust.name } }}</span>
                  <button
                    type="button"
                    class="btn-link"
                    (click)="clearEmailInvoiceCustomer()"
                    data-testid="waiter-floor-email-invoice-clear-customer"
                  >
                    {{ 'WAITER_FLOOR.EMAIL_INVOICE_CLEAR_CUSTOMER' | translate }}
                  </button>
                </div>
              }
              @if ((emailOrder.invoice_email || '').trim()) {
                <div class="email-invoice-chips">
                  <button
                    type="button"
                    class="email-invoice-chip"
                    (click)="applyOrderInvoiceEmailChip(emailOrder)"
                    data-testid="waiter-floor-email-invoice-chip"
                  >
                    {{ 'WAITER_FLOOR.EMAIL_INVOICE_CHIP_ORDER' | translate }}: {{ emailOrder.invoice_email }}
                  </button>
                </div>
              }
              <label for="waiter-email-invoice-to">{{ 'ORDERS.EMAIL_INVOICE_TO' | translate }}</label>
              <input
                id="waiter-email-invoice-to"
                type="email"
                class="form-input"
                [(ngModel)]="emailInvoiceTo"
                name="waiterEmailInvoiceTo"
                autocomplete="email"
                data-testid="waiter-floor-email-invoice-to"
                [placeholder]="'ORDERS.EMAIL_INVOICE_PLACEHOLDER' | translate"
              />
              @if (emailOrder.invoice_email_sent_at) {
                <p class="hint">{{ 'ORDERS.EMAIL_INVOICE_ALREADY_SENT_HINT' | translate }}</p>
              }
              <button
                type="button"
                class="btn-link email-invoice-guest-link"
                (click)="openEmailInvoiceGuestForm()"
                data-testid="waiter-floor-email-invoice-guest-open"
              >
                {{ 'WAITER_FLOOR.EMAIL_INVOICE_GUEST_ADD' | translate }}
              </button>
              <div class="modal-actions">
                <button type="button" class="btn btn-secondary btn-sm" (click)="closeEmailInvoiceModal()">
                  {{ 'COMMON.CANCEL' | translate }}
                </button>
                <button
                  type="button"
                  class="btn btn-primary btn-sm"
                  (click)="sendEmailInvoice()"
                  [disabled]="emailInvoiceSending()"
                  data-testid="waiter-floor-email-invoice-send"
                >
                  {{ emailInvoiceSending() ? ('COMMON.LOADING' | translate) : ('ORDERS.EMAIL_INVOICE' | translate) }}
                </button>
              </div>
            </div>
          </div>
        }
        @if (emailInvoiceGuestOpen()) {
          <div
            class="guest-invoice-overlay"
            data-testid="waiter-floor-email-invoice-guest-form"
            role="dialog"
            aria-modal="true"
            [attr.aria-label]="'WAITER_FLOOR.EMAIL_INVOICE_GUEST_TITLE' | translate"
          >
            <header class="guest-invoice-header">
              @if (emailInvoiceGuestLogoUrl(); as logoUrl) {
                <img [src]="logoUrl" alt="" class="guest-invoice-logo" />
              }
              <div class="guest-invoice-brand">
                <p class="guest-invoice-tenant">{{ emailInvoiceGuestTenantName() }}</p>
                <h2>{{ 'WAITER_FLOOR.EMAIL_INVOICE_GUEST_TITLE' | translate }}</h2>
                <p class="guest-invoice-hint">{{ 'WAITER_FLOOR.EMAIL_INVOICE_GUEST_HINT' | translate }}</p>
              </div>
              <button
                type="button"
                class="btn btn-secondary btn-sm guest-invoice-close"
                (click)="closeEmailInvoiceGuestForm()"
                data-testid="waiter-floor-email-invoice-guest-cancel"
                [attr.aria-label]="'COMMON.CANCEL' | translate"
              >
                {{ 'COMMON.CANCEL' | translate }}
              </button>
            </header>
            <form class="guest-invoice-form" (ngSubmit)="submitEmailInvoiceGuestForm()">
              <label for="waiter-guest-name">{{ 'CUSTOMERS.NAME' | translate }}</label>
              <input
                id="waiter-guest-name"
                type="text"
                class="form-input guest-invoice-input"
                [(ngModel)]="guestFormName"
                name="waiterGuestName"
                required
                autocomplete="name"
                data-testid="waiter-floor-email-invoice-guest-name"
              />
              <label for="waiter-guest-email">{{ 'CUSTOMERS.EMAIL' | translate }}</label>
              <input
                id="waiter-guest-email"
                type="email"
                class="form-input guest-invoice-input"
                [(ngModel)]="guestFormEmail"
                name="waiterGuestEmail"
                required
                autocomplete="email"
                data-testid="waiter-floor-email-invoice-guest-email"
              />
              <label for="waiter-guest-phone">{{ 'CUSTOMERS.PHONE' | translate }}</label>
              <input
                id="waiter-guest-phone"
                type="tel"
                class="form-input guest-invoice-input"
                [(ngModel)]="guestFormPhone"
                name="waiterGuestPhone"
                autocomplete="tel"
                data-testid="waiter-floor-email-invoice-guest-phone"
              />
              <label for="waiter-guest-company">{{ 'CUSTOMERS.COMPANY' | translate }}</label>
              <input
                id="waiter-guest-company"
                type="text"
                class="form-input guest-invoice-input"
                [(ngModel)]="guestFormCompany"
                name="waiterGuestCompany"
                autocomplete="organization"
                data-testid="waiter-floor-email-invoice-guest-company"
              />
              <label for="waiter-guest-tax">{{ 'CUSTOMERS.TAX_ID' | translate }}</label>
              <input
                id="waiter-guest-tax"
                type="text"
                class="form-input guest-invoice-input"
                [(ngModel)]="guestFormTaxId"
                name="waiterGuestTax"
                data-testid="waiter-floor-email-invoice-guest-tax"
              />
              <label for="waiter-guest-address">{{ 'CUSTOMERS.ADDRESS' | translate }}</label>
              <input
                id="waiter-guest-address"
                type="text"
                class="form-input guest-invoice-input"
                [(ngModel)]="guestFormAddress"
                name="waiterGuestAddress"
                autocomplete="street-address"
                data-testid="waiter-floor-email-invoice-guest-address"
              />
              @if (emailInvoiceGuestError(); as guestErr) {
                <p class="guest-invoice-error" data-testid="waiter-floor-email-invoice-guest-error">{{ guestErr }}</p>
              }
              <div class="guest-invoice-actions">
                <button
                  type="button"
                  class="btn btn-secondary"
                  (click)="closeEmailInvoiceGuestForm()"
                  [disabled]="emailInvoiceGuestSaving()"
                >
                  {{ 'COMMON.CANCEL' | translate }}
                </button>
                <button
                  type="submit"
                  class="btn btn-primary"
                  [disabled]="emailInvoiceGuestSaving()"
                  data-testid="waiter-floor-email-invoice-guest-done"
                >
                  {{
                    emailInvoiceGuestSaving()
                      ? ('COMMON.LOADING' | translate)
                      : ('WAITER_FLOOR.EMAIL_INVOICE_GUEST_DONE' | translate)
                  }}
                </button>
              </div>
            </form>
          </div>
        }
        @if (waitlistToSeat(); as seatGuest) {
          <div
            class="modal-overlay"
            data-testid="waiter-floor-wl-seat-modal"
            (click)="closeWaitlistSeatModal()"
          >
            <div
              class="modal waitlist-seat-modal"
              (click)="$event.stopPropagation()"
              role="dialog"
              aria-modal="true"
              [attr.aria-label]="'WAITER_FLOOR.WAITLIST_SEAT_TITLE' | translate"
            >
              <h3>{{ 'WAITER_FLOOR.WAITLIST_SEAT_TITLE' | translate }}</h3>
              <p class="waitlist-seat-meta" data-testid="waiter-floor-wl-seat-guest">
                {{ seatGuest.customer_name }}
                ·
                {{ 'RESERVATIONS.PARTY_SIZE' | translate }}: {{ seatGuest.party_size }}
              </p>
              <label for="waiter-wl-seat-table">{{ 'WAITER_FLOOR.WAITLIST_SEAT_TABLE' | translate }}</label>
              <select
                id="waiter-wl-seat-table"
                class="form-input"
                [(ngModel)]="waitlistSeatTableId"
                name="waiterWlSeatTable"
                data-testid="waiter-floor-wl-seat-table"
              >
                <option [ngValue]="null">{{ 'WAITER_FLOOR.WAITLIST_SEAT_TABLE_PLACEHOLDER' | translate }}</option>
                @for (t of availableTablesForWaitlistSeat(); track t.id) {
                  <option [ngValue]="t.id">
                    {{ t.name }} ({{ t.seat_count ?? 0 }} {{ 'TABLES.SEATS' | translate }})
                    @if (operationalKey(t) !== 'available') {
                      - {{ operationalLabelKey(t) | translate }}
                    }
                  </option>
                }
              </select>
              @if (availableTablesForWaitlistSeat().length === 0) {
                <p class="hint" data-testid="waiter-floor-wl-seat-no-tables">
                  {{ 'RESERVATIONS.NO_AVAILABLE_TABLES' | translate }}
                </p>
              }
              @if (waitlistSeatError()) {
                <p class="waitlist-seat-error" role="alert" data-testid="waiter-floor-wl-seat-error">
                  {{ waitlistSeatError() }}
                </p>
              }
              <div class="modal-actions">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  (click)="closeWaitlistSeatModal()"
                  [disabled]="waitlistActionId() === seatGuest.id"
                  data-testid="waiter-floor-wl-seat-cancel"
                >
                  {{ 'COMMON.CANCEL' | translate }}
                </button>
                <button
                  type="button"
                  class="btn btn-primary btn-sm"
                  (click)="confirmWaitlistSeat()"
                  [disabled]="
                    waitlistSeatTableId == null ||
                    waitlistActionId() === seatGuest.id ||
                    availableTablesForWaitlistSeat().length === 0
                  "
                  data-testid="waiter-floor-wl-seat-confirm"
                >
                  {{
                    waitlistActionId() === seatGuest.id
                      ? ('WAITER_FLOOR.SEATING' | translate)
                      : ('WAITER_FLOOR.WAITLIST_SEAT_CONFIRM' | translate)
                  }}
                </button>
              </div>
            </div>
          </div>
        }
        @if (orderToMarkPaid(); as payOrder) {
          <app-order-payment-modal
            [order]="payOrder"
            [finishMode]="paymentModalFinishMode()"
            [currency]="currencySymbol()"
            [currencyCode]="currencyCode()"
            [tenantSettings]="tenantSettingsCache()"
            (closed)="closePaymentModal()"
            (settled)="onPaymentModalSettled()"
            (orderPatched)="onPaymentOrderPatched($event)"
            (toast)="showToast($event.message, $event.type)"
          />
        }
        <app-staff-pos-page-header>
            <div class="header-left">
              <h1 data-testid="waiter-floor-title">{{ 'WAITER_FLOOR.TITLE' | translate }}</h1>
              <p class="subtitle">{{ 'WAITER_FLOOR.SUBTITLE' | translate }}</p>
            </div>
            <div class="header-actions">
              <button
                type="button"
                class="btn btn-ghost btn-sm"
                (click)="refresh()"
                [disabled]="loading()"
                data-testid="waiter-floor-refresh"
              >
                {{ 'WAITER_FLOOR.REFRESH' | translate }}
              </button>
            </div>
        </app-staff-pos-page-header>

        @if (error()) {
          <div class="alert alert-error" role="alert" data-testid="waiter-floor-error">{{ error() }}</div>
        }

        <div class="floor-toolbar">
          @if (floors().length > 0) {
            <div class="floor-tabs" role="tablist" data-testid="waiter-floor-tabs">
              @for (floor of floors(); track floor.id) {
                <button
                  type="button"
                  role="tab"
                  class="floor-tab"
                  [class.active]="selectedFloorId() === floor.id"
                  [attr.aria-selected]="selectedFloorId() === floor.id"
                  (click)="selectFloor(floor.id!)"
                  [attr.data-testid]="'waiter-floor-tab-' + floor.id"
                >
                  {{ floor.name }}
                </button>
              }
            </div>
          } @else {
            <div class="floor-toolbar-spacer"></div>
          }
          <div class="chrome-overflow" data-testid="waiter-floor-chrome-overflow">
            <button
              type="button"
              class="chrome-overflow-btn"
              (click)="toggleChromeMenu($event)"
              [attr.aria-expanded]="chromeMenuOpen()"
              [attr.aria-controls]="'waiter-floor-chrome-menu'"
              [attr.aria-label]="'WAITER_FLOOR.OVERFLOW_MENU_ARIA' | translate"
              data-testid="waiter-floor-overflow"
            >
              <span aria-hidden="true">⋯</span>
            </button>
            @if (chromeMenuOpen()) {
              <div
                id="waiter-floor-chrome-menu"
                class="chrome-overflow-menu"
                role="menu"
                data-testid="waiter-floor-overflow-menu"
                (click)="$event.stopPropagation()"
              >
                <div class="chrome-menu-section" role="none">
                  <div class="chrome-menu-label">{{ 'WAITER_FLOOR.THEME_SECTION' | translate }}</div>
                  <div class="chrome-theme-list" role="listbox" [attr.aria-label]="'WAITER_FLOOR.THEME_SECTION' | translate">
                    @for (theme of floorThemeOptions; track theme.id) {
                      <button
                        type="button"
                        role="option"
                        class="chrome-theme-btn"
                        [class.active]="floorTheme() === theme.id"
                        [attr.aria-selected]="floorTheme() === theme.id"
                        (click)="setFloorTheme(theme.id)"
                        [attr.data-testid]="'waiter-floor-theme-' + theme.id"
                      >
                        {{ theme.labelKey | translate }}
                      </button>
                    }
                  </div>
                </div>
                <div class="chrome-menu-section" role="none">
                  <div class="chrome-menu-label">{{ 'WAITER_FLOOR.LEGEND_SECTION' | translate }}</div>
                  <div class="legend legend--menu" data-testid="waiter-floor-legend">
                    @for (leg of floorLegendItems; track leg.key) {
                      <span class="legend-item">
                        <span class="legend-swatch" [style.background]="leg.swatch"></span>
                        {{ leg.labelKey | translate }}
                      </span>
                    }
                    @for (leg of floorPaymentLegendItems; track leg.key) {
                      <span class="legend-item">
                        <span class="legend-swatch legend-swatch--chip" [style.background]="leg.swatch"></span>
                        {{ leg.labelKey | translate }}
                      </span>
                    }
                  </div>
                </div>
                <div class="chrome-menu-section" role="none">
                  <div class="chrome-menu-label">{{ 'WAITER_FLOOR.ZOOM_SECTION' | translate }}</div>
                  <div class="chrome-zoom-row" data-testid="waiter-floor-zoom">
                    <button
                      type="button"
                      class="zoom-btn zoom-btn--menu"
                      (click)="zoomIn()"
                      [title]="'TABLES.ZOOM_IN' | translate"
                      data-testid="waiter-floor-zoom-in"
                    >
                      +
                    </button>
                    <button
                      type="button"
                      class="zoom-btn zoom-btn--menu"
                      (click)="zoomOut()"
                      [title]="'TABLES.ZOOM_OUT' | translate"
                      data-testid="waiter-floor-zoom-out"
                    >
                      −
                    </button>
                    <button
                      type="button"
                      class="zoom-btn zoom-btn--menu"
                      (click)="resetView()"
                      [title]="'TABLES.RESET_ZOOM' | translate"
                      data-testid="waiter-floor-zoom-reset"
                    >
                      ⟳
                    </button>
                  </div>
                </div>
                <div class="chrome-menu-section" role="none">
                  <a
                    routerLink="/kitchen"
                    class="chrome-menu-link"
                    role="menuitem"
                    data-testid="waiter-floor-overflow-kitchen"
                    (click)="closeChromeMenu()"
                  >
                    {{ 'NAV.KITCHEN_DISPLAY' | translate }}
                  </a>
                  <a
                    routerLink="/bar"
                    class="chrome-menu-link"
                    role="menuitem"
                    data-testid="waiter-floor-overflow-bar"
                    (click)="closeChromeMenu()"
                  >
                    {{ 'NAV.BEVERAGES_DISPLAY' | translate }}
                  </a>
                </div>
                @if (canManageLayout()) {
                  <div class="chrome-menu-section" role="none">
                    <a
                      routerLink="/tables/canvas"
                      class="chrome-menu-link"
                      role="menuitem"
                      data-testid="waiter-floor-setup-link"
                      (click)="closeChromeMenu()"
                    >
                      {{ 'WAITER_FLOOR.OPEN_SETUP' | translate }}
                    </a>
                  </div>
                }
              </div>
            }
          </div>
        </div>

        <div class="hub-shell" data-testid="waiter-floor-hub" [class.hub-shell--table-selected]="selectedTableId() != null">
        <div class="body-row">
        <div
          class="canvas-area"
          #canvasArea
          [attr.data-theme]="floorTheme()"
          (pointerdown)="onCanvasPointerDown($event)"
          (wheel)="onCanvasWheel($event)"
          data-testid="waiter-floor-canvas"
        >
          @if (loading() && tables().length === 0) {
            <div class="empty-state">{{ 'WAITER_FLOOR.LOADING' | translate }}</div>
          } @else if (floors().length === 0) {
            <div class="empty-state" data-testid="waiter-floor-empty-floors">
              <h3>{{ 'WAITER_FLOOR.NO_FLOORS' | translate }}</h3>
              <p>{{ 'WAITER_FLOOR.NO_FLOORS_HINT' | translate }}</p>
              @if (canManageLayout()) {
                <a routerLink="/tables/canvas" class="btn btn-primary">{{ 'WAITER_FLOOR.OPEN_SETUP' | translate }}</a>
              }
            </div>
          } @else if (tablesOnCurrentFloor().length === 0 && decorationsOnCurrentFloor().length === 0) {
            <div class="empty-state" data-testid="waiter-floor-empty-tables">
              <h3>{{ 'WAITER_FLOOR.NO_TABLES' | translate }}</h3>
              <p>{{ 'WAITER_FLOOR.NO_TABLES_HINT' | translate }}</p>
            </div>
          } @else {
            <svg
              class="canvas-svg"
              [attr.viewBox]="viewBox()"
              preserveAspectRatio="xMidYMid meet"
            >
              <defs>
                <filter id="wfTableShadow" x="-30%" y="-30%" width="160%" height="160%">
                  <feDropShadow dx="1.5" dy="3" stdDeviation="3.5" flood-opacity="0.28" />
                </filter>
              </defs>
              @for (decor of decorationsOnCurrentFloor(); track decor.id) {
                <g
                  class="floor-decor"
                  pointer-events="none"
                  [attr.transform]="decorationGroupTransform(decor)"
                  [attr.data-testid]="'waiter-floor-decor-' + decor.kind"
                >
                  @if (decor.kind === 'wall') {
                    <rect
                      [attr.x]="-decor.width / 2"
                      [attr.y]="-decor.height / 2"
                      [attr.width]="decor.width"
                      [attr.height]="decor.height"
                      rx="3"
                      fill="#6b7280"
                      stroke="#374151"
                      stroke-width="1.5"
                      opacity="0.9"
                    />
                  } @else {
                    <circle [attr.r]="plantOuterRadius(decor)" fill="#166534" opacity="0.35" />
                    <circle [attr.r]="plantMidRadius(decor)" fill="#22c55e" opacity="0.85" />
                    <circle [attr.r]="plantInnerRadius(decor)" fill="#14532d" opacity="0.9" />
                  }
                </g>
              }
              @for (table of tablesOnCurrentFloor(); track table.id) {
                <g
                  class="table-group"
                  [class.table-group--highlight]="isTableHighlighted(table)"
                  [attr.transform]="tableGroupTransform(table)"
                  [attr.data-testid]="'waiter-floor-table-' + table.id"
                  [attr.data-table-id]="table.id"
                  [attr.data-op-status]="operationalKey(table)"
                  [attr.data-highlighted]="isTableHighlighted(table) ? 'true' : null"
                  [attr.data-selected]="selectedTableId() === table.id ? 'true' : null"
                  (click)="onTableTap($event, table)"
                  (keydown.enter)="onTableTap($event, table)"
                  (keydown.space)="onTableTap($event, table)"
                  tabindex="0"
                  role="button"
                  [attr.aria-label]="tableAriaLabel(table)"
                >
                  <g filter="url(#wfTableShadow)">
                    @if (table.shape === 'circle' || table.shape === 'oval') {
                      <ellipse
                        cx="0"
                        cy="0"
                        [attr.rx]="shapeWidth(table) / 2"
                        [attr.ry]="shapeHeight(table) / 2"
                        [attr.fill]="tableSurfaceFill(table)"
                        [attr.stroke]="tableSurfaceStroke(table)"
                        [attr.stroke-width]="table.table_group_id ? 3.5 : 2"
                      />
                    } @else {
                      <rect
                        [attr.x]="-shapeWidth(table) / 2"
                        [attr.y]="-shapeHeight(table) / 2"
                        [attr.width]="shapeWidth(table)"
                        [attr.height]="shapeHeight(table)"
                        rx="6"
                        [attr.fill]="tableSurfaceFill(table)"
                        [attr.stroke]="tableSurfaceStroke(table)"
                        [attr.stroke-width]="table.table_group_id ? 3.5 : 2"
                      />
                    }
                  </g>
                  <text class="table-caption" text-anchor="middle" [attr.fill]="tableCaptionFill(table)">
                    <tspan x="0" dy="-0.85em" font-size="12" font-weight="700">{{ tableCaptionName(table) }}</tspan>
                    <tspan x="0" dy="1.15em" font-size="10" font-weight="500" opacity="0.95">
                      {{ tableMetaLine(table) }}
                    </tspan>
                    @if (openDuration(table); as dur) {
                      <tspan x="0" dy="1.15em" font-size="10" font-weight="600" opacity="0.95">{{ dur }}</tspan>
                    }
                  </text>
                  @if (showPaymentChip(table)) {
                    <g [attr.transform]="'translate(0,' + shapeHeight(table) / 2 + ')'" pointer-events="none">
                      <rect
                        x="-28"
                        y="-8"
                        width="56"
                        height="16"
                        rx="8"
                        [attr.fill]="paymentChipFill(table)"
                        stroke="rgba(0,0,0,0.2)"
                        stroke-width="1"
                      />
                      <text
                        text-anchor="middle"
                        dominant-baseline="central"
                        fill="#fafafa"
                        font-size="9"
                        font-weight="600"
                      >
                        {{ paymentChipLabelKey(table) | translate }}
                      </text>
                    </g>
                  }
                  @if (getWaiterInitials(table); as initials) {
                    <g [attr.transform]="'translate(' + (shapeWidth(table) / 2 - 2) + ',' + (-shapeHeight(table) / 2 + 2) + ')'">
                      <circle r="11" [attr.fill]="getWaiterColor(table)" opacity="0.95" />
                      <text
                        text-anchor="middle"
                        dominant-baseline="central"
                        fill="#fff"
                        font-size="9"
                        font-weight="700"
                      >
                        {{ initials }}
                      </text>
                    </g>
                  }
                </g>
              }
            </svg>
          }
        </div>

        <div
          class="side-rail"
          data-testid="waiter-floor-side-rail"
          [class.side-rail--table-detail]="selectedTableId() != null"
          [class.side-rail--compact]="
            selectedTableId() == null && reservationsCollapsed() && stripCollapsed()
          "
          [attr.aria-label]="'WAITER_FLOOR.SIDE_RAIL_ARIA' | translate"
        >
        @if (selectedTable(); as sel) {
          <aside
            class="side-panel table-detail-panel"
            data-testid="waiter-floor-table-detail"
            aria-labelledby="waiter-floor-table-detail-title"
          >
            <div class="side-panel-header">
              <div>
                <h2 id="waiter-floor-table-detail-title">{{ sel.name || ('WAITER_FLOOR.TABLE_ID' | translate: { id: sel.id }) }}</h2>
                <span class="side-panel-hint">{{ 'WAITER_FLOOR.TABLE_DETAIL_HINT' | translate }}</span>
              </div>
              <button
                type="button"
                class="btn btn-ghost btn-sm"
                (click)="clearTableSelection()"
                data-testid="waiter-floor-table-detail-close"
              >
                {{ 'WAITER_FLOOR.TABLE_DETAIL_CLOSE' | translate }}
              </button>
            </div>
            <dl class="table-detail-facts" data-testid="waiter-floor-table-detail-facts">
              <div>
                <dt>{{ 'WAITER_FLOOR.TABLE_DETAIL_COVERS' | translate }}</dt>
                <dd>{{ tableCovers(sel) }}</dd>
              </div>
              <div>
                <dt>{{ 'WAITER_FLOOR.TABLE_DETAIL_STATUS' | translate }}</dt>
                <dd>{{ operationalLabelKey(sel) | translate }}</dd>
              </div>
              @if (openDuration(sel); as dur) {
                <div>
                  <dt>{{ 'WAITER_FLOOR.TABLE_DETAIL_DURATION' | translate }}</dt>
                  <dd>{{ dur }}</dd>
                </div>
              }
              @if (showPaymentChip(sel)) {
                <div>
                  <dt>{{ 'WAITER_FLOOR.TABLE_DETAIL_PAYMENT' | translate }}</dt>
                  <dd>{{ paymentChipLabelKey(sel) | translate }}</dd>
                </div>
              }
              @if (!canManageTableAssignments() && (sel.effective_waiter_name || sel.assigned_waiter_name); as waiterName) {
                <div>
                  <dt>{{ 'WAITER_FLOOR.TABLE_DETAIL_WAITER' | translate }}</dt>
                  <dd>{{ waiterName }}</dd>
                </div>
              }
            </dl>
            @if (canManageTableAssignments()) {
              <div class="table-detail-assign-waiter" data-testid="waiter-floor-assign-waiter">
                <label for="waiter-floor-assign-waiter-select">{{ 'TABLES.ASSIGNED_WAITER' | translate }}</label>
                <select
                  id="waiter-floor-assign-waiter-select"
                  class="table-detail-assign-select"
                  data-testid="waiter-floor-assign-waiter-select"
                  [disabled]="assigningWaiter()"
                  (change)="onWaiterAssign($event)"
                >
                  <option value="" [selected]="!sel.assigned_waiter_id">{{ 'TABLES.UNASSIGNED' | translate }}</option>
                  @for (w of waiters(); track w.id) {
                    <option [value]="w.id" [selected]="sel.assigned_waiter_id === w.id">
                      {{ w.full_name || w.email }}
                    </option>
                  }
                </select>
                @if (!sel.assigned_waiter_id && sel.effective_waiter_name) {
                  <div class="table-detail-assign-hint" data-testid="waiter-floor-assign-waiter-inherited">
                    {{ 'TABLES.SECTION_DEFAULT' | translate }}: {{ sel.effective_waiter_name }}
                  </div>
                }
              </div>
            }
            <app-waiter-floor-service-run [tableId]="sel.id ?? null" />
            @if (selectedOrder(); as order) {
              @if (editOrderOpen()) {
                <div
                  class="table-detail-order-edit"
                  data-testid="waiter-floor-edit-order"
                  role="region"
                  [attr.aria-label]="'WAITER_FLOOR.EDIT_ORDER_TITLE' | translate: { id: order.id }"
                >
                  <div class="side-panel-header">
                    <div>
                      <h3 class="edit-order-title">
                        {{ 'WAITER_FLOOR.EDIT_ORDER_TITLE' | translate: { id: order.id } }}
                      </h3>
                      <span class="side-panel-hint">{{ 'WAITER_FLOOR.EDIT_ORDER_HINT' | translate }}</span>
                    </div>
                    <button
                      type="button"
                      class="btn btn-ghost btn-sm"
                      (click)="closeEditOrder()"
                      data-testid="waiter-floor-edit-order-close"
                    >
                      {{ 'WAITER_FLOOR.EDIT_ORDER_CLOSE' | translate }}
                    </button>
                  </div>
                  <ul class="edit-order-lines" data-testid="waiter-floor-edit-order-lines">
                    @for (item of orderLinesEditable(order); track item.id ?? item.product_name) {
                      <li
                        class="edit-order-line"
                        [attr.data-item-status]="item.status"
                        [attr.data-testid]="'waiter-floor-edit-line-' + (item.id ?? 'x')"
                      >
                        <div class="edit-order-line-main">
                          <span class="edit-order-line-name">{{ item.quantity }}× {{ item.product_name }}</span>
                          <span class="line-status" [attr.data-status]="item.status">
                            {{ itemStatusLabel(item.status) }}
                          </span>
                        </div>
                        @if (item.notes) {
                          <div class="edit-order-line-notes">{{ item.notes }}</div>
                        }
                        @if (!isCounterPickupOrder(order) && canDeliverItem(item)) {
                          <button
                            type="button"
                            class="btn btn-primary btn-sm edit-order-deliver"
                            (click)="markItemDelivered(order.id, item)"
                            [disabled]="deliveringItemId() === item.id || deliveringAll() || markingPickedUp()"
                            [attr.data-testid]="'waiter-floor-deliver-item-' + item.id"
                          >
                            @if (deliveringItemId() === item.id) {
                              {{ 'WAITER_FLOOR.DELIVERING' | translate }}
                            } @else {
                              {{ 'WAITER_FLOOR.DELIVERED' | translate }}
                            }
                          </button>
                        }
                      </li>
                    }
                  </ul>
                  @if (canMarkPickedUp(order)) {
                    <button
                      type="button"
                      class="btn btn-primary btn-sm edit-order-picked-up"
                      (click)="markOrderPickedUp(order)"
                      [disabled]="markingPickedUp()"
                      data-testid="waiter-floor-picked-up"
                    >
                      @if (markingPickedUp()) {
                        {{ 'WAITER_FLOOR.PICKING_UP' | translate }}
                      } @else {
                        {{ 'WAITER_FLOOR.PICKED_UP' | translate }}
                      }
                    </button>
                  } @else if (canUpdateItemStatus() && readyItemCount(order) > 0) {
                    <button
                      type="button"
                      class="btn btn-primary btn-sm edit-order-deliver-all"
                      (click)="markAllReadyDelivered(order)"
                      [disabled]="deliveringAll() || deliveringItemId() != null"
                      data-testid="waiter-floor-deliver-all-ready"
                    >
                      @if (deliveringAll()) {
                        {{ 'WAITER_FLOOR.DELIVERING' | translate }}
                      } @else {
                        {{ 'WAITER_FLOOR.DELIVER_ALL_READY' | translate: { count: readyItemCount(order) } }}
                      }
                    </button>
                  }
                  @if (canPayOrder(order)) {
                    <button
                      type="button"
                      class="btn btn-primary btn-sm"
                      (click)="openPayOrder(order)"
                      data-testid="waiter-floor-pay"
                    >
                      {{ 'ORDERS.PAY_NOW' | translate }}
                    </button>
                  }
                </div>
              } @else {
                <div class="table-detail-order" data-testid="waiter-floor-table-detail-order">
                  <div class="table-detail-order-title">
                    {{ 'WAITER_FLOOR.TABLE_DETAIL_ORDER_SUMMARY' | translate: { id: order.id } }}
                  </div>
                  <p class="table-detail-order-meta">
                    {{ order.status }}
                    · {{ formatCents(order.total_cents) }}
                    · {{ 'WAITER_FLOOR.TABLE_DETAIL_ITEMS_READY' | translate: { ready: readyItemCount(order), total: activeItemCount(order) } }}
                  </p>
                  <ul class="table-detail-lines">
                    @for (item of orderLinesPreview(order); track item.id ?? item.product_name) {
                      <li [attr.data-item-status]="item.status">
                        <span>{{ item.quantity }}× {{ item.product_name }}</span>
                        <span class="line-status">{{ itemStatusLabel(item.status) }}</span>
                      </li>
                    }
                  </ul>
                  <div class="table-detail-order-actions">
                    @if (canMarkPickedUp(order)) {
                      <button
                        type="button"
                        class="btn btn-primary btn-sm"
                        (click)="markOrderPickedUp(order)"
                        [disabled]="markingPickedUp()"
                        data-testid="waiter-floor-picked-up"
                      >
                        @if (markingPickedUp()) {
                          {{ 'WAITER_FLOOR.PICKING_UP' | translate }}
                        } @else {
                          {{ 'WAITER_FLOOR.PICKED_UP' | translate }}
                        }
                      </button>
                    }
                    @if (canPayOrder(order)) {
                      <button
                        type="button"
                        class="btn btn-primary btn-sm"
                        (click)="openPayOrder(order)"
                        data-testid="waiter-floor-pay"
                      >
                        {{ 'ORDERS.PAY_NOW' | translate }}
                      </button>
                    }
                    @if (canFinishPayOrder(order)) {
                      <button
                        type="button"
                        class="btn btn-success btn-sm"
                        (click)="openFinishPayOrder(order)"
                        data-testid="waiter-floor-finish-pay"
                      >
                        {{ 'ORDERS.FINISH_ORDER' | translate }}
                      </button>
                    }
                    <button
                      type="button"
                      class="btn btn-secondary btn-sm table-detail-edit-btn"
                      (click)="openEditOrder()"
                      data-testid="waiter-floor-open-edit-order"
                    >
                      {{ 'WAITER_FLOOR.EDIT_ORDER' | translate }}
                    </button>
                    <button
                      type="button"
                      class="btn btn-secondary btn-sm"
                      (click)="openEmailInvoiceModal(order)"
                      data-testid="waiter-floor-email-invoice"
                    >
                      {{ 'ORDERS.EMAIL_INVOICE' | translate }}
                    </button>
                  </div>
                </div>
              }
            } @else {
              <div class="table-detail-no-order" data-testid="waiter-floor-table-detail-no-order">
                <p class="side-panel-empty">{{ 'WAITER_FLOOR.TABLE_DETAIL_NO_ORDER' | translate }}</p>
                @if (canOpenStaffOrders()) {
                  <button
                    type="button"
                    class="btn btn-primary btn-sm table-detail-new-order"
                    (click)="startNewOrder(sel)"
                    [disabled]="newOrderOpening() || sel.id == null"
                    data-testid="waiter-floor-new-order"
                  >
                    @if (newOrderOpening()) {
                      {{ 'WAITER_FLOOR.NEW_ORDER_OPENING' | translate }}
                    } @else {
                      {{ 'WAITER_FLOOR.NEW_ORDER' | translate }}
                    }
                  </button>
                }
                @if (canFreeNow(sel)) {
                  <button
                    type="button"
                    class="btn btn-warning btn-sm table-detail-free-now"
                    (click)="freeNow(sel)"
                    [disabled]="freeingTable() || sel.id == null"
                    data-testid="waiter-floor-free-now"
                  >
                    @if (freeingTable()) {
                      {{ 'WAITER_FLOOR.FREEING' | translate }}
                    } @else {
                      {{ 'WAITER_FLOOR.FREE_NOW' | translate }}
                    }
                  </button>
                }
              </div>
            }
            @if (recentOrdersLimit() > 0) {
              <div class="table-detail-history" data-testid="waiter-floor-recent-orders">
                <div class="table-detail-history-title">{{ 'WAITER_FLOOR.RECENT_ORDERS' | translate }}</div>
                @if (recentOrdersForSelected().length === 0) {
                  <p class="side-panel-empty table-detail-history-empty" data-testid="waiter-floor-recent-orders-empty">
                    {{ 'WAITER_FLOOR.RECENT_ORDERS_EMPTY' | translate }}
                  </p>
                } @else {
                  <ul class="table-detail-history-list" data-testid="waiter-floor-recent-orders-list">
                    @for (hist of recentOrdersForSelected(); track hist.id) {
                      <li>
                        <button
                          type="button"
                          class="table-detail-history-row"
                          (click)="openRecentOrder(hist, sel)"
                          [attr.data-testid]="'waiter-floor-recent-order-' + hist.id"
                        >
                          <span class="history-row-main">
                            <span class="history-time">{{ formatOrderShortTime(hist.created_at) }}</span>
                            <span class="history-status">{{ hist.status }}</span>
                          </span>
                          <span class="history-row-meta">
                            <span class="history-amount">{{ formatCents(hist.total_cents) }}</span>
                            <span class="history-summary">{{ orderHistorySummary(hist) }}</span>
                          </span>
                        </button>
                      </li>
                    }
                  </ul>
                }
              </div>
            }
            @if (canOpenStaffOrders()) {
              <a
                class="btn btn-secondary btn-sm table-detail-escape"
                [routerLink]="['/staff/orders']"
                [queryParams]="fullOrdersQueryParams(sel)"
                data-testid="waiter-floor-open-full-orders"
              >
                {{ 'WAITER_FLOOR.OPEN_FULL_ORDERS' | translate }}
              </a>
            }
          </aside>
        } @else {
          <aside
            class="side-panel reservations-panel"
            [class.side-panel--collapsed]="reservationsCollapsed()"
            [class.side-panel--grow]="!reservationsCollapsed() && stripCollapsed()"
            data-testid="waiter-floor-reservations"
            aria-labelledby="waiter-floor-reservations-title"
          >
            <div class="side-panel-header">
              <div class="side-panel-header-text">
                <h2 id="waiter-floor-reservations-title">{{ 'WAITER_FLOOR.RESERVATIONS_TITLE' | translate }}</h2>
                <p
                  class="reservations-cue"
                  [class.reservations-cue--overbooked]="reservationsCue().level === 'overbooked'"
                  [class.reservations-cue--tight]="reservationsCue().level === 'tight'"
                  [class.reservations-cue--ok]="reservationsCue().level === 'ok'"
                  [attr.data-cue-state]="reservationsCue().state"
                  [attr.data-cue-level]="reservationsCue().level ?? null"
                  data-testid="waiter-floor-reservations-cue"
                >
                  @if (reservationsCue().state === 'loading') {
                    <span data-testid="waiter-floor-reservations-loading">{{
                      'WAITER_FLOOR.RESERVATIONS_LOADING' | translate
                    }}</span>
                  } @else if (reservationsCue().state === 'empty') {
                    <span data-testid="waiter-floor-reservations-empty">{{
                      'WAITER_FLOOR.RESERVATIONS_NONE_UPCOMING' | translate
                    }}</span>
                  } @else {
                    <span class="reservations-cue-free" data-testid="waiter-floor-reservations-free">
                      @if (reservationsCue().freeCount === 0) {
                        {{ 'WAITER_FLOOR.RESERVATIONS_FREE_NONE' | translate }}
                      } @else {
                        {{
                          'WAITER_FLOOR.RESERVATIONS_FREE_SUMMARY'
                            | translate
                              : { count: reservationsCue().freeCount, names: reservationsCue().freeNames }
                        }}
                      }
                    </span>
                    <span class="reservations-cue-sep" aria-hidden="true">·</span>
                    <span
                      class="reservations-cue-level"
                      data-testid="waiter-floor-reservations-capacity"
                    >
                      {{ capacityLevelLabelKey(reservationsCue().level) | translate }}
                    </span>
                  }
                </p>
                @if (!reservationsCollapsed() && upcomingReservations().length > 0) {
                  <span class="side-panel-hint">{{ 'WAITER_FLOOR.RESERVATIONS_WINDOW_HINT' | translate }}</span>
                }
                @if (!reservationsCollapsed()) {
                  <a
                    class="host-cal-link"
                    [routerLink]="['/reservations']"
                    [queryParams]="{ view: 'calendar' }"
                    data-testid="waiter-floor-host-calendar-link"
                  >
                    {{ 'WAITER_FLOOR.HOST_CALENDAR_LINK' | translate }}
                  </a>
                }
              </div>
              <button
                type="button"
                class="btn btn-ghost btn-sm collapse-btn collapse-btn--icon"
                (click)="toggleReservationsCollapsed()"
                [attr.aria-expanded]="!reservationsCollapsed()"
                [attr.aria-label]="
                  (reservationsCollapsed()
                    ? 'WAITER_FLOOR.EXPAND_RESERVATIONS'
                    : 'WAITER_FLOOR.COLLAPSE_RESERVATIONS'
                  ) | translate
                "
                data-testid="waiter-floor-reservations-toggle"
              >
                <svg
                  class="collapse-chevron"
                  [class.collapse-chevron--collapsed]="reservationsCollapsed()"
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  aria-hidden="true"
                >
                  <polyline points="6 9 12 15 18 9" />
                </svg>
              </button>
            </div>
            @if (!reservationsCollapsed()) {
              @if (canWriteReservations()) {
                <div class="waitlist-add-bar" data-testid="waiter-floor-waitlist-add-bar">
                  @if (!waitlistFormOpen()) {
                    <button
                      type="button"
                      class="btn btn-ghost btn-sm waitlist-add-btn"
                      (click)="openWaitlistForm()"
                      data-testid="waiter-floor-add-waitlist"
                    >
                      {{ 'WAITER_FLOOR.ADD_WAITLIST' | translate }}
                    </button>
                  } @else {
                    <form
                      class="waitlist-mini-form"
                      data-testid="waiter-floor-waitlist-form"
                      (ngSubmit)="submitWaitlistForm()"
                    >
                      <div class="waitlist-form-row">
                        <label class="sr-only" for="wf-wl-name">{{ 'RESERVATIONS.CUSTOMER_NAME' | translate }}</label>
                        <input
                          id="wf-wl-name"
                          type="text"
                          name="wlName"
                          required
                          maxlength="200"
                          [(ngModel)]="wlFormName"
                          [placeholder]="'RESERVATIONS.CUSTOMER_NAME' | translate"
                          data-testid="waiter-floor-wl-name"
                        />
                        <label class="sr-only" for="wf-wl-party">{{ 'RESERVATIONS.PARTY_SIZE' | translate }}</label>
                        <input
                          id="wf-wl-party"
                          type="number"
                          name="wlParty"
                          min="1"
                          max="99"
                          required
                          [(ngModel)]="wlFormPartySize"
                          [attr.aria-label]="'RESERVATIONS.PARTY_SIZE' | translate"
                          data-testid="waiter-floor-wl-party"
                        />
                      </div>
                      <div class="waitlist-form-row">
                        <label class="sr-only" for="wf-wl-phone">{{ 'RESERVATIONS.CUSTOMER_PHONE' | translate }}</label>
                        <input
                          id="wf-wl-phone"
                          type="tel"
                          name="wlPhone"
                          [(ngModel)]="wlFormPhone"
                          [placeholder]="'RESERVATIONS.CUSTOMER_PHONE' | translate"
                          data-testid="waiter-floor-wl-phone"
                        />
                        <label class="sr-only" for="wf-wl-email">{{ 'RESERVATIONS.CUSTOMER_EMAIL' | translate }}</label>
                        <input
                          id="wf-wl-email"
                          type="email"
                          name="wlEmail"
                          [(ngModel)]="wlFormEmail"
                          [placeholder]="'RESERVATIONS.CUSTOMER_EMAIL' | translate"
                          data-testid="waiter-floor-wl-email"
                        />
                      </div>
                      <div class="waitlist-form-prefs">
                        <label class="waitlist-pref">
                          <input
                            type="checkbox"
                            name="wlNotifyWa"
                            [(ngModel)]="wlFormNotifyWhatsapp"
                            [disabled]="!wlFormPhone.trim()"
                            data-testid="waiter-floor-wl-notify-wa"
                          />
                          {{ 'WAITER_FLOOR.NOTIFY_WHATSAPP' | translate }}
                        </label>
                        <label class="waitlist-pref">
                          <input
                            type="checkbox"
                            name="wlNotifyEmail"
                            [(ngModel)]="wlFormNotifyEmail"
                            [disabled]="!wlFormEmail.trim()"
                            data-testid="waiter-floor-wl-notify-email"
                          />
                          {{ 'WAITER_FLOOR.NOTIFY_EMAIL' | translate }}
                        </label>
                      </div>
                      @if (waitlistFormError()) {
                        <p class="waitlist-form-error" role="alert" data-testid="waiter-floor-wl-form-error">
                          {{ waitlistFormError() }}
                        </p>
                      }
                      <div class="waitlist-form-actions">
                        <button
                          type="submit"
                          class="btn btn-primary btn-sm"
                          [disabled]="waitlistSubmitting()"
                          data-testid="waiter-floor-wl-submit"
                        >
                          {{
                            waitlistSubmitting()
                              ? ('WAITER_FLOOR.WAITLIST_ADDING' | translate)
                              : ('WAITER_FLOOR.WAITLIST_SUBMIT' | translate)
                          }}
                        </button>
                        <button
                          type="button"
                          class="btn btn-ghost btn-sm"
                          (click)="closeWaitlistForm()"
                          [disabled]="waitlistSubmitting()"
                          data-testid="waiter-floor-wl-cancel"
                        >
                          {{ 'COMMON.CANCEL' | translate }}
                        </button>
                      </div>
                    </form>
                  }
                </div>
              }
              @if (upcomingReservations().length > 0) {
                <ul class="reservations-list" data-testid="waiter-floor-reservations-list">
                  @for (row of upcomingReservations(); track row.reservation.id) {
                    <li>
                      <button
                        type="button"
                        class="reservation-row"
                        [class.reservation-row--selected]="selectedReservationId() === row.reservation.id"
                        [class.reservation-row--late]="row.urgency === 'late'"
                        [class.reservation-row--due]="row.urgency === 'due'"
                        [class.reservation-row--soon]="row.urgency === 'soon'"
                        (click)="selectReservation(row)"
                        [attr.data-testid]="'waiter-floor-reservation-' + row.reservation.id"
                        [attr.data-urgency]="row.urgency"
                      >
                        <div class="reservation-row-main">
                          <span class="reservation-time">{{ formatReservationTime(row.reservation) }}</span>
                          <span
                            class="reservation-urgency"
                            [attr.data-testid]="'waiter-floor-reservation-urgency-' + row.reservation.id"
                          >
                            {{ urgencyLabelKey(row.urgency) | translate }}
                          </span>
                        </div>
                        <div class="reservation-name">{{ row.reservation.customer_name }}</div>
                        <div class="reservation-meta">
                          <span>{{ 'WAITER_FLOOR.PARTY_SIZE' | translate: { count: row.reservation.party_size } }}</span>
                          <span class="reservation-table">
                            @if (row.reservation.table_name) {
                              {{ row.reservation.table_name }}
                            } @else if (row.reservation.table_id) {
                              {{ 'WAITER_FLOOR.TABLE_ID' | translate: { id: row.reservation.table_id } }}
                            } @else {
                              {{ 'WAITER_FLOOR.TABLE_NONE' | translate }}
                            }
                          </span>
                        </div>
                      </button>
                      @if (canSeatReservation(row.reservation)) {
                        <button
                          type="button"
                          class="btn btn-primary btn-sm reservation-seat-btn"
                          (click)="seatReservation(row.reservation, $event)"
                          [disabled]="seatingReservationId() === row.reservation.id"
                          [attr.data-testid]="'waiter-floor-seat-' + row.reservation.id"
                        >
                          @if (seatingReservationId() === row.reservation.id) {
                            {{ 'WAITER_FLOOR.SEATING' | translate }}
                          } @else {
                            {{ 'RESERVATIONS.SEAT' | translate }}
                          }
                        </button>
                      }
                    </li>
                  }
                </ul>
                @if (seatError()) {
                  <div class="alert alert-error reservations-seat-error" role="alert" data-testid="waiter-floor-seat-error">
                    {{ seatError() }}
                  </div>
                }
              }
              <div class="waitlist-section" data-testid="waiter-floor-waitlist">
                <h3 class="waitlist-section-title">{{ 'WAITER_FLOOR.WAITLIST_TITLE' | translate }}</h3>
                @if (waitlistLoading() && activeWaitlist().length === 0) {
                  <p class="waitlist-empty" data-testid="waiter-floor-waitlist-loading">
                    {{ 'WAITER_FLOOR.WAITLIST_LOADING' | translate }}
                  </p>
                } @else if (activeWaitlist().length === 0) {
                  <p class="waitlist-empty" data-testid="waiter-floor-waitlist-empty">
                    {{ 'WAITER_FLOOR.WAITLIST_NONE' | translate }}
                  </p>
                } @else {
                  <ul class="waitlist-list" data-testid="waiter-floor-waitlist-list">
                    @for (w of activeWaitlist(); track w.id) {
                      <li class="waitlist-row" [attr.data-testid]="'waiter-floor-waitlist-' + w.id">
                        <div class="waitlist-row-main">
                          <span class="waitlist-name">{{ w.customer_name }}</span>
                          <span class="waitlist-status" [attr.data-status]="w.status">{{
                            waitlistStatusLabelKey(w.status) | translate
                          }}</span>
                        </div>
                        <div class="waitlist-meta">
                          <span>{{ 'WAITER_FLOOR.PARTY_SIZE' | translate: { count: w.party_size } }}</span>
                          <span>{{ formatWaitlistWait(w.created_at) }}</span>
                          <span class="waitlist-channels">{{ waitlistChannelsLabel(w) }}</span>
                        </div>
                        @if (w.customer_phone) {
                          <div class="waitlist-contact" [attr.data-testid]="'waiter-floor-wl-phone-' + w.id">
                            <a
                              class="waitlist-phone"
                              [href]="'tel:' + w.customer_phone"
                              [attr.data-testid]="'waiter-floor-wl-tel-' + w.id"
                            >{{ w.customer_phone }}</a>
                            <a
                              class="waitlist-whatsapp"
                              [href]="waitlistWhatsAppUrl(w.customer_phone) || '#'"
                              target="_blank"
                              rel="noopener noreferrer"
                              (click)="openWaitlistWhatsApp($event, w)"
                              [attr.data-testid]="'waiter-floor-wl-whatsapp-' + w.id"
                              [attr.aria-label]="'WAITER_FLOOR.WAITLIST_WHATSAPP' | translate"
                            >{{ 'WAITER_FLOOR.WAITLIST_WHATSAPP' | translate }}</a>
                          </div>
                        }
                        @if (canWriteReservations()) {
                          <div class="waitlist-actions">
                            @if (w.status === 'waiting') {
                              <button
                                type="button"
                                class="btn btn-ghost btn-sm"
                                (click)="notifyWaitlistEntry(w)"
                                [disabled]="waitlistActionId() === w.id"
                                [attr.data-testid]="'waiter-floor-wl-notify-' + w.id"
                              >
                                {{ 'WAITER_FLOOR.WAITLIST_NOTIFY' | translate }}
                              </button>
                            }
                            @if (w.status === 'waiting' || w.status === 'notified') {
                              <button
                                type="button"
                                class="btn btn-primary btn-sm"
                                (click)="seatWaitlistEntry(w)"
                                [disabled]="waitlistActionId() === w.id"
                                [attr.data-testid]="'waiter-floor-wl-seat-' + w.id"
                              >
                                {{ 'WAITER_FLOOR.WAITLIST_SEAT' | translate }}
                              </button>
                            }
                            <button
                              type="button"
                              class="btn btn-ghost btn-sm waitlist-remove"
                              (click)="removeWaitlistEntry(w)"
                              [disabled]="waitlistActionId() === w.id"
                              [attr.data-testid]="'waiter-floor-wl-remove-' + w.id"
                            >
                              {{ 'WAITER_FLOOR.WAITLIST_REMOVE' | translate }}
                            </button>
                          </div>
                        }
                      </li>
                    }
                  </ul>
                }
              </div>
            }
          </aside>

          <section
            class="side-panel orders-strip"
            [class.side-panel--collapsed]="stripCollapsed()"
            [class.orders-strip--collapsed]="stripCollapsed()"
            [class.side-panel--grow]="!stripCollapsed() && reservationsCollapsed()"
            data-testid="waiter-floor-orders-strip"
            aria-labelledby="waiter-floor-orders-strip-title"
          >
            <div class="side-panel-header">
              <div class="side-panel-header-text">
                <h2 id="waiter-floor-orders-strip-title">{{ 'WAITER_FLOOR.STRIP_TITLE' | translate }}</h2>
                @if (!stripCollapsed()) {
                  <span class="side-panel-hint">{{ 'WAITER_FLOOR.STRIP_HINT' | translate }}</span>
                  <span class="strip-kds-links" data-testid="waiter-floor-kds-links">
                    <a
                      routerLink="/kitchen"
                      class="strip-kds-link"
                      data-testid="waiter-floor-open-kitchen"
                    >{{ 'NAV.KITCHEN_DISPLAY' | translate }}</a>
                    <span class="strip-kds-sep" aria-hidden="true">·</span>
                    <a
                      routerLink="/bar"
                      class="strip-kds-link"
                      data-testid="waiter-floor-open-bar"
                    >{{ 'NAV.BEVERAGES_DISPLAY' | translate }}</a>
                  </span>
                }
              </div>
              <button
                type="button"
                class="btn btn-ghost btn-sm collapse-btn collapse-btn--icon"
                (click)="toggleStripCollapsed()"
                [attr.aria-expanded]="!stripCollapsed()"
                [attr.aria-label]="
                  (stripCollapsed() ? 'WAITER_FLOOR.EXPAND_STRIP' : 'WAITER_FLOOR.COLLAPSE_STRIP') | translate
                "
                data-testid="waiter-floor-orders-strip-toggle"
              >
                <svg
                  class="collapse-chevron"
                  [class.collapse-chevron--collapsed]="stripCollapsed()"
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  aria-hidden="true"
                >
                  <polyline points="6 9 12 15 18 9" />
                </svg>
              </button>
            </div>
            @if (!stripCollapsed()) {
              @if (stripCues().length === 0) {
                <p class="side-panel-empty" data-testid="waiter-floor-orders-strip-empty">
                  {{ 'WAITER_FLOOR.STRIP_EMPTY' | translate }}
                </p>
              } @else {
                <ul class="strip-list" data-testid="waiter-floor-orders-strip-list">
                  @for (cue of stripCues(); track cue.id) {
                    <li>
                      <button
                        type="button"
                        class="strip-cue"
                        [attr.data-kind]="cue.kind"
                        [attr.data-testid]="'waiter-floor-strip-cue-' + cue.kind"
                        (click)="onStripCueClick(cue)"
                      >
                        <span class="strip-cue-kind">{{ stripKindLabelKey(cue.kind) | translate }}</span>
                        <span class="strip-cue-title">{{ cue.title }}</span>
                        <span class="strip-cue-meta">
                          <span
                            class="strip-cue-table"
                            data-testid="waiter-floor-strip-cue-table"
                            >{{ cue.tableName }}</span
                          >
                          <span class="strip-cue-sep" aria-hidden="true">·</span>
                          <span
                            class="strip-cue-waiting"
                            data-testid="waiter-floor-strip-cue-waiting"
                            >{{ cue.waitingLabel }}</span
                          >
                          @if (cue.meta) {
                            <span class="strip-cue-sep" aria-hidden="true">·</span>
                            <span class="strip-cue-extra">{{ cue.meta }}</span>
                          }
                        </span>
                      </button>
                    </li>
                  }
                </ul>
              }
            }
          </section>
        }
        </div>
        </div>
        </div>
      </div>
    </app-sidebar>
  `,
  styles: `
    .waiter-floor {
      display: flex;
      flex-direction: column;
      gap: 0.75rem;
      min-height: calc(100vh - 2rem);
      /* No extra outer padding — sidebar .main already pads; keeps toolbar aligned (#526). */
      padding: 0;
      box-sizing: border-box;
    }
    .header-left h1 {
      margin: 0;
      font-size: 1.5rem;
      font-weight: 600;
      color: var(--color-text);
    }
    .subtitle {
      margin: 0.2rem 0 0;
      color: var(--color-text-muted, #6b7280);
      font-size: 0.9rem;
    }
    .header-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
    }
    .floor-toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem 1rem;
      align-items: center;
      justify-content: space-between;
    }
    .floor-toolbar-spacer {
      flex: 1;
      min-width: 0;
    }
    .floor-tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
      flex: 1;
      min-width: 0;
    }
    .floor-tab {
      border: 1px solid var(--color-border, #d1d5db);
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
      border-radius: 999px;
      padding: 0.35rem 0.85rem;
      font-size: 0.85rem;
      cursor: pointer;
      min-height: 2.25rem;
    }
    .floor-tab.active {
      background: var(--color-primary, #2563eb);
      border-color: var(--color-primary, #2563eb);
      color: var(--color-on-primary, #fff);
    }
    .chrome-overflow {
      position: relative;
      flex-shrink: 0;
    }
    .chrome-overflow-btn {
      width: 2.5rem;
      height: 2.5rem;
      border-radius: 0.65rem;
      border: 1px solid var(--color-border, #d1d5db);
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
      font-size: 1.35rem;
      line-height: 1;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }
    .chrome-overflow-btn:hover,
    .chrome-overflow-btn[aria-expanded='true'] {
      border-color: var(--color-primary, #2563eb);
      color: var(--color-primary, #2563eb);
    }
    .chrome-overflow-menu {
      position: absolute;
      top: calc(100% + 0.35rem);
      right: 0;
      z-index: 40;
      width: min(20rem, calc(100vw - 2rem));
      max-height: min(70vh, 28rem);
      overflow: auto;
      padding: 0.75rem;
      border-radius: 0.75rem;
      border: 1px solid var(--color-border, #d1d5db);
      background: var(--color-surface, #fff);
      box-shadow: 0 12px 28px rgba(15, 23, 42, 0.16);
      display: flex;
      flex-direction: column;
      gap: 0.85rem;
    }
    .chrome-menu-section {
      display: flex;
      flex-direction: column;
      gap: 0.45rem;
    }
    .chrome-menu-label {
      font-size: 0.7rem;
      font-weight: 650;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: var(--color-text-muted, #6b7280);
    }
    .chrome-theme-list {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0.35rem;
    }
    .chrome-theme-btn {
      border: 1px solid var(--color-border, #d1d5db);
      background: var(--color-subtle, #f9fafb);
      color: var(--color-text, #111827);
      border-radius: 0.5rem;
      padding: 0.45rem 0.55rem;
      font-size: 0.8rem;
      font-weight: 550;
      cursor: pointer;
      min-height: 2.25rem;
      text-align: left;
    }
    .chrome-theme-btn.active {
      border-color: var(--color-primary, #2563eb);
      background: color-mix(in srgb, var(--color-primary, #2563eb) 14%, #fff);
      color: var(--color-primary, #1d4ed8);
    }
    .chrome-zoom-row {
      display: flex;
      gap: 0.4rem;
    }
    .zoom-btn--menu {
      width: 2.35rem;
      height: 2.35rem;
      border-radius: 0.5rem;
      border: 1px solid var(--color-border, #d1d5db);
      background: var(--color-subtle, #f9fafb);
      color: var(--color-text, #111827);
      font-size: 1.05rem;
      cursor: pointer;
    }
    .chrome-menu-link {
      display: inline-flex;
      align-items: center;
      min-height: 2.35rem;
      padding: 0.4rem 0.65rem;
      border-radius: 0.5rem;
      border: 1px solid var(--color-border, #d1d5db);
      color: var(--color-text, #111827);
      text-decoration: none;
      font-size: 0.85rem;
      font-weight: 550;
    }
    .chrome-menu-link:hover {
      border-color: var(--color-primary, #2563eb);
      color: var(--color-primary, #2563eb);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 0.55rem 0.85rem;
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .legend--menu {
      gap: 0.4rem 0.7rem;
    }
    .legend-item {
      display: inline-flex;
      align-items: center;
      gap: 0.3rem;
    }
    .legend-swatch {
      width: 0.7rem;
      height: 0.7rem;
      border-radius: 0.2rem;
      display: inline-block;
    }
    .legend-swatch--chip {
      border-radius: 999px;
      height: 0.45rem;
      width: 1rem;
    }
    .hub-shell {
      display: flex;
      flex-direction: column;
      flex: 1;
      min-height: 420px;
    }
    .canvas-area {
      --wf-floor-base: #172033;
      --wf-floor-mid: #243247;
      --wf-floor-edge: rgba(2, 6, 23, 0.55);
      --wf-floor-glow: rgba(96, 165, 250, 0.08);
      --wf-floor-grid: transparent;
      --wf-empty-fg: #d1d5db;
      --wf-empty-title: #f9fafb;
      --wf-empty-muted: #9ca3af;
      position: relative;
      flex: 1;
      min-height: 420px;
      border-radius: 12px;
      border: 1px solid var(--color-border, #d1d5db);
      background:
        radial-gradient(ellipse 85% 70% at 50% 42%, var(--wf-floor-glow), transparent 62%),
        radial-gradient(ellipse 120% 100% at 50% 50%, transparent 48%, var(--wf-floor-edge) 100%),
        linear-gradient(165deg, var(--wf-floor-mid) 0%, var(--wf-floor-base) 55%, #111827 100%);
      overflow: hidden;
      touch-action: none;
      cursor: grab;
      transition: background 180ms ease;
    }
    .canvas-area[data-theme='day'] {
      --wf-floor-base: #d7e2ec;
      --wf-floor-mid: #eef3f7;
      --wf-floor-edge: rgba(148, 163, 184, 0.35);
      --wf-floor-glow: rgba(255, 255, 255, 0.55);
      --wf-empty-fg: #334155;
      --wf-empty-title: #0f172a;
      --wf-empty-muted: #64748b;
      background:
        radial-gradient(ellipse 90% 75% at 50% 35%, var(--wf-floor-glow), transparent 65%),
        radial-gradient(ellipse 120% 100% at 50% 50%, transparent 55%, var(--wf-floor-edge) 100%),
        linear-gradient(160deg, #f8fafc 0%, var(--wf-floor-mid) 42%, var(--wf-floor-base) 100%);
    }
    .canvas-area[data-theme='grid'] {
      --wf-floor-base: #1b2536;
      --wf-floor-mid: #243247;
      --wf-floor-edge: rgba(2, 6, 23, 0.5);
      --wf-floor-glow: rgba(125, 211, 252, 0.07);
      --wf-floor-grid: rgba(226, 232, 240, 0.11);
      --wf-empty-fg: #d1d5db;
      --wf-empty-title: #f8fafc;
      --wf-empty-muted: #94a3b8;
      background-color: var(--wf-floor-base);
      background-image:
        linear-gradient(to right, var(--wf-floor-grid) 1px, transparent 1px),
        linear-gradient(to bottom, var(--wf-floor-grid) 1px, transparent 1px),
        radial-gradient(ellipse 85% 70% at 50% 42%, var(--wf-floor-glow), transparent 62%),
        radial-gradient(ellipse 120% 100% at 50% 50%, transparent 48%, var(--wf-floor-edge) 100%),
        linear-gradient(165deg, var(--wf-floor-mid) 0%, var(--wf-floor-base) 55%, #111827 100%);
      background-size:
        32px 32px,
        32px 32px,
        auto,
        auto,
        auto;
      background-position: center center;
    }
    .canvas-area[data-theme='soft'] {
      --wf-floor-base: #3a2c24;
      --wf-floor-mid: #4a382c;
      --wf-floor-edge: rgba(28, 18, 12, 0.5);
      --wf-floor-glow: rgba(251, 191, 36, 0.08);
      --wf-empty-fg: #e7e0d6;
      --wf-empty-title: #faf6f1;
      --wf-empty-muted: #c4b5a5;
      background:
        radial-gradient(ellipse 80% 65% at 35% 30%, var(--wf-floor-glow), transparent 58%),
        radial-gradient(ellipse 120% 100% at 50% 50%, transparent 50%, var(--wf-floor-edge) 100%),
        linear-gradient(155deg, #5a4334 0%, var(--wf-floor-mid) 40%, var(--wf-floor-base) 100%);
    }
    .canvas-area:active {
      cursor: grabbing;
    }
    .canvas-svg {
      width: 100%;
      height: 100%;
      min-height: 420px;
      display: block;
      user-select: none;
    }
    .table-group {
      cursor: pointer;
      outline: none;
    }
    .table-group:focus-visible :is(ellipse, rect) {
      stroke: #fbbf24;
      stroke-width: 4;
    }
    .table-group:hover {
      filter: brightness(1.08);
    }
    .table-caption {
      pointer-events: none;
    }
    .empty-state {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 0.5rem;
      min-height: 420px;
      color: var(--wf-empty-fg, #e5e7eb);
      text-align: center;
      padding: 1.5rem;
    }
    .empty-state h3 {
      margin: 0;
      color: var(--wf-empty-title, #f9fafb);
    }
    .empty-state p {
      margin: 0;
      max-width: 28rem;
      color: var(--wf-empty-muted, #d1d5db);
    }
    .alert-error {
      background: #fef2f2;
      color: #991b1b;
      border: 1px solid #fecaca;
      border-radius: 0.5rem;
      padding: 0.65rem 0.85rem;
    }
    /* Sticky ~60/40 split (#545): collapse only changes rail content, not column widths. */
    .body-row {
      display: grid;
      grid-template-columns: minmax(0, 3fr) minmax(280px, 2fr);
      flex: 1;
      gap: 0.75rem;
      min-height: 420px;
      align-items: stretch;
    }
    .body-row .canvas-area {
      min-width: 0;
      width: 100%;
      height: 100%;
    }
    .side-rail {
      width: auto;
      min-width: 0;
      display: flex;
      flex-direction: column;
      gap: 0.65rem;
      min-height: 0;
      max-height: min(78vh, 860px);
      align-self: stretch;
    }
    .side-rail--compact,
    .side-rail--table-detail {
      width: auto;
    }
    .table-group--highlight :is(ellipse, rect) {
      stroke: #fbbf24;
      stroke-width: 4.5;
    }
    .table-group--highlight {
      filter: brightness(1.12);
    }
    .side-panel {
      width: 100%;
      flex: 0 1 auto;
      min-height: 0;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 12px;
      background: var(--color-surface, #fff);
      padding: 0.75rem;
      box-sizing: border-box;
      overflow: auto;
    }
    .side-panel--grow {
      flex: 1 1 auto;
    }
    .side-panel--collapsed {
      flex: 0 0 auto;
      overflow: visible;
    }
    .table-detail-panel {
      flex: 1 1 auto;
      max-height: none;
    }
    .side-panel-header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 0.5rem;
    }
    .side-panel-header-text {
      min-width: 0;
      flex: 1 1 auto;
    }
    .side-panel-header h2 {
      margin: 0;
      font-size: 1rem;
      color: var(--color-text, #111827);
    }
    .side-panel-hint {
      display: block;
      margin-top: 0.15rem;
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .host-cal-link {
      display: inline-block;
      margin-top: 0.35rem;
      font-size: 0.8rem;
      font-weight: 550;
      color: var(--color-primary-hover, color-mix(in srgb, var(--color-primary, #2563eb) 82%, black));
      text-decoration: none;
    }
    .host-cal-link:hover {
      text-decoration: underline;
    }
    .strip-kds-links {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 0.25rem 0.35rem;
      margin-top: 0.2rem;
      font-size: 0.75rem;
    }
    .strip-kds-link {
      /* Darken primary so small strip text stays WCAG AA on white (#578) */
      color: var(--color-primary-hover, color-mix(in srgb, var(--color-primary, #2563eb) 82%, black));
      text-decoration: none;
      font-weight: 550;
    }
    .strip-kds-link:hover {
      text-decoration: underline;
      color: color-mix(in srgb, var(--color-primary, #2563eb) 70%, black);
    }
    .strip-kds-sep {
      color: var(--color-text-muted, #6b7280);
      opacity: 0.7;
    }
    .side-panel-empty {
      margin: 0.5rem 0 0;
      font-size: 0.875rem;
      color: var(--color-text-muted, #6b7280);
    }
    .reservations-cue {
      margin: 0.2rem 0 0;
      font-size: 0.8rem;
      line-height: 1.3;
      color: var(--color-text-muted, #6b7280);
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 0.25rem 0.35rem;
    }
    .reservations-cue-sep {
      opacity: 0.7;
    }
    .reservations-cue-level {
      font-weight: 600;
      letter-spacing: 0.01em;
    }
    .reservations-cue--ok .reservations-cue-level {
      color: #059669;
    }
    .reservations-cue--tight .reservations-cue-level {
      color: #d97706;
    }
    .reservations-cue--overbooked .reservations-cue-level {
      color: #dc2626;
    }
    .collapse-btn {
      flex-shrink: 0;
      white-space: nowrap;
    }
    .collapse-btn--icon {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-width: 2rem;
      min-height: 2rem;
      padding: 0.25rem;
      color: var(--color-text, #111827);
    }
    .collapse-chevron {
      display: block;
      transition: transform 0.15s ease;
    }
    .collapse-chevron--collapsed {
      transform: rotate(-90deg);
    }
    .reservations-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }
    .reservations-list > li {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
    }
    .reservation-row {
      width: 100%;
      text-align: left;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.65rem;
      background: var(--color-subtle, #f9fafb);
      padding: 0.55rem 0.65rem;
      cursor: pointer;
      color: var(--color-text, #111827);
    }
    .reservation-row:hover {
      border-color: #93c5fd;
    }
    .reservation-row--selected {
      border-color: #2563eb;
      box-shadow: 0 0 0 1px #2563eb;
    }
    .reservation-row--late {
      border-left: 4px solid #dc2626;
    }
    .reservation-row--due {
      border-left: 4px solid #d97706;
    }
    .reservation-row--soon {
      border-left: 4px solid #2563eb;
    }
    .reservation-row-main {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
    }
    .reservation-time {
      font-weight: 700;
      font-variant-numeric: tabular-nums;
    }
    .reservation-urgency {
      font-size: 0.7rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      padding: 0.15rem 0.4rem;
      border-radius: 999px;
      background: #e5e7eb;
      color: #374151;
    }
    .reservation-row--late .reservation-urgency {
      background: #fee2e2;
      color: #991b1b;
    }
    .reservation-row--due .reservation-urgency {
      background: #ffedd5;
      color: #9a3412;
    }
    .reservation-row--soon .reservation-urgency {
      background: #dbeafe;
      color: #1e40af;
    }
    .reservation-name {
      margin-top: 0.2rem;
      font-weight: 600;
      font-size: 0.9rem;
    }
    .reservation-meta {
      display: flex;
      justify-content: space-between;
      gap: 0.5rem;
      margin-top: 0.15rem;
      font-size: 0.78rem;
      color: var(--color-text-muted, #6b7280);
    }
    .reservation-seat-btn {
      align-self: stretch;
    }
    .waitlist-add-bar {
      padding: 0.35rem 0.65rem 0.25rem;
      flex-shrink: 0;
    }
    .waitlist-add-btn {
      width: 100%;
    }
    .waitlist-mini-form {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
    }
    .waitlist-form-row {
      display: flex;
      gap: 0.35rem;
    }
    .waitlist-form-row input {
      flex: 1;
      min-width: 0;
      font-size: 0.8rem;
      padding: 0.35rem 0.45rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 6px;
      background: var(--color-surface, #fff);
      color: var(--color-text, #111);
    }
    .waitlist-form-row input[type='number'] {
      flex: 0 0 3.5rem;
    }
    .waitlist-form-prefs {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem 0.75rem;
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .waitlist-pref {
      display: inline-flex;
      align-items: center;
      gap: 0.25rem;
      cursor: pointer;
    }
    .waitlist-form-error {
      margin: 0;
      font-size: 0.75rem;
      color: #b91c1c;
    }
    .waitlist-form-actions {
      display: flex;
      gap: 0.35rem;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      white-space: nowrap;
      border: 0;
    }
    .waitlist-section {
      padding: 0.35rem 0.65rem 0.5rem;
      border-top: 1px solid var(--color-border, #e5e7eb);
      flex-shrink: 0;
      min-height: 0;
      overflow: auto;
    }
    .waitlist-section-title {
      margin: 0 0 0.25rem;
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      color: var(--color-text-muted, #6b7280);
    }
    .waitlist-empty {
      margin: 0;
      font-size: 0.8rem;
      color: var(--color-text-muted, #6b7280);
    }
    .waitlist-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
    }
    .waitlist-row {
      padding: 0.35rem 0.4rem;
      border-radius: 6px;
      background: var(--color-subtle, #f9fafb);
    }
    .waitlist-row-main {
      display: flex;
      justify-content: space-between;
      gap: 0.35rem;
      align-items: baseline;
    }
    .waitlist-name {
      font-size: 0.85rem;
      font-weight: 600;
      color: var(--color-text, #111);
    }
    .waitlist-status {
      font-size: 0.7rem;
      font-weight: 600;
      text-transform: uppercase;
    }
    .waitlist-status[data-status='waiting'] {
      color: #b45309;
    }
    .waitlist-status[data-status='notified'] {
      color: #1d4ed8;
    }
    .waitlist-meta {
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem 0.55rem;
      font-size: 0.72rem;
      color: var(--color-text-muted, #6b7280);
      margin-top: 0.15rem;
    }
    .waitlist-contact {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.35rem 0.55rem;
      margin-top: 0.2rem;
      font-size: 0.75rem;
    }
    .waitlist-phone {
      color: var(--color-text, #111);
      text-decoration: none;
    }
    .waitlist-phone:hover {
      text-decoration: underline;
    }
    .waitlist-whatsapp {
      font-weight: 600;
      color: #15803d;
      text-decoration: none;
    }
    .waitlist-whatsapp:hover {
      text-decoration: underline;
    }
    .waitlist-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.25rem;
      margin-top: 0.3rem;
    }
    .waitlist-remove {
      color: #b91c1c;
    }
    .reservations-seat-error {
      margin-top: 0.25rem;
      font-size: 0.8rem;
    }
    .table-detail-facts {
      margin: 0;
      display: grid;
      gap: 0.45rem;
    }
    .table-detail-facts > div {
      display: flex;
      justify-content: space-between;
      gap: 0.75rem;
      font-size: 0.875rem;
    }
    .table-detail-facts dt {
      margin: 0;
      color: var(--color-text-muted, #6b7280);
    }
    .table-detail-facts dd {
      margin: 0;
      font-weight: 600;
      color: var(--color-text, #111827);
      text-align: right;
    }
    .table-detail-assign-waiter {
      display: grid;
      gap: 0.35rem;
      margin-top: 0.15rem;
    }
    .table-detail-assign-waiter label {
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .table-detail-assign-select {
      width: 100%;
      padding: 0.45rem 0.55rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.45rem;
      font-size: 0.8125rem;
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
    }
    .table-detail-assign-select:disabled {
      opacity: 0.65;
    }
    .table-detail-assign-hint {
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .table-detail-order {
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.65rem;
      padding: 0.55rem 0.65rem;
      background: var(--color-subtle, #f9fafb);
    }
    .table-detail-order-title {
      font-weight: 700;
      font-size: 0.875rem;
    }
    .table-detail-order-meta {
      margin: 0.25rem 0 0.5rem;
      font-size: 0.78rem;
      color: var(--color-text-muted, #6b7280);
    }
    .table-detail-lines {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      font-size: 0.8rem;
    }
    .table-detail-lines li {
      display: flex;
      justify-content: space-between;
      gap: 0.5rem;
    }
    .line-status {
      color: var(--color-text-muted, #6b7280);
      text-transform: lowercase;
    }
    .table-detail-escape {
      align-self: stretch;
      text-align: center;
      text-decoration: none;
    }
    .table-detail-no-order {
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }
    .table-detail-new-order {
      width: 100%;
    }
    .table-detail-free-now {
      width: 100%;
      margin-top: 0.4rem;
    }
    .table-detail-history {
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.65rem;
      padding: 0.55rem 0.65rem;
      background: var(--color-subtle, #f9fafb);
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
    }
    .table-detail-history-title {
      font-weight: 700;
      font-size: 0.85rem;
      color: var(--color-text, #111827);
    }
    .table-detail-history-empty {
      margin: 0;
      font-size: 0.78rem;
    }
    .table-detail-history-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.3rem;
    }
    .table-detail-history-row {
      width: 100%;
      display: flex;
      flex-direction: column;
      align-items: stretch;
      gap: 0.15rem;
      padding: 0.4rem 0.45rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.45rem;
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
      text-align: left;
      cursor: pointer;
      font: inherit;
    }
    .table-detail-history-row:hover,
    .table-detail-history-row:focus-visible {
      border-color: var(--color-primary, #2563eb);
      outline: none;
    }
    .history-row-main,
    .history-row-meta {
      display: flex;
      justify-content: space-between;
      gap: 0.5rem;
      font-size: 0.78rem;
    }
    .history-time {
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
    .history-status {
      text-transform: lowercase;
      color: var(--color-text-muted, #6b7280);
    }
    .history-amount {
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
    .history-summary {
      color: var(--color-text-muted, #6b7280);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      max-width: 55%;
    }
    .table-detail-order-actions {
      margin-top: 0.5rem;
      display: flex;
      flex-direction: column;
      gap: 0.4rem;
    }
    .table-detail-edit-btn {
      width: 100%;
    }
    .modal-overlay {
      position: fixed;
      inset: 0;
      z-index: 80;
      background: rgba(15, 23, 42, 0.45);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 1rem;
    }
    .email-invoice-modal {
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
      border-radius: 0.75rem;
      padding: 1rem 1.1rem;
      width: min(100%, 420px);
      max-height: min(90vh, 640px);
      overflow: auto;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
      box-shadow: 0 12px 40px rgba(15, 23, 42, 0.25);
    }
    .email-invoice-modal h3,
    .recent-order-modal h3 {
      margin: 0;
      font-size: 1.05rem;
    }
    .recent-order-modal {
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
      border-radius: 0.75rem;
      padding: 1rem 1.1rem;
      width: min(100%, 440px);
      max-height: min(90vh, 640px);
      overflow: auto;
      display: flex;
      flex-direction: column;
      gap: 0.55rem;
      box-shadow: 0 12px 40px rgba(15, 23, 42, 0.25);
    }
    .recent-order-meta {
      margin: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
      font-size: 0.85rem;
      color: var(--color-text-muted, #6b7280);
    }
    .recent-order-lines {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.3rem;
      font-size: 0.85rem;
    }
    .recent-order-lines li {
      display: flex;
      justify-content: space-between;
      gap: 0.75rem;
    }
    .recent-order-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      margin-top: 0.25rem;
    }
    .recent-order-modal .hint {
      margin: 0;
      font-size: 0.85rem;
      color: var(--color-text-muted, #6b7280);
    }
    .email-invoice-meta {
      margin: 0;
      font-size: 0.85rem;
      color: var(--color-text-muted, #6b7280);
    }
    .email-invoice-modal .form-input {
      width: 100%;
      padding: 0.5rem 0.65rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.5rem;
      font-size: 0.95rem;
      box-sizing: border-box;
    }
    .email-invoice-modal .hint {
      margin: 0;
      font-size: 0.8rem;
      color: var(--color-text-muted, #6b7280);
    }
    .email-invoice-results {
      list-style: none;
      margin: 0;
      padding: 0;
      max-height: 10rem;
      overflow: auto;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.5rem;
    }
    .email-invoice-result {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 0.1rem;
      width: 100%;
      text-align: left;
      padding: 0.55rem 0.7rem;
      border: 0;
      border-bottom: 1px solid var(--color-border, #e5e7eb);
      background: transparent;
      color: inherit;
      cursor: pointer;
      font: inherit;
    }
    .email-invoice-result:last-child {
      border-bottom: 0;
    }
    .email-invoice-result:hover,
    .email-invoice-result:focus-visible {
      background: var(--color-subtle, #f3f4f6);
      outline: none;
    }
    .email-invoice-result-name {
      font-weight: 600;
      font-size: 0.92rem;
    }
    .email-invoice-result-meta {
      font-size: 0.78rem;
      color: var(--color-text-muted, #6b7280);
    }
    .email-invoice-selected {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.35rem;
      font-size: 0.85rem;
      padding: 0.35rem 0.5rem;
      border-radius: 0.5rem;
      background: var(--color-subtle, #f3f4f6);
    }
    .email-invoice-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
    }
    .email-invoice-chip {
      border: 1px solid var(--color-border, #d1d5db);
      background: var(--color-subtle, #f3f4f6);
      color: var(--color-text, #111827);
      border-radius: 999px;
      padding: 0.25rem 0.65rem;
      font-size: 0.78rem;
      cursor: pointer;
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .email-invoice-chip:hover,
    .email-invoice-chip:focus-visible {
      border-color: var(--color-primary, #2563eb);
      outline: none;
    }
    .btn-link {
      border: 0;
      background: transparent;
      color: var(--color-primary, #2563eb);
      padding: 0;
      font: inherit;
      font-size: 0.85rem;
      cursor: pointer;
      text-align: left;
      text-decoration: underline;
    }
    .email-invoice-guest-link {
      margin-top: 0.15rem;
    }
    .email-invoice-modal .modal-actions {
      display: flex;
      justify-content: flex-end;
      gap: 0.5rem;
      margin-top: 0.35rem;
    }
    .guest-invoice-overlay {
      position: fixed;
      inset: 0;
      z-index: 90;
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
      display: flex;
      flex-direction: column;
      padding: 1rem 1.25rem 1.5rem;
      overflow: auto;
    }
    .guest-invoice-header {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      gap: 0.75rem 1rem;
      margin-bottom: 1rem;
    }
    .guest-invoice-logo {
      width: 3.5rem;
      height: 3.5rem;
      object-fit: contain;
      border-radius: 0.5rem;
      background: var(--color-subtle, #f3f4f6);
    }
    .guest-invoice-brand {
      flex: 1 1 12rem;
      min-width: 0;
    }
    .guest-invoice-tenant {
      margin: 0 0 0.2rem;
      font-size: 1.15rem;
      font-weight: 700;
    }
    .guest-invoice-brand h2 {
      margin: 0;
      font-size: 1.35rem;
    }
    .guest-invoice-hint {
      margin: 0.35rem 0 0;
      font-size: 0.95rem;
      color: var(--color-text-muted, #6b7280);
    }
    .guest-invoice-close {
      margin-left: auto;
    }
    .guest-invoice-form {
      display: flex;
      flex-direction: column;
      gap: 0.45rem;
      width: min(100%, 36rem);
      margin: 0 auto;
      flex: 1;
    }
    .guest-invoice-form label {
      font-size: 0.95rem;
      font-weight: 600;
      margin-top: 0.35rem;
    }
    .guest-invoice-input {
      width: 100%;
      box-sizing: border-box;
      padding: 0.85rem 0.9rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.65rem;
      font-size: 1.15rem;
      min-height: 3rem;
    }
    .guest-invoice-error {
      margin: 0.35rem 0 0;
      color: #b91c1c;
      font-size: 0.95rem;
    }
    .guest-invoice-actions {
      display: flex;
      justify-content: flex-end;
      gap: 0.65rem;
      margin-top: 1rem;
      padding-bottom: 0.5rem;
    }
    .guest-invoice-actions .btn {
      min-height: 2.75rem;
      padding: 0.65rem 1.25rem;
      font-size: 1.05rem;
    }
    .waitlist-seat-modal {
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
      border-radius: 0.75rem;
      padding: 1rem 1.1rem;
      width: min(100%, 360px);
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
      box-shadow: 0 12px 40px rgba(15, 23, 42, 0.25);
    }
    .waitlist-seat-modal h3 {
      margin: 0;
      font-size: 1.05rem;
    }
    .waitlist-seat-meta {
      margin: 0;
      font-size: 0.85rem;
      color: var(--color-text-muted, #6b7280);
    }
    .waitlist-seat-modal .form-input {
      width: 100%;
      padding: 0.5rem 0.65rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.5rem;
      font-size: 0.95rem;
      background: var(--color-surface, #fff);
    }
    .waitlist-seat-modal .hint {
      margin: 0;
      font-size: 0.8rem;
      color: var(--color-text-muted, #6b7280);
    }
    .waitlist-seat-error {
      margin: 0;
      font-size: 0.85rem;
      color: var(--color-danger, #b91c1c);
    }
    .waitlist-seat-modal .modal-actions {
      display: flex;
      justify-content: flex-end;
      gap: 0.5rem;
      margin-top: 0.35rem;
    }
    .table-detail-order-edit {
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.65rem;
      padding: 0.55rem 0.65rem;
      background: var(--color-subtle, #f9fafb);
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
    }
    .edit-order-title {
      margin: 0;
      font-size: 0.95rem;
      font-weight: 700;
      color: var(--color-text, #111827);
    }
    .edit-order-lines {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.45rem;
    }
    .edit-order-line {
      display: flex;
      flex-direction: column;
      gap: 0.3rem;
      padding: 0.4rem 0.45rem;
      border: 1px solid var(--color-border, #e5e7eb);
      border-radius: 0.5rem;
      background: var(--color-surface, #fff);
    }
    .edit-order-line[data-item-status='ready'] {
      border-left: 3px solid #7c3aed;
    }
    .edit-order-line[data-item-status='delivered'] {
      opacity: 0.7;
    }
    .edit-order-line-main {
      display: flex;
      justify-content: space-between;
      gap: 0.5rem;
      font-size: 0.85rem;
    }
    .edit-order-line-name {
      font-weight: 600;
      color: var(--color-text, #111827);
    }
    .edit-order-line-notes {
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .edit-order-deliver,
    .edit-order-deliver-all,
    .edit-order-picked-up {
      width: 100%;
    }
    .orders-strip--collapsed {
      overflow: visible;
    }
    .strip-list {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.45rem;
    }
    .strip-cue {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 0.1rem;
      text-align: left;
      width: 100%;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.65rem;
      background: var(--color-subtle, #f9fafb);
      padding: 0.45rem 0.6rem;
      cursor: pointer;
      color: var(--color-text, #111827);
    }
    .strip-cue:hover {
      border-color: #93c5fd;
    }
    .strip-cue[data-kind='ready'] {
      border-left: 4px solid #7c3aed;
    }
    .strip-cue[data-kind='held'] {
      border-left: 4px solid #d97706;
    }
    .strip-cue[data-kind='payment'] {
      border-left: 4px solid #ea580c;
    }
    .strip-cue[data-kind='open_check'] {
      border-left: 4px solid #2563eb;
    }
    .strip-cue-kind {
      font-size: 0.65rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      color: var(--color-text-muted, #6b7280);
    }
    .strip-cue-title {
      font-size: 0.85rem;
      font-weight: 600;
    }
    .strip-cue-meta {
      display: flex;
      flex-wrap: wrap;
      align-items: baseline;
      gap: 0.25rem;
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .strip-cue-sep {
      opacity: 0.7;
    }
    .strip-cue-waiting {
      font-variant-numeric: tabular-nums;
      font-weight: 600;
      color: var(--color-text, #111827);
    }
    @media (max-width: 900px) {
      .body-row {
        display: flex;
        flex-direction: column;
      }
      .side-rail,
      .side-rail--compact,
      .side-rail--table-detail {
        width: 100%;
        max-height: none;
      }
      .side-panel {
        width: 100%;
        max-height: 280px;
      }
      .side-panel--collapsed {
        max-height: none;
      }
      .side-panel--grow,
      .table-detail-panel {
        max-height: 360px;
      }
    }
    @media (max-width: 720px) {
      .waiter-floor {
        padding: 0;
      }
      .canvas-area,
      .canvas-svg,
      .empty-state {
        min-height: 360px;
      }
    }
  `,
})
export class WaiterFloorComponent implements OnInit, OnDestroy {
  private api = inject(ApiService);
  private invoicePrint = inject(OrderInvoicePrintService);
  private apiErr = inject(ApiErrorMessageService);
  private staffToast = inject(StaffToastService);
  private permissions = inject(PermissionService);
  private viewPrefs = inject(WaiterFloorViewPreferenceService);
  private translate = inject(TranslateService);
  @ViewChild('canvasArea') canvasArea?: ElementRef<HTMLElement>;

  floors = signal<Floor[]>([]);
  tables = signal<CanvasTable[]>([]);
  openOrders = signal<Order[]>([]);
  selectedFloorId = signal<number | null>(null);
  selectedTableId = signal<number | null>(null);
  /**
   * Prefer this order when resolving table detail / edit panel (#548).
   * Strip ready/held/open_check cues set it from `cue.orderId` so the editor opens
   * even when the canvas table lacks `active_order_id`.
   */
  focusedOrderId = signal<number | null>(null);
  /** Compact in-rail edit surface for open order (#548). */
  editOrderOpen = signal(false);
  /** Opening staff menu for New order (#547). */
  newOrderOpening = signal(false);
  /** Closing paid table session via Free now (#564). */
  freeingTable = signal(false);
  /** Tenant setting: recent history rows on table detail (#547); 0 hides. */
  recentOrdersLimit = signal(5);
  /** Historical order opened in place on the floor (#645). */
  recentOrderPopover = signal<Order | null>(null);
  recentOrderPrinting = signal(false);
  recentOrderDetail = computed((): Order | null => {
    const current = this.recentOrderPopover();
    if (!current?.id) return null;
    return this.openOrders().find((o) => o.id === current.id) ?? current;
  });
  /** Email invoice modal for selected table order (#549 / #562). */
  emailInvoiceOrder = signal<Order | null>(null);
  emailInvoiceTo = '';
  emailInvoiceSending = signal(false);
  emailInvoiceSearch = '';
  emailInvoiceSearchResults = signal<BillingCustomer[]>([]);
  emailInvoiceSearching = signal(false);
  emailInvoiceSelectedCustomer = signal<BillingCustomer | null>(null);
  emailInvoiceBillingCustomerId: number | null = null;
  emailInvoiceGuestOpen = signal(false);
  emailInvoiceGuestSaving = signal(false);
  emailInvoiceGuestError = signal<string | null>(null);
  guestFormName = '';
  guestFormEmail = '';
  guestFormPhone = '';
  guestFormCompany = '';
  guestFormTaxId = '';
  guestFormAddress = '';
  private emailInvoiceSearchTimer: ReturnType<typeof setTimeout> | null = null;
  private emailInvoiceSearchSub?: Subscription;
  /** Shared staff payment dialog (#559). */
  orderToMarkPaid = signal<Order | null>(null);
  paymentModalFinishMode = signal(false);
  currencySymbol = signal('€');
  currencyCode = signal<string | null>(null);
  tenantSettingsCache = signal<TenantSettings | null>(null);
  deliveringItemId = signal<number | null>(null);
  deliveringAll = signal(false);
  markingPickedUp = signal(false);
  /** Waiters for table assign picker (#560). */
  waiters = signal<User[]>([]);
  assigningWaiter = signal(false);
  /** Defaults match first-visit (#539): reservations open, strip collapsed. */
  reservationsCollapsed = signal(false);
  stripCollapsed = signal(true);
  /** Floor atmosphere theme (#531); default night. */
  floorTheme = signal<WaiterFloorThemeId>('night');
  /** Overflow menu for secondary chrome (#531). */
  chromeMenuOpen = signal(false);
  loading = signal(false);
  error = signal('');
  private nowTick = signal(Date.now());
  private durationTimer: ReturnType<typeof setInterval> | null = null;
  private pollTimer: ReturnType<typeof setInterval> | null = null;

  /** Tenant IANA timezone for reservation window (fallback: browser local). */
  private tenantTimezone = signal<string | null>(null);
  private bookedToday = signal<Reservation[]>([]);
  reservationsLoading = signal(false);
  selectedReservationId = signal<number | null>(null);
  seatingReservationId = signal<number | null>(null);

  /** Active waitlist queue inside Reservations rail (#551). */
  private waitlistEntries = signal<WaitingListEntry[]>([]);
  waitlistLoading = signal(false);
  waitlistFormOpen = signal(false);
  waitlistSubmitting = signal(false);
  waitlistFormError = signal<string | null>(null);
  waitlistActionId = signal<number | null>(null);
  /** Seat dialog guest (#561). */
  waitlistToSeat = signal<WaitingListEntry | null>(null);
  waitlistSeatTableId: number | null = null;
  waitlistSeatError = signal<string | null>(null);
  wlFormName = '';
  wlFormPartySize = 2;
  wlFormPhone = '';
  wlFormEmail = '';
  wlFormNotifyWhatsapp = false;
  wlFormNotifyEmail = false;
  seatError = signal('');
  private wsSub?: Subscription;

  private panX = signal(0);
  private panY = signal(0);
  private zoom = signal(1);
  private isPanning = false;
  private panStartX = 0;
  private panStartY = 0;
  private panOriginX = 0;
  private panOriginY = 0;
  private suppressTapUntil = 0;
  /** True after first floor selection applied restored prefs (avoid overwrite before restore). */
  private viewRestored = false;
  private viewPersistTimer: ReturnType<typeof setTimeout> | null = null;

  readonly floorLegendItems: { key: TableOperationalStatus; swatch: string; labelKey: string }[] = [
    { key: 'available', swatch: '#4b5563', labelKey: 'TABLES.OP_AVAILABLE' },
    { key: 'reserved', swatch: '#d97706', labelKey: 'TABLES.OP_RESERVED' },
    { key: 'occupied', swatch: '#059669', labelKey: 'TABLES.OP_OCCUPIED' },
    { key: 'open_order', swatch: '#2563eb', labelKey: 'TABLES.OP_OPEN_ORDER' },
    { key: 'ready_to_serve', swatch: '#7c3aed', labelKey: 'TABLES.OP_READY_TO_SERVE' },
  ];

  readonly floorPaymentLegendItems: { key: 'pending' | 'paid'; swatch: string; labelKey: string }[] = [
    { key: 'pending', swatch: '#ea580c', labelKey: 'TABLES.LEGEND_PAYMENT_PENDING' },
    { key: 'paid', swatch: '#059669', labelKey: 'TABLES.LEGEND_PAYMENT_PAID' },
  ];

  readonly floorThemeOptions: { id: WaiterFloorThemeId; labelKey: string }[] = [
    { id: 'night', labelKey: 'WAITER_FLOOR.THEME_NIGHT' },
    { id: 'day', labelKey: 'WAITER_FLOOR.THEME_DAY' },
    { id: 'grid', labelKey: 'WAITER_FLOOR.THEME_GRID' },
    { id: 'soft', labelKey: 'WAITER_FLOOR.THEME_SOFT' },
  ];

  tablesOnCurrentFloor = computed(() => {
    const floorId = this.selectedFloorId();
    if (floorId == null) return [];
    return this.tables().filter((t) => t.floor_id === floorId);
  });

  decorationsOnCurrentFloor = computed((): FloorDecoration[] => {
    const floorId = this.selectedFloorId();
    if (floorId == null) return [];
    const floor = this.floors().find((f) => f.id === floorId);
    return normalizeFloorDecorations(floor?.decorations);
  });

  activeWaitlist = computed((): WaitingListEntry[] => {
    // Touch nowTick so wait-time labels stay fresh with the duration timer.
    void this.nowTick();
    return this.waitlistEntries().filter(
      (w) => !w.deleted_at && (w.status === 'waiting' || w.status === 'notified'),
    );
  });

  upcomingReservations = computed((): UpcomingReservationRow[] => {
    const now = this.nowTick();
    const tz = this.tenantTimezone();
    const windowEnd = now + RESERVATION_WINDOW_HOURS * 60 * 60 * 1000;
    const lateStart = now - RESERVATION_LATE_MINUTES * 60 * 1000;
    const dueEnd = now + RESERVATION_DUE_MINUTES * 60 * 1000;
    const rows: UpcomingReservationRow[] = [];
    for (const r of this.bookedToday()) {
      if (r.status !== 'booked') continue;
      const startMs = this.reservationStartMs(r, tz);
      if (Number.isNaN(startMs)) continue;
      if (startMs < lateStart || startMs > windowEnd) continue;
      let urgency: ReservationUrgency;
      if (startMs < now) urgency = 'late';
      else if (startMs <= dueEnd) urgency = 'due';
      else urgency = 'soon';
      rows.push({ reservation: r, startMs, urgency });
    }
    rows.sort((a, b) => a.startMs - b.startMs);
    return rows;
  });

  /**
   * Compact cue under the Reservations title (#550): none upcoming, or free tables
   * vs upcoming demand (parties/seats) for a simple ok / tight / overbooked hint.
   * Snapshot of current free tables vs bookings in the same upcoming window - not a
   * full slot-by-slot overbooking report.
   */
  reservationsCue = computed((): ReservationsCue => {
    const upcoming = this.upcomingReservations();
    if (this.reservationsLoading() && upcoming.length === 0) {
      return {
        state: 'loading',
        freeCount: 0,
        freeNames: '',
        parties: 0,
        guests: 0,
        freeSeats: 0,
        level: null,
      };
    }
    if (upcoming.length === 0) {
      return {
        state: 'empty',
        freeCount: 0,
        freeNames: '',
        parties: 0,
        guests: 0,
        freeSeats: 0,
        level: null,
      };
    }
    const free = this.tables().filter((t) => this.operationalKey(t) === 'available');
    const freeCount = free.length;
    const freeSeats = free.reduce((sum, t) => sum + (t.seat_count ?? 0), 0);
    const parties = upcoming.length;
    const guests = upcoming.reduce((sum, row) => sum + (row.reservation.party_size || 0), 0);
    const sortedNames = free
      .map((t) => t.name?.trim() || (t.id != null ? `#${t.id}` : ''))
      .filter(Boolean)
      .sort((a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' }));
    let freeNames = sortedNames.slice(0, FREE_TABLE_NAME_PREVIEW).join(', ');
    const extra = sortedNames.length - FREE_TABLE_NAME_PREVIEW;
    if (extra > 0) {
      freeNames = freeNames ? `${freeNames} +${extra}` : `+${extra}`;
    }
    let level: CapacityLevel = 'ok';
    if (parties > freeCount || guests > freeSeats) {
      level = 'overbooked';
    } else if (freeCount - parties <= 1 || freeSeats - guests <= Math.max(4, Math.ceil(guests * 0.15))) {
      level = 'tight';
    }
    return {
      state: 'summary',
      freeCount,
      freeNames,
      parties,
      guests,
      freeSeats,
      level,
    };
  });

  selectedTable = computed((): CanvasTable | null => {
    const id = this.selectedTableId();
    if (id == null) return null;
    return this.tables().find((t) => t.id === id) ?? null;
  });

  selectedOrder = computed((): Order | null => {
    const table = this.selectedTable();
    if (!table) return null;
    const focusId = this.focusedOrderId();
    if (focusId != null) {
      const focused = this.openOrders().find((o) => o.id === focusId) ?? null;
      if (focused && this.orderBelongsToTable(focused, table) && this.isOpenCheckOrder(focused)) {
        return focused;
      }
    }
    const target = this.staffOrderTarget(table);
    if (!target) return null;
    const order = this.openOrders().find((o) => o.id === target.orderId) ?? null;
    // Paid/cancelled sessions show New order + Free now, not the open-check panel (#564).
    return order && this.isOpenCheckOrder(order) ? order : null;
  });

  /** Recent orders for the selected table (excludes current open order); newest first (#547). */
  recentOrdersForSelected = computed((): Order[] => {
    const table = this.selectedTable();
    const limit = this.recentOrdersLimit();
    if (!table?.id || limit <= 0) return [];
    const activeId = this.selectedOrder()?.id ?? null;
    const tableId = table.id;
    return this.openOrders()
      .filter((o) => o.table_id === tableId && o.id !== activeId)
      .slice()
      .sort((a, b) => {
        const ta = a.created_at || '';
        const tb = b.created_at || '';
        return tb.localeCompare(ta);
      })
      .slice(0, limit);
  });

  /** Compact waiting/next cues for the kitchen/bar/orders strip (#528 / #546). */
  stripCues = computed((): StripCue[] => {
    const nowMs = this.nowTick();
    const cues: StripCue[] = [];
    const seenOpen = new Set<number>();
    for (const order of this.openOrders()) {
      if (order.status === 'cancelled' || order.status === 'paid') continue;
      // Floor strip is dine-in / counter; courier channels stay on /courier (#548).
      const channel = String(order.order_channel || 'table').toLowerCase();
      if (channel === 'satisfecho_delivery' || channel === 'marketplace') continue;
      const tableName =
        order.table_group_label ||
        order.table_name ||
        (order.table_id != null ? `#${order.table_id}` : '—');
      for (const item of order.items || []) {
        if (item.removed_by_customer || item.status === 'cancelled' || item.status === 'delivered') {
          continue;
        }
        // Ready/held cues need a table to select on the floor plan.
        if (order.table_id == null) continue;
        if (item.status === 'ready') {
          // Age = time since marked ready (status_updated_at); fallback order created_at.
          cues.push({
            id: `ready-${order.id}-${item.id ?? item.product_name}`,
            kind: 'ready',
            tableId: order.table_id,
            tableName,
            orderId: order.id,
            title: `${item.quantity}× ${item.product_name}`,
            waitingLabel: this.stripWaitingLabel(
              item.status_updated_at || order.created_at,
              nowMs,
            ),
            meta: item.kitchen_station_name || item.category || '',
          });
        } else if (item.held) {
          // Age = time since held / last status change; fallback order created_at.
          cues.push({
            id: `held-${order.id}-${item.id ?? item.product_name}`,
            kind: 'held',
            tableId: order.table_id,
            tableName,
            orderId: order.id,
            title: `${item.quantity}× ${item.product_name}`,
            waitingLabel: this.stripWaitingLabel(
              item.status_updated_at || order.created_at,
              nowMs,
            ),
            meta: item.kitchen_station_name || item.category || '',
          });
        }
      }
      if (order.table_id != null && !seenOpen.has(order.id) && order.status !== 'completed') {
        const active = (order.items || []).filter(
          (i) => !i.removed_by_customer && i.status !== 'cancelled' && i.status !== 'delivered',
        );
        if (active.length > 0) {
          seenOpen.add(order.id);
          // Age = time since order opened (created_at).
          cues.push({
            id: `open-${order.id}`,
            kind: 'open_check',
            tableId: order.table_id,
            tableName,
            orderId: order.id,
            title: `Order #${order.id}`,
            waitingLabel: this.stripWaitingLabel(order.created_at, nowMs),
            meta: `${active.length} open`,
          });
        }
      }
    }
    for (const table of this.tables()) {
      if (table.id == null) continue;
      if (table.payment_status === 'pending') {
        // Age = table open duration (activated_at).
        cues.push({
          id: `pay-${table.id}`,
          kind: 'payment',
          tableId: table.id,
          tableName: table.name || `#${table.id}`,
          orderId: table.active_order_id ?? null,
          title: table.name || `#${table.id}`,
          waitingLabel: this.stripWaitingLabel(table.activated_at, nowMs),
          meta: '',
        });
      }
    }
    const priority: Record<StripCueKind, number> = {
      ready: 0,
      payment: 1,
      held: 2,
      open_check: 3,
    };
    cues.sort((a, b) => priority[a.kind] - priority[b.kind] || a.tableName.localeCompare(b.tableName));
    // Prefer ready/held/payment; cap open_check noise
    const readyHeldPay = cues.filter((c) => c.kind !== 'open_check');
    const openOnly = cues.filter((c) => c.kind === 'open_check').slice(0, 4);
    return [...readyHeldPay, ...openOnly].slice(0, 16);
  });

  viewBox = computed(() => {
    const z = this.zoom();
    const w = FLOOR_CANVAS_WIDTH / z;
    const h = FLOOR_CANVAS_HEIGHT / z;
    const x = this.panX() + (FLOOR_CANVAS_WIDTH - w) / 2;
    const y = this.panY() + (FLOOR_CANVAS_HEIGHT - h) / 2;
    return `${x} ${y} ${w} ${h}`;
  });

  ngOnInit(): void {
    this.restorePanelPrefs();
    this.restoreThemePref();
    this.api.getTenantSettings().subscribe({
      next: (s) => {
        this.tenantSettingsCache.set(s);
        this.tenantTimezone.set(s.timezone?.trim() || null);
        this.recentOrdersLimit.set(this.clampRecentOrdersLimit(s.waiter_floor_recent_orders_limit));
        const code = (s.currency_code || '').trim() || null;
        this.currencyCode.set(code);
        if (code) {
          try {
            const parts = new Intl.NumberFormat(undefined, {
              style: 'currency',
              currency: code,
              currencyDisplay: 'symbol',
            }).formatToParts(0);
            const sym = parts.find((p) => p.type === 'currency')?.value;
            if (sym) this.currencySymbol.set(sym);
          } catch {
            /* keep default */
          }
        }
        this.loadReservations(true);
        this.loadWaitlist(true);
      },
      error: () => {
        this.tenantSettingsCache.set(null);
        this.tenantTimezone.set(null);
        this.recentOrdersLimit.set(5);
        this.loadReservations(true);
        this.loadWaitlist(true);
      },
    });
    this.refresh();
    this.durationTimer = setInterval(() => this.nowTick.set(Date.now()), 30_000);
    this.pollTimer = setInterval(() => this.refresh(true), 20_000);
    this.api.waitForInitialAuthCheck().subscribe(() => {
      if (this.canManageTableAssignments()) {
        this.api.getWaiters().subscribe({
          next: (w) => this.waiters.set(w),
          error: () => this.waiters.set([]),
        });
      }
    });
    try {
      this.api.connectWebSocket();
      this.wsSub = this.api.reservationUpdates$.subscribe(() => {
        this.loadReservations(true);
        this.loadWaitlist(true);
      });
    } catch {
      // continue without WebSocket
    }
  }

  ngOnDestroy(): void {
    this.flushViewPreference();
    if (this.durationTimer) clearInterval(this.durationTimer);
    if (this.pollTimer) clearInterval(this.pollTimer);
    if (this.emailInvoiceSearchTimer) clearTimeout(this.emailInvoiceSearchTimer);
    this.emailInvoiceSearchSub?.unsubscribe();
    this.wsSub?.unsubscribe();
  }

  @HostListener('document:keydown.escape')
  onEscapeKey(): void {
    if (this.emailInvoiceGuestOpen()) {
      this.closeEmailInvoiceGuestForm();
      return;
    }
    if (this.emailInvoiceOrder()) {
      this.closeEmailInvoiceModal();
      return;
    }
    if (this.recentOrderPopover()) {
      this.closeRecentOrder();
      return;
    }
    if (this.orderToMarkPaid()) {
      this.closePaymentModal();
      return;
    }
    if (this.chromeMenuOpen()) {
      this.closeChromeMenu();
      return;
    }
    if (this.editOrderOpen()) {
      this.closeEditOrder();
    }
  }

  emailInvoiceGuestLogoUrl = computed((): string | null => {
    const s = this.tenantSettingsCache();
    if (!s?.logo_filename || s.id == null) return null;
    return this.api.getTenantLogoUrl(s.logo_filename, s.id);
  });

  emailInvoiceGuestTenantName = computed((): string => {
    return (this.tenantSettingsCache()?.name || '').trim();
  });

  @HostListener('document:click')
  onDocumentClick(): void {
    if (this.chromeMenuOpen()) {
      this.closeChromeMenu();
    }
  }

  private restorePanelPrefs(): void {
    const { tenantId, userId } = this.prefScope();
    const panels = this.viewPrefs.readPanels(tenantId, userId);
    this.reservationsCollapsed.set(panels.reservationsCollapsed);
    this.stripCollapsed.set(panels.stripCollapsed);
  }

  private persistPanelPrefs(): void {
    const { tenantId, userId } = this.prefScope();
    this.viewPrefs.writePanels(tenantId, userId, {
      reservationsCollapsed: this.reservationsCollapsed(),
      stripCollapsed: this.stripCollapsed(),
    });
  }

  private restoreThemePref(): void {
    const { tenantId, userId } = this.prefScope();
    this.floorTheme.set(this.viewPrefs.readTheme(tenantId, userId));
  }

  setFloorTheme(theme: WaiterFloorThemeId): void {
    if (this.floorTheme() === theme) return;
    this.floorTheme.set(theme);
    const { tenantId, userId } = this.prefScope();
    this.viewPrefs.writeTheme(tenantId, userId, theme);
  }

  toggleChromeMenu(event?: Event): void {
    event?.stopPropagation();
    this.chromeMenuOpen.update((open) => !open);
  }

  closeChromeMenu(): void {
    this.chromeMenuOpen.set(false);
  }

  toggleReservationsCollapsed(): void {
    this.reservationsCollapsed.set(!this.reservationsCollapsed());
    this.persistPanelPrefs();
  }

  toggleStripCollapsed(): void {
    this.stripCollapsed.set(!this.stripCollapsed());
    this.persistPanelPrefs();
  }

  canManageLayout(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'table:write');
  }

  /** Same gate as Tables / canvas assign waiter (`table:write`). */
  canManageTableAssignments(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'table:write');
  }

  canOpenStaffOrders(): boolean {
    const role = this.api.getCurrentUser()?.role;
    return role != null && STAFF_ORDERS_ROLES.has(role);
  }

  /** Same gate as Tables close session (`table:activate` → POST /tables/{id}/close). */
  canCloseTableSession(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'table:activate');
  }

  /**
   * Free now (#564): paid payment chip while the session is still open.
   * Hidden when already free, unpaid open check (Pay first), or no close permission.
   */
  canFreeNow(table: CanvasTable | null | undefined): boolean {
    if (!table?.id || !this.canCloseTableSession()) return false;
    if (this.paymentStatusKey(table) !== 'paid') return false;
    return !!(table.is_active || (table.active_order_id != null && table.active_order_id > 0));
  }

  canUpdateItemStatus(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'order:item_status');
  }

  canMarkPaid(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'order:mark_paid');
  }

  canFinishOrder(): boolean {
    return (
      this.permissions.hasPermission(this.api.getCurrentUser(), 'order:update_status') &&
      this.permissions.hasPermission(this.api.getCurrentUser(), 'order:mark_paid')
    );
  }

  canPayOrder(order: Order | null | undefined): boolean {
    if (!order || !this.canMarkPaid()) return false;
    const s = (order.status || '').toLowerCase();
    return s !== 'paid' && s !== 'cancelled';
  }

  canFinishPayOrder(order: Order | null | undefined): boolean {
    if (!order || !this.canFinishOrder()) return false;
    const s = (order.status || '').toLowerCase();
    return s !== 'paid' && s !== 'cancelled';
  }

  openPayOrder(order: Order): void {
    if (!this.canPayOrder(order)) return;
    this.editOrderOpen.set(false);
    this.paymentModalFinishMode.set(false);
    this.orderToMarkPaid.set(order);
  }

  openFinishPayOrder(order: Order): void {
    if (!this.canFinishPayOrder(order)) return;
    this.editOrderOpen.set(false);
    this.paymentModalFinishMode.set(true);
    this.orderToMarkPaid.set(order);
  }

  closePaymentModal(): void {
    this.orderToMarkPaid.set(null);
    this.paymentModalFinishMode.set(false);
  }

  onPaymentModalSettled(): void {
    this.closePaymentModal();
    this.refresh(true);
  }

  onPaymentOrderPatched(order: Order): void {
    this.orderToMarkPaid.set(order);
    this.refresh(true);
  }

  canUpdateOrderStatus(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'order:update_status');
  }

  /** True for Take away / Home ordering tables (counter handoff), not courier delivery. */
  isTakeAwayTableName(name: string | null | undefined): boolean {
    return TAKE_AWAY_TABLE_NAMES.has((name || '').trim().toLowerCase());
  }

  /**
   * Counter / takeaway pickup on Waiter floor (#554).
   * Excludes satisfecho_delivery and marketplace (courier / marketplace flows).
   */
  isCounterPickupOrder(order: Order): boolean {
    const ch = (order.order_channel || 'table').toLowerCase();
    if (ch === 'satisfecho_delivery' || ch === 'marketplace') return false;
    if (this.isTakeAwayTableName(order.table_name)) return true;
    if (this.isTakeAwayTableName(order.table_group_label)) return true;
    const sel = this.selectedTable();
    return sel != null && this.isTakeAwayTableName(sel.name);
  }

  /** Ready for guest counter handoff: all active lines ready (or already delivered) with ≥1 ready. */
  isReadyForCounterPickup(order: Order): boolean {
    if (order.status === 'cancelled' || order.status === 'completed') return false;
    if (order.status === 'ready') return true;
    const active = this.orderLinesEditable(order).filter((i) => !i.held);
    if (active.length === 0) return false;
    const anyReady = active.some((i) => i.status === 'ready');
    const allReadyOrDelivered = active.every(
      (i) => i.status === 'ready' || i.status === 'delivered',
    );
    return anyReady && allReadyOrDelivered;
  }

  canMarkPickedUp(order: Order): boolean {
    return (
      this.canUpdateOrderStatus() &&
      this.isCounterPickupOrder(order) &&
      this.isReadyForCounterPickup(order)
    );
  }

  canWriteReservations(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'reservation:write');
  }

  canSeatReservation(r: Reservation): boolean {
    return this.canWriteReservations() && r.table_id != null && r.table_id > 0 && r.status === 'booked';
  }

  selectFloor(id: number): void {
    if (this.selectedFloorId() === id) return;
    this.flushViewPreference();
    this.selectedFloorId.set(id);
    this.applyRestoredViewForFloor(id);
    this.persistLastFloor(id);
  }

  refresh(quiet = false): void {
    if (!quiet) this.loading.set(true);
    if (!quiet) this.error.set('');
    this.api.getFloors().subscribe({
      next: (floors) => {
        this.floors.set(
          floors.map((f) => ({
            ...f,
            decorations: normalizeFloorDecorations(f.decorations),
          }))
        );
        const ids = floors.map((f) => f.id).filter((id): id is number => id != null);
        const current = this.selectedFloorId();
        if (current != null && ids.includes(current)) {
          if (!this.viewRestored) {
            this.applyRestoredViewForFloor(current);
          }
          return;
        }
        const { tenantId, userId } = this.prefScope();
        const remembered =
          tenantId != null ? this.viewPrefs.readLastFloorId(tenantId, userId) : null;
        const pick =
          remembered != null && ids.includes(remembered)
            ? remembered
            : (ids[0] ?? null);
        this.selectedFloorId.set(pick);
        if (pick != null) {
          this.applyRestoredViewForFloor(pick);
          this.persistLastFloor(pick);
        }
      },
      error: (err) => {
        if (!quiet) {
          this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'));
          this.loading.set(false);
        }
      },
    });
    this.api.getTablesWithStatus().subscribe({
      next: (tables) => {
        this.tables.set(tables);
        this.loading.set(false);
        const sel = this.selectedTableId();
        if (sel != null && !tables.some((t) => t.id === sel)) {
          this.editOrderOpen.set(false);
          this.closeRecentOrder();
          this.focusedOrderId.set(null);
          this.selectedTableId.set(null);
        }
      },
      error: (err) => {
        if (!quiet) {
          this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'));
        }
        this.loading.set(false);
      },
    });
    this.loadOrders(quiet);
    this.loadReservations(quiet);
    this.loadWaitlist(quiet);
  }

  private loadOrders(_quiet = false): void {
    this.api.getOrders().subscribe({
      next: (orders) => this.openOrders.set(orders || []),
      error: () => {
        /* keep previous strip data on quiet poll failures */
      },
    });
  }

  private loadReservations(quiet = false): void {
    if (!quiet) this.reservationsLoading.set(true);
    const date = this.tenantTodayYyyyMmDd();
    this.api.getReservations({ date, status: 'booked' }).subscribe({
      next: (list) => {
        this.bookedToday.set(list);
        this.reservationsLoading.set(false);
        const selected = this.selectedReservationId();
        if (selected != null && !list.some((r) => r.id === selected)) {
          this.selectedReservationId.set(null);
        }
      },
      error: () => {
        if (!quiet) this.bookedToday.set([]);
        this.reservationsLoading.set(false);
      },
    });
  }

  private loadWaitlist(quiet = false): void {
    if (!quiet) this.waitlistLoading.set(true);
    // Same-day floor queue: preferred_date null or today (#579).
    this.api
      .getWaitingList({ active_only: true, for_date: this.tenantTodayYyyyMmDd() })
      .subscribe({
      next: (list) => {
        this.waitlistEntries.set(list || []);
        this.waitlistLoading.set(false);
      },
      error: () => {
        if (!quiet) this.waitlistEntries.set([]);
        this.waitlistLoading.set(false);
      },
    });
  }

  openWaitlistForm(): void {
    this.waitlistFormError.set(null);
    this.waitlistFormOpen.set(true);
  }

  closeWaitlistForm(): void {
    this.waitlistFormOpen.set(false);
    this.waitlistFormError.set(null);
    this.wlFormName = '';
    this.wlFormPartySize = 2;
    this.wlFormPhone = '';
    this.wlFormEmail = '';
    this.wlFormNotifyWhatsapp = false;
    this.wlFormNotifyEmail = false;
  }

  submitWaitlistForm(): void {
    this.waitlistFormError.set(null);
    const name = this.wlFormName.trim();
    if (!name) {
      this.waitlistFormError.set(this.translate.instant('RESERVATIONS.CUSTOMER_NAME'));
      return;
    }
    const phone = this.wlFormPhone.trim();
    const email = this.wlFormEmail.trim();
    if (!phone && !email) {
      this.waitlistFormError.set(this.translate.instant('WAITER_FLOOR.WAITLIST_CONTACT_REQUIRED'));
      return;
    }
    if (phone && !contactPhoneValid(phone)) {
      this.waitlistFormError.set(this.translate.instant('WAITLIST.INVALID_PHONE'));
      return;
    }
    if (email && !contactEmailValid(email)) {
      this.waitlistFormError.set(this.translate.instant('WAITER_FLOOR.WAITLIST_INVALID_EMAIL'));
      return;
    }
    if (this.wlFormPartySize < 1 || this.wlFormPartySize > 99) {
      this.waitlistFormError.set(this.translate.instant('RESERVATIONS.ERROR_PARTY_SIZE_RANGE'));
      return;
    }
    const notifyWa = !!(this.wlFormNotifyWhatsapp && phone);
    const notifyEmail = !!(this.wlFormNotifyEmail && email);
    this.waitlistSubmitting.set(true);
    this.api
      .createWaitingListEntry({
        customer_name: name,
        customer_phone: phone || null,
        customer_email: email || null,
        party_size: this.wlFormPartySize,
        notify_whatsapp: notifyWa,
        notify_email: notifyEmail,
      })
      .subscribe({
        next: () => {
          this.waitlistSubmitting.set(false);
          this.closeWaitlistForm();
          this.showToast(this.translate.instant('WAITER_FLOOR.WAITLIST_ADDED'), 'success');
          this.loadWaitlist(true);
        },
        error: (err) => {
          this.waitlistSubmitting.set(false);
          this.waitlistFormError.set(
            this.apiErr.fromHttpError(err, 'WAITER_FLOOR.WAITLIST_ADD_FAIL'),
          );
        },
      });
  }

  waitlistStatusLabelKey(status: string): string {
    if (status === 'notified') return 'RESERVATIONS.WL_STATUS_NOTIFIED';
    return 'RESERVATIONS.WL_STATUS_WAITING';
  }

  formatWaitlistWait(iso: string | null | undefined): string {
    return this.stripWaitingLabel(iso, this.nowTick());
  }

  waitlistChannelsLabel(w: WaitingListEntry): string {
    const parts: string[] = [];
    if (w.notify_whatsapp) parts.push(this.translate.instant('WAITER_FLOOR.NOTIFY_WHATSAPP'));
    if (w.notify_email) parts.push(this.translate.instant('WAITER_FLOOR.NOTIFY_EMAIL'));
    if (parts.length === 0) return this.translate.instant('WAITER_FLOOR.WAITLIST_CHANNELS_NONE');
    return parts.join(' · ');
  }

  notifyWaitlistEntry(w: WaitingListEntry): void {
    this.waitlistActionId.set(w.id);
    this.api.notifyWaitingListEntry(w.id).subscribe({
      next: (res) => {
        this.waitlistActionId.set(null);
        if (res.marked_only) {
          this.showToast(this.translate.instant('WAITER_FLOOR.WAITLIST_MARKED_NOTIFIED'), 'success');
        } else {
          this.showToast(this.translate.instant('WAITER_FLOOR.WAITLIST_NOTIFIED_OK'), 'success');
        }
        this.loadWaitlist(true);
      },
      error: () => {
        this.waitlistActionId.set(null);
        this.showToast(this.translate.instant('WAITER_FLOOR.WAITLIST_NOTIFY_FAIL'), 'error');
      },
    });
  }

  /** Prefer free tables that fit party size; include reserved if still large enough (#561). */
  availableTablesForWaitlistSeat = computed((): CanvasTable[] => {
    const guest = this.waitlistToSeat();
    if (!guest) return [];
    const party = guest.party_size ?? 1;
    const free = this.tables().filter(
      (t) =>
        t.id != null &&
        this.operationalKey(t) === 'available' &&
        (t.seat_count ?? 0) >= party,
    );
    if (free.length > 0) {
      return [...free].sort(
        (a, b) => (a.seat_count ?? 0) - (b.seat_count ?? 0) || a.name.localeCompare(b.name),
      );
    }
    const reserved = this.tables().filter(
      (t) =>
        t.id != null &&
        this.operationalKey(t) === 'reserved' &&
        (t.seat_count ?? 0) >= party,
    );
    return [...reserved].sort(
      (a, b) => (a.seat_count ?? 0) - (b.seat_count ?? 0) || a.name.localeCompare(b.name),
    );
  });

  seatWaitlistEntry(w: WaitingListEntry): void {
    this.waitlistSeatError.set(null);
    this.waitlistSeatTableId = null;
    this.waitlistToSeat.set(w);
  }

  closeWaitlistSeatModal(): void {
    if (this.waitlistActionId() != null) return;
    this.waitlistToSeat.set(null);
    this.waitlistSeatTableId = null;
    this.waitlistSeatError.set(null);
  }

  confirmWaitlistSeat(): void {
    const w = this.waitlistToSeat();
    const tableId = this.waitlistSeatTableId;
    if (!w || tableId == null) return;
    this.waitlistSeatError.set(null);
    this.waitlistActionId.set(w.id);
    this.api.updateWaitingListStatus(w.id, 'seated', { table_id: tableId }).subscribe({
      next: () => {
        this.waitlistActionId.set(null);
        this.waitlistToSeat.set(null);
        this.waitlistSeatTableId = null;
        this.showToast(this.translate.instant('WAITER_FLOOR.WAITLIST_SEATED_OK'), 'success');
        this.loadWaitlist(true);
        this.refresh(true);
        const table = this.tables().find((t) => t.id === tableId);
        if (table) {
          this.selectTable(table);
        } else {
          this.selectedTableId.set(tableId);
        }
      },
      error: (err) => {
        this.waitlistActionId.set(null);
        this.waitlistSeatError.set(
          this.apiErr.fromHttpError(err, 'WAITER_FLOOR.WAITLIST_SEAT_FAIL'),
        );
      },
    });
  }

  /** Digits-only wa.me URL; null when phone has no usable digits (#558). */
  waitlistWhatsAppUrl(phone: string | null | undefined): string | null {
    const digits = (phone || '').replace(/\D/g, '');
    if (digits.length < 8) return null;
    return `https://wa.me/${digits}`;
  }

  openWaitlistWhatsApp(event: Event, w: WaitingListEntry): void {
    const url = this.waitlistWhatsAppUrl(w.customer_phone);
    if (!url) {
      event.preventDefault();
      this.showToast(this.translate.instant('WAITER_FLOOR.WAITLIST_WHATSAPP_INVALID'), 'error');
    }
  }

  removeWaitlistEntry(w: WaitingListEntry): void {
    this.waitlistActionId.set(w.id);
    this.api.softDeleteWaitingListEntry(w.id).subscribe({
      next: () => {
        this.waitlistActionId.set(null);
        this.waitlistEntries.update((list) => list.filter((e) => e.id !== w.id));
        this.showToast(this.translate.instant('WAITER_FLOOR.WAITLIST_REMOVED_OK'), 'success');
        this.loadWaitlist(true);
      },
      error: () => {
        this.waitlistActionId.set(null);
        this.showToast(this.translate.instant('WAITER_FLOOR.WAITLIST_REMOVE_FAIL'), 'error');
      },
    });
  }

  private tenantTodayYyyyMmDd(d = new Date()): string {
    const tz = this.tenantTimezone()?.trim();
    if (tz) {
      try {
        return new Intl.DateTimeFormat('en-CA', {
          timeZone: tz,
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
        }).format(d);
      } catch {
        // invalid TZ → local
      }
    }
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  }

  /** Epoch ms for reservation_date + reservation_time interpreted in tenant TZ. */
  private reservationStartMs(r: Reservation, tz: string | null): number {
    const ymd = (r.reservation_date || '').slice(0, 10);
    const hms = (r.reservation_time || '00:00').slice(0, 8);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(ymd)) return NaN;
    const time = hms.length >= 5 ? hms : '00:00:00';
    const [ys, ms, ds] = ymd.split('-').map(Number);
    const [hs, mins, secs] = (time.length === 5 ? time + ':00' : time).split(':').map(Number);
    if (!tz) {
      return new Date(ys, ms - 1, ds, hs || 0, mins || 0, secs || 0).getTime();
    }
    return this.zonedLocalToUtcMs(ys, ms, ds, hs || 0, mins || 0, secs || 0, tz);
  }

  private zonedLocalToUtcMs(
    year: number,
    month: number,
    day: number,
    hour: number,
    minute: number,
    second: number,
    timeZone: string,
  ): number {
    let t = Date.UTC(year, month - 1, day, hour, minute, second);
    for (let i = 0; i < 3; i++) {
      const parts = new Intl.DateTimeFormat('en-US', {
        timeZone,
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
        hourCycle: 'h23',
      }).formatToParts(new Date(t));
      const get = (type: string) => Number(parts.find((p) => p.type === type)?.value);
      let h = get('hour');
      if (h === 24) h = 0;
      const asUtc = Date.UTC(get('year'), get('month') - 1, get('day'), h, get('minute'), get('second'));
      const desired = Date.UTC(year, month - 1, day, hour, minute, second);
      t += desired - asUtc;
    }
    return t;
  }

  formatReservationTime(r: Reservation): string {
    const t = (r.reservation_time || '').slice(0, 5);
    return t || '--:--';
  }

  urgencyLabelKey(u: ReservationUrgency): string {
    if (u === 'late') return 'WAITER_FLOOR.URGENCY_LATE';
    if (u === 'due') return 'WAITER_FLOOR.URGENCY_DUE';
    return 'WAITER_FLOOR.URGENCY_SOON';
  }

  capacityLevelLabelKey(level: CapacityLevel | null): string {
    if (level === 'overbooked') return 'WAITER_FLOOR.RESERVATIONS_CAPACITY_OVERBOOKED';
    if (level === 'tight') return 'WAITER_FLOOR.RESERVATIONS_CAPACITY_TIGHT';
    return 'WAITER_FLOOR.RESERVATIONS_CAPACITY_OK';
  }

  stripKindLabelKey(kind: StripCueKind): string {
    if (kind === 'ready') return 'WAITER_FLOOR.STRIP_READY';
    if (kind === 'held') return 'WAITER_FLOOR.STRIP_HELD';
    if (kind === 'payment') return 'WAITER_FLOOR.STRIP_PAYMENT';
    return 'WAITER_FLOOR.STRIP_OPEN_CHECK';
  }

  /** Compact age for strip meta (#546); "—" when timestamp missing/invalid. */
  stripWaitingLabel(iso: string | null | undefined, nowMs: number = this.nowTick()): string {
    return formatElapsedActiveDuration(iso, nowMs) ?? '—';
  }

  selectReservation(row: UpcomingReservationRow): void {
    const id = row.reservation.id;
    if (this.selectedReservationId() === id) {
      this.selectedReservationId.set(null);
      return;
    }
    this.selectedReservationId.set(id);
    this.seatError.set('');
    const tableId = row.reservation.table_id;
    if (tableId == null) return;
    const table = this.tables().find((t) => t.id === tableId);
    if (!table) return;
    if (table.floor_id != null && table.floor_id !== this.selectedFloorId()) {
      this.selectFloor(table.floor_id);
    }
  }

  isTableHighlighted(table: CanvasTable): boolean {
    if (table.id != null && this.selectedTableId() === table.id) return true;
    const selId = this.selectedReservationId();
    if (selId == null || table.id == null) return false;
    const row = this.upcomingReservations().find((r) => r.reservation.id === selId);
    return row?.reservation.table_id === table.id;
  }

  clearTableSelection(): void {
    this.editOrderOpen.set(false);
    this.closeRecentOrder();
    this.focusedOrderId.set(null);
    this.selectedTableId.set(null);
  }

  openEditOrder(): void {
    if (!this.selectedOrder()) return;
    this.editOrderOpen.set(true);
  }

  closeEditOrder(): void {
    this.editOrderOpen.set(false);
  }

  openEmailInvoiceModal(order: Order): void {
    if (order.id == null) return;
    this.resetEmailInvoiceSearchState();
    this.emailInvoiceGuestOpen.set(false);
    this.emailInvoiceOrder.set(order);
    this.emailInvoiceBillingCustomerId = order.billing_customer_id ?? null;
    this.emailInvoiceSelectedCustomer.set(order.billing_customer ?? null);
    this.emailInvoiceTo = (
      order.invoice_email ||
      order.billing_customer?.email ||
      ''
    ).trim();
    this.emailInvoiceSending.set(false);
  }

  closeEmailInvoiceModal(): void {
    this.closeEmailInvoiceGuestForm();
    this.resetEmailInvoiceSearchState();
    this.emailInvoiceOrder.set(null);
    this.emailInvoiceTo = '';
    this.emailInvoiceBillingCustomerId = null;
    this.emailInvoiceSelectedCustomer.set(null);
    this.emailInvoiceSending.set(false);
  }

  emailInvoiceCustomerMeta(c: BillingCustomer): string {
    const parts = [c.email, c.tax_id].map((p) => (p || '').trim()).filter(Boolean);
    return parts.join(' · ');
  }

  onEmailInvoiceSearchChange(value: string): void {
    this.emailInvoiceSearch = value;
    if (this.emailInvoiceSearchTimer) clearTimeout(this.emailInvoiceSearchTimer);
    this.emailInvoiceSearchSub?.unsubscribe();
    const term = (value || '').trim();
    if (term.length < 2) {
      this.emailInvoiceSearchResults.set([]);
      this.emailInvoiceSearching.set(false);
      return;
    }
    this.emailInvoiceSearching.set(true);
    this.emailInvoiceSearchTimer = setTimeout(() => {
      this.emailInvoiceSearchSub = this.api.getBillingCustomers(term).subscribe({
        next: (list) => {
          this.emailInvoiceSearchResults.set(list.slice(0, 12));
          this.emailInvoiceSearching.set(false);
        },
        error: () => {
          this.emailInvoiceSearchResults.set([]);
          this.emailInvoiceSearching.set(false);
        },
      });
    }, 280);
  }

  selectEmailInvoiceCustomer(c: BillingCustomer): void {
    this.emailInvoiceSelectedCustomer.set(c);
    this.emailInvoiceBillingCustomerId = c.id;
    const email = (c.email || '').trim();
    if (email) this.emailInvoiceTo = email;
    this.emailInvoiceSearch = '';
    this.emailInvoiceSearchResults.set([]);
    this.emailInvoiceSearching.set(false);
  }

  clearEmailInvoiceCustomer(): void {
    this.emailInvoiceSelectedCustomer.set(null);
    this.emailInvoiceBillingCustomerId = null;
  }

  applyOrderInvoiceEmailChip(order: Order): void {
    const email = (order.invoice_email || '').trim();
    if (!email) return;
    this.emailInvoiceTo = email;
  }

  openEmailInvoiceGuestForm(): void {
    const order = this.emailInvoiceOrder();
    if (!order) return;
    const selected = this.emailInvoiceSelectedCustomer();
    this.guestFormName = (selected?.name || '').trim();
    this.guestFormEmail = (this.emailInvoiceTo || selected?.email || order.invoice_email || '').trim();
    this.guestFormPhone = (selected?.phone || '').trim();
    this.guestFormCompany = (selected?.company_name || '').trim();
    this.guestFormTaxId = (selected?.tax_id || '').trim();
    this.guestFormAddress = (selected?.address || '').trim();
    this.emailInvoiceGuestError.set(null);
    this.emailInvoiceGuestSaving.set(false);
    this.emailInvoiceGuestOpen.set(true);
  }

  closeEmailInvoiceGuestForm(): void {
    this.emailInvoiceGuestOpen.set(false);
    this.emailInvoiceGuestSaving.set(false);
    this.emailInvoiceGuestError.set(null);
  }

  submitEmailInvoiceGuestForm(): void {
    const order = this.emailInvoiceOrder();
    if (!order?.id) return;
    const name = (this.guestFormName || '').trim();
    const email = (this.guestFormEmail || '').trim();
    if (!name) {
      this.emailInvoiceGuestError.set(this.translate.instant('WAITER_FLOOR.EMAIL_INVOICE_GUEST_NAME_REQUIRED'));
      return;
    }
    if (!contactEmailValid(email)) {
      this.emailInvoiceGuestError.set(this.translate.instant('ORDERS.EMAIL_INVOICE_INVALID'));
      return;
    }
    const phone = (this.guestFormPhone || '').trim();
    if (phone && !contactPhoneValid(phone)) {
      this.emailInvoiceGuestError.set(this.translate.instant('WAITER_FLOOR.EMAIL_INVOICE_GUEST_PHONE_INVALID'));
      return;
    }

    const applyLocalOnly = () => {
      this.emailInvoiceTo = email;
      this.emailInvoiceSelectedCustomer.set(null);
      this.emailInvoiceBillingCustomerId = null;
      this.closeEmailInvoiceGuestForm();
    };

    const user = this.api.getCurrentUser();
    const canWrite = this.permissions.hasPermission(user, 'billing_customer:write');
    if (!canWrite) {
      applyLocalOnly();
      return;
    }

    this.emailInvoiceGuestSaving.set(true);
    this.emailInvoiceGuestError.set(null);
    const payload = {
      name,
      email,
      phone: phone || undefined,
      company_name: (this.guestFormCompany || '').trim() || undefined,
      tax_id: (this.guestFormTaxId || '').trim() || undefined,
      address: (this.guestFormAddress || '').trim() || undefined,
    };

    const afterCustomer = (customer: BillingCustomer) => {
      this.api.setOrderBillingCustomer(order.id!, customer.id).subscribe({
        next: () => {
          this.emailInvoiceGuestSaving.set(false);
          this.emailInvoiceSelectedCustomer.set(customer);
          this.emailInvoiceBillingCustomerId = customer.id;
          this.emailInvoiceTo = (customer.email || email).trim();
          this.openOrders.update((list) =>
            list.map((o) =>
              o.id === order.id
                ? { ...o, billing_customer_id: customer.id, billing_customer: customer }
                : o,
            ),
          );
          this.closeEmailInvoiceGuestForm();
        },
        error: () => {
          // Customer saved; still return to send dialog even if order link failed.
          this.emailInvoiceGuestSaving.set(false);
          this.emailInvoiceSelectedCustomer.set(customer);
          this.emailInvoiceBillingCustomerId = customer.id;
          this.emailInvoiceTo = (customer.email || email).trim();
          this.showToast(this.translate.instant('WAITER_FLOOR.EMAIL_INVOICE_GUEST_LINK_FAIL'), 'error');
          this.closeEmailInvoiceGuestForm();
        },
      });
    };

    // Guest form is the "not listed" path: always create a new billing customer.
    this.api.createBillingCustomer(payload).subscribe({
      next: (customer) => afterCustomer(customer),
      error: (err: unknown) => {
        this.emailInvoiceGuestSaving.set(false);
        const detail = (err as { error?: { detail?: unknown } })?.error?.detail;
        this.emailInvoiceGuestError.set(
          typeof detail === 'string' && detail.trim()
            ? detail
            : this.translate.instant('WAITER_FLOOR.EMAIL_INVOICE_GUEST_SAVE_FAIL'),
        );
      },
    });
  }

  private resetEmailInvoiceSearchState(): void {
    if (this.emailInvoiceSearchTimer) clearTimeout(this.emailInvoiceSearchTimer);
    this.emailInvoiceSearchTimer = null;
    this.emailInvoiceSearchSub?.unsubscribe();
    this.emailInvoiceSearchSub = undefined;
    this.emailInvoiceSearch = '';
    this.emailInvoiceSearchResults.set([]);
    this.emailInvoiceSearching.set(false);
  }

  sendEmailInvoice(): void {
    const order = this.emailInvoiceOrder();
    if (!order?.id) return;
    const toEmail = (this.emailInvoiceTo || '').trim();
    if (!contactEmailValid(toEmail)) {
      this.showToast(this.translate.instant('ORDERS.EMAIL_INVOICE_INVALID'), 'error');
      return;
    }
    this.emailInvoiceSending.set(true);
    const billingCustomerId =
      this.emailInvoiceBillingCustomerId ?? order.billing_customer_id ?? null;
    this.api
      .sendOrderInvoiceEmail(order.id, {
        to_email: toEmail,
        billing_customer_id: billingCustomerId,
      })
      .subscribe({
        next: (res) => {
          this.emailInvoiceSending.set(false);
          const selected = this.emailInvoiceSelectedCustomer();
          this.openOrders.update((list) =>
            list.map((o) =>
              o.id === order.id
                ? {
                    ...o,
                    invoice_email: res.to_email,
                    invoice_email_sent_at: res.sent_at,
                    billing_customer_id: billingCustomerId ?? o.billing_customer_id,
                    billing_customer: selected ?? o.billing_customer,
                  }
                : o,
            ),
          );
          this.showToast(
            this.translate.instant(
              res.already_sent ? 'ORDERS.EMAIL_INVOICE_RESENT' : 'ORDERS.EMAIL_INVOICE_SENT',
            ),
            'success',
          );
          this.closeEmailInvoiceModal();
        },
        error: (err: unknown) => {
          this.emailInvoiceSending.set(false);
          const detail = (err as { error?: { detail?: unknown } })?.error?.detail;
          const msg =
            typeof detail === 'string' && detail.trim()
              ? detail
              : this.translate.instant('ORDERS.EMAIL_INVOICE_FAILED');
          this.showToast(msg, 'error');
        },
      });
  }

  onStripCueClick(cue: StripCue): void {
    if (cue.tableId == null) return;
    const table = this.tables().find((t) => t.id === cue.tableId);
    if (!table || table.id == null) return;
    // Avoid toggle-off when already selected so ready cues can open the editor.
    this.selectedTableId.set(table.id);
    this.selectedReservationId.set(null);
    // Resolve the cue's order even when the table has no active_order_id (#548).
    this.focusedOrderId.set(cue.orderId != null && cue.orderId > 0 ? cue.orderId : null);
    if (table.floor_id != null && table.floor_id !== this.selectedFloorId()) {
      this.selectFloor(table.floor_id);
    }
    if (cue.kind === 'ready' || cue.kind === 'held' || cue.kind === 'open_check') {
      this.editOrderOpen.set(true);
    } else if (cue.kind === 'payment') {
      const order = this.selectedOrder();
      if (order && this.canPayOrder(order)) {
        this.openPayOrder(order);
      }
    }
  }

  selectTable(table: CanvasTable): void {
    if (table.id == null) return;
    if (this.selectedTableId() === table.id) {
      this.editOrderOpen.set(false);
      this.closeRecentOrder();
      this.focusedOrderId.set(null);
      this.selectedTableId.set(null);
      return;
    }
    this.editOrderOpen.set(false);
    this.closeRecentOrder();
    this.focusedOrderId.set(null);
    this.selectedTableId.set(table.id);
    this.selectedReservationId.set(null);
    if (table.floor_id != null && table.floor_id !== this.selectedFloorId()) {
      this.selectFloor(table.floor_id);
    }
  }

  seatReservation(r: Reservation, event: Event): void {
    event.preventDefault();
    event.stopPropagation();
    if (!this.canSeatReservation(r) || r.table_id == null) return;
    this.seatError.set('');
    this.seatingReservationId.set(r.id);
    const tableId = r.table_id;
    this.api.seatReservation(r.id, tableId).subscribe({
      next: () => {
        this.seatingReservationId.set(null);
        this.selectedReservationId.set(null);
        this.loadReservations(true);
        this.refresh(true);
        const table = this.tables().find((t) => t.id === tableId);
        if (table) {
          this.selectTable(table);
        } else {
          this.selectedTableId.set(tableId);
        }
      },
      error: (err) => {
        this.seatingReservationId.set(null);
        this.seatError.set(this.apiErr.fromHttpError(err, 'RESERVATIONS.ERROR_FAILED_SEAT'));
      },
    });
  }

  operationalKey(table: CanvasTable): TableOperationalStatus {
    const op = table.operational_status as string | undefined;
    if (op === 'bill_issued') return 'ready_to_serve';
    if (op) return op as TableOperationalStatus;
    if (table.status === 'reserved') return 'reserved';
    if (table.status === 'occupied') return 'occupied';
    return 'available';
  }

  operationalLabelKey(table: CanvasTable): string {
    const key = this.operationalKey(table);
    const map: Record<TableOperationalStatus, string> = {
      available: 'TABLES.OP_AVAILABLE',
      reserved: 'TABLES.OP_RESERVED',
      occupied: 'TABLES.OP_OCCUPIED',
      open_order: 'TABLES.OP_OPEN_ORDER',
      ready_to_serve: 'TABLES.OP_READY_TO_SERVE',
    };
    return map[key];
  }

  private opColors(key: TableOperationalStatus): { fill: string; stroke: string } {
    const map: Record<TableOperationalStatus, { fill: string; stroke: string }> = {
      available: { fill: '#374151', stroke: '#9ca3af' },
      reserved: { fill: '#92400e', stroke: '#fbbf24' },
      occupied: { fill: '#065f46', stroke: '#34d399' },
      open_order: { fill: '#1e40af', stroke: '#93c5fd' },
      ready_to_serve: { fill: '#5b21b6', stroke: '#c4b5fd' },
    };
    return map[key];
  }

  tableSurfaceFill(table: CanvasTable): string {
    return this.opColors(this.operationalKey(table)).fill;
  }

  tableSurfaceStroke(table: CanvasTable): string {
    if (table.table_group_id) return '#a855f7';
    return this.opColors(this.operationalKey(table)).stroke;
  }

  tableCaptionFill(table: CanvasTable): string {
    return this.operationalKey(table) === 'reserved' ? '#fef3c7' : '#f9fafb';
  }

  tableGroupTransform(table: CanvasTable): string {
    const { x, y } = tableCenter(table);
    return `translate(${x},${y})`;
  }

  decorationGroupTransform(d: FloorDecoration): string {
    return decorationTransform(d);
  }

  plantOuterRadius(d: FloorDecoration): number {
    return Math.max(d.width, d.height) / 2;
  }

  plantMidRadius(d: FloorDecoration): number {
    return Math.max(d.width, d.height) / 2.6;
  }

  plantInnerRadius(d: FloorDecoration): number {
    return Math.max(d.width, d.height) / 5;
  }

  shapeWidth(table: CanvasTable): number {
    if (table.width != null && table.width > 0) return table.width;
    if (table.shape === 'circle') return 80;
    if (table.shape === 'oval') return 120;
    if (table.shape === 'bar') return 160;
    return 100;
  }

  shapeHeight(table: CanvasTable): number {
    if (table.height != null && table.height > 0) return table.height;
    if (table.shape === 'circle') return 80;
    if (table.shape === 'oval') return 70;
    if (table.shape === 'bar') return 40;
    if (table.shape === 'booth') return 80;
    return 70;
  }

  tableCaptionName(table: CanvasTable): string {
    const raw = (table.name || '').trim();
    if (raw.length <= 14) return raw || '?';
    return raw.slice(0, 12) + '…';
  }

  tableMetaLine(table: CanvasTable): string {
    const seats = table.group_seat_total ?? table.seat_count ?? 0;
    return `— ${seats}`;
  }

  tableCovers(table: CanvasTable): number {
    return table.group_seat_total ?? table.seat_count ?? 0;
  }

  openDuration(table: CanvasTable): string | null {
    return formatElapsedActiveDuration(table.activated_at, this.nowTick());
  }

  paymentStatusKey(table: CanvasTable): TablePaymentStatus {
    return table.payment_status ?? 'none';
  }

  showPaymentChip(table: CanvasTable): boolean {
    const p = this.paymentStatusKey(table);
    return p === 'pending' || p === 'paid';
  }

  paymentChipFill(table: CanvasTable): string {
    return this.paymentStatusKey(table) === 'paid' ? '#059669' : '#ea580c';
  }

  paymentChipLabelKey(table: CanvasTable): string {
    return this.paymentStatusKey(table) === 'paid' ? 'TABLES.PAID' : 'TABLES.PAYMENT_PENDING';
  }

  getWaiterInitials(table: CanvasTable): string | null {
    const name = table.effective_waiter_name || table.assigned_waiter_name;
    if (!name) return null;
    const parts = name.trim().split(/\s+/);
    if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    return name.substring(0, 2).toUpperCase();
  }

  getWaiterColor(table: CanvasTable): string {
    const id = table.effective_waiter_id || table.assigned_waiter_id || 0;
    return WAITER_COLORS[id % WAITER_COLORS.length];
  }

  /** Instant-save assign/clear via PUT /tables/{id}/assign-waiter (#560). */
  onWaiterAssign(event: Event): void {
    const select = event.target as HTMLSelectElement;
    const waiterId = select.value ? Number(select.value) : null;
    const table = this.selectedTable();
    if (!table?.id || this.assigningWaiter()) return;
    this.assigningWaiter.set(true);
    this.api.assignWaiterToTable(table.id, waiterId).subscribe({
      next: (res: {
        assigned_waiter_id?: number | null;
        assigned_waiter_name?: string | null;
      }) => {
        const assignedId = res.assigned_waiter_id ?? null;
        const assignedName = res.assigned_waiter_name ?? null;
        let effectiveId = assignedId;
        let effectiveName = assignedName;
        if (!assignedId) {
          const floor = this.floors().find((f) => f.id === table.floor_id);
          effectiveId = floor?.default_waiter_id ?? null;
          effectiveName = floor?.default_waiter_name ?? null;
        }
        this.tables.update((tables) =>
          tables.map((t) =>
            t.id === table.id
              ? {
                  ...t,
                  assigned_waiter_id: assignedId,
                  assigned_waiter_name: assignedName,
                  effective_waiter_id: effectiveId,
                  effective_waiter_name: effectiveName,
                }
              : t,
          ),
        );
        this.assigningWaiter.set(false);
        this.showToast(this.translate.instant('WAITER_FLOOR.ASSIGN_WAITER_OK'), 'success');
      },
      error: (err: { error?: unknown; status?: number }) => {
        this.assigningWaiter.set(false);
        // Restore select to current assigned value after a failed change.
        const current = this.selectedTable()?.assigned_waiter_id;
        select.value = current != null ? String(current) : '';
        this.showToast(
          this.apiErr.fromHttpError(err, 'WAITER_FLOOR.ASSIGN_WAITER_FAIL'),
          'error',
        );
      },
    });
  }

  tableAriaLabel(table: CanvasTable): string {
    const name = table.name || `#${table.id}`;
    const status = this.operationalKey(table);
    const dur = this.openDuration(table);
    return dur ? `${name}, ${status}, ${dur}` : `${name}, ${status}`;
  }

  formatCents(cents: number | null | undefined): string {
    const n = typeof cents === 'number' ? cents : 0;
    return (n / 100).toFixed(2);
  }

  activeItemCount(order: Order): number {
    return (order.items || []).filter(
      (i) => !i.removed_by_customer && i.status !== 'cancelled' && i.status !== 'delivered',
    ).length;
  }

  readyItemCount(order: Order): number {
    return (order.items || []).filter(
      (i) => !i.removed_by_customer && i.status === 'ready',
    ).length;
  }

  orderLinesPreview(order: Order) {
    return (order.items || [])
      .filter((i) => !i.removed_by_customer && i.status !== 'cancelled')
      .slice(0, 8);
  }

  orderLinesEditable(order: Order): OrderItem[] {
    return (order.items || []).filter((i) => !i.removed_by_customer && i.status !== 'cancelled');
  }

  itemStatusLabel(status: string | null | undefined): string {
    if (!status) return '—';
    const key = `ITEM_STATUS.${status}`;
    const translated = this.translate.instant(key);
    return translated !== key ? translated : status;
  }

  canDeliverItem(item: OrderItem): boolean {
    return (
      this.canUpdateItemStatus() &&
      item.id != null &&
      item.status === 'ready' &&
      !item.held &&
      !item.removed_by_customer
    );
  }

  markItemDelivered(orderId: number, item: OrderItem): void {
    if (!this.canDeliverItem(item) || item.id == null) return;
    this.deliveringItemId.set(item.id);
    this.api.updateOrderItemStatus(orderId, item.id, 'delivered').subscribe({
      next: () => {
        this.deliveringItemId.set(null);
        this.showToast(this.translate.instant('WAITER_FLOOR.DELIVERED_OK'), 'success');
        this.refresh(true);
      },
      error: (err) => {
        this.deliveringItemId.set(null);
        this.showToast(
          this.apiErr.fromHttpError(err, 'WAITER_FLOOR.DELIVERED_FAIL'),
          'error',
        );
      },
    });
  }

  markAllReadyDelivered(order: Order): void {
    if (!this.canUpdateItemStatus() || order.id == null) return;
    const ready = this.orderLinesEditable(order).filter(
      (i) => i.id != null && i.status === 'ready' && !i.held,
    );
    if (ready.length === 0) return;
    const itemIds = ready.map((i) => i.id!).filter((id) => id != null);
    this.deliveringAll.set(true);
    this.api.markOrderItemsDelivered(order.id, itemIds).subscribe({
      next: () => {
        this.deliveringAll.set(false);
        this.showToast(
          this.translate.instant('WAITER_FLOOR.DELIVERED_ALL_OK', { count: itemIds.length }),
          'success',
        );
        this.refresh(true);
      },
      error: (err) => {
        this.deliveringAll.set(false);
        this.showToast(
          this.apiErr.fromHttpError(err, 'WAITER_FLOOR.DELIVERED_FAIL'),
          'error',
        );
      },
    });
  }

  /**
   * Counter handoff (#554): same path as staff Orders ready → completed
   * (`PUT /orders/{id}/status` with status=completed; remaps active lines to delivered).
   */
  markOrderPickedUp(order: Order): void {
    if (!this.canMarkPickedUp(order) || order.id == null) return;
    this.markingPickedUp.set(true);
    this.api.updateOrderStatus(order.id, 'completed').subscribe({
      next: () => {
        this.markingPickedUp.set(false);
        this.showToast(this.translate.instant('WAITER_FLOOR.PICKED_UP_OK'), 'success');
        this.editOrderOpen.set(false);
        this.refresh(true);
      },
      error: (err) => {
        this.markingPickedUp.set(false);
        this.showToast(
          this.apiErr.fromHttpError(err, 'WAITER_FLOOR.PICKED_UP_FAIL'),
          'error',
        );
      },
    });
  }

  /** Thin wrapper around shell `StaffToastService` (#563). */
  showToast(message: string, type: 'success' | 'error'): void {
    this.staffToast.show(message, type);
  }

  fullOrdersQueryParams(table: CanvasTable): Record<string, number> {
    const target = this.staffOrderTarget(table);
    if (target) {
      return { focusOrder: target.orderId, table: table.id! };
    }
    return { focusTableId: table.id!, table: table.id! };
  }

  private clampRecentOrdersLimit(raw: number | null | undefined): number {
    const n = typeof raw === 'number' && Number.isFinite(raw) ? Math.trunc(raw) : 5;
    return Math.max(0, Math.min(20, n));
  }

  /**
   * New order for empty table (#547): same staff-menu create flow as Tables / Orders.
   * Opens menu in a new tab so Waiter floor stays open.
   */
  startNewOrder(table: CanvasTable): void {
    if (!this.canOpenStaffOrders() || table.id == null || this.newOrderOpening()) return;
    this.newOrderOpening.set(true);
    this.api.getStaffMenuToken(table.id).subscribe({
      next: (res) => {
        this.newOrderOpening.set(false);
        const url = `${window.location.origin}/menu/${res.table_token}?staff_access=${encodeURIComponent(res.token)}`;
        window.open(url, '_blank');
      },
      error: (err) => {
        this.newOrderOpening.set(false);
        this.showToast(this.apiErr.fromHttpError(err, 'ORDERS.OPEN_MENU_ERROR'), 'error');
      },
    });
  }

  /**
   * Free now (#564): one tap closes a paid table session via POST /tables/{id}/close.
   * No confirm when already paid; toast + floor refresh.
   */
  freeNow(table: CanvasTable): void {
    if (!this.canFreeNow(table) || table.id == null || this.freeingTable()) return;
    const tableId = table.id;
    this.freeingTable.set(true);
    this.api.closeTable(tableId).subscribe({
      next: () => {
        this.freeingTable.set(false);
        this.tables.update((list) =>
          list.map((t) =>
            t.id === tableId
              ? {
                  ...t,
                  is_active: false,
                  order_pin: null,
                  active_order_id: null,
                  payment_status: 'none',
                  activated_at: null,
                }
              : t,
          ),
        );
        this.showToast(this.translate.instant('WAITER_FLOOR.FREE_NOW_OK'), 'success');
        this.refresh(true);
      },
      error: (err) => {
        this.freeingTable.set(false);
        this.showToast(this.apiErr.fromHttpError(err, 'WAITER_FLOOR.FREE_NOW_FAIL'), 'error');
      },
    });
  }

  /** Open unpaid/in-flight check for table detail (excludes paid so Free now + New order show). */
  private isOpenCheckOrder(order: Order): boolean {
    const s = (order.status || '').toLowerCase();
    return s !== 'paid' && s !== 'cancelled';
  }

  formatOrderShortTime(iso: string | null | undefined): string {
    if (!iso) return '—';
    try {
      const raw =
        iso.endsWith('Z') || iso.includes('+') || iso.includes('-', 10) ? iso : `${iso}Z`;
      const d = new Date(raw);
      if (Number.isNaN(d.getTime())) return '—';
      return d.toLocaleString(undefined, { dateStyle: 'short', timeStyle: 'short' });
    } catch {
      return '—';
    }
  }

  orderHistorySummary(order: Order): string {
    const lines = (order.items || [])
      .filter((i) => !i.removed_by_customer && i.status !== 'cancelled')
      .slice(0, 2)
      .map((i) => `${i.quantity}× ${i.product_name}`);
    if (lines.length === 0) return `#${order.id}`;
    const more =
      (order.items || []).filter((i) => !i.removed_by_customer && i.status !== 'cancelled')
        .length > 2;
    return more ? `${lines.join(', ')}…` : lines.join(', ');
  }

  /** History row tap: stay on the floor and open the order summary (#645). */
  openRecentOrder(order: Order, _table: CanvasTable): void {
    if (order.id == null) return;
    this.recentOrderPopover.set(order);
  }

  closeRecentOrder(): void {
    this.recentOrderPopover.set(null);
    this.recentOrderPrinting.set(false);
  }

  recentOrderLines(order: Order): OrderItem[] {
    return (order.items || []).filter((i) => !i.removed_by_customer && i.status !== 'cancelled');
  }

  orderStatusLabel(status: string | null | undefined): string {
    if (!status) return '—';
    const key = `ORDER_STATUS.${status}`;
    const translated = this.translate.instant(key);
    return translated !== key ? translated : status;
  }

  recentOrderOrdersQuery(order: Order): Record<string, number> {
    const params: Record<string, number> = {};
    if (order.id != null) params['focusOrder'] = order.id;
    const tableId = order.table_id ?? this.selectedTable()?.id;
    if (tableId != null) params['table'] = tableId;
    return params;
  }

  /**
   * Same print path as staff Orders: issue a fiscal invoice when the tenant is in
   * test/live mode, then open the shared HTML invoice (#645).
   */
  printRecentOrderInvoice(): void {
    const order = this.recentOrderDetail();
    if (!order?.id || this.recentOrderPrinting()) return;
    const customer = order.billing_customer ?? null;
    const settings = this.tenantSettingsCache();
    const finish = (fi: FiscalInvoicePublic | null) => {
      void this.invoicePrint
        .printInvoice({
          order,
          billingCustomer: customer,
          fiscalMeta: fi,
          settings,
          currencyCode: this.currencyCode(),
          currencySymbol: this.currencySymbol(),
        })
        .finally(() => this.recentOrderPrinting.set(false));
    };
    const mode = (settings?.fiscal_mode || '').toString();
    if (mode === 'test' || mode === 'live') {
      this.recentOrderPrinting.set(true);
      this.api.issueOrderFiscalInvoice(order.id).subscribe({
        next: (fi) => finish(fi),
        error: (err: { error?: { detail?: unknown } }) => {
          this.recentOrderPrinting.set(false);
          const detail = err?.error?.detail;
          this.showToast(
            typeof detail === 'string' && detail.trim()
              ? detail
              : this.translate.instant('ORDERS.FISCAL_ISSUE_FAILED'),
            'error',
          );
        },
      });
      return;
    }
    this.recentOrderPrinting.set(true);
    finish(null);
  }

  /** True when order is tied to this table or a joined group member. */
  private orderBelongsToTable(order: Order, table: CanvasTable): boolean {
    if (table.id == null) return false;
    if (order.table_id === table.id) return true;
    if (table.active_order_id != null && order.id === table.active_order_id) return true;
    const memberIds = table.group_member_ids ?? [];
    if (order.table_id != null && memberIds.includes(order.table_id)) return true;
    for (const id of memberIds) {
      if (id == null || id === table.id) continue;
      const sib = this.tables().find((t) => t.id === id);
      if (sib?.active_order_id != null && order.id === sib.active_order_id) return true;
    }
    return false;
  }

  private staffOrderTarget(table: CanvasTable): { orderId: number; tableId: number } | null {
    if (table.id == null) return null;
    if (table.active_order_id != null && table.active_order_id > 0) {
      return { orderId: table.active_order_id, tableId: table.id };
    }
    const memberIds = table.group_member_ids ?? [];
    for (const id of memberIds) {
      if (id == null || id === table.id) continue;
      const sib = this.tables().find((t) => t.id === id);
      const sibOrderId = sib?.active_order_id;
      if (sib?.id != null && sibOrderId != null && sibOrderId > 0) {
        return { orderId: sibOrderId, tableId: sib.id };
      }
    }
    // Fallback when canvas table has no active_order_id but an open order is linked (#548).
    const byTable = this.openOrders().find(
      (o) =>
        o.id != null &&
        o.table_id === table.id &&
        o.status !== 'cancelled' &&
        o.status !== 'paid' &&
        o.status !== 'completed',
    );
    if (byTable?.id != null) {
      return { orderId: byTable.id, tableId: table.id };
    }
    return null;
  }

  onTableTap(event: Event, table: CanvasTable): void {
    event.preventDefault();
    event.stopPropagation();
    if (Date.now() < this.suppressTapUntil) return;
    if (table.id == null) return;
    // Stay on /waiter: select table for in-place detail (#528).
    this.selectTable(table);
  }

  onCanvasPointerDown(event: PointerEvent): void {
    if (event.button !== 0) return;
    const target = event.target as Element | null;
    if (target?.closest?.('.table-group')) return;
    if (target?.closest?.('.zoom-controls')) return;
    this.isPanning = true;
    this.panStartX = event.clientX;
    this.panStartY = event.clientY;
    this.panOriginX = this.panX();
    this.panOriginY = this.panY();
    (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
  }

  @HostListener('document:pointermove', ['$event'])
  onPointerMove(event: PointerEvent): void {
    if (!this.isPanning) return;
    const dx = event.clientX - this.panStartX;
    const dy = event.clientY - this.panStartY;
    if (Math.abs(dx) + Math.abs(dy) > 6) {
      this.suppressTapUntil = Date.now() + 250;
    }
    const scale = this.zoom();
    this.panX.set(this.panOriginX - dx / scale);
    this.panY.set(this.panOriginY - dy / scale);
  }

  @HostListener('document:pointerup')
  @HostListener('document:pointercancel')
  onPointerUp(): void {
    if (this.isPanning && Date.now() >= this.suppressTapUntil && this.selectedTableId() != null) {
      // Plain background click (no drag) clears selection.
      this.editOrderOpen.set(false);
      this.closeRecentOrder();
      this.focusedOrderId.set(null);
      this.selectedTableId.set(null);
    }
    if (this.isPanning) {
      this.schedulePersistView();
    }
    this.isPanning = false;
  }

  onCanvasWheel(event: WheelEvent): void {
    event.preventDefault();
    const delta = event.deltaY > 0 ? -0.1 : 0.1;
    this.zoom.set(Math.min(2.5, Math.max(0.5, this.zoom() + delta)));
    this.schedulePersistView();
  }

  zoomIn(): void {
    this.zoom.set(Math.min(2.5, this.zoom() + 0.15));
    this.schedulePersistView();
  }

  zoomOut(): void {
    this.zoom.set(Math.max(0.5, this.zoom() - 0.15));
    this.schedulePersistView();
  }

  /** Reset zoom/pan to default and clear saved position for the current floor (#530). */
  resetView(): void {
    const def = this.viewPrefs.defaultView();
    this.applyView(def);
    const floorId = this.selectedFloorId();
    const { tenantId, userId } = this.prefScope();
    this.clearPersistTimer();
    this.viewPrefs.clearView(tenantId, userId, floorId);
  }

  private prefScope(): { tenantId: number | null; userId: number | null } {
    const user = this.api.getCurrentUser();
    return {
      tenantId: user?.tenant_id ?? null,
      userId: user?.id ?? null,
    };
  }

  private applyView(view: WaiterFloorViewState): void {
    this.panX.set(view.panX);
    this.panY.set(view.panY);
    this.zoom.set(view.zoom);
  }

  private applyRestoredViewForFloor(floorId: number): void {
    const { tenantId, userId } = this.prefScope();
    const saved = this.viewPrefs.readView(tenantId, userId, floorId);
    this.applyView(saved ?? this.viewPrefs.defaultView());
    this.viewRestored = true;
  }

  private persistLastFloor(floorId: number): void {
    const { tenantId, userId } = this.prefScope();
    this.viewPrefs.writeLastFloorId(tenantId, userId, floorId);
  }

  private currentView(): WaiterFloorViewState {
    return { panX: this.panX(), panY: this.panY(), zoom: this.zoom() };
  }

  private schedulePersistView(): void {
    if (!this.viewRestored) return;
    this.clearPersistTimer();
    this.viewPersistTimer = setTimeout(() => this.flushViewPreference(), VIEW_PREF_DEBOUNCE_MS);
  }

  private clearPersistTimer(): void {
    if (this.viewPersistTimer != null) {
      clearTimeout(this.viewPersistTimer);
      this.viewPersistTimer = null;
    }
  }

  private flushViewPreference(): void {
    this.clearPersistTimer();
    if (!this.viewRestored) return;
    const floorId = this.selectedFloorId();
    if (floorId == null) return;
    const { tenantId, userId } = this.prefScope();
    this.viewPrefs.writeView(tenantId, userId, floorId, this.currentView());
    this.persistLastFloor(floorId);
  }
}
