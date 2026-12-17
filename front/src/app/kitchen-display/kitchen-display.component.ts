import {
  Component,
  inject,
  signal,
  computed,
  OnInit,
  OnDestroy,
  AfterViewInit,
  ChangeDetectionStrategy,
  ViewChild,
  ElementRef,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import {
  ApiService,
  KitchenDisplaySettings,
  KitchenStation,
  Order,
  OrderItem,
  OrderLineModifiers,
} from '../services/api.service';
import { AudioService } from '../services/audio.service';
import { PermissionService } from '../services/permission.service';
import { Subscription } from 'rxjs';
import { FocusFirstInputDirective } from '../shared/focus-first-input.directive';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';

const REFRESH_INTERVAL_MS = 15000;
const SOUND_STORAGE_KEY = 'kitchen-display-sound';

function defaultKitchenDisplaySettings(): KitchenDisplaySettings {
  return {
    yellow_minutes: 5,
    orange_minutes: 10,
    red_minutes: 15,
    sla_threshold_mode: 'absolute',
    sla_ticket_aggregation: 'max_line',
    yellow_percent: 70,
    orange_percent: 90,
    red_percent: 100,
    expected_prep_by_category: {},
    course_pacing_enabled: false,
  };
}

type FullscreenCapableElement = HTMLElement & {
  webkitRequestFullscreen?: () => Promise<void> | void;
  mozRequestFullScreen?: () => Promise<void> | void;
  msRequestFullscreen?: () => Promise<void> | void;
};

type FullscreenDocument = Document & {
  webkitFullscreenElement?: Element | null;
  mozFullScreenElement?: Element | null;
  msFullscreenElement?: Element | null;
  webkitExitFullscreen?: () => Promise<void> | void;
  mozCancelFullScreen?: () => Promise<void> | void;
  msExitFullscreen?: () => Promise<void> | void;
};

function getFullscreenElement(): Element | null {
  const d = document as FullscreenDocument;
  return (
    document.fullscreenElement ??
    d.webkitFullscreenElement ??
    d.mozFullScreenElement ??
    d.msFullscreenElement ??
    null
  );
}

function requestFullscreenOnElement(el: HTMLElement): Promise<void> | void {
  const e = el as FullscreenCapableElement;
  if (typeof e.requestFullscreen === 'function') {
    return e.requestFullscreen();
  }
  if (typeof e.webkitRequestFullscreen === 'function') {
    return Promise.resolve(e.webkitRequestFullscreen());
  }
  if (typeof e.mozRequestFullScreen === 'function') {
    return Promise.resolve(e.mozRequestFullScreen());
  }
  if (typeof e.msRequestFullscreen === 'function') {
    return Promise.resolve(e.msRequestFullscreen());
  }
}

function exitDocumentFullscreen(): Promise<void> | void {
  const d = document as FullscreenDocument;
  if (typeof document.exitFullscreen === 'function') {
    return document.exitFullscreen();
  }
  if (typeof d.webkitExitFullscreen === 'function') {
    return Promise.resolve(d.webkitExitFullscreen());
  }
  if (typeof d.mozCancelFullScreen === 'function') {
    return Promise.resolve(d.mozCancelFullScreen());
  }
  if (typeof d.msExitFullscreen === 'function') {
    return Promise.resolve(d.msExitFullscreen());
  }
}

/** Category filter: kitchen = main course only, bar = beverages only. */
const VIEW_CATEGORY: Record<string, string> = {
  kitchen: 'Main Course',
  bar: 'Beverages',
};

@Component({
  selector: 'app-kitchen-display',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe, TranslateDirective, FormsModule, FocusFirstInputDirective],
  template: `
    <div class="kitchen-view" #kitchenRoot>
      <header class="kitchen-header">
        <a routerLink="/staff/orders" class="back-link">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polyline points="15,18 9,12 15,6"/>
          </svg>
          {{ 'KITCHEN_DISPLAY.BACK_TO_ORDERS' | translate }}
        </a>
        <h1 class="kitchen-title">{{ pageTitle() }}</h1>
        <div class="header-actions">
          @if (stationsForCurrentView().length > 0) {
            <label class="station-filter">
              <span class="station-filter-label">{{ 'KITCHEN_DISPLAY.STATION' | translate }}</span>
              <select
                class="station-filter-select"
                [ngModel]="stationSelection()"
                (ngModelChange)="onStationSelectChange($event)"
              >
                <option [ngValue]="'all'">{{ 'KITCHEN_DISPLAY.ALL_STATIONS' | translate }}</option>
                @for (s of stationsForCurrentView(); track s.id) {
                  <option [ngValue]="s.id">{{ s.name }}</option>
                }
              </select>
            </label>
          }
          <button
            type="button"
            class="fullscreen-btn"
            data-testid="kitchen-fullscreen-toggle"
            (click)="toggleFullscreen()"
            [title]="(isFullscreen() ? 'COMMON.EXIT_FULLSCREEN' : 'COMMON.ENTER_FULLSCREEN') | translate"
          >
            @if (isFullscreen()) {
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="M8 3v3a2 2 0 0 1-2 2H3m18 0h-3a2 2 0 0 1-2-2V3m0 18v-3a2 2 0 0 1 2-2h3M3 16h3a2 2 0 0 1 2 2v3"/>
              </svg>
              {{ 'COMMON.EXIT_FULLSCREEN' | translate }}
            } @else {
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3"/>
              </svg>
              {{ 'COMMON.ENTER_FULLSCREEN' | translate }}
            }
          </button>
          <button type="button" class="timer-settings-btn" (click)="openTimerSettingsModal()" [title]="'KITCHEN_DISPLAY.TIMER_SETTINGS' | translate">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>
            {{ 'KITCHEN_DISPLAY.TIMER_SETTINGS' | translate }}
          </button>
          <label class="sound-toggle">
            <input type="checkbox" [checked]="soundEnabled()" (change)="toggleSound($event)" />
            <span class="sound-label">{{ soundEnabled() ? ('KITCHEN_DISPLAY.SOUND_ON' | translate) : ('KITCHEN_DISPLAY.SOUND_OFF' | translate) }}</span>
          </label>
          <span class="last-refresh" [title]="lastRefreshExact()">{{ 'KITCHEN_DISPLAY.LAST_REFRESH' | translate }}: {{ lastRefreshRelative() }}</span>
        </div>
      </header>

      <main class="kitchen-main">
        @if (loading()) {
          <div class="empty-state">
            <p>{{ 'ORDERS.LOADING' | translate }}</p>
          </div>
        } @else if (activeOrders().length === 0) {
          <div class="empty-state">
            <div class="empty-icon">
              <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14,2 14,8 20,8"/>
              </svg>
            </div>
            <h2>{{ 'KITCHEN_DISPLAY.NO_ACTIVE_ORDERS' | translate }}</h2>
            <p>{{ 'KITCHEN_DISPLAY.NO_ACTIVE_ORDERS_DESC' | translate }}</p>
          </div>
        } @else {
          <div class="order-grid">
            @for (order of activeOrders(); track order.id) {
              <article
                class="order-card status-{{ order.status }} {{ getTimerColorClass(order) }}"
                [class.order-card-urgent]="order.staff_urgent"
                [attr.data-sla]="getSlaLevel(order)"
                data-testid="kitchen-order-card"
              >
                <div class="order-header">
                  <div class="order-meta">
                    <span class="order-id">#{{ order.id }}</span>
                    <span class="order-table">{{ order.table_name }}</span>
                    @if (order.staff_urgent) {
                      <span class="urgent-badge">{{ 'KITCHEN_DISPLAY.URGENT' | translate }}</span>
                    }
                    @if (order.customer_name) {
                      <span class="order-customer">{{ 'ORDERS.CUSTOMER' | translate }}: {{ order.customer_name }}</span>
                    }
                    <span
                      class="order-placed"
                      data-testid="kitchen-order-placed"
                      [title]="formatExactTime(order.created_at)"
                    >
                      {{ 'KITCHEN_DISPLAY.PLACED' | translate }}: {{ formatPlacedClock(order.created_at) }}
                      <span class="order-placed-relative">({{ formatOrderTime(order.created_at) }})</span>
                    </span>
                    <span class="order-waiting" [title]="formatExactTime(order.created_at)">
                      {{ 'KITCHEN_DISPLAY.WAITING' | translate }}: {{ formatWaitingTime(order.created_at) }}
                    </span>
                    <span
                      class="sla-badge sla-{{ getSlaLevel(order) }}"
                      data-testid="kitchen-sla-badge"
                      [attr.aria-label]="getSlaLabel(order)"
                    >{{ getSlaLabel(order) }}</span>
                  </div>
                  <div class="order-header-actions">
                    @if (canUpdateItemStatus() && hasReadyItemsForPickup(order)) {
                      <button
                        type="button"
                        class="pickup-notice-btn"
                        data-testid="kitchen-pickup-notice"
                        (click)="sendPickupNotice(order)"
                        [disabled]="pickupNoticeBusyId() === order.id || isPickupNoticeCooling(order.id)"
                        [title]="'KITCHEN_DISPLAY.CALL_PICKUP_HINT' | translate"
                      >
                        @if (pickupNoticeFeedbackId() === order.id) {
                          {{ 'KITCHEN_DISPLAY.PICKUP_NOTIFIED' | translate }}
                        } @else if (isPickupNoticeCooling(order.id)) {
                          {{ 'KITCHEN_DISPLAY.CALL_PICKUP_COOLDOWN' | translate }}
                        } @else {
                          {{ 'KITCHEN_DISPLAY.CALL_PICKUP' | translate }}
                        }
                      </button>
                    }
                    @if (canMarkUrgent()) {
                      <button
                        type="button"
                        class="urgent-toggle-btn"
                        data-testid="kitchen-urgent-toggle"
                        (click)="toggleStaffUrgent(order)"
                        [disabled]="urgentUpdatingId() === order.id"
                        [title]="(order.staff_urgent ? 'ORDERS.CLEAR_URGENT' : 'ORDERS.MARK_URGENT') | translate"
                      >
                        {{ (order.staff_urgent ? 'ORDERS.CLEAR_URGENT' : 'ORDERS.MARK_URGENT') | translate }}
                      </button>
                    }
                    <span class="status-badge status-{{ order.status }}">{{ getStatusLabel(order.status) }}</span>
                  </div>
                </div>
                <div class="order-timer-bar-wrap" [attr.aria-label]="'KITCHEN_DISPLAY.TIMER_BAR_HINT' | translate">
                  <div class="order-timer-bar-track">
                    <div class="order-timer-bar-fill" [class]="getTimerBarFillClass(order)" [style.width.%]="getTimerBarPercent(order)"></div>
                  </div>
                </div>
                <ul class="order-items">
                  @for (item of getSortedItems(order.items); track item.id) {
                    @if (!item.removed_by_customer) {
                      <li class="order-item" [class.item-held]="!!item.held" [attr.data-testid]="item.held ? 'kitchen-item-held' : 'kitchen-item-active'">
                        <span class="item-qty">{{ item.quantity }}×</span>
                        <span class="item-name">{{ item.product_name }}</span>
                        @if (coursePacingEnabled() && (item.course ?? 1) > 0) {
                          <span class="item-badge" data-testid="kitchen-item-course">{{ 'KITCHEN_DISPLAY.COURSE' | translate }} {{ item.course ?? 1 }}</span>
                        }
                        @if (item.held) {
                          <span class="held-badge" data-testid="kitchen-held-badge">{{ 'KITCHEN_DISPLAY.HELD' | translate }}</span>
                        }
                        @if (hasCustomization(item)) {
                          <span class="item-customization">{{ formatCustomizationItem(item) }}</span>
                        }
                        @if (item.notes) {
                          <span class="item-notes"><strong>{{ 'KITCHEN_DISPLAY.ITEM_COMMENT' | translate }}:</strong> {{ item.notes }}</span>
                        }
                        @if (coursePacingEnabled() && canUpdateItemStatus() && item.id != null && item.status !== 'delivered' && item.status !== 'cancelled') {
                          @if (item.held) {
                            <button
                              type="button"
                              class="fire-btn"
                              data-testid="kitchen-fire-btn"
                              (click)="fireItem(order.id, item.id!)"
                              [title]="'KITCHEN_DISPLAY.FIRE' | translate"
                            >
                              {{ 'KITCHEN_DISPLAY.FIRE' | translate }}
                            </button>
                          } @else if (item.status === 'pending' || item.status === 'preparing') {
                            <button
                              type="button"
                              class="hold-btn"
                              data-testid="kitchen-hold-btn"
                              (click)="holdItem(order.id, item.id!)"
                              [title]="'KITCHEN_DISPLAY.HOLD' | translate"
                            >
                              {{ 'KITCHEN_DISPLAY.HOLD' | translate }}
                            </button>
                          }
                        }
                        @if (canUpdateItemStatus() && item.id != null && item.status !== 'delivered' && item.status !== 'cancelled' && !item.held) {
                          <div class="item-status-control">
                            <button
                              type="button"
                              class="item-status-badge clickable"
                              [class]="'status-' + (item.status || 'pending')"
                              (click)="toggleItemStatusDropdown(order.id, item.id!)"
                              [title]="'ORDERS.CLICK_TO_CHANGE_STATUS' | translate">
                              {{ getItemStatusLabel(item.status || 'pending') }}
                              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <polyline points="6,9 12,15 18,9"/>
                              </svg>
                            </button>
                            @if (itemStatusDropdownOpen() === order.id + '-' + item.id) {
                              <div class="status-dropdown item-status-dropdown" data-testid="kitchen-item-status-dropdown" (click)="$event.stopPropagation()">
                                @if (getItemStatusTransitions(item.status || 'pending').backward.length > 0) {
                                  <div class="dropdown-section">
                                    <div class="dropdown-label">{{ 'ORDERS.GO_BACK' | translate }}</div>
                                    @for (status of getItemStatusTransitions(item.status || 'pending').backward; track status) {
                                      <button type="button" class="dropdown-item backward" (click)="updateItemStatus(order.id, item.id!, status); itemStatusDropdownOpen.set(null)">
                                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="15,18 9,12 15,6"/></svg>
                                        {{ getItemStatusLabel(status) }}
                                      </button>
                                    }
                                  </div>
                                }
                                @if (getItemStatusTransitions(item.status || 'pending').forward.length > 0) {
                                  <div class="dropdown-section">
                                    <div class="dropdown-label">{{ 'ORDERS.MOVE_FORWARD' | translate }}</div>
                                    @for (status of getItemStatusTransitions(item.status || 'pending').forward; track status) {
                                      <button type="button" class="dropdown-item forward" (click)="updateItemStatus(order.id, item.id!, status); itemStatusDropdownOpen.set(null)">
                                        {{ getItemStatusLabel(status) }}
                                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="9,18 15,12 9,6"/></svg>
                                      </button>
                                    }
                                  </div>
                                }
                              </div>
                            }
                          </div>
                        } @else if (item.held) {
                          <span class="item-status status-held">{{ 'KITCHEN_DISPLAY.HELD' | translate }}</span>
                        } @else {
                          <span class="item-status" [class]="'status-' + (item.status || 'pending')">{{ getItemStatusLabel(item.status || 'pending') }}</span>
                        }
                      </li>
                    }
                  }
                </ul>
                @if (order.notes) {
                  <div class="order-notes">{{ 'KITCHEN_DISPLAY.NOTES' | translate }}: {{ order.notes }}</div>
                }
              </article>
            }
          </div>
        }
      </main>
      @if (timerSettingsModalOpen()) {
        <div class="modal-backdrop" (click)="closeTimerSettingsModal()"></div>
        <div class="modal timer-settings-modal" role="dialog" aria-labelledby="timer-settings-title" appFocusFirstInput>
          <h2 id="timer-settings-title" class="modal-title">{{ 'KITCHEN_DISPLAY.TIMER_SETTINGS_TITLE' | translate }}</h2>
          <p class="modal-desc">{{ 'KITCHEN_DISPLAY.TIMER_SETTINGS_DESC' | translate }}</p>
          <div class="timer-settings-form">
            <label>
              <span>{{ 'KITCHEN_DISPLAY.SLA_THRESHOLD_MODE' | translate }}</span>
              <select
                [ngModel]="timerSettingsForm().sla_threshold_mode"
                (ngModelChange)="updateTimerFormMode($event)"
                data-testid="kitchen-sla-mode"
              >
                <option value="absolute">{{ 'KITCHEN_DISPLAY.SLA_MODE_ABSOLUTE' | translate }}</option>
                <option value="percent_of_expected">{{ 'KITCHEN_DISPLAY.SLA_MODE_PERCENT' | translate }}</option>
              </select>
            </label>
            <label>
              <span>{{ 'KITCHEN_DISPLAY.SLA_TICKET_AGGREGATION' | translate }}</span>
              <select
                [ngModel]="timerSettingsForm().sla_ticket_aggregation"
                (ngModelChange)="updateTimerFormAggregation($event)"
                data-testid="kitchen-sla-aggregation"
              >
                <option value="max_line">{{ 'KITCHEN_DISPLAY.SLA_AGG_MAX_LINE' | translate }}</option>
                <option value="sum">{{ 'KITCHEN_DISPLAY.SLA_AGG_SUM' | translate }}</option>
                <option value="primary_category">{{ 'KITCHEN_DISPLAY.SLA_AGG_PRIMARY_CATEGORY' | translate }}</option>
              </select>
            </label>
            @if (timerSettingsForm().sla_threshold_mode === 'percent_of_expected') {
              <label>
                <span>{{ 'KITCHEN_DISPLAY.TIMER_YELLOW_PERCENT' | translate }}</span>
                <input type="number" min="0" step="1" [ngModel]="timerSettingsForm().yellow_percent" (ngModelChange)="updateTimerFormYellowPercent($event)" />
              </label>
              <label>
                <span>{{ 'KITCHEN_DISPLAY.TIMER_ORANGE_PERCENT' | translate }}</span>
                <input type="number" min="0" step="1" [ngModel]="timerSettingsForm().orange_percent" (ngModelChange)="updateTimerFormOrangePercent($event)" />
              </label>
              <label>
                <span>{{ 'KITCHEN_DISPLAY.TIMER_RED_PERCENT' | translate }}</span>
                <input type="number" min="0" step="1" [ngModel]="timerSettingsForm().red_percent" (ngModelChange)="updateTimerFormRedPercent($event)" />
              </label>
            } @else {
              <label>
                <span>{{ 'KITCHEN_DISPLAY.TIMER_YELLOW_MINUTES' | translate }}</span>
                <input type="number" min="0" step="1" [ngModel]="timerSettingsForm().yellow_minutes" (ngModelChange)="updateTimerFormYellow($event)" />
              </label>
              <label>
                <span>{{ 'KITCHEN_DISPLAY.TIMER_ORANGE_MINUTES' | translate }}</span>
                <input type="number" min="0" step="1" [ngModel]="timerSettingsForm().orange_minutes" (ngModelChange)="updateTimerFormOrange($event)" />
              </label>
              <label>
                <span>{{ 'KITCHEN_DISPLAY.TIMER_RED_MINUTES' | translate }}</span>
                <input type="number" min="0" step="1" [ngModel]="timerSettingsForm().red_minutes" (ngModelChange)="updateTimerFormRed($event)" />
              </label>
            }
            <p class="modal-desc category-prep-heading">{{ 'KITCHEN_DISPLAY.EXPECTED_PREP_BY_CATEGORY' | translate }}</p>
            @for (cat of canonicalCategories; track cat) {
              <label>
                <span>{{ cat }}</span>
                <input
                  type="number"
                  min="0"
                  step="1"
                  [attr.data-testid]="'kitchen-prep-' + cat"
                  [ngModel]="categoryPrepFormValue(cat)"
                  (ngModelChange)="updateCategoryPrep(cat, $event)"
                />
              </label>
            }
            <label class="course-pacing-toggle" data-testid="kitchen-course-pacing">
              <input
                type="checkbox"
                [ngModel]="timerSettingsForm().course_pacing_enabled"
                (ngModelChange)="updateTimerFormCoursePacing($event)"
              />
              <span>{{ 'KITCHEN_DISPLAY.COURSE_PACING_ENABLED' | translate }}</span>
            </label>
            <p class="modal-desc">{{ 'KITCHEN_DISPLAY.COURSE_PACING_HINT' | translate }}</p>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn-secondary" (click)="closeTimerSettingsModal()">{{ 'COMMON.CANCEL' | translate }}</button>
            <button type="button" class="btn-primary" (click)="saveTimerSettings()">{{ 'COMMON.SAVE' | translate }}</button>
          </div>
        </div>
      }
    </div>
  `,
  styles: [`
    .kitchen-view {
      min-height: 100vh;
      background: var(--color-bg);
      display: flex;
      flex-direction: column;
    }
    .kitchen-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: var(--space-4);
      padding: var(--space-4) var(--space-6);
      background: var(--color-surface);
      border-bottom: 2px solid var(--color-border);
      box-shadow: var(--shadow-sm);
    }
    .back-link {
      display: inline-flex;
      align-items: center;
      gap: var(--space-2);
      color: var(--color-primary);
      font-weight: 500;
      text-decoration: none;
      font-size: 1rem;
    }
    .back-link:hover { text-decoration: underline; }
    .kitchen-title {
      font-size: clamp(1.5rem, 4vw, 2.25rem);
      font-weight: 700;
      color: var(--color-text);
      margin: 0;
    }
    .header-actions {
      display: flex;
      align-items: center;
      gap: var(--space-5);
      flex-wrap: wrap;
    }
    .timer-settings-btn,
    .fullscreen-btn {
      display: inline-flex;
      align-items: center;
      gap: var(--space-2);
      padding: var(--space-2) var(--space-3);
      font-size: 0.9375rem;
      font-weight: 500;
      color: var(--color-primary);
      background: transparent;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      cursor: pointer;
    }
    .timer-settings-btn:hover,
    .fullscreen-btn:hover { background: var(--color-bg); }
    .sound-toggle {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      cursor: pointer;
      font-size: 1rem;
      font-weight: 500;
      color: var(--color-text);
    }
    .sound-toggle input { cursor: pointer; width: 18px; height: 18px; }
    .last-refresh {
      font-size: 0.875rem;
      color: var(--color-text-muted);
    }
    .station-filter {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      font-size: 0.9375rem;
      font-weight: 500;
      color: var(--color-text);
    }
    .station-filter-label { white-space: nowrap; }
    .station-filter-select {
      min-width: 160px;
      padding: var(--space-2) var(--space-3);
      font-size: 1rem;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      background: var(--color-surface);
      color: var(--color-text);
    }
    .kitchen-main {
      flex: 1;
      padding: var(--space-5) var(--space-6);
      overflow: auto;
    }
    .empty-state {
      text-align: center;
      padding: var(--space-8);
      background: var(--color-surface);
      border: 1px dashed var(--color-border);
      border-radius: var(--radius-lg);
    }
    .empty-state .empty-icon { color: var(--color-text-muted); margin-bottom: var(--space-4); }
    .empty-state h2 { margin: 0 0 var(--space-2); font-size: 1.5rem; color: var(--color-text); }
    .empty-state p { margin: 0; color: var(--color-text-muted); }
    .order-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
      gap: var(--space-5);
      align-items: start;
    }
    .order-card {
      background: var(--color-surface);
      border: 2px solid var(--color-border);
      border-left: 6px solid var(--color-warning);
      border-radius: var(--radius-lg);
      overflow: visible;
      box-shadow: var(--shadow-md);
    }
    .order-card.status-preparing { border-left-color: #3B82F6; }
    .order-card.status-ready { border-left-color: var(--color-success); }
    .order-card-urgent {
      box-shadow: 0 0 0 2px rgba(220, 38, 38, 0.45), var(--shadow-sm);
    }
    .urgent-badge {
      font-size: 0.75rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      padding: 2px 8px;
      border-radius: var(--radius-sm);
      background: rgba(220, 38, 38, 0.15);
      color: #b91c1c;
      width: fit-content;
    }
    .order-placed {
      font-size: 1.0625rem;
      font-weight: 700;
      color: var(--color-text);
    }
    .order-placed-relative {
      font-weight: 500;
      color: var(--color-text-muted);
      font-size: 0.9375rem;
    }
    .sla-badge {
      display: inline-flex;
      align-items: center;
      width: fit-content;
      margin-top: var(--space-1);
      padding: 2px 10px;
      border-radius: 999px;
      font-size: 0.8125rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .sla-badge.sla-fresh {
      background: rgba(34, 197, 94, 0.18);
      color: #15803d;
    }
    .sla-badge.sla-warning {
      background: rgba(234, 179, 8, 0.22);
      color: #a16207;
    }
    .sla-badge.sla-overdue {
      background: rgba(239, 68, 68, 0.18);
      color: #b91c1c;
    }
    .order-header-actions {
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      gap: var(--space-2);
    }
    .pickup-notice-btn {
      min-height: 44px;
      padding: var(--space-2) var(--space-3);
      font-size: 0.875rem;
      font-weight: 700;
      color: #0f766e;
      background: rgba(13, 148, 136, 0.12);
      border: 1px solid rgba(13, 148, 136, 0.4);
      border-radius: var(--radius-md);
      cursor: pointer;
      white-space: nowrap;
    }
    .pickup-notice-btn:hover:not(:disabled) {
      background: rgba(13, 148, 136, 0.2);
    }
    .pickup-notice-btn:disabled {
      opacity: 0.65;
      cursor: not-allowed;
    }
    .urgent-toggle-btn {
      padding: var(--space-1) var(--space-3);
      font-size: 0.8125rem;
      font-weight: 600;
      color: #b91c1c;
      background: rgba(220, 38, 38, 0.08);
      border: 1px solid rgba(220, 38, 38, 0.35);
      border-radius: var(--radius-md);
      cursor: pointer;
      white-space: nowrap;
    }
    .urgent-toggle-btn:hover:not(:disabled) {
      background: rgba(220, 38, 38, 0.15);
    }
    .urgent-toggle-btn:disabled {
      opacity: 0.6;
      cursor: wait;
    }
    .order-timer-bar-wrap {
      padding: 0 var(--space-5) var(--space-3);
    }
    .order-timer-bar-track {
      height: 8px;
      border-radius: 4px;
      background: rgba(0, 0, 0, 0.08);
      overflow: hidden;
    }
    .order-timer-bar-fill {
      height: 100%;
      border-radius: 4px;
      transition: width 0.35s ease-out, background 0.25s;
      min-width: 0;
    }
    .timer-fill-green { background: linear-gradient(90deg, #16a34a, #22c55e); }
    .timer-fill-yellow { background: linear-gradient(90deg, #ca8a04, #eab308); }
    .timer-fill-orange { background: linear-gradient(90deg, #ea580c, #f97316); }
    .timer-fill-red { background: linear-gradient(90deg, #b91c1c, #ef4444); }
    .order-card.timer-green { border-left-color: #22c55e; }
    .order-card.timer-yellow { border-left-color: #eab308; }
    .order-card.timer-orange { border-left-color: #f97316; }
    .order-card.timer-red { border-left-color: #ef4444; }
    .order-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      padding: var(--space-4) var(--space-5);
      border-bottom: 2px solid var(--color-border);
      background: var(--color-bg);
    }
    .order-meta {
      display: flex;
      flex-direction: column;
      gap: var(--space-1);
    }
    .order-id {
      font-size: 1.5rem;
      font-weight: 700;
      color: var(--color-text);
    }
    .order-table {
      font-size: 1.25rem;
      font-weight: 600;
      color: var(--color-primary);
    }
    .order-customer { font-size: 1rem; color: var(--color-text-muted); }
    .order-waiting { font-size: 1.125rem; font-weight: 700; color: var(--color-text); }
    .status-badge {
      padding: var(--space-2) var(--space-4);
      border-radius: 20px;
      font-size: 0.9375rem;
      font-weight: 700;
    }
    .status-badge.pending { background: rgba(245, 158, 11, 0.2); color: var(--color-warning); }
    .status-badge.preparing { background: rgba(59, 130, 246, 0.2); color: #3B82F6; }
    .status-badge.ready { background: var(--color-success-light); color: var(--color-success); }
    .status-badge.partially_delivered { background: var(--color-success-light); color: var(--color-success); }
    .order-items {
      list-style: none;
      margin: 0;
      padding: var(--space-4) var(--space-5);
    }
    .order-item {
      display: grid;
      grid-template-columns: auto 1fr auto auto;
      align-items: center;
      gap: var(--space-3);
      padding: var(--space-3) 0;
      font-size: 1.125rem;
      line-height: 1.4;
      border-bottom: 1px solid var(--color-border);
    }
    .order-item:last-child { border-bottom: none; }
    .item-qty {
      font-weight: 700;
      color: var(--color-primary);
      font-size: 1.25rem;
    }
    .item-name { font-weight: 600; color: var(--color-text); }
    .item-notes {
      grid-column: 1 / -1;
      font-size: 1rem;
      font-weight: 600;
      color: #b45309;
      background: rgba(245, 158, 11, 0.12);
      padding: var(--space-2) var(--space-3);
      border-radius: var(--radius-sm);
      border-left: 3px solid var(--color-warning);
      white-space: pre-wrap;
      word-break: break-word;
      font-style: normal;
    }
    .item-customization {
      grid-column: 2 / 4;
      font-size: 0.8125rem;
      color: var(--color-text-muted);
    }
    .item-status {
      font-size: 0.8125rem;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 10px;
    }
    .item-status.status-pending { background: rgba(245, 158, 11, 0.15); color: var(--color-warning); }
    .item-status.status-preparing { background: rgba(59, 130, 246, 0.15); color: #3B82F6; }
    .item-status.status-held { background: rgba(100, 116, 139, 0.2); color: #64748b; }
    .order-item.item-held {
      opacity: 0.72;
      border-left: 3px solid #94a3b8;
      padding-left: var(--space-2);
    }
    .course-badge,
    .held-badge {
      display: inline-flex;
      align-items: center;
      font-size: 0.75rem;
      font-weight: 700;
      letter-spacing: 0.02em;
      padding: 0.15rem 0.45rem;
      border-radius: 4px;
      text-transform: uppercase;
    }
    .course-badge {
      background: rgba(59, 130, 246, 0.12);
      color: #2563eb;
    }
    .held-badge {
      background: rgba(100, 116, 139, 0.18);
      color: #475569;
    }
    .fire-btn,
    .hold-btn {
      font-size: 0.8rem;
      font-weight: 700;
      padding: 0.25rem 0.55rem;
      border-radius: 4px;
      border: 1px solid transparent;
      cursor: pointer;
      margin-left: auto;
    }
    .fire-btn {
      background: #16a34a;
      color: #fff;
    }
    .fire-btn:hover { background: #15803d; }
    .hold-btn {
      background: transparent;
      color: #64748b;
      border-color: #94a3b8;
    }
    .hold-btn:hover { background: rgba(100, 116, 139, 0.12); }
    .course-pacing-toggle {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      margin-top: var(--space-3);
    }
    .course-pacing-toggle input { width: auto; }
    .item-status.status-ready { background: var(--color-success-light); color: var(--color-success); }
    .item-status.status-delivered { background: var(--color-bg); color: var(--color-text-muted); }
    .item-status-control {
      position: relative;
      display: inline-flex;
      z-index: 10;
    }
    .order-item:hover .item-status-control {
      z-index: 50;
    }
    .item-status-badge.clickable {
      display: inline-flex;
      align-items: center;
      gap: var(--space-2);
      min-height: 44px;
      padding: var(--space-2) var(--space-3);
      font-size: 0.875rem;
      font-weight: 600;
      border-radius: 14px;
      border: 1px solid var(--color-border);
      cursor: pointer;
      background: inherit;
      transition: all 0.15s;
    }
    .item-status-badge.clickable:hover {
      filter: brightness(0.95);
      transform: scale(1.05);
    }
    .item-status-badge.status-pending.clickable { background: rgba(245, 158, 11, 0.15); color: var(--color-warning); }
    .item-status-badge.status-preparing.clickable { background: rgba(59, 130, 246, 0.15); color: #3B82F6; }
    .item-status-badge.status-ready.clickable { background: var(--color-success-light); color: var(--color-success); }
    .status-dropdown {
      position: absolute;
      top: 100%;
      right: 0;
      left: auto;
      margin-top: 6px;
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
      z-index: 100;
      min-width: 160px;
      overflow: hidden;
    }
    .dropdown-section {
      padding: 8px 0;
    }
    .dropdown-section:not(:last-child) {
      border-bottom: 1px solid var(--color-border);
    }
    .dropdown-label {
      padding: 6px 12px;
      font-size: 0.7rem;
      font-weight: 600;
      color: var(--color-text-muted);
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    .dropdown-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--space-2);
      width: 100%;
      min-height: 48px;
      padding: var(--space-3) var(--space-4);
      background: none;
      border: none;
      text-align: left;
      font-size: 1rem;
      font-weight: 500;
      color: var(--color-text);
      cursor: pointer;
      transition: background 0.15s;
    }
    .dropdown-item:hover {
      background: var(--color-bg);
    }
    .dropdown-item.forward {
      color: var(--color-primary);
    }
    .dropdown-item.backward {
      color: var(--color-text-muted);
    }
    .dropdown-item svg {
      flex-shrink: 0;
    }
    .order-notes {
      padding: var(--space-3) var(--space-5);
      background: rgba(245, 158, 11, 0.12);
      font-size: 1rem;
      font-weight: 600;
      color: var(--color-text);
      border-top: 1px solid var(--color-border);
      border-left: 4px solid var(--color-warning);
      white-space: pre-wrap;
      word-break: break-word;
    }
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(0,0,0,0.4);
      z-index: 1000;
    }
    .modal {
      position: fixed;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow-md);
      padding: var(--space-6);
      z-index: 1001;
      min-width: min(420px, 92vw);
      max-width: min(560px, 94vw);
    }
    .modal-title { margin: 0 0 var(--space-2); font-size: 1.25rem; }
    .modal-desc { margin: 0 0 var(--space-4); color: var(--color-text-muted); font-size: 0.9375rem; }
    .timer-settings-form {
      display: flex;
      flex-direction: column;
      gap: var(--space-4);
      margin-bottom: var(--space-5);
    }
    .timer-settings-form label {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--space-3);
    }
    .timer-settings-form label span {
      min-width: 140px;
      flex: 0 1 auto;
      font-weight: 500;
    }
    .timer-settings-form input,
    .timer-settings-form select {
      padding: var(--space-2) var(--space-3);
      font-size: 1rem;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
    }
    /* Long SLA option labels (ES/DE/…) need more than the old fixed 140px. */
    .timer-settings-form select {
      flex: 1 1 16rem;
      width: auto;
      min-width: min(100%, 16rem);
      max-width: 100%;
    }
    .timer-settings-form input {
      width: 80px;
      flex: 0 0 auto;
    }
    .category-prep-heading { margin: var(--space-2) 0 0; font-weight: 600; }
    .modal-actions {
      display: flex;
      justify-content: flex-end;
      gap: var(--space-3);
    }
    .modal-actions .btn-primary, .modal-actions .btn-secondary {
      padding: var(--space-2) var(--space-4);
      font-size: 1rem;
      font-weight: 500;
      border-radius: var(--radius-md);
      cursor: pointer;
    }
    .modal-actions .btn-primary {
      background: var(--color-primary);
      color: white;
      border: none;
    }
    .modal-actions .btn-secondary {
      background: var(--color-bg);
      color: var(--color-text);
      border: 1px solid var(--color-border);
    }
  `],
})
export class KitchenDisplayComponent implements OnInit, AfterViewInit, OnDestroy {
  @ViewChild('kitchenRoot', { read: ElementRef }) kitchenRootRef?: ElementRef<HTMLElement>;

  private api = inject(ApiService);
  private audio = inject(AudioService);
  private translate = inject(TranslateService);
  private permissions = inject(PermissionService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);

  private refreshIntervalId: ReturnType<typeof setInterval> | null = null;
  private wsSub: Subscription | null = null;
  private routeDataSub: Subscription | null = null;
  private queryParamSub: Subscription | null = null;
  private initialLoadDone = false;
  private pendingBackgroundRefresh = false;

  orders = signal<Order[]>([]);
  loading = signal(true);
  lastRefreshAt = signal<Date | null>(null);
  soundEnabled = signal(true);
  itemStatusDropdownOpen = signal<string | null>(null);
  /** 'kitchen' = cocina (Main Course), 'bar' = beverages only */
  viewMode = signal<'kitchen' | 'bar'>('kitchen');
  /** Loaded prep stations; filtered per view by display_route */
  kitchenStations = signal<KitchenStation[]>([]);
  /** KDS station filter when tenant has stations for this view */
  stationSelection = signal<number | 'all'>('all');
  /** Current time for live timer (updates every second). */
  now = signal(Date.now());
  readonly canonicalCategories = [
    'Starters',
    'Main Course',
    'Desserts',
    'Beverages',
    'Sides',
  ] as const;

  /** Timer / SLA settings. Defaults preserve 5/10/15 absolute minutes. */
  timerSettings = signal<KitchenDisplaySettings>(defaultKitchenDisplaySettings());
  timerSettingsModalOpen = signal(false);
  timerSettingsForm = signal<KitchenDisplaySettings>(defaultKitchenDisplaySettings());
  /** Order id currently saving staff_urgent; null when idle. */
  urgentUpdatingId = signal<number | null>(null);
  /** Order id currently sending pickup notice; null when idle. */
  pickupNoticeBusyId = signal<number | null>(null);
  /** Brief "Notified" feedback on card after successful notice. */
  pickupNoticeFeedbackId = signal<number | null>(null);
  /** Client-side cooldown until timestamps (ms epoch) keyed by order id. */
  private pickupNoticeCooldownUntil = signal<Record<number, number>>({});
  private pickupNoticeFeedbackTimer: ReturnType<typeof setTimeout> | null = null;
  private tickIntervalId: ReturnType<typeof setInterval> | null = null;

  /** True when this view’s root element is the browser fullscreen element. */
  isFullscreen = signal(false);

  canUpdateItemStatus = computed(() =>
    this.permissions.hasPermission(this.permissions.getCurrentUser(), 'order:item_status')
  );

  canMarkUrgent = computed(() =>
    this.permissions.hasPermission(this.permissions.getCurrentUser(), 'order:update_status')
  );

  coursePacingEnabled = computed(() => !!this.timerSettings().course_pacing_enabled);

  pageTitle = computed(() =>
    this.viewMode() === 'bar'
      ? this.translate.instant('BAR_DISPLAY.TITLE')
      : this.translate.instant('KITCHEN_DISPLAY.TITLE')
  );

  stationsForCurrentView = computed(() => {
    const route = this.viewMode() === 'bar' ? 'bar' : 'kitchen';
    return [...this.kitchenStations()]
      .filter((s) => s.display_route === route)
      .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id);
  });

  /** Orders that are active (including paid but not yet delivered); category or station filter. */
  activeOrders = computed(() => {
    const view = this.viewMode();
    const category = VIEW_CATEGORY[view] ?? '';
    const routeKey = view === 'bar' ? 'bar' : 'kitchen';
    const useStations = this.stationsForCurrentView().length > 0;
    const sel = this.stationSelection();

    const itemVisible = (i: OrderItem): boolean => {
      if (i.removed_by_customer) return false;
      if (!(i.status === 'pending' || i.status === 'preparing' || i.status === 'ready')) return false;
      // Ready-made / skip-kitchen lines never appear on KDS (#454)
      if (i.skip_kitchen || i.kitchen_station_route === 'none') return false;
      if (!useStations) {
        return i.category === category;
      }
      const kr =
        i.kitchen_station_route ||
        (i.category === 'Beverages' ? 'bar' : 'kitchen');
      if (kr !== routeKey) return false;
      if (sel === 'all') return true;
      return i.kitchen_station_id === sel;
    };

    const list = this.orders().filter((o) => {
      if (!['pending', 'preparing', 'ready', 'partially_delivered', 'paid'].includes(o.status)) return false;
      const items = (o.items ?? []).filter(itemVisible);
      return items.length > 0;
    });
    const mapped = list.map((o) => ({
      ...o,
      staff_urgent: !!o.staff_urgent,
      items: (o.items ?? []).filter(itemVisible),
    }));
    return mapped.sort((a, b) => {
      if (!!a.staff_urgent !== !!b.staff_urgent) {
        return a.staff_urgent ? -1 : 1;
      }
      const ta = new Date(a.created_at).getTime();
      const tb = new Date(b.created_at).getTime();
      return ta - tb;
    });
  });

  lastRefreshRelative = computed(() => {
    const at = this.lastRefreshAt();
    if (!at) return '—';
    const sec = Math.floor((Date.now() - at.getTime()) / 1000);
    if (sec < 10) return '< 10s';
    if (sec < 60) return `${sec}s`;
    const min = Math.floor(sec / 60);
    return `${min}m`;
  });

  lastRefreshExact = computed(() => {
    const at = this.lastRefreshAt();
    return at ? at.toLocaleTimeString() : '';
  });

  ngOnInit(): void {
    const stored = localStorage.getItem(SOUND_STORAGE_KEY);
    this.soundEnabled.set(stored !== 'false');
    this.audio.setEnabled(this.soundEnabled());

    const view = (this.route.snapshot.data['view'] as 'kitchen' | 'bar') || 'kitchen';
    this.viewMode.set(view);
    this.routeDataSub = this.route.data.subscribe((data) => {
      const v = (data['view'] as 'kitchen' | 'bar') || 'kitchen';
      this.viewMode.set(v);
    });

    this.queryParamSub = this.route.queryParamMap.subscribe((qm) => {
      const s = qm.get('station');
      if (s == null || s === '' || s === 'all') {
        this.stationSelection.set('all');
      } else {
        const n = Number.parseInt(s, 10);
        if (Number.isFinite(n)) {
          this.stationSelection.set(n);
        }
      }
    });

    this.api.getKitchenStations().subscribe({
      next: (list) => this.kitchenStations.set(list),
      error: () => this.kitchenStations.set([]),
    });

    this.loadTimerSettings();
    this.loadOrders({ initial: true });
    this.refreshIntervalId = setInterval(
      () => this.loadOrders({ background: true }),
      REFRESH_INTERVAL_MS
    );
    this.tickIntervalId = setInterval(() => this.now.set(Date.now()), 1000);

    try {
      this.api.connectWebSocket();
      this.wsSub = this.api.orderUpdates$.subscribe((update: unknown) => {
        if (update && typeof update === 'object' && 'type' in update) {
          const type = (update as { type: string }).type;
          if (this.soundEnabled() && ['new_order', 'items_added'].includes(type)) {
            this.audio.playRestaurantOrderChange();
          }
          this.loadOrders({ background: true });
        }
      });
    } catch {
      // continue without WebSocket
    }

    document.addEventListener('click', this.closeItemStatusDropdown);

    document.addEventListener('fullscreenchange', this.onFullscreenChange);
    document.addEventListener('webkitfullscreenchange', this.onFullscreenChange);
    document.addEventListener('mozfullscreenchange', this.onFullscreenChange);
    document.addEventListener('MSFullscreenChange', this.onFullscreenChange);
  }

  ngAfterViewInit(): void {
    this.syncFullscreenState();
  }

  ngOnDestroy(): void {
    if (this.refreshIntervalId) {
      clearInterval(this.refreshIntervalId);
      this.refreshIntervalId = null;
    }
    if (this.tickIntervalId) {
      clearInterval(this.tickIntervalId);
      this.tickIntervalId = null;
    }
    if (this.pickupNoticeFeedbackTimer) {
      clearTimeout(this.pickupNoticeFeedbackTimer);
      this.pickupNoticeFeedbackTimer = null;
    }
    this.wsSub?.unsubscribe();
    this.routeDataSub?.unsubscribe();
    this.queryParamSub?.unsubscribe();
    document.removeEventListener('click', this.closeItemStatusDropdown);
    document.removeEventListener('fullscreenchange', this.onFullscreenChange);
    document.removeEventListener('webkitfullscreenchange', this.onFullscreenChange);
    document.removeEventListener('mozfullscreenchange', this.onFullscreenChange);
    document.removeEventListener('MSFullscreenChange', this.onFullscreenChange);
    void this.exitFullscreenIfActive();
  }

  onStationSelectChange(value: number | 'all'): void {
    this.stationSelection.set(value);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { station: value === 'all' ? undefined : value },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  loadTimerSettings(): void {
    this.api.getKitchenDisplaySettings().subscribe({
      next: (s) => this.timerSettings.set(this.normalizeSettings(s)),
      error: () => {},
    });
  }

  private normalizeSettings(s: KitchenDisplaySettings): KitchenDisplaySettings {
    const base = defaultKitchenDisplaySettings();
    return {
      ...base,
      ...s,
      sla_threshold_mode: s.sla_threshold_mode === 'percent_of_expected' ? 'percent_of_expected' : 'absolute',
      sla_ticket_aggregation:
        s.sla_ticket_aggregation === 'sum' || s.sla_ticket_aggregation === 'primary_category'
          ? s.sla_ticket_aggregation
          : 'max_line',
      expected_prep_by_category: { ...(s.expected_prep_by_category || {}) },
      course_pacing_enabled: !!s.course_pacing_enabled,
    };
  }

  /** Elapsed minutes since order created_at (uses live now() for updates). */
  getElapsedMinutes(createdAt: string): number {
    const created = this.parseOrderDate(createdAt);
    if (!created) return 0;
    return (this.now() - created) / 60000;
  }

  /** Ticket expected prep from visible lines + tenant aggregation mode. */
  getTicketExpectedMinutes(order: Order): number | null {
    const agg = this.timerSettings().sla_ticket_aggregation || 'max_line';
    const lines = (order.items ?? [])
      .filter((i) => !i.removed_by_customer && !i.held)
      .map((i) => ({
        expected_prep_minutes: i.expected_prep_minutes,
        category: i.category ?? null,
      }))
      .filter((l) => l.expected_prep_minutes != null && Number(l.expected_prep_minutes) >= 0) as {
      expected_prep_minutes: number;
      category: string | null;
    }[];
    if (!lines.length) return null;

    if (agg === 'sum') {
      return lines.reduce((sum, l) => sum + Number(l.expected_prep_minutes), 0);
    }
    if (agg === 'primary_category') {
      const byCat = new Map<string, number>();
      let uncategorized = 0;
      for (const l of lines) {
        const m = Number(l.expected_prep_minutes);
        if (!l.category) {
          uncategorized = Math.max(uncategorized, m);
          continue;
        }
        byCat.set(l.category, Math.max(byCat.get(l.category) ?? 0, m));
      }
      if (byCat.size > 0) {
        return Math.max(...byCat.values());
      }
      return uncategorized > 0 ? uncategorized : null;
    }
    return Math.max(...lines.map((l) => Number(l.expected_prep_minutes)));
  }

  /** Resolved yellow/orange/red minute thresholds for this ticket. */
  getOrderThresholds(order: Order): { yellow: number; orange: number; red: number } {
    const s = this.timerSettings();
    const y0 = s.yellow_minutes ?? 5;
    const o0 = s.orange_minutes ?? 10;
    const r0 = s.red_minutes ?? 15;
    const expected = this.getTicketExpectedMinutes(order);
    if (expected == null || expected <= 0) {
      return this.orderedThresholds(y0, o0, r0);
    }
    if (s.sla_threshold_mode === 'percent_of_expected') {
      const y = Math.max(0, Math.floor((expected * (s.yellow_percent ?? 70)) / 100));
      const o = Math.max(0, Math.floor((expected * (s.orange_percent ?? 90)) / 100));
      let r = Math.max(0, Math.floor((expected * (s.red_percent ?? 100)) / 100));
      if (r <= 0) r = expected;
      return this.orderedThresholds(y, o, r);
    }
    // absolute + expected: overdue at expected; yellow/orange from absolute settings
    return this.orderedThresholds(Math.min(y0, expected), Math.min(o0, expected), expected);
  }

  private orderedThresholds(y: number, o: number, r: number): { yellow: number; orange: number; red: number } {
    const yellow = Math.max(0, y);
    const orange = Math.max(yellow, o);
    const red = Math.max(orange, r);
    return { yellow, orange, red };
  }

  /** CSS class for timer-based card color: timer-green, timer-yellow, timer-orange, timer-red. */
  getTimerColorClass(order: Order): string {
    const min = this.getElapsedMinutes(order.created_at);
    const t = this.getOrderThresholds(order);
    if (min >= t.red) return 'timer-red';
    if (min >= t.orange) return 'timer-orange';
    if (min >= t.yellow) return 'timer-yellow';
    return 'timer-green';
  }

  /**
   * SLA level for badge: fresh (green), warning (yellow/orange), overdue (red).
   * Uses the same tenant timer thresholds as the card border / progress bar.
   */
  getSlaLevel(order: Order): 'fresh' | 'warning' | 'overdue' {
    const color = this.getTimerColorClass(order);
    if (color === 'timer-red') return 'overdue';
    if (color === 'timer-yellow' || color === 'timer-orange') return 'warning';
    return 'fresh';
  }

  getSlaLabel(order: Order): string {
    const level = this.getSlaLevel(order);
    const key =
      level === 'overdue'
        ? 'KITCHEN_DISPLAY.SLA_OVERDUE'
        : level === 'warning'
          ? 'KITCHEN_DISPLAY.SLA_WARNING'
          : 'KITCHEN_DISPLAY.SLA_FRESH';
    return this.translate.instant(key);
  }

  /** Absolute clock time (HH:MM) for clear placed-at display on every ticket. */
  formatPlacedClock(dateString: string): string {
    if (!dateString) return '—';
    const created = this.parseOrderDate(dateString);
    if (created == null) return '—';
    const date = new Date(created);
    return date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
  }

  toggleStaffUrgent(order: Order): void {
    if (!this.canMarkUrgent() || this.urgentUpdatingId() != null) return;
    const next = !order.staff_urgent;
    this.urgentUpdatingId.set(order.id);
    this.api.setOrderStaffUrgent(order.id, next).subscribe({
      next: (res) => {
        this.orders.update((list) =>
          list.map((o) => (o.id === order.id ? { ...o, staff_urgent: res.staff_urgent } : o))
        );
        this.urgentUpdatingId.set(null);
      },
      error: () => {
        this.urgentUpdatingId.set(null);
        this.loadOrders({ background: true });
      },
    });
  }

  /** True when the card has at least one ready line waiting for floor pickup. */
  hasReadyItemsForPickup(order: Order): boolean {
    return (order.items ?? []).some(
      (i) => !i.removed_by_customer && (i.status || 'pending') === 'ready'
    );
  }

  isPickupNoticeCooling(orderId: number): boolean {
    const until = this.pickupNoticeCooldownUntil()[orderId] ?? 0;
    return until > Date.now();
  }

  sendPickupNotice(order: Order): void {
    if (!this.canUpdateItemStatus() || !this.hasReadyItemsForPickup(order)) return;
    if (this.pickupNoticeBusyId() != null || this.isPickupNoticeCooling(order.id)) return;
    this.pickupNoticeBusyId.set(order.id);
    this.api.sendOrderPickupNotice(order.id).subscribe({
      next: (res) => {
        const cooldownSec = Math.max(1, Number(res.cooldown_sec) || 20);
        this.pickupNoticeCooldownUntil.update((m) => ({
          ...m,
          [order.id]: Date.now() + cooldownSec * 1000,
        }));
        this.pickupNoticeBusyId.set(null);
        this.pickupNoticeFeedbackId.set(order.id);
        if (this.pickupNoticeFeedbackTimer) clearTimeout(this.pickupNoticeFeedbackTimer);
        this.pickupNoticeFeedbackTimer = setTimeout(() => {
          if (this.pickupNoticeFeedbackId() === order.id) {
            this.pickupNoticeFeedbackId.set(null);
          }
        }, 2500);
      },
      error: () => {
        this.pickupNoticeBusyId.set(null);
      },
    });
  }

  /** Fill width 0–100% toward red threshold (visual progress of wait time). */
  getTimerBarPercent(order: Order): number {
    const min = this.getElapsedMinutes(order.created_at);
    const cap = this.getOrderThresholds(order).red;
    if (cap <= 0) return 0;
    return Math.min(100, (min / cap) * 100);
  }

  getTimerBarFillClass(order: Order): string {
    return this.getTimerColorClass(order).replace('timer-', 'timer-fill-');
  }

  /** Format waiting time with seconds (mm:ss or h:mm:ss) so it ticks every second. */
  formatWaitingTime(createdAt: string): string {
    const created = this.parseOrderDate(createdAt);
    if (!created) return '—';
    const totalSeconds = Math.floor((this.now() - created) / 1000);
    if (totalSeconds < 0) return '0:00';
    const s = totalSeconds % 60;
    const m = Math.floor(totalSeconds / 60) % 60;
    const h = Math.floor(totalSeconds / 3600);
    const pad = (n: number) => (n < 10 ? '0' + n : String(n));
    if (h > 0) return `${h}:${pad(m)}:${pad(s)}`;
    return `${m}:${pad(s)}`;
  }

  private parseOrderDate(dateString: string): number | null {
    if (!dateString) return null;
    const str =
      dateString.endsWith('Z') || dateString.includes('+') || dateString.includes('-', 10)
        ? dateString
        : dateString + 'Z';
    const date = new Date(str).getTime();
    return isNaN(date) ? null : date;
  }

  openTimerSettingsModal(): void {
    const cur = this.normalizeSettings(this.timerSettings());
    this.timerSettingsForm.set({
      ...cur,
      expected_prep_by_category: { ...(cur.expected_prep_by_category || {}) },
    });
    this.timerSettingsModalOpen.set(true);
  }

  closeTimerSettingsModal(): void {
    this.timerSettingsModalOpen.set(false);
  }

  updateTimerFormYellow(v: number): void {
    this.timerSettingsForm.update((f) => ({ ...f, yellow_minutes: Math.max(0, Number(v) || 0) }));
  }
  updateTimerFormOrange(v: number): void {
    this.timerSettingsForm.update((f) => ({ ...f, orange_minutes: Math.max(0, Number(v) || 0) }));
  }
  updateTimerFormRed(v: number): void {
    this.timerSettingsForm.update((f) => ({ ...f, red_minutes: Math.max(0, Number(v) || 0) }));
  }
  updateTimerFormYellowPercent(v: number): void {
    this.timerSettingsForm.update((f) => ({ ...f, yellow_percent: Math.max(0, Number(v) || 0) }));
  }
  updateTimerFormOrangePercent(v: number): void {
    this.timerSettingsForm.update((f) => ({ ...f, orange_percent: Math.max(0, Number(v) || 0) }));
  }
  updateTimerFormRedPercent(v: number): void {
    this.timerSettingsForm.update((f) => ({ ...f, red_percent: Math.max(0, Number(v) || 0) }));
  }
  updateTimerFormMode(v: string): void {
    const mode = v === 'percent_of_expected' ? 'percent_of_expected' : 'absolute';
    this.timerSettingsForm.update((f) => ({ ...f, sla_threshold_mode: mode }));
  }
  updateTimerFormAggregation(v: string): void {
    const agg =
      v === 'sum' || v === 'primary_category' ? v : 'max_line';
    this.timerSettingsForm.update((f) => ({ ...f, sla_ticket_aggregation: agg }));
  }
  updateTimerFormCoursePacing(v: boolean): void {
    this.timerSettingsForm.update((f) => ({ ...f, course_pacing_enabled: !!v }));
  }
  categoryPrepFormValue(cat: string): number | null {
    const map = this.timerSettingsForm().expected_prep_by_category || {};
    const v = map[cat];
    return v == null ? null : Number(v);
  }
  updateCategoryPrep(cat: string, v: number | string | null): void {
    this.timerSettingsForm.update((f) => {
      const map = { ...(f.expected_prep_by_category || {}) };
      if (v === null || v === '' || Number.isNaN(Number(v))) {
        delete map[cat];
      } else {
        map[cat] = Math.max(0, Math.floor(Number(v)));
      }
      return { ...f, expected_prep_by_category: map };
    });
  }

  saveTimerSettings(): void {
    const form = this.timerSettingsForm();
    this.api.updateKitchenDisplaySettings(form).subscribe({
      next: (s) => {
        this.timerSettings.set(this.normalizeSettings(s));
        this.closeTimerSettingsModal();
      },
      error: () => {},
    });
  }

  private closeItemStatusDropdown = (e: Event): void => {
    const target = e.target as HTMLElement;
    if (!target.closest('.item-status-control')) {
      if (this.itemStatusDropdownOpen()) {
        this.itemStatusDropdownOpen.set(null);
        this.flushPendingBackgroundRefresh();
      }
    }
  };

  private onFullscreenChange = (): void => {
    this.syncFullscreenState();
  };

  private syncFullscreenState(): void {
    const root = this.kitchenRootRef?.nativeElement;
    const fs = getFullscreenElement();
    this.isFullscreen.set(!!root && fs === root);
  }

  toggleFullscreen(): void {
    if (this.isFullscreen()) {
      void this.exitFullscreenIfActive();
      return;
    }
    const root = this.kitchenRootRef?.nativeElement;
    const target = root ?? document.documentElement;
    const p = requestFullscreenOnElement(target);
    if (p && typeof (p as Promise<void>).catch === 'function') {
      (p as Promise<void>).catch(() => {});
    }
  }

  private exitFullscreenIfActive(): Promise<void> | void {
    if (!getFullscreenElement()) return;
    const p = exitDocumentFullscreen();
    if (p && typeof (p as Promise<void>).catch === 'function') {
      return (p as Promise<void>).catch(() => {});
    }
    return p;
  }

  loadOrders(options?: { initial?: boolean; background?: boolean }): void {
    const isInitial = options?.initial ?? (!options?.background && !this.initialLoadDone);
    const isBackground = options?.background ?? !isInitial;

    if (isBackground && this.itemStatusDropdownOpen()) {
      this.pendingBackgroundRefresh = true;
      return;
    }
    this.pendingBackgroundRefresh = false;

    if (isInitial) {
      this.loading.set(true);
    }

    this.api.getOrders(false).subscribe({
      next: (list) => {
        this.orders.set(list);
        this.lastRefreshAt.set(new Date());
        if (isInitial) {
          this.loading.set(false);
          this.initialLoadDone = true;
        }
      },
      error: () => {
        if (isInitial) {
          this.loading.set(false);
          this.initialLoadDone = true;
        }
      },
    });
  }

  private flushPendingBackgroundRefresh(): void {
    if (!this.pendingBackgroundRefresh) return;
    this.pendingBackgroundRefresh = false;
    this.loadOrders({ background: true });
  }

  toggleSound(event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.soundEnabled.set(checked);
    this.audio.setEnabled(checked);
    localStorage.setItem(SOUND_STORAGE_KEY, String(checked));
  }

  getStatusLabel(status: string): string {
    return this.translate.instant('ORDER_STATUS.' + status) || status;
  }

  getItemStatusLabel(status: string): string {
    return this.translate.instant('ITEM_STATUS.' + status) || status;
  }

  hasCustomization(item: OrderItem): boolean {
    if (item?.customization_summary?.trim()) return true;
    const a = item?.customization_answers;
    if (!!a && typeof a === 'object' && Object.keys(a).length > 0) return true;
    if (item?.line_modifiers_summary?.trim()) return true;
    const m = item?.line_modifiers;
    if (!m || typeof m !== 'object') return false;
    return (
      (!!m.remove && m.remove.length > 0) ||
      (!!m.add && m.add.length > 0) ||
      (!!m.substitute && m.substitute.length > 0)
    );
  }

  private formatLineModifiersFromJson(m: OrderLineModifiers | null | undefined): string {
    if (!m) return '';
    const parts: string[] = [];
    if (m.remove?.length) parts.push(`Remove: ${m.remove.join(', ')}`);
    if (m.add?.length) parts.push(`Add: ${m.add.join(', ')}`);
    if (m.substitute?.length) {
      parts.push(`Sub: ${m.substitute.map(s => `${s.from}→${s.to}`).join(', ')}`);
    }
    return parts.join(' · ');
  }

  formatCustomizationItem(item: OrderItem): string {
    const snapQ = item.customization_summary?.trim();
    let c = '';
    if (snapQ) {
      c = snapQ;
    } else {
      const answers = item.customization_answers;
      if (answers && Object.keys(answers).length > 0) {
        const parts: string[] = [];
        for (const v of Object.values(answers)) {
          if (Array.isArray(v)) parts.push(v.join(', '));
          else parts.push(String(v));
        }
        c = parts.join(' · ');
      }
    }
    const snapM = item.line_modifiers_summary?.trim();
    const m = snapM || this.formatLineModifiersFromJson(item.line_modifiers ?? undefined);
    if (c && m) return `${c} · ${m}`;
    return c || m || '';
  }

  /** Items sorted by active-then-held, course, then status. */
  getSortedItems(items: OrderItem[]): OrderItem[] {
    const order: Record<string, number> = {
      pending: 0,
      preparing: 1,
      ready: 2,
      delivered: 3,
      cancelled: 4,
    };
    const notYetDelivered = [...items].filter(
      (i) => !i.removed_by_customer && (i.status === 'pending' || i.status === 'preparing' || i.status === 'ready')
    );
    return notYetDelivered.sort((a, b) => {
      const aHeld = a.held ? 1 : 0;
      const bHeld = b.held ? 1 : 0;
      if (aHeld !== bHeld) return aHeld - bHeld;
      const aCourse = a.course ?? 1;
      const bCourse = b.course ?? 1;
      if (aCourse !== bCourse) return aCourse - bCourse;
      const aOrder = order[a.status || 'pending'] ?? 5;
      const bOrder = order[b.status || 'pending'] ?? 5;
      return aOrder - bOrder;
    });
  }

  holdItem(orderId: number, itemId: number): void {
    this.api.holdOrderItem(orderId, itemId).subscribe({
      next: () => this.loadOrders({ background: true }),
      error: () => this.loadOrders({ background: true }),
    });
  }

  fireItem(orderId: number, itemId: number): void {
    this.api.fireOrderItem(orderId, itemId).subscribe({
      next: () => this.loadOrders({ background: true }),
      error: () => this.loadOrders({ background: true }),
    });
  }

  formatOrderTime(dateString: string): string {
    if (!dateString) return '—';
    const dateStr =
      dateString.endsWith('Z') || dateString.includes('+') || dateString.includes('-', 10)
        ? dateString
        : dateString + 'Z';
    const date = new Date(dateStr);
    if (isNaN(date.getTime())) return '—';
    const diffMs = Date.now() - date.getTime();
    if (diffMs < 60_000) return '< 1m ago';
    if (diffMs < 3600_000) return `${Math.floor(diffMs / 60_000)}m ago`;
    if (diffMs < 86400_000) return `${Math.floor(diffMs / 3600_000)}h ago`;
    return date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
  }

  formatExactTime(dateString: string): string {
    if (!dateString) return '';
    const dateStr =
      dateString.endsWith('Z') || dateString.includes('+') || dateString.includes('-', 10)
        ? dateString
        : dateString + 'Z';
    const date = new Date(dateStr);
    return isNaN(date.getTime()) ? dateString : date.toLocaleString();
  }

  getItemStatusTransitions(currentStatus: string): { forward: string[]; backward: string[] } {
    const transitions: Record<string, { forward: string[]; backward: string[] }> = {
      pending: { forward: ['preparing'], backward: [] },
      preparing: { forward: ['ready'], backward: ['pending'] },
      ready: { forward: ['delivered'], backward: ['preparing'] },
      delivered: { forward: [], backward: ['ready'] },
      cancelled: { forward: [], backward: [] },
    };
    const key = (currentStatus ?? '').toString().toLowerCase();
    return transitions[key] ?? { forward: [], backward: [] };
  }

  toggleItemStatusDropdown(orderId: number, itemId: number): void {
    const key = `${orderId}-${itemId}`;
    const wasOpen = this.itemStatusDropdownOpen() === key;
    this.itemStatusDropdownOpen.update((current) => (current === key ? null : key));
    if (wasOpen) {
      this.flushPendingBackgroundRefresh();
    }
  }

  updateItemStatus(orderId: number, itemId: number, status: string): void {
    this.itemStatusDropdownOpen.set(null);
    this.api.updateOrderItemStatus(orderId, itemId, status).subscribe({
      next: () => this.loadOrders({ background: true }),
      error: () => this.loadOrders({ background: true }),
    });
  }
}
