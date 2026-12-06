import { Component, inject, signal, computed, OnInit, OnDestroy, ChangeDetectionStrategy } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { environment } from '../../environments/environment';
import {
  ApiService,
  Order,
  OrderItem,
  OrderGuestSessionGroup,
  TenantSettings,
  BillingCustomer,
  TenantProduct,
  OrderItemCreate,
  OrderLineModifiers,
  FiscalInvoicePublic,
  TseTransactionPublic,
  Product,
  User,
  OrderDeliveryUpdate,
  OrderChangeEvent,
} from '../services/api.service';
import { AudioService } from '../services/audio.service';
import { WaiterAlertService, WaiterAlertItem } from '../services/waiter-alert.service';
import { PermissionService, Permission } from '../services/permission.service';
import { PrintBridgeService } from '../services/print-bridge.service';
import { Subscription } from 'rxjs';
import { AgGridAngular } from 'ag-grid-angular';
import { SidebarComponent } from '../shared/sidebar.component';
import { StaffPosPageHeaderComponent } from '../shared/staff-pos-page-header.component';
import { FocusFirstInputDirective } from '../shared/focus-first-input.directive';
import { OfflineCashSaleComponent } from './offline-cash-sale.component';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { intlLocaleFromTranslate } from '../shared/intl-locale';
import { currencySymbolFromIsoCode } from '../shared/currency-symbol';
import {
  ColDef,
  ModuleRegistry,
  ClientSideRowModelModule,
  TextFilterModule,
  NumberFilterModule,
  DateFilterModule,
  themeQuartz,
  ICellRendererParams,
} from 'ag-grid-community';

ModuleRegistry.registerModules([
  ClientSideRowModelModule,
  TextFilterModule,
  NumberFilterModule,
  DateFilterModule,
]);

@Component({
  selector: 'app-orders',
  standalone: true,
  imports: [AgGridAngular, SidebarComponent, StaffPosPageHeaderComponent, FormsModule, FocusFirstInputDirective, TranslateModule, OfflineCashSaleComponent],
  template: `
    <app-sidebar>
        <app-staff-pos-page-header>
            <h1>{{ 'ORDERS.TITLE' | translate }}</h1>
            <div class="page-header-actions">
              @if (canUpdateStatus()) {
                <button type="button" class="btn btn-primary" (click)="openCreateDeliveryModal()">
                  {{ 'ORDERS.NEW_DELIVERY_ORDER' | translate }}
                </button>
              }
              <button class="btn btn-secondary" (click)="loadOrders()">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="23,4 23,10 17,10"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/>
                </svg>
                {{ 'ORDERS.REFRESH' | translate }}
              </button>
            </div>
        </app-staff-pos-page-header>

        <div class="content">
          @if (canMarkPaid() && canUpdateStatus()) {
            <app-offline-cash-sale />
          }
          @if (loading()) {
            <div class="empty-state"><p>{{ 'ORDERS.LOADING' | translate }}</p></div>
          } @else {
            @if (tableScopeId() != null) {
              <div class="orders-table-scope-banner" role="status">
                <span>{{ 'ORDERS.TABLE_SCOPE_LABEL' | translate: { name: tableScopeLabel() } }}</span>
                <div class="orders-table-scope-actions">
                  @if (canMarkPaid() && unpaidOpenOrdersInScope().length >= 2) {
                    <button
                      type="button"
                      class="btn btn-sm btn-primary"
                      (click)="requestCombineScopedOpenOrders()"
                      [disabled]="combineInFlight()"
                      data-testid="orders-table-combine-open">
                      {{ 'ORDERS.COMBINE_FOR_PAYMENT' | translate: { count: unpaidOpenOrdersInScope().length } }}
                    </button>
                  }
                  <button
                    type="button"
                    class="btn btn-sm btn-primary"
                    (click)="openStaffMenuForScopedTable()"
                    [disabled]="staffMenuOpening()"
                    [title]="'ORDERS.OPEN_MENU_LINK' | translate"
                    data-testid="orders-table-scope-start">
                    {{ 'ORDERS.START_ORDER' | translate }}
                  </button>
                  <button type="button" class="btn btn-sm btn-secondary" (click)="clearTableScope()">
                    {{ 'ORDERS.TABLE_SCOPE_CLEAR' | translate }}
                  </button>
                </div>
              </div>
            }
            <!-- Filter Toggle -->
            <div class="filter-tabs">
              <button 
                class="filter-tab" 
                [class.active]="viewMode() === 'active'"
                (click)="viewMode.set('active')">
                {{ 'ORDERS.ACTIVE_ORDERS' | translate }}
                @if (activeOrders().length > 0) {
                  <span class="tab-badge">{{ activeOrders().length }}</span>
                }
              </button>
              <button 
                class="filter-tab" 
                [class.active]="viewMode() === 'not_paid'"
                (click)="viewMode.set('not_paid')">
                {{ 'ORDERS.NOT_PAID_YET' | translate }}
                @if (notPaidOrders().length > 0) {
                  <span class="tab-badge">{{ notPaidOrders().length }}</span>
                }
              </button>
              <button 
                class="filter-tab" 
                [class.active]="viewMode() === 'history'"
                (click)="viewMode.set('history')">
                {{ 'ORDERS.ORDER_HISTORY' | translate }}
                @if (completedOrders().length > 0) {
                  <span class="tab-badge">{{ completedOrders().length }}</span>
                }
              </button>
              <button
                class="filter-tab"
                [class.active]="viewMode() === 'delivery'"
                (click)="viewMode.set('delivery')">
                {{ 'ORDERS.DELIVERY_TAB' | translate }}
                @if (deliveryOrders().length > 0) {
                  <span class="tab-badge">{{ deliveryOrders().length }}</span>
                }
              </button>
              @if (viewMode() === 'active') {
                <label class="toggle-removed">
                  <input type="checkbox" [(ngModel)]="showRemovedItems" (change)="loadOrders()">
                  <span>{{ 'ORDERS.SHOW_REMOVED_ITEMS' | translate }}</span>
                </label>
              }
            </div>

            <!-- Active Orders Section -->
            @if (viewMode() === 'active' && activeOrders().length > 0) {
              <div class="order-grid">
                @for (order of activeOrders(); track order.id) {
                  <div class="order-card" [id]="'order-card-' + order.id" [class]="'status-' + order.status + (orderCardHasOpenStatusDropdown(order.id) ? ' status-dropdown-open' : '')">
                    <div class="order-header">
                      <div class="order-header-main">
                        <span class="order-id">#{{ order.id }}</span>
                        <span class="order-table">{{ order.table_name }}</span>
                        @if (orderChannelBadgeKey(order); as channelKey) {
                          <span class="order-channel-badge" [class.marketplace]="isMarketplaceDelivery(order)">{{ channelKey | translate }}</span>
                        }
                        @if (order.table_group_label) {
                          <span class="order-table-group">{{ order.table_group_label }}</span>
                        }
                        @if (order.customer_name) {
                          <span class="order-customer">{{ 'ORDERS.CUSTOMER' | translate }}: {{ order.customer_name }}</span>
                        }
                        @if (order.staff_urgent) {
                          <span class="order-urgent-badge">{{ 'ORDERS.URGENT_BADGE' | translate }}</span>
                        }
                        @if (order.hub_fulfillment?.status === 'prepared_at_hq') {
                          <span class="order-hub-badge prepared" data-testid="hub-prepared-badge">{{ 'ORDERS.HUB_PREPARED_BADGE' | translate }}</span>
                        } @else if (order.hub_fulfillment) {
                          <span class="order-hub-badge" data-testid="hub-fulfillment-badge">{{ hubFulfillmentLabel(order.hub_fulfillment.status) | translate }}</span>
                        }
                        <span class="order-time" [title]="formatExactTime(order.created_at)">{{ 'ORDERS.ORDER_TIME' | translate }}: {{ formatOrderTime(order.created_at) }}</span>
                      </div>
                    </div>

                    @if (isDeliveryChannel(order)) {
                      <div class="order-delivery-meta">
                        @if (order.delivery_address) {
                          <div>{{ 'ORDERS.DELIVERY_ADDRESS' | translate }}: {{ order.delivery_address }}</div>
                        }
                        @if (order.customer_phone) {
                          <div>{{ 'ORDERS.DELIVERY_PHONE' | translate }}: {{ order.customer_phone }}</div>
                        }
                        @if (isSatisfechoDelivery(order)) {
                          <div>{{ 'ORDERS.COURIER' | translate }}: {{ courierDisplayName(order.courier_user_id) }}</div>
                        }
                      </div>
                    }

                    <div class="order-items">
                      @for (item of getSortedItems(order.items); track item.id) {
                        <div class="order-item" [class.removed]="item.removed_by_customer">
                          <div class="item-name-row">
                            <span class="item-qty">
                              @if (!item.removed_by_customer && item.status !== 'cancelled' && item.status !== 'delivered') {
                                <input type="number" 
                                  [value]="item.quantity" 
                                  (change)="updateItemQuantity(order.id, item.id!, +$any($event.target).value)"
                                  min="1" 
                                  class="quantity-input"
                                />
                              } @else {
                                {{ item.quantity }}x
                              }
                            </span>
                            <span class="item-name">{{ item.product_name }}</span>
                            @if (hasItemModifiersLine(item)) {
                              <span class="item-customization">{{ formatItemModifiersLine(item) }}</span>
                            }
                            @if (item.notes?.trim()) {
                              <span class="item-notes">{{ item.notes }}</span>
                            }
                          </div>
                          <div class="item-details-row">
                            <span class="item-price">
                              {{ formatPrice(item.price_cents) }}
                              @if (item.quantity > 1) {
                                <span class="price-total">({{ formatPrice(item.price_cents * item.quantity) }} total)</span>
                              }
                            </span>
                            <div class="item-actions">
                              @if (!item.removed_by_customer && item.status !== 'cancelled') {
                                <button class="btn-remove-item" (click)="removeItemStaff(order.id, item.id!, item.status ?? 'pending')" [title]="'ORDERS.REMOVE_ITEM' | translate">
                                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                    <path d="M18 6L6 18M6 6l12 12"/>
                                  </svg>
                                </button>
                              }
                              @if (item.status && !item.removed_by_customer) {
                                <div class="item-status-control">
                                  <button 
                                    class="item-status-badge clickable" 
                                    [class]="'status-' + item.status"
                                    (click)="toggleItemStatusDropdown(order.id, item.id!)"
                                    [title]="'ORDERS.CLICK_TO_CHANGE_STATUS' | translate">
                                    {{ getItemStatusLabel(item.status) }}
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                      <polyline points="6,9 12,15 18,9"/>
                                    </svg>
                                  </button>
                                  @if (itemStatusDropdownOpen() === order.id + '-' + item.id) {
                                    <div class="status-dropdown item-status-dropdown" (click)="$event.stopPropagation()">
                                      @if (getItemStatusTransitions(item.status).backward.length > 0) {
                                        <div class="dropdown-section">
                                          <div class="dropdown-label">{{ 'ORDERS.GO_BACK' | translate }}</div>
                                          @for (status of getItemStatusTransitions(item.status).backward; track status) {
                                            <button 
                                              class="dropdown-item backward"
                                              (click)="updateItemStatus(order.id, item.id!, status); itemStatusDropdownOpen.set(null)">
                                              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                                <polyline points="15,18 9,12 15,6"/>
                                              </svg>
                                              {{ getItemStatusLabel(status) }}
                                            </button>
                                          }
                                        </div>
                                      }
                                      @if (getItemStatusTransitions(item.status).forward.length > 0) {
                                        <div class="dropdown-section">
                                          <div class="dropdown-label">{{ 'ORDERS.MOVE_FORWARD' | translate }}</div>
                                          @for (status of getItemStatusTransitions(item.status).forward; track status) {
                                            <button 
                                              class="dropdown-item forward"
                                              (click)="updateItemStatus(order.id, item.id!, status); itemStatusDropdownOpen.set(null)">
                                              {{ getItemStatusLabel(status) }}
                                              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                                <polyline points="9,18 15,12 9,6"/>
                                              </svg>
                                            </button>
                                          }
                                        </div>
                                      }
                                    </div>
                                  }
                                </div>
                              }
                            </div>
                          </div>
                          @if (item.removed_by_customer) {
                            <div class="removed-indicator">
                              <span class="removed-label">{{ 'ORDERS.REMOVED_BY_CUSTOMER' | translate }}</span>
                              @if (item.removed_at) {
                                <span class="removed-time">{{ formatTime(item.removed_at) }}</span>
                              }
                            </div>
                          }
                        </div>
                      }
                    </div>

                    @if (displayOrderNotes(order.notes)) {
                      <div class="order-notes-banner">{{ 'ORDERS.ORDER_NOTES' | translate }}: {{ displayOrderNotes(order.notes) }}</div>
                    }

                    <div class="order-footer">
                      <div class="order-footer-left">
                        <span class="order-total">{{ 'ORDERS.TOTAL' | translate }}: {{ formatPrice(order.total_cents) }}</span>
                        @if (order.removed_items_count && order.removed_items_count > 0) {
                          <span class="removed-count">{{ 'ORDERS.ITEMS_REMOVED' | translate:{ count: order.removed_items_count } }}</span>
                        }
                      </div>
                      <div class="order-actions">
                        @if (canUpdateStatus() && order.status !== 'cancelled') {
                          <button type="button" class="btn btn-urgent" (click)="toggleStaffUrgent(order, $event)">
                            {{ order.staff_urgent ? ('ORDERS.CLEAR_URGENT' | translate) : ('ORDERS.MARK_URGENT' | translate) }}
                          </button>
                        }
                        @if (canUpdateStatus() && order.can_request_hub_fulfillment && order.status !== 'cancelled' && order.status !== 'paid') {
                          <button
                            type="button"
                            class="btn btn-secondary"
                            data-testid="request-hub-fulfillment"
                            (click)="requestHubFulfillment(order)"
                          >
                            {{ 'ORDERS.REQUEST_HQ_PREP' | translate }}
                          </button>
                        }
                        @if (order.table_token) {
                          <button
                            type="button"
                            class="btn btn-secondary"
                            data-testid="open-customer-display"
                            (click)="openCustomerDisplay(order)"
                            [title]="'ORDERS.CUSTOMER_DISPLAY_HINT' | translate"
                          >
                            {{ 'ORDERS.CUSTOMER_DISPLAY' | translate }}
                          </button>
                        }
                        <button type="button" class="btn btn-edit-order" (click)="openOrderEdit(order)" [title]="'ORDERS.EDIT_ORDER' | translate">
                          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                            <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                            <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                          </svg>
                          {{ 'COMMON.EDIT' | translate }}
                        </button>
                        @if (isSatisfechoDelivery(order) && canUpdateStatus() && order.status !== 'cancelled') {
                          <button type="button" class="btn btn-secondary" (click)="openEditDeliveryModal(order)">
                            {{ 'ORDERS.EDIT_DELIVERY' | translate }}
                          </button>
                        }
                        @if (order.status !== 'paid' && order.status !== 'cancelled' && canMarkPaid()) {
                          <button
                            type="button"
                            class="btn"
                            [class.btn-secondary]="canFinishOrder()"
                            [class.btn-primary]="!canFinishOrder()"
                            (click)="markAsPaid(order)"
                            [title]="'ORDERS.PAY_NOW_HINT' | translate">
                            {{ 'ORDERS.PAY_NOW' | translate }}
                          </button>
                        }
                        @if (order.status !== 'paid' && order.status !== 'cancelled' && canFinishOrder()) {
                          <button type="button" class="btn btn-success" (click)="openFinishPaymentModal(order)" [title]="'ORDERS.FINISH_ORDER_MENU' | translate">
                            {{ 'ORDERS.FINISH_ORDER' | translate }}
                          </button>
                        }
                        <div class="status-control">
                          <button
                            class="status-badge-btn"
                            [class]="order.status"
                            (click)="toggleStatusDropdown(order.id)"
                            [title]="'ORDERS.CLICK_TO_CHANGE_STATUS' | translate">
                            {{ getStatusLabel(order.status) }}
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                              <polyline points="6,9 12,15 18,9"/>
                            </svg>
                          </button>
                          @if (statusDropdownOpen() === order.id) {
                            <div class="status-dropdown" (click)="$event.stopPropagation()">
                              @if (getOrderStatusTransitions(order.status).backward.length > 0) {
                                <div class="dropdown-section">
                                  <div class="dropdown-label">{{ 'ORDERS.GO_BACK' | translate }}</div>
                                  @for (status of getOrderStatusTransitions(order.status).backward; track status) {
                                    <button
                                      class="dropdown-item backward"
                                      (click)="updateStatus(order, status)">
                                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <polyline points="15,18 9,12 15,6"/>
                                      </svg>
                                      {{ getStatusLabel(status) }}
                                    </button>
                                  }
                                </div>
                              }
                              @if (getOrderStatusTransitions(order.status).forward.length > 0) {
                                <div class="dropdown-section">
                                  <div class="dropdown-label">{{ 'ORDERS.MOVE_FORWARD' | translate }}</div>
                                  @for (status of getOrderStatusTransitions(order.status).forward; track status) {
                                    <button
                                      class="dropdown-item forward"
                                      (click)="updateStatus(order, status)">
                                      {{ getStatusLabel(status) }}
                                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <polyline points="9,18 15,12 9,6"/>
                                      </svg>
                                    </button>
                                  }
                                </div>
                              }
                              @if (order.status !== 'paid' && order.status !== 'cancelled' && canMarkPaid()) {
                                <div class="dropdown-section">
                                  <button
                                    class="dropdown-item forward"
                                    (click)="markAsPaid(order); statusDropdownOpen.set(null)">
                                    {{ 'ORDERS.MARK_AS_PAID' | translate }}
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                      <polyline points="9,18 15,12 9,6"/>
                                    </svg>
                                  </button>
                                </div>
                              }
                              @if (order.status !== 'paid' && order.status !== 'cancelled' && canFinishOrder()) {
                                <div class="dropdown-section">
                                  <button
                                    class="dropdown-item forward"
                                    (click)="openFinishPaymentModal(order); statusDropdownOpen.set(null)">
                                    {{ 'ORDERS.FINISH_ORDER_MENU' | translate }}
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                      <polyline points="9,18 15,12 9,6"/>
                                    </svg>
                                  </button>
                                </div>
                              }
                              @if (orderCanUnmarkPaid(order) && canUnmarkPaid()) {
                                <div class="dropdown-section">
                                  <button
                                    class="dropdown-item backward"
                                    (click)="unmarkPaid(order)">
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                      <polyline points="15,18 9,12 15,6"/>
                                    </svg>
                                    {{ 'ORDERS.UNMARK_PAID' | translate }}
                                  </button>
                                </div>
                              }
                            </div>
                          }
                        </div>
                        @if (canDeleteThisOrder(order)) {
                          <button type="button" class="btn btn-delete-order" (click)="deleteOrder(order)" [title]="'ORDERS.DELETE_ORDER' | translate">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                              <path d="M3 6h18M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
                              <line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/>
                            </svg>
                            {{ 'ORDERS.DELETE_ORDER' | translate }}
                          </button>
                        }
                        @if (canViewOrderAudit()) {
                          <button type="button" class="btn btn-secondary" (click)="openOrderAudit(order)" [title]="'ORDERS.AUDIT_LOG' | translate">
                            {{ 'ORDERS.AUDIT_LOG' | translate }}
                          </button>
                        }
                        @if (order.table_id != null && order.table_token) {
                          <button type="button" class="btn btn-menu-link" (click)="openMenuForOrder(order)" [title]="'ORDERS.OPEN_MENU_LINK' | translate">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                              <path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>
                            </svg>
                            {{ 'ORDERS.OPEN_MENU' | translate }}
                          </button>
                        }
                        <button type="button" class="btn btn-print" (click)="openFacturaModal(order)" [title]="'CUSTOMERS.PRINT_FACTURA' | translate">
                          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 01-2-2v-5a2 2 0 012-2h16a2 2 0 012 2v5a2 2 0 01-2 2h-2"/>
                          </svg>
                        </button>
                      </div>
                    </div>
                  </div>
                }
              </div>
            } @else if (viewMode() === 'active' && activeOrders().length === 0 && notPaidOrders().length === 0) {
              <div class="empty-state">
                <div class="empty-icon">
                  <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                    <polyline points="14,2 14,8 20,8"/>
                  </svg>
                </div>
                <h3>{{ 'ORDERS.NO_ORDERS' | translate }}</h3>
                @if (tableScopeId() != null) {
                  <p>{{ 'ORDERS.NO_ORDERS_TABLE_DESC' | translate }}</p>
                  <button
                    type="button"
                    class="btn btn-primary"
                    (click)="openStaffMenuForScopedTable()"
                    [disabled]="staffMenuOpening()"
                    data-testid="orders-empty-start-order">
                    {{ 'ORDERS.START_ORDER' | translate }}
                  </button>
                } @else {
                  <p>{{ 'ORDERS.NO_ORDERS_DESC' | translate }}</p>
                }
              </div>
            }

            <!-- Not Paid Yet Section -->
            @if (viewMode() === 'not_paid') {
              @if (notPaidOrders().length > 0) {
                <div class="order-grid">
                  @for (order of notPaidOrders(); track order.id) {
                    <div class="order-card" [id]="'order-card-' + order.id" [class]="'status-' + order.status + (orderCardHasOpenStatusDropdown(order.id) ? ' status-dropdown-open' : '')">
                      <div class="order-header">
                        <div class="order-header-main">
                          <span class="order-id">#{{ order.id }}</span>
                          <span class="order-table">{{ order.table_name }}</span>
                          @if (orderChannelBadgeKey(order); as channelKey) {
                            <span class="order-channel-badge" [class.marketplace]="isMarketplaceDelivery(order)">{{ channelKey | translate }}</span>
                          }
                          @if (order.table_group_label) {
                            <span class="order-table-group">{{ order.table_group_label }}</span>
                          }
                          @if (order.customer_name) {
                            <span class="order-customer">{{ 'ORDERS.CUSTOMER' | translate }}: {{ order.customer_name }}</span>
                          }
                          @if (order.staff_urgent) {
                            <span class="order-urgent-badge">{{ 'ORDERS.URGENT_BADGE' | translate }}</span>
                          }
                          @if (order.hub_fulfillment?.status === 'prepared_at_hq') {
                            <span class="order-hub-badge prepared" data-testid="hub-prepared-badge">{{ 'ORDERS.HUB_PREPARED_BADGE' | translate }}</span>
                          } @else if (order.hub_fulfillment) {
                            <span class="order-hub-badge" data-testid="hub-fulfillment-badge">{{ hubFulfillmentLabel(order.hub_fulfillment.status) | translate }}</span>
                          }
                          <span class="order-time" [title]="formatExactTime(order.created_at)">{{ 'ORDERS.ORDER_TIME' | translate }}: {{ formatOrderTime(order.created_at) }}</span>
                        </div>
                      </div>

                      @if (isDeliveryChannel(order)) {
                        <div class="order-delivery-meta">
                          @if (order.delivery_address) {
                            <div>{{ 'ORDERS.DELIVERY_ADDRESS' | translate }}: {{ order.delivery_address }}</div>
                          }
                          @if (order.customer_phone) {
                            <div>{{ 'ORDERS.DELIVERY_PHONE' | translate }}: {{ order.customer_phone }}</div>
                          }
                          @if (isSatisfechoDelivery(order)) {
                            <div>{{ 'ORDERS.COURIER' | translate }}: {{ courierDisplayName(order.courier_user_id) }}</div>
                          }
                        </div>
                      }

                      <div class="order-items">
                        @for (item of getSortedItems(order.items); track item.id) {
                          <div class="order-item" [class.removed]="item.removed_by_customer">
                            <div class="item-name-row">
                              <span class="item-qty">
                                @if (!item.removed_by_customer && item.status !== 'cancelled' && item.status !== 'delivered') {
                                  <input type="number"
                                    [value]="item.quantity"
                                    (change)="updateItemQuantity(order.id, item.id!, +$any($event.target).value)"
                                    min="1"
                                    class="quantity-input"
                                  />
                                } @else {
                                  {{ item.quantity }}x
                                }
                              </span>
                              <span class="item-name">{{ item.product_name }}</span>
                              @if (hasItemModifiersLine(item)) {
                                <span class="item-customization">{{ formatItemModifiersLine(item) }}</span>
                              }
                              @if (item.notes?.trim()) {
                                <span class="item-notes">{{ item.notes }}</span>
                              }
                            </div>
                            <div class="item-details-row">
                              <span class="item-price">
                                {{ formatPrice(item.price_cents) }}
                                @if (item.quantity > 1) {
                                  <span class="price-total">({{ formatPrice(item.price_cents * item.quantity) }} total)</span>
                                }
                              </span>
                              <div class="item-actions">
                                @if (!item.removed_by_customer && item.status !== 'cancelled') {
                                  <button class="btn-remove-item" (click)="removeItemStaff(order.id, item.id!, item.status ?? 'pending')" [title]="'ORDERS.REMOVE_ITEM' | translate">
                                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                      <path d="M18 6L6 18M6 6l12 12"/>
                                    </svg>
                                  </button>
                                }
                                @if (item.status && !item.removed_by_customer) {
                                  <div class="item-status-control">
                                    <button
                                      class="item-status-badge clickable"
                                      [class]="'status-' + item.status"
                                      (click)="toggleItemStatusDropdown(order.id, item.id!)"
                                      [title]="'ORDERS.CLICK_TO_CHANGE_STATUS' | translate">
                                      {{ getItemStatusLabel(item.status) }}
                                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <polyline points="6,9 12,15 18,9"/>
                                      </svg>
                                    </button>
                                    @if (itemStatusDropdownOpen() === order.id + '-' + item.id) {
                                      <div class="status-dropdown item-status-dropdown" (click)="$event.stopPropagation()">
                                        @if (getItemStatusTransitions(item.status).backward.length > 0) {
                                          <div class="dropdown-section">
                                            <div class="dropdown-label">{{ 'ORDERS.GO_BACK' | translate }}</div>
                                            @for (status of getItemStatusTransitions(item.status).backward; track status) {
                                              <button
                                                class="dropdown-item backward"
                                                (click)="updateItemStatus(order.id, item.id!, status); itemStatusDropdownOpen.set(null)">
                                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                                  <polyline points="15,18 9,12 15,6"/>
                                                </svg>
                                                {{ getItemStatusLabel(status) }}
                                              </button>
                                            }
                                          </div>
                                        }
                                        @if (getItemStatusTransitions(item.status).forward.length > 0) {
                                          <div class="dropdown-section">
                                            <div class="dropdown-label">{{ 'ORDERS.MOVE_FORWARD' | translate }}</div>
                                            @for (status of getItemStatusTransitions(item.status).forward; track status) {
                                              <button
                                                class="dropdown-item forward"
                                                (click)="updateItemStatus(order.id, item.id!, status); itemStatusDropdownOpen.set(null)">
                                                {{ getItemStatusLabel(status) }}
                                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                                  <polyline points="9,18 15,12 9,6"/>
                                                </svg>
                                              </button>
                                            }
                                          </div>
                                        }
                                      </div>
                                    }
                                  </div>
                                }
                              </div>
                            </div>
                            @if (item.removed_by_customer) {
                              <div class="removed-indicator">
                                <span class="removed-label">{{ 'ORDERS.REMOVED_BY_CUSTOMER' | translate }}</span>
                                @if (item.removed_at) {
                                  <span class="removed-time">{{ formatTime(item.removed_at) }}</span>
                                }
                              </div>
                            }
                          </div>
                        }
                      </div>

                      <div class="order-footer">
                        <div class="order-footer-left">
                          <span class="order-total">{{ 'ORDERS.TOTAL' | translate }}: {{ formatPrice(order.total_cents) }}</span>
                          @if (order.removed_items_count && order.removed_items_count > 0) {
                            <span class="removed-count">{{ 'ORDERS.ITEMS_REMOVED' | translate:{ count: order.removed_items_count } }}</span>
                          }
                        </div>
                        <div class="order-actions">
                          @if (canUpdateStatus() && order.status !== 'cancelled') {
                            <button type="button" class="btn btn-urgent" (click)="toggleStaffUrgent(order, $event)">
                              {{ order.staff_urgent ? ('ORDERS.CLEAR_URGENT' | translate) : ('ORDERS.MARK_URGENT' | translate) }}
                            </button>
                          }
                          @if (canUpdateStatus() && order.can_request_hub_fulfillment && order.status !== 'cancelled' && order.status !== 'paid') {
                            <button
                              type="button"
                              class="btn btn-secondary"
                              data-testid="request-hub-fulfillment"
                              (click)="requestHubFulfillment(order)"
                            >
                              {{ 'ORDERS.REQUEST_HQ_PREP' | translate }}
                            </button>
                          }
                          @if (order.table_token) {
                            <button
                              type="button"
                              class="btn btn-secondary"
                              data-testid="open-customer-display"
                              (click)="openCustomerDisplay(order)"
                              [title]="'ORDERS.CUSTOMER_DISPLAY_HINT' | translate"
                            >
                              {{ 'ORDERS.CUSTOMER_DISPLAY' | translate }}
                            </button>
                          }
                          <button type="button" class="btn btn-edit-order" (click)="openOrderEdit(order)" [title]="'ORDERS.EDIT_ORDER' | translate">
                            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                              <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                              <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                            </svg>
                            {{ 'COMMON.EDIT' | translate }}
                          </button>
                          @if (isSatisfechoDelivery(order) && canUpdateStatus() && order.status !== 'cancelled') {
                            <button type="button" class="btn btn-secondary" (click)="openEditDeliveryModal(order)">
                              {{ 'ORDERS.EDIT_DELIVERY' | translate }}
                            </button>
                          }
                          @if (order.status !== 'paid' && order.status !== 'cancelled' && canMarkPaid()) {
                            <button
                              type="button"
                              class="btn"
                              [class.btn-secondary]="canFinishOrder()"
                              [class.btn-primary]="!canFinishOrder()"
                              (click)="markAsPaid(order)"
                              [title]="'ORDERS.PAY_NOW_HINT' | translate">
                              {{ 'ORDERS.PAY_NOW' | translate }}
                            </button>
                          }
                          @if (order.status !== 'paid' && order.status !== 'cancelled' && canFinishOrder()) {
                            <button type="button" class="btn btn-success" (click)="openFinishPaymentModal(order)" [title]="'ORDERS.FINISH_ORDER_MENU' | translate">
                              {{ 'ORDERS.FINISH_ORDER' | translate }}
                            </button>
                          }
                          <div class="status-control">
                            <button
                              class="status-badge-btn"
                              [class]="order.status"
                              (click)="toggleStatusDropdown(order.id)"
                              [title]="'ORDERS.CLICK_TO_CHANGE_STATUS' | translate">
                              {{ getStatusLabel(order.status) }}
                              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <polyline points="6,9 12,15 18,9"/>
                              </svg>
                            </button>
                            @if (statusDropdownOpen() === order.id) {
                              <div class="status-dropdown" (click)="$event.stopPropagation()">
                                @if (getOrderStatusTransitions(order.status).backward.length > 0) {
                                  <div class="dropdown-section">
                                    <div class="dropdown-label">{{ 'ORDERS.GO_BACK' | translate }}</div>
                                    @for (status of getOrderStatusTransitions(order.status).backward; track status) {
                                      <button
                                        class="dropdown-item backward"
                                        (click)="updateStatus(order, status)">
                                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                          <polyline points="15,18 9,12 15,6"/>
                                        </svg>
                                        {{ getStatusLabel(status) }}
                                      </button>
                                    }
                                  </div>
                                }
                                @if (getOrderStatusTransitions(order.status).forward.length > 0) {
                                  <div class="dropdown-section">
                                    <div class="dropdown-label">{{ 'ORDERS.MOVE_FORWARD' | translate }}</div>
                                    @for (status of getOrderStatusTransitions(order.status).forward; track status) {
                                      <button
                                        class="dropdown-item forward"
                                        (click)="updateStatus(order, status)">
                                        {{ getStatusLabel(status) }}
                                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                          <polyline points="9,18 15,12 9,6"/>
                                        </svg>
                                      </button>
                                    }
                                  </div>
                                }
                                @if (order.status !== 'paid' && order.status !== 'cancelled' && canMarkPaid()) {
                                  <div class="dropdown-section">
                                    <button
                                      class="dropdown-item forward"
                                      (click)="markAsPaid(order); statusDropdownOpen.set(null)">
                                      {{ 'ORDERS.MARK_AS_PAID' | translate }}
                                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <polyline points="9,18 15,12 9,6"/>
                                      </svg>
                                    </button>
                                  </div>
                                }
                                @if (order.status !== 'paid' && order.status !== 'cancelled' && canFinishOrder()) {
                                  <div class="dropdown-section">
                                    <button
                                      class="dropdown-item forward"
                                      (click)="openFinishPaymentModal(order); statusDropdownOpen.set(null)">
                                      {{ 'ORDERS.FINISH_ORDER_MENU' | translate }}
                                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <polyline points="9,18 15,12 9,6"/>
                                      </svg>
                                    </button>
                                  </div>
                                }
                                @if (orderCanUnmarkPaid(order) && canUnmarkPaid()) {
                                  <div class="dropdown-section">
                                    <button
                                      class="dropdown-item backward"
                                      (click)="unmarkPaid(order)">
                                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                        <polyline points="15,18 9,12 15,6"/>
                                      </svg>
                                      {{ 'ORDERS.UNMARK_PAID' | translate }}
                                    </button>
                                  </div>
                                }
                              </div>
                            }
                          </div>
                          @if (canDeleteThisOrder(order)) {
                            <button type="button" class="btn btn-delete-order" (click)="deleteOrder(order)" [title]="'ORDERS.DELETE_ORDER' | translate">
                              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <path d="M3 6h18M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
                                <line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/>
                              </svg>
                              {{ 'ORDERS.DELETE_ORDER' | translate }}
                            </button>
                          }
                          @if (canViewOrderAudit()) {
                            <button type="button" class="btn btn-secondary" (click)="openOrderAudit(order)" [title]="'ORDERS.AUDIT_LOG' | translate">
                              {{ 'ORDERS.AUDIT_LOG' | translate }}
                            </button>
                          }
                          @if (order.table_id != null && order.table_token) {
                            <button type="button" class="btn btn-menu-link" (click)="openMenuForOrder(order)" [title]="'ORDERS.OPEN_MENU_LINK' | translate">
                              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>
                              </svg>
                              {{ 'ORDERS.OPEN_MENU' | translate }}
                            </button>
                          }
                          <button type="button" class="btn btn-print" (click)="openFacturaModal(order)" [title]="'CUSTOMERS.PRINT_FACTURA' | translate">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                              <polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 01-2-2v-5a2 2 0 012-2h16a2 2 0 012 2v5a2 2 0 01-2 2h-2"/>
                            </svg>
                          </button>
                        </div>
                      </div>
                    </div>
                  }
                </div>
              } @else {
                <div class="empty-state">
                  <div class="empty-icon">
                    <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                      <path d="M9 12l2 2 4-4M21 12c0 4.97-4.03 9-9 9s-9-4.03-9-9 4.03-9 9-9 9 4.03 9 9z"/>
                    </svg>
                  </div>
                  <h3>{{ 'ORDERS.ALL_ORDERS_PAID' | translate }}</h3>
                  <p>{{ 'ORDERS.NO_UNPAID_ORDERS' | translate }}</p>
                </div>
              }
            }

            <!-- Delivery Orders Section -->
            @if (viewMode() === 'delivery') {
              @if (deliveryOrders().length > 0) {
                <div class="order-grid">
                  @for (order of deliveryOrders(); track order.id) {
                    <div class="order-card" [id]="'order-card-' + order.id" [class]="'status-' + order.status + (orderCardHasOpenStatusDropdown(order.id) ? ' status-dropdown-open' : '')">
                      <div class="order-header">
                        <div class="order-header-main">
                          <span class="order-id">#{{ order.id }}</span>
                          <span class="order-table">{{ order.table_name }}</span>
                          @if (orderChannelBadgeKey(order); as channelKey) {
                            <span class="order-channel-badge" [class.marketplace]="isMarketplaceDelivery(order)">{{ channelKey | translate }}</span>
                          }
                          @if (order.customer_name) {
                            <span class="order-customer">{{ 'ORDERS.CUSTOMER' | translate }}: {{ order.customer_name }}</span>
                          }
                          @if (order.staff_urgent) {
                            <span class="order-urgent-badge">{{ 'ORDERS.URGENT_BADGE' | translate }}</span>
                          }
                          @if (order.hub_fulfillment?.status === 'prepared_at_hq') {
                            <span class="order-hub-badge prepared" data-testid="hub-prepared-badge">{{ 'ORDERS.HUB_PREPARED_BADGE' | translate }}</span>
                          } @else if (order.hub_fulfillment) {
                            <span class="order-hub-badge" data-testid="hub-fulfillment-badge">{{ hubFulfillmentLabel(order.hub_fulfillment.status) | translate }}</span>
                          }
                          <span class="order-time" [title]="formatExactTime(order.created_at)">{{ 'ORDERS.ORDER_TIME' | translate }}: {{ formatOrderTime(order.created_at) }}</span>
                        </div>
                      </div>
                      <div class="order-delivery-meta">
                        @if (order.delivery_address) {
                          <div>{{ 'ORDERS.DELIVERY_ADDRESS' | translate }}: {{ order.delivery_address }}</div>
                        }
                        @if (order.customer_phone) {
                          <div>{{ 'ORDERS.DELIVERY_PHONE' | translate }}: {{ order.customer_phone }}</div>
                        }
                        @if (isSatisfechoDelivery(order)) {
                          <div>{{ 'ORDERS.COURIER' | translate }}: {{ courierDisplayName(order.courier_user_id) }}</div>
                        }
                        @if (isMarketplaceDelivery(order) && order.external_order_ref) {
                          <div>{{ 'ORDERS.MARKETPLACE_REF' | translate }}: {{ order.external_order_ref }}</div>
                        }
                      </div>
                      <div class="order-items">
                        @for (item of getSortedItems(order.items); track item.id) {
                          <div class="order-item" [class.removed]="item.removed_by_customer">
                            <div class="item-name-row">
                              <span class="item-qty">{{ item.quantity }}x</span>
                              <span class="item-name">{{ item.product_name }}</span>
                              @if (item.notes?.trim()) {
                                <span class="item-notes">{{ item.notes }}</span>
                              }
                            </div>
                            <div class="item-details-row">
                              <span class="item-price">{{ formatPrice(item.price_cents) }}</span>
                              @if (item.status) {
                                <span class="item-status-badge" [class]="'status-' + item.status">{{ getItemStatusLabel(item.status) }}</span>
                              }
                            </div>
                          </div>
                        }
                      </div>
                      @if (displayOrderNotes(order.notes)) {
                        <div class="order-notes-banner">{{ 'ORDERS.ORDER_NOTES' | translate }}: {{ displayOrderNotes(order.notes) }}</div>
                      }
                      <div class="order-footer">
                        <div class="order-footer-left">
                          <span class="order-total">{{ 'ORDERS.TOTAL' | translate }}: {{ formatPrice(order.total_cents) }}</span>
                        </div>
                        <div class="order-actions">
                          @if (order.table_token) {
                            <button
                              type="button"
                              class="btn btn-secondary"
                              data-testid="open-customer-display"
                              (click)="openCustomerDisplay(order)"
                              [title]="'ORDERS.CUSTOMER_DISPLAY_HINT' | translate"
                            >
                              {{ 'ORDERS.CUSTOMER_DISPLAY' | translate }}
                            </button>
                          }
                          <button type="button" class="btn btn-edit-order" (click)="openOrderEdit(order)" [title]="'ORDERS.EDIT_ORDER' | translate">
                            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                              <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                              <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
                            </svg>
                            {{ 'COMMON.EDIT' | translate }}
                          </button>
                          @if (isSatisfechoDelivery(order) && canUpdateStatus() && order.status !== 'cancelled') {
                            <button type="button" class="btn btn-secondary" (click)="openEditDeliveryModal(order)">
                              {{ 'ORDERS.EDIT_DELIVERY' | translate }}
                            </button>
                          }
                          @if (order.status !== 'paid' && order.status !== 'cancelled' && canMarkPaid()) {
                            <button type="button" class="btn btn-primary" (click)="markAsPaid(order)">{{ 'ORDERS.PAY_NOW' | translate }}</button>
                          }
                          @if (order.status !== 'paid' && order.status !== 'cancelled' && canFinishOrder()) {
                            <button type="button" class="btn btn-success" (click)="openFinishPaymentModal(order)">{{ 'ORDERS.FINISH_ORDER' | translate }}</button>
                          }
                        </div>
                      </div>
                    </div>
                  }
                </div>
              } @else {
                <div class="empty-state">
                  <div class="empty-icon">
                    <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                      <path d="M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z"/>
                      <polyline points="9 22 9 12 15 12 15 22"/>
                    </svg>
                  </div>
                  <h3>{{ 'ORDERS.NO_DELIVERY_ORDERS' | translate }}</h3>
                  <p>{{ 'ORDERS.NO_DELIVERY_ORDERS_DESC' | translate }}</p>
                  @if (canUpdateStatus()) {
                    <button type="button" class="btn btn-primary" (click)="openCreateDeliveryModal()">{{ 'ORDERS.NEW_DELIVERY_ORDER' | translate }}</button>
                  }
                </div>
              }
            }

            <!-- Order History Section (AG Grid) - only when History tab is selected -->
            @if (viewMode() === 'history') {
              @if (completedOrders().length > 0) {
                <div class="section-header history-header">
                  <h2>{{ 'ORDERS.ORDER_HISTORY' | translate }}</h2>
                  <span class="badge secondary">{{ completedOrders().length }}</span>
                </div>
                <div class="grid-container" (click)="onGridClick($event)">
                  <ag-grid-angular
                    style="width: 100%; height: 400px;"
                    [theme]="gridTheme"
                    [rowData]="completedOrders()"
                    [columnDefs]="columnDefs"
                    [defaultColDef]="defaultColDef"
                  />
                </div>
              } @else {
                <div class="empty-state">
                  <div class="empty-icon">
                    <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                      <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                      <polyline points="14,2 14,8 20,8"/>
                    </svg>
                  </div>
                  <h3>{{ 'ORDERS.ORDER_HISTORY' | translate }}</h3>
                  <p>{{ 'ORDERS.NO_ORDER_HISTORY_YET' | translate }}</p>
                </div>
              }
            }
          }
        </div>

        <!-- Order Edit Widget Modal (add/remove/change items, billing, print) -->
        @if (editOrder(); as order) {
          <div class="modal-overlay">
            <div class="modal modal-order-edit" (click)="$event.stopPropagation()" appFocusFirstInput>
              <div class="modal-header">
                <h3 class="edit-order-title">
                  <span class="edit-order-title-main">{{ 'COMMON.EDIT' | translate }} #{{ order.id }}</span>
                  @if (order.table_name) {
                    <span class="edit-order-title-sub">{{ order.table_name }}</span>
                  }
                </h3>
                <button class="icon-btn" (click)="closeOrderEdit()">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
              <div class="modal-body">
                <p class="order-summary">{{ 'ORDERS.TOTAL' | translate }}: {{ formatPrice(order.total_cents) }}{{ order.customer_name ? ' · ' + ('ORDERS.CUSTOMER' | translate) + ': ' + order.customer_name : '' }}</p>

                <div class="edit-order-items">
                  <div class="edit-order-label">{{ 'ORDERS.ITEMS' | translate }}</div>
                  @for (item of getSortedItems(order.items); track item.id) {
                    @if (!item.removed_by_customer) {
                      <div class="edit-order-item-block">
                        <div class="edit-order-row">
                          <span class="edit-item-name">{{ item.product_name }}</span>
                          <input type="number" class="quantity-input" [value]="item.quantity" min="1"
                            (change)="updateEditItemQuantity(order.id, item.id!, +$any($event.target).value)"
                          />
                          <select class="form-select edit-item-status" [ngModel]="item.status"
                            (ngModelChange)="updateEditItemStatus(order.id, item.id!, $event)"
                            [name]="'edit-status-' + item.id">
                            @for (s of ['pending','preparing','ready','delivered','cancelled']; track s) {
                              <option [value]="s">{{ getItemStatusLabel(s) }}</option>
                            }
                          </select>
                          <button type="button" class="btn btn-sm btn-secondary" (click)="toggleModifierEdit(item)">
                            {{ modifierEditItemId === item.id ? ('COMMON.CANCEL' | translate) : ('ORDERS.MODIFIERS' | translate) }}
                          </button>
                          <button type="button" class="btn btn-sm btn-remove-item" (click)="removeEditItem(order.id, item.id!, item.status ?? 'pending')" [title]="'ORDERS.REMOVE_ITEM' | translate">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                          </button>
                        </div>
                        @if (modifierEditItemId === item.id) {
                          <div class="modifier-edit-fields">
                            <label class="modifier-label">{{ 'ORDERS.LINE_MODIFIERS_REMOVE' | translate }}</label>
                            <input type="text" class="form-input" [(ngModel)]="modifierEditRemove" [name]="'mod-rem-' + item.id" [placeholder]="'ORDERS.LINE_MODIFIERS_REMOVE_PLACEHOLDER' | translate" />
                            <label class="modifier-label">{{ 'ORDERS.LINE_MODIFIERS_ADD' | translate }}</label>
                            <input type="text" class="form-input" [(ngModel)]="modifierEditAdd" [name]="'mod-add-' + item.id" [placeholder]="'ORDERS.LINE_MODIFIERS_ADD_PLACEHOLDER' | translate" />
                            <label class="modifier-label">{{ 'ORDERS.LINE_MODIFIERS_SUBSTITUTE' | translate }}</label>
                            <textarea class="form-input modifier-textarea" rows="2" [(ngModel)]="modifierEditSubstitute" [name]="'mod-sub-' + item.id" [placeholder]="'ORDERS.LINE_MODIFIERS_SUBSTITUTE_PLACEHOLDER' | translate"></textarea>
                            <button type="button" class="btn btn-primary btn-sm" (click)="saveItemModifiers(order.id, item)" [disabled]="savingItemModifiers()">
                              {{ savingItemModifiers() ? ('COMMON.LOADING' | translate) : ('ORDERS.SAVE_MODIFIERS' | translate) }}
                            </button>
                          </div>
                        }
                        <label class="modifier-label">{{ 'ORDERS.ITEM_NOTES' | translate }}</label>
                        <textarea class="form-input modifier-textarea" rows="2" [(ngModel)]="item.notes" [name]="'item-notes-' + item.id"
                          [placeholder]="'ORDERS.ITEM_NOTES_PLACEHOLDER' | translate" maxlength="500"
                          (blur)="saveEditItemNotes(order.id, item)"></textarea>
                      </div>
                    }
                  }
                </div>

                @if (canAddItemsToOrder(order)) {
                  <div class="form-group add-items-section">
                    <div class="edit-order-label">{{ 'ORDERS.ADD_ITEM' | translate }}</div>
                    <div class="add-items-row">
                      <select class="form-select" [(ngModel)]="addItemProductId" name="addProduct">
                        <option [ngValue]="null">{{ 'COMMON.SELECT' | translate }}</option>
                        @for (p of editOrderTenantProducts(); track p.id) {
                          <option [ngValue]="p.id">{{ p.name }} — {{ formatPrice(p.price_cents) }}</option>
                        }
                      </select>
                      <input type="number" class="quantity-input" [(ngModel)]="addItemQuantity" min="1" name="addQty" />
                      <button
                        type="button"
                        class="btn btn-primary"
                        (click)="addItemToEditOrder()"
                        [disabled]="!addItemProductId || addItemQuantity < 1 || addingItem() || !staffMenuToken"
                      >
                        {{ addingItem() ? ('COMMON.LOADING' | translate) : ('COMMON.ADD' | translate) }}
                      </button>
                    </div>
                    <div class="add-modifiers-fields">
                      <label class="modifier-label">{{ 'ORDERS.ITEM_NOTES' | translate }}</label>
                      <textarea class="form-input modifier-textarea" rows="2" [(ngModel)]="addItemNotes" name="addItemNotes"
                        [placeholder]="'ORDERS.ITEM_NOTES_PLACEHOLDER' | translate" maxlength="500"></textarea>
                      <label class="modifier-label">{{ 'ORDERS.LINE_MODIFIERS_REMOVE' | translate }}</label>
                      <input type="text" class="form-input" [(ngModel)]="addItemModifiersRemove" name="addModRem" [placeholder]="'ORDERS.LINE_MODIFIERS_REMOVE_PLACEHOLDER' | translate" />
                      <label class="modifier-label">{{ 'ORDERS.LINE_MODIFIERS_ADD' | translate }}</label>
                      <input type="text" class="form-input" [(ngModel)]="addItemModifiersAdd" name="addModAdd" [placeholder]="'ORDERS.LINE_MODIFIERS_ADD_PLACEHOLDER' | translate" />
                      <label class="modifier-label">{{ 'ORDERS.LINE_MODIFIERS_SUBSTITUTE' | translate }}</label>
                      <textarea class="form-input modifier-textarea" rows="2" [(ngModel)]="addItemModifiersSubstitute" name="addModSub" [placeholder]="'ORDERS.LINE_MODIFIERS_SUBSTITUTE_PLACEHOLDER' | translate"></textarea>
                    </div>
                  </div>
                }

                <div class="form-group">
                  <label for="edit-billing-customer">{{ 'CUSTOMERS.SELECT_FOR_FACTURA' | translate }}</label>
                  <select id="edit-billing-customer" class="form-select" [(ngModel)]="editOrderBillingId" name="editBillingCustomer">
                    <option [ngValue]="null">{{ 'COMMON.NONE' | translate }}</option>
                    @for (c of editOrderBillingCustomers(); track c.id) {
                      <option [ngValue]="c.id">{{ c.company_name || c.name }}{{ c.tax_id ? ' (' + c.tax_id + ')' : '' }}</option>
                    }
                  </select>
                </div>
                @if (fiscalInvoicingEnabled() && hasActiveFiscalAlta(editOrderFiscalInvoice())) {
                  <div class="fiscal-anulacion-block">
                    <p class="fiscal-anulacion-hint">{{ 'ORDERS.FISCAL_ANULACION_HINT' | translate }}: {{ editOrderFiscalInvoice()!.full_number }}</p>
                    <button type="button" class="btn btn-secondary btn-fiscal-cancel" (click)="cancelFiscalInvoiceForOrder(order, 'edit')" [disabled]="cancellingFiscalInvoice()">
                      {{ cancellingFiscalInvoice() ? ('COMMON.LOADING' | translate) : ('ORDERS.FISCAL_ANULACION' | translate) }}
                    </button>
                  </div>
                }
              </div>
              <div class="modal-actions">
                <button type="button" class="btn btn-secondary" (click)="closeOrderEdit()">{{ 'COMMON.CLOSE' | translate }}</button>
                <button type="button" class="btn btn-secondary" (click)="saveEditOrderBilling()">{{ 'COMMON.SAVE' | translate }}</button>
                <button type="button" class="btn btn-secondary" (click)="printEditOrderInvoice()">{{ 'ORDERS.PRINT_INVOICE' | translate }}</button>
                <button type="button" class="btn btn-secondary" (click)="printEditOrderKitchen()">{{ 'ORDERS.PRINT_KITCHEN' | translate }}</button>
                @if (order.status !== 'paid' && order.status !== 'cancelled' && canMarkPaid()) {
                  <button type="button" class="btn btn-primary" (click)="markEditOrderAsPaid(order)">{{ 'ORDERS.MARK_AS_PAID' | translate }}</button>
                }
                @if (order.status !== 'paid' && order.status !== 'cancelled' && canFinishOrder()) {
                  <button type="button" class="btn btn-success" (click)="markEditOrderFinish(order)">{{ 'ORDERS.FINISH_ORDER' | translate }}</button>
                }
              </div>
            </div>
          </div>
        }

        <!-- Create Satisfecho Delivery Order Modal -->
        @if (createDeliveryOpen()) {
          <div class="modal-overlay">
            <div class="modal modal-order-edit" (click)="$event.stopPropagation()" appFocusFirstInput>
              <div class="modal-header">
                <h3>{{ 'ORDERS.NEW_DELIVERY_ORDER' | translate }}</h3>
                <button class="icon-btn" (click)="closeCreateDeliveryModal()">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
              <div class="modal-body">
                <p class="modal-hint">{{ 'ORDERS.NEW_DELIVERY_HINT' | translate }}</p>
                <div class="form-group">
                  <label for="delivery-address">{{ 'ORDERS.DELIVERY_ADDRESS' | translate }} *</label>
                  <input id="delivery-address" type="text" class="form-input" [(ngModel)]="deliveryFormAddress" name="deliveryAddress" required />
                </div>
                <div class="form-group">
                  <label for="delivery-phone">{{ 'ORDERS.DELIVERY_PHONE' | translate }}</label>
                  <input id="delivery-phone" type="tel" class="form-input" [(ngModel)]="deliveryFormPhone" name="deliveryPhone" />
                </div>
                <div class="form-group">
                  <label for="delivery-customer">{{ 'ORDERS.CUSTOMER' | translate }}</label>
                  <input id="delivery-customer" type="text" class="form-input" [(ngModel)]="deliveryFormCustomerName" name="deliveryCustomer" />
                </div>
                <div class="form-group">
                  <label for="delivery-notes">{{ 'ORDERS.ORDER_NOTES' | translate }}</label>
                  <textarea id="delivery-notes" class="form-input modifier-textarea" rows="2" [(ngModel)]="deliveryFormNotes" name="deliveryNotes"></textarea>
                </div>
                <div class="form-group">
                  <label for="delivery-courier">{{ 'ORDERS.COURIER' | translate }}</label>
                  <select id="delivery-courier" class="form-select" [(ngModel)]="deliveryFormCourierId" name="deliveryCourier">
                    <option [ngValue]="null">{{ 'COMMON.NONE' | translate }}</option>
                    @for (c of couriers(); track c.id) {
                      <option [ngValue]="c.id">{{ c.full_name || c.email }}</option>
                    }
                  </select>
                </div>
                <div class="edit-order-label">{{ 'ORDERS.ITEMS' | translate }} *</div>
                <div class="delivery-draft-items">
                  @for (line of deliveryDraftItems; track $index; let i = $index) {
                    <div class="edit-order-row">
                      <span class="edit-item-name">{{ line.name }} × {{ line.quantity }}</span>
                      <button type="button" class="btn btn-sm btn-secondary" (click)="removeDeliveryDraftItem(i)">{{ 'ORDERS.REMOVE_ITEM' | translate }}</button>
                    </div>
                  }
                </div>
                <div class="add-items-row">
                  <select class="form-select" [(ngModel)]="deliveryAddProductId" name="deliveryAddProduct">
                    <option [ngValue]="null">{{ 'COMMON.SELECT' | translate }}</option>
                    @for (p of deliveryProducts(); track p.id) {
                      <option [ngValue]="p.id">{{ p.name }} — {{ formatPrice(p.price_cents) }}</option>
                    }
                  </select>
                  <input type="number" class="quantity-input" [(ngModel)]="deliveryAddQuantity" min="1" name="deliveryAddQty" />
                  <button type="button" class="btn btn-secondary" (click)="addDeliveryDraftItem()" [disabled]="!deliveryAddProductId || deliveryAddQuantity < 1">
                    {{ 'COMMON.ADD' | translate }}
                  </button>
                </div>
              </div>
              <div class="modal-actions">
                <button type="button" class="btn btn-secondary" (click)="closeCreateDeliveryModal()">{{ 'COMMON.CANCEL' | translate }}</button>
                <button type="button" class="btn btn-primary" (click)="submitCreateDelivery()" [disabled]="creatingDelivery() || !deliveryFormAddress.trim() || deliveryDraftItems.length === 0">
                  {{ creatingDelivery() ? ('COMMON.LOADING' | translate) : ('ORDERS.CREATE_DELIVERY' | translate) }}
                </button>
              </div>
            </div>
          </div>
        }

        <!-- Edit Satisfecho Delivery metadata Modal -->
        @if (editDeliveryOrder(); as dOrder) {
          <div class="modal-overlay">
            <div class="modal modal-order-edit" (click)="$event.stopPropagation()" appFocusFirstInput>
              <div class="modal-header">
                <h3>{{ 'ORDERS.EDIT_DELIVERY' | translate }} — #{{ dOrder.id }}</h3>
                <button class="icon-btn" (click)="closeEditDeliveryModal()">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
              <div class="modal-body">
                <div class="form-group">
                  <label for="edit-delivery-address">{{ 'ORDERS.DELIVERY_ADDRESS' | translate }} *</label>
                  <input id="edit-delivery-address" type="text" class="form-input" [(ngModel)]="deliveryFormAddress" name="editDeliveryAddress" />
                </div>
                <div class="form-group">
                  <label for="edit-delivery-phone">{{ 'ORDERS.DELIVERY_PHONE' | translate }}</label>
                  <input id="edit-delivery-phone" type="tel" class="form-input" [(ngModel)]="deliveryFormPhone" name="editDeliveryPhone" />
                </div>
                <div class="form-group">
                  <label for="edit-delivery-customer">{{ 'ORDERS.CUSTOMER' | translate }}</label>
                  <input id="edit-delivery-customer" type="text" class="form-input" [(ngModel)]="deliveryFormCustomerName" name="editDeliveryCustomer" />
                </div>
                <div class="form-group">
                  <label for="edit-delivery-notes">{{ 'ORDERS.ORDER_NOTES' | translate }}</label>
                  <textarea id="edit-delivery-notes" class="form-input modifier-textarea" rows="2" [(ngModel)]="deliveryFormNotes" name="editDeliveryNotes"></textarea>
                </div>
                <div class="form-group">
                  <label for="edit-delivery-courier">{{ 'ORDERS.COURIER' | translate }}</label>
                  <select id="edit-delivery-courier" class="form-select" [(ngModel)]="deliveryFormCourierId" name="editDeliveryCourier">
                    <option [ngValue]="null">{{ 'COMMON.NONE' | translate }}</option>
                    @for (c of couriers(); track c.id) {
                      <option [ngValue]="c.id">{{ c.full_name || c.email }}</option>
                    }
                  </select>
                </div>
              </div>
              <div class="modal-actions">
                <button type="button" class="btn btn-secondary" (click)="closeEditDeliveryModal()">{{ 'COMMON.CANCEL' | translate }}</button>
                <button type="button" class="btn btn-primary" (click)="submitEditDelivery()" [disabled]="savingDelivery() || !deliveryFormAddress.trim()">
                  {{ savingDelivery() ? ('COMMON.LOADING' | translate) : ('COMMON.SAVE' | translate) }}
                </button>
              </div>
            </div>
          </div>
        }

        <!-- Print Factura Modal -->
        @if (facturaOrder()) {
          <div class="modal-overlay">
            <div class="modal modal-edit-order" (click)="$event.stopPropagation()" appFocusFirstInput>
              <div class="modal-header">
                <h3>{{ facturaModalEditMode() ? ('ORDERS.EDIT_ORDER' | translate) : ('CUSTOMERS.PRINT_FACTURA' | translate) }}</h3>
                <button class="icon-btn" (click)="closeFacturaModal()">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
              <div class="modal-body">
                <p class="order-summary">{{ 'ORDERS.ORDER_ID' | translate }}{{ facturaOrder()!.id }} — {{ facturaOrder()!.table_name }} — {{ formatPrice(facturaOrder()!.total_cents) }}</p>
                <div class="form-group">
                  <label for="factura-customer">{{ 'CUSTOMERS.SELECT_FOR_FACTURA' | translate }}</label>
                  <select id="factura-customer" class="form-select" [(ngModel)]="facturaCustomerId" name="facturaCustomer" (ngModelChange)="onFacturaCustomerChange()">
                    <option [ngValue]="null">{{ 'COMMON.NONE' | translate }}</option>
                    @for (c of facturaCustomers(); track c.id) {
                      <option [ngValue]="c.id">{{ c.company_name || c.name }}{{ c.tax_id ? ' (' + c.tax_id + ')' : '' }}</option>
                    }
                  </select>
                </div>
                <div class="form-group">
                  <label for="factura-email-to">{{ 'ORDERS.EMAIL_INVOICE_TO' | translate }}</label>
                  <input
                    id="factura-email-to"
                    type="email"
                    class="form-input"
                    [(ngModel)]="facturaEmailTo"
                    name="facturaEmailTo"
                    autocomplete="email"
                    data-testid="factura-email-to"
                    [placeholder]="'ORDERS.EMAIL_INVOICE_PLACEHOLDER' | translate"
                  />
                  @if (facturaOrder()?.invoice_email_sent_at) {
                    <p class="hint" data-testid="factura-email-already-sent">{{ 'ORDERS.EMAIL_INVOICE_ALREADY_SENT_HINT' | translate }}</p>
                  }
                </div>
                @if (fiscalInvoicingEnabled() && hasActiveFiscalAlta(facturaFiscalInvoice())) {
                  <div class="fiscal-anulacion-block">
                    <p class="fiscal-anulacion-hint">{{ 'ORDERS.FISCAL_ANULACION_HINT' | translate }}: {{ facturaFiscalInvoice()!.full_number }}</p>
                    <button type="button" class="btn btn-secondary btn-fiscal-cancel" (click)="cancelFiscalInvoiceForOrder(facturaOrder()!, 'factura')" [disabled]="cancellingFiscalInvoice()">
                      {{ cancellingFiscalInvoice() ? ('COMMON.LOADING' | translate) : ('ORDERS.FISCAL_ANULACION' | translate) }}
                    </button>
                  </div>
                }
              </div>
              <div class="modal-actions">
                <button type="button" class="btn btn-secondary" (click)="closeFacturaModal()">{{ 'COMMON.CANCEL' | translate }}</button>
                <button
                  type="button"
                  class="btn btn-secondary"
                  (click)="emailFacturaAndClose()"
                  [disabled]="emailingFactura()"
                  data-testid="factura-email-send"
                >
                  {{ emailingFactura() ? ('COMMON.LOADING' | translate) : ('ORDERS.EMAIL_INVOICE' | translate) }}
                </button>
                @if (facturaModalEditMode()) {
                  <button type="button" class="btn btn-secondary" (click)="printFacturaAndClose()">
                    {{ 'ORDERS.PRINT_INVOICE' | translate }}
                  </button>
                  <button type="button" class="btn btn-primary" (click)="saveFacturaCustomerAndClose()">
                    {{ 'COMMON.SAVE' | translate }}
                  </button>
                } @else {
                  <button type="button" class="btn btn-primary" (click)="printFacturaAndClose()">
                    {{ 'ORDERS.PRINT_INVOICE' | translate }}
                  </button>
                }
              </div>
            </div>
          </div>
        }

        <!-- Mark as Paid / Finish order Modal -->
        @if (orderToMarkPaid()) {
          <div class="modal-overlay">
            <div
              class="modal modal-payment"
              (click)="$event.stopPropagation()"
              appFocusFirstInput
              data-testid="payment-modal"
            >
              <div class="modal-header">
                <h3>{{ paymentModalFinishMode() ? ('ORDERS.FINISH_ORDER_TITLE' | translate) : ('ORDERS.MARK_ORDER_AS_PAID' | translate) }}</h3>
                <button class="icon-btn" (click)="closePaymentModal()">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
              <div class="modal-body">
                <p>{{ 'ORDERS.ORDER_ID' | translate }}{{ orderToMarkPaid()!.id }}</p>
                <p class="payment-amount-line">
                  {{ 'ORDERS.SUBTOTAL' | translate }}: {{ formatPrice(orderPaymentSubtotal(orderToMarkPaid()!)) }}
                </p>
                @if ((orderToMarkPaid()!.delivery_fee_cents || 0) > 0) {
                  <p class="payment-amount-line" data-testid="delivery-fee-line">
                    {{ 'ORDERS.DELIVERY_FEE' | translate }}:
                    {{ formatPrice(orderToMarkPaid()!.delivery_fee_cents || 0) }}
                  </p>
                }
                @if ((orderToMarkPaid()!.floor_surcharge_cents || 0) > 0) {
                  <p class="payment-amount-line" data-testid="floor-surcharge-line">
                    {{
                      'ORDERS.FLOOR_SURCHARGE'
                        | translate
                          : {
                              percent:
                                orderToMarkPaid()!.floor_surcharge_percent != null
                                  ? orderToMarkPaid()!.floor_surcharge_percent
                                  : ''
                            }
                    }}:
                    {{ formatPrice(orderToMarkPaid()!.floor_surcharge_cents || 0) }}
                  </p>
                }
                @if ((orderToMarkPaid()!.loyalty_discount_cents || 0) > 0) {
                  <p class="payment-amount-line" data-testid="loyalty-discount-line">
                    {{ 'ORDERS.LOYALTY_DISCOUNT' | translate }}:
                    −{{ formatPrice(orderToMarkPaid()!.loyalty_discount_cents || 0) }}
                  </p>
                }
                @if (canRedeemLoyalty() && !(orderToMarkPaid()!.loyalty_units_redeemed)) {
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
                      <button type="button" class="btn btn-sm" [class.btn-primary]="paymentTipPercent === 0" [class.btn-secondary]="paymentTipPercent !== 0" (click)="paymentTipPercent = 0">
                        {{ 'ORDERS.TIP_NONE' | translate }}
                      </button>
                      @for (p of tipPresetsForPayment(); track p) {
                        <button type="button" class="btn btn-sm" [class.btn-primary]="paymentTipPercent === p" [class.btn-secondary]="paymentTipPercent !== p" (click)="paymentTipPercent = p">
                          {{ p }}%
                        </button>
                      }
                    </div>
                    @if (paymentTipPercent > 0) {
                      <p class="modal-hint payment-tip-preview">
                        {{ 'ORDERS.TIP_AMOUNT' | translate }}: {{ formatPrice(paymentTipPreviewCents(orderToMarkPaid()!)) }}
                        — {{ 'ORDERS.AMOUNT_DUE' | translate }}: {{ formatPrice(paymentGrandTotalCents(orderToMarkPaid()!)) }}
                      </p>
                    }
                  </div>
                }
                @if (paymentModalFinishMode()) {
                  <p class="modal-hint">{{ 'ORDERS.FINISH_ORDER_HELP' | translate }}</p>
                } @else {
                  <p class="modal-hint">{{ 'ORDERS.PAY_NOW_HELP' | translate }}</p>
                }
                @if (orderToMarkPaid(); as payOrder) {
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
                            @if (p.payer_label) { ({{ p.payer_label }}) }
                            @if (payOrder.paid_at && fiscalInvoicingEnabled()) {
                              <button
                                type="button"
                                class="btn btn-sm btn-secondary"
                                style="margin-left: 0.5rem;"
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
                    @if (!paymentModalFinishMode() && paymentAmountRemainingCents(payOrder) > 0) {
                      @if (guestSessionGroups(payOrder).length > 0) {
                        <div class="form-group" data-testid="split-by-guest-session">
                          <label>{{ 'ORDERS.SPLIT_BY_GUEST_SESSION' | translate }}</label>
                          <p class="modal-hint">{{ 'ORDERS.SPLIT_BY_GUEST_SESSION_HINT' | translate }}</p>
                          <ul class="split-line-list">
                            @for (g of guestSessionGroups(payOrder); track guestSessionTrack(g)) {
                              <li class="split-line-row" style="justify-content: space-between; gap: 0.5rem;">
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
                  <select id="payment-method" [(ngModel)]="paymentMethod" class="form-select">
                    <option value="cash">{{ 'ORDERS.CASH' | translate }}</option>
                    <option value="terminal">{{ 'ORDERS.CARD_TERMINAL' | translate }}</option>
                    <option value="stripe">{{ 'ORDERS.STRIPE_ONLINE' | translate }}</option>
                    <option value="other">{{ 'ORDERS.OTHER' | translate }}</option>
                  </select>
                </div>
              </div>
              <div class="modal-actions">
                <button class="btn btn-secondary" (click)="closePaymentModal()">{{ 'ORDERS.CANCEL' | translate }}</button>
                <button class="btn btn-primary" (click)="confirmMarkAsPaid()" [disabled]="processingPayment()">
                  @if (processingPayment()) {
                    {{ 'ORDERS.PROCESSING' | translate }}
                  } @else if (paymentModalFinishMode()) {
                    {{ 'ORDERS.FINISH_ORDER_CONFIRM' | translate }}
                  } @else {
                    {{ 'ORDERS.MARK_AS_PAID' | translate }}
                  }
                </button>
              </div>
            </div>
          </div>
        }

        <!-- Order change audit (#473) -->
        @if (orderAuditOpen()) {
          <div class="modal-overlay" (click)="closeOrderAudit()">
            <div class="modal" (click)="$event.stopPropagation()" appFocusFirstInput>
              <div class="modal-header">
                <h3>{{ 'ORDERS.AUDIT_LOG_TITLE' | translate:{ id: orderAuditOrderId() } }}</h3>
                <button class="icon-btn" (click)="closeOrderAudit()">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
              <div class="modal-body">
                @if (orderAuditLoading()) {
                  <p>{{ 'COMMON.LOADING' | translate }}</p>
                } @else if (orderAuditError()) {
                  <p class="error-text">{{ orderAuditError() }}</p>
                } @else if (orderAuditEvents().length === 0) {
                  <p>{{ 'ORDERS.AUDIT_LOG_EMPTY' | translate }}</p>
                } @else {
                  <ul class="order-audit-list">
                    @for (ev of orderAuditEvents(); track ev.id) {
                      <li>
                        <strong>{{ formatOrderAuditTime(ev.created_at) }}</strong>
                        - {{ formatOrderAuditAction(ev.action) }}
                        ({{ ev.actor_name || ('ORDERS.AUDIT_ACTOR_UNKNOWN' | translate) }})
                        <div class="muted">{{ ev.summary }}</div>
                      </li>
                    }
                  </ul>
                }
              </div>
              <div class="modal-actions">
                <button class="btn btn-secondary" (click)="closeOrderAudit()">{{ 'COMMON.CLOSE' | translate }}</button>
              </div>
            </div>
          </div>
        }

        <!-- Confirmation Modal (replaces native confirm/prompt) -->
        @if (confirmAction()) {
          <div class="modal-overlay" (click)="closeConfirmModal()">
            <div class="modal" (click)="$event.stopPropagation()" appFocusFirstInput>
              <div class="modal-header">
                <h3>{{ 'COMMON.CONFIRM' | translate }}</h3>
                <button class="icon-btn" (click)="closeConfirmModal()">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
              <div class="modal-body">
                <p>{{ confirmAction()!.message }}</p>
                @if (confirmAction()!.requireReason) {
                  <div class="form-group">
                    <textarea 
                      class="form-textarea"
                      [(ngModel)]="confirmReason"
                      rows="3"
                      [placeholder]="'COMMON.DESCRIPTION' | translate"
                    ></textarea>
                  </div>
                }
              </div>
              <div class="modal-actions">
                <button class="btn btn-secondary" (click)="closeConfirmModal()">{{ 'COMMON.CANCEL' | translate }}</button>
                <button class="btn btn-primary" (click)="handleConfirm()">
                  {{ confirmAction()!.confirmText || ('COMMON.CONFIRM' | translate) }}
                </button>
              </div>
            </div>
          </div>
        }

        <!-- Toast Notification -->
        @if (toast()) {
          <div class="toast" [class]="toast()!.type">
            <span>{{ toast()!.message }}</span>
            <button class="toast-close" type="button" (click)="dismissToast()" [attr.aria-label]="'COMMON.CLOSE' | translate">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M18 6L6 18M6 6l12 12"/>
              </svg>
            </button>
          </div>
        }

        <!-- Waiter Alert Banner -->
        @if (waiterAlert()) {
          <div class="waiter-alert-banner" [class.payment]="waiterAlert()!.type === 'payment_requested'">
            <div class="waiter-alert-icon">
              @if (waiterAlert()!.type === 'call_waiter') {
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M15.05 5A5 5 0 0 1 19 8.95M15.05 1A9 9 0 0 1 23 8.94"/>
                  <path d="M22 16.92v3a2 2 0 0 1-2.18 2A19.79 19.79 0 0 1 3 5.18 2 2 0 0 1 5 3h3a2 2 0 0 1 2 1.72c.13.81.36 1.61.68 2.36a2 2 0 0 1-.45 2.11L8.91 10.5a16 16 0 0 0 6.59 6.59l1.31-1.32a2 2 0 0 1 2.11-.45c.75.32 1.55.55 2.36.68A2 2 0 0 1 22 16.92z"/>
                </svg>
              } @else {
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <rect x="1" y="4" width="22" height="16" rx="2" ry="2"/>
                  <line x1="1" y1="10" x2="23" y2="10"/>
                </svg>
              }
            </div>
            <div class="waiter-alert-text">
              <strong>{{ waiterAlert()!.tableName }}</strong>
              <span>{{ waiterAlert()!.type === 'call_waiter' ? ('NOTIFICATIONS.CALL_WAITER_YOURS' | translate) : ('NOTIFICATIONS.PAYMENT_REQUEST_YOURS' | translate) }}</span>
              @if (waiterAlert()!.message) {
                <span class="waiter-alert-message">"{{ waiterAlert()!.message }}"</span>
              }
            </div>
            <button class="waiter-alert-dismiss" (click)="dismissWaiterAlert()">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M18 6L6 18M6 6l12 12"/>
              </svg>
            </button>
          </div>
        }
    </app-sidebar>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [`
    /* Title styles for content projected into app-staff-pos-page-header (#526). */
    h1 { font-size: 1.5rem; font-weight: 600; color: var(--color-text); margin: 0; }

    .orders-table-scope-banner {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: var(--space-3);
      padding: var(--space-3) var(--space-4);
      margin-bottom: var(--space-4);
      background: var(--color-primary-light);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      font-size: 0.9375rem;
      font-weight: 500;
      color: var(--color-text);
    }
    .orders-table-scope-actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-2);
      align-items: center;
    }
    .empty-state .btn {
      margin-top: var(--space-3);
    }

    .page-header-actions {
      display: flex;
      gap: 0.5rem;
      align-items: center;
      flex-wrap: wrap;
    }
    .order-delivery-meta {
      font-size: 0.8125rem;
      color: var(--color-text-muted);
      padding: 0.35rem 0.75rem 0.5rem;
      line-height: 1.4;
      border-bottom: 1px solid var(--color-border, #E7E5E4);
    }
    .order-channel-badge {
      display: inline-block;
      font-size: 0.6875rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.02em;
      padding: 0.15rem 0.45rem;
      border-radius: 4px;
      background: rgba(211, 82, 51, 0.12);
      color: #D35233;
      margin-left: 0.35rem;
    }
    .order-channel-badge.marketplace {
      background: rgba(59, 130, 246, 0.12);
      color: #2563eb;
    }
    .delivery-draft-items {
      margin-bottom: 0.75rem;
    }
        .filter-tabs {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      margin-bottom: var(--space-4);
      border-bottom: 2px solid var(--color-border);
    }
    .filter-tab {
      padding: var(--space-3) var(--space-4);
      background: none;
      border: none;
      border-bottom: 2px solid transparent;
      font-size: 0.875rem;
      font-weight: 600;
      color: var(--color-text-muted);
      cursor: pointer;
      transition: all 0.15s;
      display: flex;
      align-items: center;
      gap: var(--space-2);
      margin-bottom: -2px;
    }
    .filter-tab:hover {
      color: var(--color-text);
    }
    .filter-tab.active {
      color: var(--color-primary);
      border-bottom-color: var(--color-primary);
    }
    .tab-badge {
      background: var(--color-primary);
      color: white;
      padding: 2px 8px;
      border-radius: 12px;
      font-size: 0.75rem;
      font-weight: 600;
    }
    .section-header { display: flex; align-items: center; gap: var(--space-3); margin-bottom: var(--space-4); }
    .section-header h2 { font-size: 1.125rem; font-weight: 600; color: var(--color-text); margin: 0; }
    .history-header { margin-top: var(--space-6); }
    .badge {
      padding: var(--space-1) var(--space-3); border-radius: 20px; font-size: 0.75rem; font-weight: 600;
      background: var(--color-primary); color: white;
      &.secondary { background: var(--color-text-muted); }
    }

    .btn { display: inline-flex; align-items: center; gap: var(--space-2); padding: var(--space-3) var(--space-4); border: none; border-radius: var(--radius-md); font-size: 0.875rem; font-weight: 500; cursor: pointer; transition: all 0.15s ease; }
    .btn-primary { background: var(--color-primary); color: white; &:hover { background: var(--color-primary-hover); } }
    .btn-secondary { background: var(--color-bg); color: var(--color-text); border: 1px solid var(--color-border); &:hover { background: var(--color-border); } }
    .btn-success { background: var(--color-success); color: white; &:hover { background: #15803d; } }
    .btn-sm { padding: var(--space-2) var(--space-3); font-size: 0.8125rem; }

    .empty-state {
      text-align: center; padding: var(--space-8); background: var(--color-surface);
      border: 1px dashed var(--color-border); border-radius: var(--radius-lg);
      .empty-icon { color: var(--color-text-muted); margin-bottom: var(--space-4); }
      h3 { margin: 0 0 var(--space-2); font-size: 1.125rem; color: var(--color-text); }
      p { margin: 0; color: var(--color-text-muted); }
    }

    .order-grid { 
      display: grid; 
      grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
      gap: var(--space-4); 
      align-items: start;
    }
    
    .grid-container {
      width: 100%;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
    }

    .order-card {
      position: relative;
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-left: 4px solid transparent;
      border-radius: var(--radius-lg);
      overflow: visible;
      box-shadow: var(--shadow-sm);
      transition: box-shadow 0.2s ease, transform 0.2s ease;
      max-width: 100%;
      z-index: 1;
      &:hover {
        box-shadow: var(--shadow-md);
        transform: translateY(-2px);
      }
      &.status-dropdown-open {
        z-index: 9998;
      }
      &.status-pending { border-left-color: var(--color-warning); }
      &.status-preparing { border-left-color: #3B82F6; }
      &.status-ready { border-left-color: var(--color-success); }
      &.status-paid { border-left-color: var(--color-success); }
      &.status-completed { border-left-color: var(--color-text-muted); }
    }

    .order-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: var(--space-3);
      padding: var(--space-4);
      border-bottom: 1px solid var(--color-border);
      margin-bottom: var(--space-3);
    }
    .order-header-main { display: flex; flex-direction: column; gap: var(--space-1); min-width: 0; flex: 1; }
    .btn-edit-order {
      display: inline-flex; align-items: center; justify-content: center; gap: 0.4rem;
      padding: 0.55rem 0.9rem; min-height: 48px; min-width: 6.5rem;
      border-radius: 14px; font-size: 1rem; font-weight: 600;
      border: 1px solid var(--color-border); background: var(--color-surface);
      color: var(--color-text); cursor: pointer; transition: all 0.15s;
      white-space: nowrap;
    }
    .btn-edit-order:hover { background: var(--color-bg); box-shadow: 0 2px 6px rgba(0,0,0,0.08); }
    .edit-order-title {
      display: flex; flex-direction: column; align-items: flex-start; gap: 0.15rem;
      margin: 0; font-size: 1.15rem; line-height: 1.25; min-width: 0;
    }
    .edit-order-title-main { font-weight: 700; }
    .edit-order-title-sub {
      font-size: 0.9rem; font-weight: 500; color: var(--color-text-muted, #666);
    }
    .btn-urgent {
      display: inline-flex; align-items: center; gap: var(--space-2);
      padding: var(--space-2) var(--space-3); min-height: 44px;
      border-radius: 14px; font-size: 0.8125rem; font-weight: 600;
      border: 1px solid rgba(220, 38, 38, 0.35); background: rgba(220, 38, 38, 0.08);
      color: #b91c1c; cursor: pointer; transition: all 0.15s;
    }
    .btn-urgent:hover { background: rgba(220, 38, 38, 0.14); }
    .order-urgent-badge {
      font-size: 0.75rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.03em;
      color: #b91c1c; background: rgba(220, 38, 38, 0.1);
      padding: 2px 8px; border-radius: 6px; width: fit-content;
    }
    .order-hub-badge {
      font-size: 0.75rem; font-weight: 700; letter-spacing: 0.02em;
      color: #1e40af; background: rgba(37, 99, 235, 0.1);
      padding: 2px 8px; border-radius: 6px; width: fit-content;
    }
    .order-hub-badge.prepared {
      color: #166534; background: rgba(22, 163, 74, 0.12);
    }
    .btn-delete-order {
      display: inline-flex; align-items: center; gap: var(--space-2);
      padding: var(--space-2) var(--space-3); min-height: 44px;
      border-radius: 14px; font-size: 0.875rem; font-weight: 500;
      border: 1px solid var(--color-border); background: var(--color-surface);
      color: var(--color-text-muted); cursor: pointer; transition: all 0.15s;
    }
    .btn-delete-order:hover { background: rgba(220, 38, 38, 0.08); color: var(--color-error, #dc2626); border-color: rgba(220, 38, 38, 0.3); }
    .order-id { font-weight: 600; color: var(--color-text); }
    .order-table { color: var(--color-text-muted); font-size: 0.875rem; }
    .order-table-group { color: var(--color-text-muted); font-size: 0.75rem; margin-left: 0.35rem; opacity: 0.9; }
    .order-customer { color: var(--color-primary); font-size: 0.875rem; font-weight: 500; }
    .order-time { color: var(--color-text-muted); font-size: 0.75rem; }

    .status-badge {
      padding: var(--space-1) var(--space-3); border-radius: 20px; font-size: 0.75rem; font-weight: 600;
      &.pending { background: rgba(245, 158, 11, 0.15); color: var(--color-warning); }
      &.preparing { background: rgba(59, 130, 246, 0.15); color: #3B82F6; }
      &.ready { background: var(--color-success-light); color: var(--color-success); }
      &.paid { background: var(--color-success-light); color: var(--color-success); }
      &.completed { background: var(--color-bg); color: var(--color-text-muted); }
    }

    .order-items { padding: 0 var(--space-4); }
    .order-item { 
      display: flex; 
      flex-direction: column;
      gap: var(--space-1); 
      padding: var(--space-3) 0; 
      font-size: 0.9375rem; 
    }
    .order-item:not(:last-child) { border-bottom: 1px solid var(--color-border); }
    .order-item.removed { 
      opacity: 0.6; 
      text-decoration: line-through;
      background: var(--color-bg);
      padding: var(--space-3);
      margin: 0 calc(-1 * var(--space-4));
      padding-left: var(--space-4);
      padding-right: var(--space-4);
    }
    .item-name-row { 
      display: flex; 
      flex-wrap: wrap;
      align-items: center;
      gap: var(--space-2);
    }
    .item-details-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--space-2);
    }
    .item-actions {
      display: flex;
      align-items: center;
      gap: var(--space-2);
    }
    .item-qty { 
      font-weight: 600; 
      color: var(--color-primary); 
      flex-shrink: 0;
    }
    .quantity-input {
      width: 42px;
      padding: 4px 4px;
      border: 1px solid var(--color-border);
      border-radius: 4px;
      font-size: 0.875rem;
      text-align: center;
      background: var(--color-surface);
      color: var(--color-text);
      box-sizing: border-box;
    }
    .quantity-input:focus {
      outline: none;
      border-color: var(--color-primary);
      box-shadow: 0 0 0 2px var(--color-primary-light);
    }
    .item-name { 
      color: var(--color-text); 
      font-weight: 500;
    }
    .item-customization {
      width: 100%;
      font-size: 0.8125rem;
      color: var(--color-text-muted);
    }
    .item-notes {
      width: 100%;
      font-size: 0.875rem;
      font-weight: 600;
      color: var(--color-warning);
      font-style: italic;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .order-notes-banner {
      margin: 0 var(--space-4) var(--space-2);
      padding: var(--space-2) var(--space-3);
      background: rgba(245, 158, 11, 0.1);
      border-left: 3px solid var(--color-warning);
      font-size: 0.875rem;
      color: var(--color-text);
      white-space: pre-wrap;
      word-break: break-word;
    }
    .item-price { 
      color: var(--color-text-muted); 
      font-size: 0.875rem;
    }
    .price-total {
      color: var(--color-text-muted);
      font-size: 0.75rem;
      font-weight: 400;
      margin-left: 4px;
    }
    .btn-remove-item {
      background: none;
      border: none;
      color: var(--color-error);
      cursor: pointer;
      min-width: 44px;
      min-height: 44px;
      padding: var(--space-2);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      opacity: 0.7;
      transition: opacity 0.15s;
    }
    .btn-remove-item:hover {
      opacity: 1;
    }
    .item-status-badge {
      min-height: 44px;
      padding: var(--space-2) var(--space-3);
      border-radius: 14px;
      font-size: 0.875rem;
      font-weight: 600;
      display: inline-flex;
      align-items: center;
      white-space: nowrap;
      border: 1px solid var(--color-border);
    }
    .item-status-badge.status-pending { 
      background: rgba(245, 158, 11, 0.15); 
      color: var(--color-warning);
    }
    .item-status-badge.status-pending.clickable:hover {
      background: var(--color-warning);
      color: white;
      transform: scale(1.05);
    }
    .item-status-badge.status-preparing { 
      background: rgba(59, 130, 246, 0.15); 
      color: #3B82F6;
    }
    .item-status-badge.status-preparing.clickable:hover {
      background: #3B82F6;
      color: white;
      transform: scale(1.05);
    }
    .item-status-badge.status-ready { 
      background: var(--color-success-light); 
      color: var(--color-success);
    }
    .item-status-badge.clickable {
      cursor: pointer;
      transition: all 0.15s;
      user-select: none;
      display: inline-flex;
      align-items: center;
      gap: var(--space-2);
    }
    .item-status-badge.clickable svg {
      transition: transform 0.15s;
    }
    .item-status-control:has(.item-status-dropdown:not([style*="display: none"])) .item-status-badge.clickable svg {
      transform: rotate(180deg);
    }
    .item-status-badge.status-ready.clickable:hover {
      background: var(--color-success);
      color: white;
      transform: scale(1.05);
    }
    .item-status-badge.status-delivered { 
      background: var(--color-bg); 
      color: var(--color-text-muted);
      border: 1px solid var(--color-border);
    }
    .item-status-badge.status-delivered.clickable:hover {
      background: rgba(59, 130, 246, 0.15);
      color: #3B82F6;
      border-color: #3B82F6;
      transform: scale(1.05);
    }
    .item-status-badge.status-cancelled { background: var(--color-bg); color: var(--color-text-muted); }
    .item-actions {
      display: flex;
      gap: var(--space-2);
      margin-top: var(--space-1);
    }
    .btn-xs {
      padding: 4px 8px;
      font-size: 0.75rem;
    }
    .btn-info {
      background: #3B82F6;
      color: white;
    }
    .btn-info:hover {
      background: #2563eb;
    }
    .btn-secondary {
      background: var(--color-text-muted);
      color: white;
    }
    .btn-secondary:hover {
      background: #57534e;
    }
    .btn-print,
    .btn-menu-link {
      background: var(--color-surface);
      color: var(--color-text);
      border: 1px solid var(--color-border);
    }
    .btn-print:hover,
    .btn-menu-link:hover {
      background: var(--color-bg);
    }
    .btn-danger {
      background: var(--color-error);
      color: white;
    }
    .btn-danger:hover {
      background: #dc2626;
    }
    .quantity-input:focus {
      outline: none;
      border-color: var(--color-primary);
      box-shadow: 0 0 0 2px var(--color-primary-light);
    }
    .removed-indicator {
      display: flex;
      gap: var(--space-2);
      font-size: 0.75rem;
      color: var(--color-text-muted);
      font-style: italic;
      margin-top: var(--space-1);
    }
    .removed-label { color: var(--color-error); }
    .removed-time { color: var(--color-text-muted); }
    .removed-count {
      font-size: 0.75rem;
      color: var(--color-text-muted);
      font-style: italic;
    }
    .toggle-removed {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      font-size: 0.875rem;
      color: var(--color-text);
      cursor: pointer;
      margin-left: auto;
      padding: var(--space-2) var(--space-3);
    }
    .toggle-removed input[type="checkbox"] {
      cursor: pointer;
    }

    .order-footer { 
      display: flex; 
      justify-content: space-between; 
      align-items: center; 
      padding: var(--space-4); 
      background: none;
      flex-wrap: wrap;
      gap: var(--space-2);
      margin-top: var(--space-3);
      border-top: 1px solid var(--color-border);
      overflow: visible;
    }
    .order-footer-left {
      display: flex;
      flex-direction: column;
      gap: var(--space-1);
    }
    .order-total { font-weight: 600; color: var(--color-text); }
    .order-actions {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: flex-end;
      gap: var(--space-2);
      position: relative;
      overflow: visible;
    }
    
    .status-control {
      position: relative;
      overflow: visible;
      z-index: 1;
    }
    .order-card.status-dropdown-open .status-control {
      z-index: 9999;
    }
    
    .status-badge-btn {
      display: inline-flex;
      align-items: center;
      gap: var(--space-2);
      min-height: 44px;
      padding: var(--space-2) var(--space-3);
      border-radius: 14px;
      font-size: 0.875rem;
      font-weight: 600;
      cursor: pointer;
      border: 1px solid var(--color-border);
      transition: all 0.15s;
      position: relative;
    }
    .status-badge-btn svg {
      transition: transform 0.15s;
    }
    .status-control:has(.status-dropdown:not([style*="display: none"])) .status-badge-btn svg {
      transform: rotate(180deg);
    }
    .status-badge-btn.pending { background: rgba(245, 158, 11, 0.15); color: var(--color-warning); }
    .status-badge-btn.preparing { background: rgba(59, 130, 246, 0.15); color: #3B82F6; }
    .status-badge-btn.ready { background: var(--color-success-light); color: var(--color-success); }
    .status-badge-btn.completed { background: var(--color-bg); color: var(--color-text-muted); }
    .status-badge-btn.paid { background: var(--color-success-light); color: var(--color-success); }
    .status-badge-btn:hover {
      transform: scale(1.05);
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    }
    
    .status-dropdown {
      position: absolute;
      top: 100%;
      left: 0;
      right: auto;
      margin-top: 6px;
      margin-left: 0;
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
      z-index: 10000;
      min-width: 220px;
      overflow: hidden;
    }
    .item-status-dropdown {
      min-width: 200px;
    }
    
    .dropdown-section {
      padding: var(--space-2) 0;
    }
    .dropdown-section:not(:last-child) {
      border-bottom: 1px solid var(--color-border);
    }
    
    .dropdown-label {
      padding: var(--space-2) var(--space-3);
      font-size: 0.75rem;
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
    
    .item-status-control {
      position: relative;
      display: inline-flex;
      z-index: 10;
    }
    .order-item:hover .item-status-control {
      z-index: 50;
    }

    .grid-container {
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-lg);
      overflow: hidden;
    }
    .grid-container .btn-factura-row,
    .grid-container .btn-edit-order-row,
    .grid-container .btn-delete-order-row {
      display: inline-flex !important;
      align-items: center;
      justify-content: center;
      width: 40px;
      height: 40px;
      padding: 0 !important;
      cursor: pointer;
      background: #fff !important;
      color: #333 !important;
      border: 1px solid #ddd !important;
      border-radius: 8px;
      transition: background 0.15s ease;
    }
    .grid-container .btn-delete-order-row {
      color: #666 !important;
    }
    .grid-container .btn-factura-row:hover,
    .grid-container .btn-edit-order-row:hover,
    .grid-container .btn-delete-order-row:hover {
      background: #f5f5f5 !important;
    }
    .grid-container .btn-factura-row svg,
    .grid-container .btn-edit-order-row svg,
    .grid-container .btn-delete-order-row svg {
      width: 16px;
      height: 16px;
      flex-shrink: 0;
    }

    .mobile-header { display: none; position: fixed; top: 0; left: 0; right: 0; height: 56px; background: var(--color-surface); border-bottom: 1px solid var(--color-border); padding: 0 var(--space-4); align-items: center; gap: var(--space-3); z-index: 99; }
    .menu-toggle { display: flex; flex-direction: column; gap: 4px; background: none; border: none; padding: var(--space-2); cursor: pointer; }
    .menu-toggle span { display: block; width: 20px; height: 2px; background: var(--color-text); border-radius: 1px; }
    .header-title { font-weight: 700; color: var(--color-primary); }
    .overlay { display: none; position: fixed; inset: 0; background: rgba(0, 0, 0, 0.4); z-index: 99; }

    .modal-overlay {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.5);
      display: flex;
      align-items: center;
      justify-content: center;
      z-index: 1000;
    }

    .modal {
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      width: 90%;
      max-width: 400px;
      overflow: hidden;
      box-shadow: var(--shadow-lg);
    }

    /* Mark-as-paid / finish: taller + scrollable body (split pay, tips, loyalty). */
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
      padding: var(--space-4);
      border-bottom: 1px solid var(--color-border);
    }

    .modal-header h3 {
      margin: 0;
      font-size: 1.125rem;
      font-weight: 600;
      color: var(--color-text);
    }

    .icon-btn {
      background: none;
      border: none;
      color: var(--color-text-muted);
      cursor: pointer;
      padding: var(--space-2);
      display: flex;
      align-items: center;
      transition: color 0.15s;
    }

    .icon-btn:hover {
      color: var(--color-text);
    }

    .modal-body {
      padding: var(--space-4);
    }

    .modal-body p {
      margin: 0 0 var(--space-4);
      color: var(--color-text);
      font-weight: 500;
    }

    .modal-body p.modal-hint {
      margin-top: calc(-1 * var(--space-3));
      font-weight: 400;
      font-size: 0.875rem;
      color: var(--color-text-muted);
    }

    .payment-amount-line { margin-bottom: var(--space-3); }
    .payment-tip-group .form-label-text {
      display: block;
      font-size: 0.875rem;
      font-weight: 600;
      margin-bottom: var(--space-2);
    }
    .tip-preset-buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-2);
      margin-bottom: var(--space-2);
    }
    .tip-preset-buttons .btn-sm {
      padding: var(--space-2) var(--space-3);
      font-size: 0.8125rem;
    }
    .payment-tip-preview { margin-top: var(--space-2); margin-bottom: 0; }

    .modal-order-edit {
      width: min(920px, 96vw);
      max-width: min(920px, 96vw);
    }
    .modal-order-edit .modal-body { max-height: 70vh; overflow-y: auto; }
    .fiscal-anulacion-block {
      margin-top: var(--space-3, 12px);
      padding: 12px;
      border: 1px solid rgba(220, 38, 38, 0.25);
      border-radius: 8px;
      background: rgba(220, 38, 38, 0.04);
    }
    .fiscal-anulacion-hint {
      margin: 0 0 10px;
      font-size: 13px;
      color: var(--color-text, #1e293b);
      line-height: 1.4;
    }
    .btn-fiscal-cancel {
      border-color: rgba(220, 38, 38, 0.35);
      color: var(--color-error, #dc2626);
    }
    .btn-fiscal-cancel:hover:not(:disabled) {
      background: rgba(220, 38, 38, 0.08);
    }
    .edit-order-items { margin-bottom: var(--space-4); }
    .edit-order-label { font-size: 0.75rem; font-weight: 600; color: var(--color-text-muted); text-transform: uppercase; margin-bottom: var(--space-2); }
    .edit-order-row {
      display: flex; align-items: center; gap: var(--space-3);
      padding: var(--space-2) 0;
      flex-wrap: wrap;
    }
    .modal-order-edit .edit-order-row { border-bottom: none; }
    .edit-order-row .edit-item-name {
      flex: 1 1 12rem;
      min-width: 10rem;
      font-size: 0.9375rem;
    }
    .edit-order-row .quantity-input { width: 64px; flex-shrink: 0; }
    .edit-order-row .edit-item-status { width: 140px; flex: 0 0 140px; }
    .edit-order-row .btn-remove-item { flex-shrink: 0; padding: var(--space-2); color: var(--color-text-muted); border: none; background: none; cursor: pointer; border-radius: 6px; }
    .edit-order-row .btn-remove-item:hover { color: var(--color-error, #dc2626); background: rgba(0,0,0,0.05); }
    .add-items-section .add-items-row { display: flex; align-items: center; gap: var(--space-3); flex-wrap: wrap; }
    .add-items-section .add-items-row .form-select { flex: 1 1 16rem; min-width: 12rem; }
    .add-items-section .add-items-row .quantity-input { width: 64px; flex-shrink: 0; }
    .edit-order-item-block { border-bottom: 1px solid var(--color-border); padding-bottom: var(--space-2); margin-bottom: var(--space-1); }
    .edit-order-item-block:last-child { border-bottom: none; }
    .modifier-edit-fields, .add-modifiers-fields {
      display: flex; flex-direction: column; gap: var(--space-1);
      margin-top: var(--space-2); padding-left: var(--space-1);
    }
    .modifier-label { font-size: 0.6875rem; font-weight: 600; color: var(--color-text-muted); text-transform: uppercase; margin-top: var(--space-1); }
    .modifier-textarea { resize: vertical; min-height: 2.5rem; font-family: inherit; }
    .add-modifiers-fields { margin-top: var(--space-3); }

    .form-group {
      margin-bottom: var(--space-4);
    }

    .form-group label {
      display: block;
      margin-bottom: var(--space-2);
      font-size: 0.875rem;
      font-weight: 500;
      color: var(--color-text);
    }

    .form-select {
      width: 100%;
      padding: var(--space-3);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      font-size: 0.9375rem;
      background: var(--color-surface);
      color: var(--color-text);
    }

    .form-select:focus {
      outline: none;
      border-color: var(--color-primary);
      box-shadow: 0 0 0 3px var(--color-primary-light);
    }

    .form-input {
      width: 100%;
      padding: var(--space-3);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      font-size: 0.9375rem;
      background: var(--color-surface);
      color: var(--color-text);
      box-sizing: border-box;
    }
    .form-input:focus {
      outline: none;
      border-color: var(--color-primary);
      box-shadow: 0 0 0 3px var(--color-primary-light);
    }

    .modal-actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-3);
      justify-content: flex-end;
      align-items: center;
      width: 100%;
      box-sizing: border-box;
      padding: var(--space-4);
      border-top: 1px solid var(--color-border);
    }
    .modal-actions .btn {
      flex: 0 1 auto;
      min-width: 6rem;
    }

    @media (max-width: 768px) {
      .mobile-header { display: flex; }
      .sidebar { transform: translateX(-100%); transition: transform 0.25s ease; }
      .sidebar-open .sidebar { transform: translateX(0); }
      .sidebar-open .overlay { display: block; }
      .close-btn { display: block; }
      .main { margin-left: 0; padding: calc(56px + var(--space-4)) var(--space-4) var(--space-4); }
      .order-grid { grid-template-columns: 1fr; }
      
      .grid-container {
        margin-left: calc(-1 * var(--space-4));
        margin-right: calc(-1 * var(--space-4));
        padding: 0 var(--space-4);
      }
      
      .status-dropdown {
        min-width: 200px;
      }
      .item-status-dropdown {
        right: 0;
        left: auto;
      }
    }

    /* Toast Notification */
    .toast {
      position: fixed;
      bottom: var(--space-6);
      right: var(--space-6);
      padding: var(--space-4) var(--space-5);
      background: var(--color-surface);
      border-radius: var(--radius-md);
      box-shadow: var(--shadow-lg);
      display: flex;
      align-items: center;
      gap: var(--space-3);
      z-index: 1100;
      animation: slideInUp 0.3s ease;
      max-width: 400px;
      border-left: 4px solid var(--color-text-muted);
    }
    .toast.success {
      border-left-color: var(--color-success);
    }
    .toast.error {
      border-left-color: var(--color-error);
    }
    .toast-close {
      background: none;
      border: none;
      color: var(--color-text-muted);
      cursor: pointer;
      padding: 4px;
      display: flex;
      transition: color 0.15s;
    }
    .toast-close:hover {
      color: var(--color-text);
    }
    @keyframes slideInUp {
      from {
        opacity: 0;
        transform: translateY(20px);
      }
      to {
        opacity: 1;
        transform: translateY(0);
      }
    }

    /* Waiter Alert Banner */
    .waiter-alert-banner {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      z-index: 1200;
      display: flex;
      align-items: center;
      gap: var(--space-4);
      padding: var(--space-4) var(--space-5);
      background: linear-gradient(135deg, #6366f1, #8b5cf6);
      color: white;
      animation: slideDown 0.3s ease, pulse 1.5s ease-in-out 3;
      box-shadow: 0 4px 20px rgba(99, 102, 241, 0.4);
    }
    .waiter-alert-banner.payment {
      background: linear-gradient(135deg, #f59e0b, #d97706);
      box-shadow: 0 4px 20px rgba(245, 158, 11, 0.4);
    }
    .waiter-alert-icon {
      flex-shrink: 0;
      display: flex;
      align-items: center;
      animation: ring 0.6s ease-in-out 3;
    }
    .waiter-alert-text {
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .waiter-alert-text strong {
      font-size: 1rem;
    }
    .waiter-alert-text span {
      font-size: 0.875rem;
      opacity: 0.9;
    }
    .waiter-alert-message {
      font-style: italic;
      margin-top: 2px;
    }
    .waiter-alert-dismiss {
      background: rgba(255,255,255,0.2);
      border: none;
      border-radius: var(--radius-sm);
      color: white;
      cursor: pointer;
      padding: var(--space-2);
      display: flex;
      transition: background 0.15s;
    }
    .waiter-alert-dismiss:hover {
      background: rgba(255,255,255,0.35);
    }
    .split-pay-summary {
      margin: var(--space-3) 0;
      padding: var(--space-3) 0;
      border-top: 1px solid var(--color-border);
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
      margin-bottom: var(--space-3);
    }
    @keyframes slideDown {
      from { transform: translateY(-100%); }
      to { transform: translateY(0); }
    }
    @keyframes pulse {
      0%, 100% { opacity: 1; }
      50% { opacity: 0.85; }
    }
    @keyframes ring {
      0%, 100% { transform: rotate(0); }
      25% { transform: rotate(15deg); }
      75% { transform: rotate(-15deg); }
    }

    /* Form textarea */
    .form-textarea {
      width: 100%;
      padding: var(--space-3);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      font-size: 0.9375rem;
      font-family: var(--font-sans);
      background: var(--color-surface);
      color: var(--color-text);
      resize: vertical;
      min-height: 80px;
    }
    .form-textarea:focus {
      outline: none;
      border-color: var(--color-primary);
      box-shadow: 0 0 0 3px var(--color-primary-light);
    }
  `]
})
export class OrdersComponent implements OnInit, OnDestroy {
  private api = inject(ApiService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  private audio = inject(AudioService);
  private translate = inject(TranslateService);
  private waiterAlerts = inject(WaiterAlertService);
  private permissions = inject(PermissionService);
  private printBridge = inject(PrintBridgeService);

  // Permission checks for UI
  canUpdateStatus = computed(() => this.permissions.hasPermission(this.api.getCurrentUser(), 'order:update_status'));
  canUpdateItemStatus = computed(() => this.permissions.hasPermission(this.api.getCurrentUser(), 'order:item_status'));
  canMarkPaid = computed(() => this.permissions.hasPermission(this.api.getCurrentUser(), 'order:mark_paid'));
  /** Server policy for unmark-paid (#471); null until loaded. Waiters stay hidden until allowed. */
  private orderPaymentCanUnmark = signal<boolean | null>(null);
  canUnmarkPaid = computed(() => {
    if (!this.canMarkPaid()) return false;
    // Owner always; other roles follow Access rights policy (#471).
    if (this.permissions.isOwner(this.api.getCurrentUser())) return true;
    return this.orderPaymentCanUnmark() === true;
  });

  /** Paid finish can display as completed; still allow unmark when paid_at is set. */
  orderCanUnmarkPaid(order: Order): boolean {
    if (order.status === 'paid') return true;
    return !!order.paid_at && order.status !== 'cancelled';
  }

  /** Soft-delete paid/completed (#472); null until policy loaded. */
  private canDeletePaidOrdersPolicy = signal<boolean | null>(null);
  canRedeemLoyalty = computed(() =>
    this.permissions.hasPermission(this.api.getCurrentUser(), 'loyalty:redeem'),
  );
  /** Finish (deliver all + pay) needs both status updates and mark-paid (same as backend). */
  canFinishOrder = computed(() =>
    this.permissions.hasPermission(this.api.getCurrentUser(), 'order:update_status') &&
    this.permissions.hasPermission(this.api.getCurrentUser(), 'order:mark_paid')
  );
  canCancelOrder = computed(() => this.permissions.hasPermission(this.api.getCurrentUser(), 'order:cancel'));
  canRemoveItem = computed(() => this.permissions.hasPermission(this.api.getCurrentUser(), 'order:remove_item'));
  canDeleteOrder = computed(() => this.permissions.hasPermission(this.api.getCurrentUser(), 'order:delete'));

  /** Paid/completed orders affect Reports; unpaid cleanup still uses canDeleteOrder. */
  orderAffectsReports(order: Order): boolean {
    const s = String(order.status || '').toLowerCase();
    return s === 'paid' || s === 'completed' || !!order.paid_at;
  }

  canDeleteThisOrder(order: Order): boolean {
    if (!this.canDeleteOrder()) return false;
    if (!this.orderAffectsReports(order)) return true;
    if (this.permissions.isOwner(this.api.getCurrentUser())) return true;
    return this.canDeletePaidOrdersPolicy() === true;
  }

  /** Owner/admin order change audit (#473). */
  canViewOrderAudit = computed(() => this.permissions.isAdmin(this.api.getCurrentUser()));
  orderAuditOpen = signal(false);
  orderAuditOrderId = signal<number | null>(null);
  orderAuditEvents = signal<OrderChangeEvent[]>([]);
  orderAuditLoading = signal(false);
  orderAuditError = signal<string | null>(null);

  // Get browser's timezone automatically
  private getBrowserTimezone(): string {
    try {
      // Use Intl API to get the timezone
      return Intl.DateTimeFormat().resolvedOptions().timeZone;
    } catch {
      // Fallback: try to detect from date offset
      const offset = -new Date().getTimezoneOffset();
      const hours = Math.floor(Math.abs(offset) / 60);
      const minutes = Math.abs(offset) % 60;
      const sign = offset >= 0 ? '+' : '-';
      return `UTC${sign}${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}`;
    }
  }
  private wsSub?: Subscription;
  private tableScopeQuerySub?: Subscription;
  private toastTimeout?: ReturnType<typeof setTimeout>;
  private quantityDebounceTimeout?: ReturnType<typeof setTimeout>;

  orders = signal<Order[]>([]);
  /** When set (via `?table=` query), order lists show only this table's orders. */
  tableScopeId = signal<number | null>(null);
  /** Joined group members for table scope (includes scoped id). Alone: [scopedId]. */
  tableScopeMemberIds = signal<number[]>([]);
  /** Display name from floor status when scoped table has no orders yet. */
  tableScopeName = signal<string | null>(null);
  staffMenuOpening = signal(false);
  loading = signal(true);
  currency = signal<string>('€');
  currencyCode = signal<string | null>(null);
  showRemovedItems = false;
  viewMode = signal<'active' | 'not_paid' | 'history' | 'delivery'>('active');

  /** Satisfecho Delivery create / edit forms */
  createDeliveryOpen = signal(false);
  editDeliveryOrder = signal<Order | null>(null);
  creatingDelivery = signal(false);
  savingDelivery = signal(false);
  couriers = signal<User[]>([]);
  deliveryProducts = signal<Product[]>([]);
  deliveryFormAddress = '';
  deliveryFormPhone = '';
  deliveryFormCustomerName = '';
  deliveryFormNotes = '';
  deliveryFormCourierId: number | null = null;
  deliveryDraftItems: { product_id: number; name: string; quantity: number }[] = [];
  deliveryAddProductId: number | null = null;
  deliveryAddQuantity = 1;
  orderToMarkPaid = signal<Order | null>(null);
  /** When true, payment modal confirms finish (deliver all + pay) instead of pay-only. */
  paymentModalFinishMode = signal(false);
  paymentMethod = 'cash';
  /** Selected POS tip preset percent; 0 = no tip */
  paymentTipPercent = 0;
  loyaltyRedeemToken = '';
  loyaltyRedeeming = signal(false);
  loyaltyRedeemError = signal('');
  /** When tip_entry_mode is overpayment: amount charged on card/terminal (major units, locale decimal) */
  paymentAmountPaidInput = '';
  /** Editable tip in major units (defaults from amount − subtotal) */
  paymentTipAmountInput = '';
  /** Split-bill partial payment amount (major units) */
  partialPaymentAmountInput = '';
  partialPaymentPayerLabel = '';
  /** Split-by-line: selected order item ids in the payment modal (#331). */
  selectedSplitLineIds = new Set<number>();
  processingPayment = signal(false);
  statusDropdownOpen = signal<number | null>(null); // Order ID for which dropdown is open
  itemStatusDropdownOpen = signal<string | null>(null); // "orderId-itemId" for which dropdown is open
  facturaOrder = signal<Order | null>(null);
  facturaCustomers = signal<BillingCustomer[]>([]);
  facturaCustomerId: number | null = null;
  /** Prefill: order.invoice_email → billing customer email → empty (#549). */
  facturaEmailTo = '';
  emailingFactura = signal(false);
  /** When true, modal is in "Edit order" mode (Save primary); when false, "Print Factura" mode (Print primary). */
  facturaModalEditMode = signal<boolean>(false);
  /** Active fiscal alta for Factura modal (null if none / cancelled). */
  facturaFiscalInvoice = signal<FiscalInvoicePublic | null>(null);

  /** Full order edit widget: add/remove/change items, billing, print. Same modal from cards and history. */
  editOrder = signal<Order | null>(null);
  editOrderTenantProducts = signal<TenantProduct[]>([]);
  editOrderBillingCustomers = signal<BillingCustomer[]>([]);
  editOrderBillingId: number | null = null;
  /** Active fiscal alta for edit-order modal (null if none / cancelled). */
  editOrderFiscalInvoice = signal<FiscalInvoicePublic | null>(null);
  cancellingFiscalInvoice = signal(false);
  addItemProductId: number | null = null;
  addItemQuantity = 1;
  addItemNotes = '';
  addItemModifiersRemove = '';
  addItemModifiersAdd = '';
  addItemModifiersSubstitute = '';
  addingItem = signal(false);
  staffMenuToken: string | null = null;
  /** Edit modifiers for a line in the order edit modal (item id). */
  modifierEditItemId: number | null = null;
  modifierEditRemove = '';
  modifierEditAdd = '';
  modifierEditSubstitute = '';
  savingItemModifiers = signal(false);

  // Toast notification system (replaces native alerts)
  toast = signal<{ message: string; type: 'success' | 'error' } | null>(null);
  waiterAlert = signal<WaiterAlertItem | null>(null);

  // Confirmation modal (replaces native confirm)
  confirmAction = signal<{
    message: string;
    onConfirm: () => void;
    confirmText?: string;
    requireReason?: boolean;
  } | null>(null);
  confirmReason = '';

  // Loading state for async actions
  loadingAction = signal<string | null>(null);

  /** Display name for the scoped table (orders list, else floor status name). */
  tableScopeLabel = computed(() => {
    const tid = this.tableScopeId();
    if (tid == null) return '';
    const named = this.tableScopeName();
    if (named) return named;
    const memberIds = this.tableScopeMemberIds();
    const ids = memberIds.length ? memberIds : [tid];
    const o = this.orders().find(x => x.table_id != null && ids.includes(x.table_id));
    return (o?.table_name && String(o.table_name).trim()) ? String(o.table_name) : `#${tid}`;
  });

  /** Unpaid open table orders in current `?table=` scope (combine-for-payment). */
  unpaidOpenOrdersInScope = computed(() => {
    const tid = this.tableScopeId();
    if (tid == null) return [];
    return this.orders().filter(
      o =>
        this.orderInTableScope(o, tid) &&
        !o.paid_at &&
        o.status !== 'cancelled' &&
        (o.order_channel == null || o.order_channel === 'table'),
    );
  });

  unpaidOpenOrdersInScopeTotalCents = computed(() =>
    this.unpaidOpenOrdersInScope().reduce((sum, o) => sum + (o.total_cents || 0), 0),
  );

  combineInFlight = signal(false);

  // Paid orders stay active until all items are delivered; then only History (#345).
  /** True when the order still has kitchen/service work (not fully delivered). */
  private orderHasUndeliveredActiveItems(order: Order): boolean {
    const items = order.items ?? [];
    const active = items.filter(
      (i) => !i.removed_by_customer && i.status !== 'cancelled'
    );
    if (active.length === 0) return false;
    return active.some((i) => i.status !== 'delivered');
  }

  private isActiveOrderStatus(order: Order): boolean {
    const workflow = ['pending', 'preparing', 'ready', 'out_for_delivery', 'partially_delivered'];
    if (workflow.includes(order.status)) return true;
    // Pre-pay: keep paid orders visible while items are still being served.
    if (order.status === 'paid' && this.orderHasUndeliveredActiveItems(order)) return true;
    return false;
  }

  /** Table ids included in current `?table=` scope (joined group when known). */
  private scopeTableIdSet(scopeId: number | null = this.tableScopeId()): Set<number> | null {
    if (scopeId == null) return null;
    const members = this.tableScopeMemberIds();
    if (members.length > 0) return new Set(members);
    return new Set([scopeId]);
  }

  private orderInTableScope(order: Order, scopeId: number | null = this.tableScopeId()): boolean {
    const ids = this.scopeTableIdSet(scopeId);
    if (!ids) return true;
    return order.table_id != null && ids.has(order.table_id);
  }

  activeOrders = computed(() => {
    const tid = this.tableScopeId();
    let list = this.orders().filter((o) => this.isActiveOrderStatus(o));
    if (tid != null) list = list.filter(o => this.orderInTableScope(o, tid));
    return [...list].sort((a, b) => {
      if (!!a.staff_urgent !== !!b.staff_urgent) {
        return a.staff_urgent ? -1 : 1;
      }
      return 0;
    });
  });
  completedOrders = computed(() => {
    const tid = this.tableScopeId();
    // History: completed / cancelled / paid (incl. legacy paid+fully delivered).
    // Exclude paid orders that still belong in Active (undelivered items).
    let list = this.orders().filter((o) => {
      if (o.status === 'completed' || o.status === 'cancelled') return true;
      if (o.status === 'paid' && !this.orderHasUndeliveredActiveItems(o)) return true;
      return false;
    });
    if (tid != null) list = list.filter(o => this.orderInTableScope(o, tid));
    return list;
  });
  notPaidOrders = computed(() => {
    const tid = this.tableScopeId();
    let list = this.orders().filter(o => o.status === 'completed' && !o.paid_at);
    if (tid != null) list = list.filter(o => this.orderInTableScope(o, tid));
    return list;
  });
  /** Satisfecho Delivery + marketplace delivery orders (Delivery tab). */
  deliveryOrders = computed(() => {
    return this.orders().filter(o => this.isDeliveryChannel(o));
  });

  // AG Grid configuration - custom light theme matching app colors
  gridTheme = themeQuartz.withParams({
    backgroundColor: '#FFFFFF',
    foregroundColor: '#1C1917',
    accentColor: '#D35233',
    borderColor: '#E7E5E4',
    chromeBackgroundColor: '#FAF9F7',
    headerTextColor: '#1C1917',
    oddRowBackgroundColor: 'rgba(0, 0, 0, 0.02)',
    rowHoverColor: 'rgba(211, 82, 51, 0.05)',
    selectedRowBackgroundColor: 'rgba(211, 82, 51, 0.1)',
    fontFamily: "'Inter', system-ui, -apple-system, sans-serif",
    borderRadius: 10,
    wrapperBorderRadius: 10,
  });

  get columnDefs(): ColDef[] {
    const currencySymbol = this.currency();
    const currencyCode = this.currencyCode();
    const locale = intlLocaleFromTranslate(this.translate);
    const formatCurrency = (value: number) => {
      if (currencyCode) {
        return new Intl.NumberFormat(locale, {
          style: 'currency',
          currency: currencyCode,
          currencyDisplay: 'symbol'
        }).format(value / 100);
      }
      return `${currencySymbol}${(value / 100).toLocaleString(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
    };
    return [
      {
        field: 'id',
        headerName: this.translate.instant('ORDERS.GRID.ORDER_NUMBER'),
        width: 100,
        valueFormatter: (params) => `#${params.value}`,
      },
      {
        field: 'table_name',
        headerName: this.translate.instant('ORDERS.GRID.TABLE'),
        width: 120,
      },
      {
        field: 'customer_name',
        headerName: this.translate.instant('ORDERS.GRID.CUSTOMER'),
        width: 150,
        valueFormatter: (params) => params.value || '-',
      },
      {
        field: 'items',
        headerName: this.translate.instant('ORDERS.GRID.ITEMS'),
        flex: 1,
        valueFormatter: (params) => {
          if (!params.value) return '';
          return params.value.map((item: any) => `${item.quantity}x ${item.product_name}`).join(', ');
        },
      },
      {
        field: 'total_cents',
        headerName: this.translate.instant('ORDERS.GRID.TOTAL'),
        width: 110,
        valueFormatter: (params) => {
          if (params.value == null) return '';
          return formatCurrency(params.value);
        },
      },
      {
        field: 'status',
        headerName: this.translate.instant('ORDERS.GRID.STATUS'),
        width: 120,
        cellRenderer: (params: ICellRendererParams) => {
          const status = params.value;
          const statusLabel = this.translate.instant(`ORDER_STATUS.${status}`) || status;
          const colorMap: Record<string, string> = {
            completed: '#78716C',  // matches --color-text-muted
            paid: '#16A34A',       // matches --color-success
          };
          const color = colorMap[status] || '#78716C';
          return `<span style="
            display: inline-block;
            padding: 2px 10px;
            border-radius: 12px;
            font-size: 0.7rem;
            font-weight: 600;
            background: ${color}20;
            color: ${color};
            line-height: 1.4;
          ">${statusLabel}</span>`;
        },
      },
      {
        field: 'created_at',
        headerName: this.translate.instant('ORDERS.GRID.DATE'),
        width: 220,
        valueFormatter: (params) => {
          if (!params.value) return '';
          // Parse date - backend sends ISO without timezone, treat as UTC
          const dateStr = params.value.endsWith('Z') || params.value.includes('+') || params.value.includes('-', 10)
            ? params.value
            : params.value + 'Z';
          const date = new Date(dateStr);
          if (isNaN(date.getTime())) return '';
          // Use browser's local timezone for display
          const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
          return date.toLocaleString(undefined, {
            month: 'numeric',
            day: 'numeric',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            timeZone: timeZone,
            hour12: false
          });
        },
      },
      {
        headerName: '',
        width: 56,
        sortable: false,
        filter: false,
        cellRenderer: (params: ICellRendererParams) => {
          const id = params.data?.id;
          if (id == null) return '';
          const editTitle = this.translate.instant('ORDERS.EDIT_ORDER');
          const safeEditTitle = (editTitle || 'Edit').replace(/"/g, '&quot;');
          const editIcon = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>';
          return `<button type="button" class="btn-edit-order-row" data-order-id="${id}" title="${safeEditTitle}" style="display:inline-flex;align-items:center;justify-content:center;width:40px;height:40px;padding:0;cursor:pointer;background:#fff;color:#333;border:1px solid #ddd;border-radius:8px;">${editIcon}</button>`;
        },
      },
      {
        headerName: '',
        width: 56,
        sortable: false,
        filter: false,
        cellRenderer: (params: ICellRendererParams) => {
          const id = params.data?.id;
          if (id == null) return '';
          const title = this.translate.instant('CUSTOMERS.PRINT_FACTURA');
          const icon = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 01-2-2v-5a2 2 0 012-2h16a2 2 0 012 2v5a2 2 0 01-2 2h-2"/></svg>';
          const safeTitle = (title || '').replace(/"/g, '&quot;');
          return `<button type="button" class="btn-factura-row" data-order-id="${id}" title="${safeTitle}" style="display:inline-flex;align-items:center;justify-content:center;width:40px;height:40px;padding:0;cursor:pointer;background:#fff;color:#333;border:1px solid #ddd;border-radius:8px;">${icon}</button>`;
        },
      },
      ...(this.canDeleteOrder() ? [{
        headerName: '',
        width: 56,
        sortable: false,
        filter: false,
        cellRenderer: (params: ICellRendererParams) => {
          const order = params.data as Order | undefined;
          const id = order?.id;
          if (id == null || !order || !this.canDeleteThisOrder(order)) return '';
          const deleteTitle = this.translate.instant('ORDERS.DELETE_ORDER');
          const safeDeleteTitle = (deleteTitle || 'Delete').replace(/"/g, '&quot;');
          const deleteIcon = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6h18M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>';
          return `<button type="button" class="btn-delete-order-row" data-order-id="${id}" title="${safeDeleteTitle}" style="display:inline-flex;align-items:center;justify-content:center;width:40px;height:40px;padding:0;cursor:pointer;background:#fff;color:#666;border:1px solid #ddd;border-radius:8px;">${deleteIcon}</button>`;
        },
      }] : []),
    ];
  }

  defaultColDef: ColDef = {
    sortable: true,
    filter: true,
    resizable: true,
  };

  ngOnInit() {
    this.tableScopeQuerySub = this.route.queryParamMap.subscribe(q => {
      const t = q.get('table');
      const id = t != null && t !== '' ? Number(t) : NaN;
      const scopeId = Number.isFinite(id) && id > 0 ? id : null;
      this.tableScopeId.set(scopeId);
      this.loadTableScopeContext(scopeId);
    });
    this.loadTenantSettings();
    this.ensureDeliveryLookups();
    this.loadOrders();
    // Connect WebSocket for real-time updates (non-blocking - HTTP requests work without it)
    try {
      this.api.connectWebSocket();
      this.wsSub = this.api.orderUpdates$.subscribe((update: any) => {
        if (update && update.type) {
          // Check for waiter-specific notifications
          if (update.type === 'call_waiter' || update.type === 'payment_requested') {
            const currentUser = this.api.getCurrentUser();
            const isMyTable = currentUser?.id && update.assigned_waiter_id === currentUser.id;
            const isManager = currentUser?.role === 'admin' || currentUser?.role === 'owner';

            if (isMyTable || isManager) {
              const item = this.waiterAlerts.add(
                update.table_name || 'Table',
                update.message || '',
                update.type
              );
              this.waiterAlert.set(item);
              this.audio.playUrgentWaiterAlert();
            } else {
              // Regular notification for other staff
              this.audio.playRestaurantOrderChange();
            }
          } else {
            // Play sound notification for order changes
            const changeTypes = ['item_removed', 'item_updated', 'order_cancelled', 'new_order', 'items_added'];
            if (changeTypes.includes(update.type)) {
              this.audio.playRestaurantOrderChange();
            }
          }
        }
        this.loadOrders();
      });
    } catch (error) {
      console.warn('WebSocket connection failed, continuing without real-time updates:', error);
    }

    // Restore any unconfirmed waiter alerts when (re)entering Orders
    const first = this.waiterAlerts.firstPending();
    if (first) {
      this.waiterAlert.set(first);
      this.audio.playUrgentWaiterAlert();
    }

    // Close dropdowns when clicking outside
    document.addEventListener('click', (e) => {
      const target = e.target as HTMLElement;
      if (!target.closest('.status-control') && !target.closest('.item-status-control')) {
        this.statusDropdownOpen.set(null);
        this.itemStatusDropdownOpen.set(null);
      }
    });
  }

  ngOnDestroy() {
    this.wsSub?.unsubscribe();
    this.tableScopeQuerySub?.unsubscribe();
    if (this.toastTimeout) {
      clearTimeout(this.toastTimeout);
      this.toastTimeout = undefined;
    }
  }

  clearTableScope() {
    this.tableScopeId.set(null);
    this.tableScopeMemberIds.set([]);
    this.tableScopeName.set(null);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { table: null },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  /** Resolve joined-group member ids + name for `?table=` scope. */
  private loadTableScopeContext(scopeId: number | null) {
    if (scopeId == null) {
      this.tableScopeMemberIds.set([]);
      this.tableScopeName.set(null);
      return;
    }
    this.api.getTablesWithStatus().subscribe({
      next: tables => {
        if (this.tableScopeId() !== scopeId) return;
        const table = tables.find(t => t.id === scopeId);
        const name = table?.name?.trim() || null;
        this.tableScopeName.set(name);
        const members =
          table?.group_member_ids?.filter((id): id is number => id != null && id > 0) ?? [];
        this.tableScopeMemberIds.set(members.length ? members : [scopeId]);
        this.applyStaffOrdersFocusFromQuery();
      },
      error: () => {
        if (this.tableScopeId() !== scopeId) return;
        this.tableScopeName.set(null);
        this.tableScopeMemberIds.set([scopeId]);
        this.applyStaffOrdersFocusFromQuery();
      },
    });
  }


  loadOrders() {
    this.loading.set(true);
    this.api.getOrders(this.showRemovedItems).subscribe({
      next: orders => {
        this.orders.set(orders);
        this.loading.set(false);
        this.applyStaffOrdersFocusFromQuery();
      },
      error: () => this.loading.set(false)
    });
  }

  /**
   * Deep-link from floor plan (and similar): ?focusOrder=123 or ?focusTableId=45
   * Picks the right tab, scrolls to the card when possible, or opens edit for history-only orders.
   */
  private applyStaffOrdersFocusFromQuery() {
    const q = this.route.snapshot.queryParamMap;
    const focusOrderRaw = q.get('focusOrder');
    const focusTableRaw = q.get('focusTableId');
    if (!focusOrderRaw && !focusTableRaw) return;

    const focusOrderId =
      focusOrderRaw != null && focusOrderRaw !== ''
        ? Number(focusOrderRaw)
        : NaN;
    const focusTableId =
      focusTableRaw != null && focusTableRaw !== ''
        ? Number(focusTableRaw)
        : NaN;

    /** Resolve focus using full order list (ignore table scope filter). */
    const rawActive = this.orders().filter((o) => this.isActiveOrderStatus(o));
    const rawNotPaid = this.orders().filter(o => o.status === 'completed' && !o.paid_at);

    let preserveTableId: number | null = null;

    const clearParams = () => {
      void this.router.navigate([], {
        relativeTo: this.route,
        queryParams: {
          focusOrder: null,
          focusTableId: null,
          ...(preserveTableId != null ? { table: preserveTableId } : {}),
        },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      });
    };

    let mode: 'active' | 'not_paid' | 'history' | null = null;
    let scrollId: number | null = null;
    let openEdit: Order | null = null;

    if (Number.isFinite(focusOrderId) && focusOrderId > 0) {
      const order = this.orders().find(o => o.id === focusOrderId);
      if (order) {
        if (order.table_id != null && order.table_id > 0) {
          preserveTableId = order.table_id;
        }
        if (rawActive.some(o => o.id === focusOrderId)) {
          mode = 'active';
          scrollId = focusOrderId;
        } else if (rawNotPaid.some(o => o.id === focusOrderId)) {
          mode = 'not_paid';
          scrollId = focusOrderId;
        } else {
          mode = 'history';
          openEdit = order;
        }
      }
    } else if (Number.isFinite(focusTableId) && focusTableId > 0) {
      preserveTableId = focusTableId;
      // Wait for joined-group membership so we do not miss a sibling's order.
      const membersReady =
        this.tableScopeId() === focusTableId && this.tableScopeMemberIds().length > 0;
      if (!membersReady) {
        return;
      }
      // Include joined siblings so a free joined table still finds the party order.
      const forTable = this.orders().filter(o => this.orderInTableScope(o, focusTableId));
      const activeForTable = forTable
        .filter((o) => this.isActiveOrderStatus(o))
        .sort((a, b) => (b.staff_urgent ? 1 : 0) - (a.staff_urgent ? 1 : 0) || a.id - b.id);
      if (activeForTable.length > 0) {
        mode = 'active';
        scrollId = activeForTable[0].id;
      } else {
        const notPaid = forTable.filter(o => o.status === 'completed' && !o.paid_at);
        if (notPaid.length > 0) {
          mode = 'not_paid';
          scrollId = notPaid[0].id;
        } else {
          const hist = forTable
            .filter((o) => {
              if (o.status === 'completed' || o.status === 'cancelled') return true;
              if (o.status === 'paid' && !this.orderHasUndeliveredActiveItems(o)) return true;
              return false;
            })
            .sort((a, b) => b.id - a.id);
          if (hist.length > 0) {
            mode = 'history';
            openEdit = hist[0];
          } else {
            // Empty-state CTA covers start-order; avoid a sticky error toast.
            mode = 'active';
          }
        }
      }
    }

    if (mode != null) {
      this.viewMode.set(mode);
      setTimeout(() => {
        if (scrollId != null) {
          this.scrollToOrder(scrollId);
        }
        if (openEdit) {
          this.openOrderEdit(openEdit);
        }
        clearParams();
      }, 150);
    } else {
      clearParams();
    }
  }

  /** Refresh orders list and update editOrder with the latest order so the edit modal stays in sync. */
  refreshEditOrder(orderId: number) {
    this.api.getOrders(this.showRemovedItems).subscribe({
      next: orders => {
        this.orders.set(orders);
        const o = orders.find(ord => ord.id === orderId);
        if (o) this.editOrder.set(o);
      }
    });
  }

  isSatisfechoDelivery(order: Order): boolean {
    return (order.order_channel || '') === 'satisfecho_delivery';
  }

  isMarketplaceDelivery(order: Order): boolean {
    return (order.order_channel || '') === 'marketplace' || !!order.delivery_integration_id;
  }

  isDeliveryChannel(order: Order): boolean {
    return this.isSatisfechoDelivery(order) || this.isMarketplaceDelivery(order);
  }

  orderChannelBadgeKey(order: Order): string | null {
    if (this.isSatisfechoDelivery(order)) return 'ORDERS.CHANNEL_SATISFECHO_DELIVERY';
    if (this.isMarketplaceDelivery(order)) return 'ORDERS.CHANNEL_MARKETPLACE';
    return null;
  }

  courierDisplayName(courierUserId: number | null | undefined): string {
    if (courierUserId == null) return this.translate.instant('ORDERS.COURIER_UNASSIGNED');
    const c = this.couriers().find(u => u.id === courierUserId);
    if (c) return (c.full_name || c.email || `#${courierUserId}`).trim();
    return `#${courierUserId}`;
  }

  private resetDeliveryForm(): void {
    this.deliveryFormAddress = '';
    this.deliveryFormPhone = '';
    this.deliveryFormCustomerName = '';
    this.deliveryFormNotes = '';
    this.deliveryFormCourierId = null;
    this.deliveryDraftItems = [];
    this.deliveryAddProductId = null;
    this.deliveryAddQuantity = 1;
  }

  private ensureDeliveryLookups(): void {
    if (this.couriers().length === 0) {
      this.api.getCouriers().subscribe({
        next: list => this.couriers.set(list),
        error: () => this.couriers.set([]),
      });
    }
    if (this.deliveryProducts().length === 0) {
      this.api.getProducts().subscribe({
        next: list => this.deliveryProducts.set(list.filter(p => p.id != null)),
        error: () => this.deliveryProducts.set([]),
      });
    }
  }

  openCreateDeliveryModal(): void {
    this.resetDeliveryForm();
    this.editDeliveryOrder.set(null);
    this.createDeliveryOpen.set(true);
    this.ensureDeliveryLookups();
  }

  closeCreateDeliveryModal(): void {
    this.createDeliveryOpen.set(false);
    this.resetDeliveryForm();
  }

  openEditDeliveryModal(order: Order): void {
    this.createDeliveryOpen.set(false);
    this.editDeliveryOrder.set(order);
    this.deliveryFormAddress = order.delivery_address || '';
    this.deliveryFormPhone = order.customer_phone || '';
    this.deliveryFormCustomerName = order.customer_name || '';
    this.deliveryFormNotes = this.displayOrderNotes(order.notes) || '';
    this.deliveryFormCourierId = order.courier_user_id ?? null;
    this.ensureDeliveryLookups();
  }

  closeEditDeliveryModal(): void {
    this.editDeliveryOrder.set(null);
    this.resetDeliveryForm();
  }

  addDeliveryDraftItem(): void {
    if (!this.deliveryAddProductId || this.deliveryAddQuantity < 1) return;
    const product = this.deliveryProducts().find(p => p.id === this.deliveryAddProductId);
    if (!product?.id) return;
    const existing = this.deliveryDraftItems.find(l => l.product_id === product.id);
    if (existing) {
      existing.quantity += this.deliveryAddQuantity;
    } else {
      this.deliveryDraftItems = [
        ...this.deliveryDraftItems,
        { product_id: product.id, name: product.name, quantity: this.deliveryAddQuantity },
      ];
    }
    this.deliveryAddProductId = null;
    this.deliveryAddQuantity = 1;
  }

  removeDeliveryDraftItem(index: number): void {
    this.deliveryDraftItems = this.deliveryDraftItems.filter((_, i) => i !== index);
  }

  submitCreateDelivery(): void {
    const address = this.deliveryFormAddress.trim();
    if (!address || this.deliveryDraftItems.length === 0) return;
    this.creatingDelivery.set(true);
    this.api.createSatisfechoDeliveryOrder({
      items: this.deliveryDraftItems.map(l => ({ product_id: l.product_id, quantity: l.quantity })),
      delivery_address: address,
      customer_phone: this.deliveryFormPhone.trim() || null,
      customer_name: this.deliveryFormCustomerName.trim() || null,
      notes: this.deliveryFormNotes.trim() || null,
      courier_user_id: this.deliveryFormCourierId,
    }).subscribe({
      next: () => {
        this.creatingDelivery.set(false);
        this.closeCreateDeliveryModal();
        this.viewMode.set('delivery');
        this.loadOrders();
        this.showToast(this.translate.instant('ORDERS.DELIVERY_CREATED'), 'success');
      },
      error: (err) => {
        this.creatingDelivery.set(false);
        const detail = err?.error?.detail;
        this.showToast(
          typeof detail === 'string' ? detail : this.translate.instant('ORDERS.DELIVERY_CREATE_FAILED'),
          'error'
        );
      },
    });
  }

  submitEditDelivery(): void {
    const order = this.editDeliveryOrder();
    const address = this.deliveryFormAddress.trim();
    if (!order || !address) return;
    this.savingDelivery.set(true);
    const body: OrderDeliveryUpdate = {
      delivery_address: address,
      customer_phone: this.deliveryFormPhone.trim() || null,
      customer_name: this.deliveryFormCustomerName.trim() || null,
      notes: this.deliveryFormNotes.trim() || null,
      courier_user_id: this.deliveryFormCourierId,
    };
    this.api.updateOrderDelivery(order.id, body).subscribe({
      next: (res) => {
        this.savingDelivery.set(false);
        this.orders.update(list =>
          list.map(o =>
            o.id === order.id
              ? {
                  ...o,
                  delivery_address: res.delivery_address,
                  customer_phone: res.customer_phone,
                  customer_name: res.customer_name ?? undefined,
                  notes: res.notes ?? undefined,
                  courier_user_id: res.courier_user_id,
                }
              : o
          )
        );
        this.closeEditDeliveryModal();
        this.showToast(this.translate.instant('ORDERS.DELIVERY_UPDATED'), 'success');
      },
      error: (err) => {
        this.savingDelivery.set(false);
        const detail = err?.error?.detail;
        this.showToast(
          typeof detail === 'string' ? detail : this.translate.instant('ORDERS.DELIVERY_UPDATE_FAILED'),
          'error'
        );
      },
    });
  }

  canAddItemsToOrder(order: Order): boolean {
    return !!(order.table_id != null && order.table_token && order.status !== 'paid' && order.status !== 'cancelled');
  }

  updateEditItemQuantity(orderId: number, itemId: number, quantity: number) {
    if (quantity < 1) return;
    this.api.updateOrderItemQuantityStaff(orderId, itemId, quantity).subscribe({
      next: () => this.refreshEditOrder(orderId),
      error: () => this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_ITEM'), 'error')
    });
  }

  updateEditItemStatus(orderId: number, itemId: number, status: string) {
    this.api.updateOrderItemStatus(orderId, itemId, status).subscribe({
      next: () => this.refreshEditOrder(orderId),
      error: () => this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_STATUS'), 'error')
    });
  }

  removeEditItem(orderId: number, itemId: number, itemStatus: string) {
    this.removeItemStaff(orderId, itemId, itemStatus, () => this.refreshEditOrder(orderId));
  }

  addItemToEditOrder() {
    const order = this.editOrder();
    if (!order?.table_token || !this.addItemProductId || this.addItemQuantity < 1) return;
    if (!this.staffMenuToken) {
      this.showToast(this.translate.instant('ORDERS.STAFF_MENU_TOKEN_REQUIRED'), 'error');
      return;
    }
    this.addingItem.set(true);
    const lm = this.buildLineModifiersFromStrings(
      this.addItemModifiersRemove,
      this.addItemModifiersAdd,
      this.addItemModifiersSubstitute,
    );
    const row: OrderItemCreate = {
      product_id: this.addItemProductId,
      quantity: this.addItemQuantity,
      source: 'tenant_product',
    };
    const note = this.addItemNotes.trim();
    if (note) row.notes = note;
    if (lm) row.line_modifiers = lm;
    const items: OrderItemCreate[] = [row];
    this.api
      .submitOrder(order.table_token, {
        items,
        staff_access: this.staffMenuToken,
        target_order_id: order.id,
      })
      .subscribe({
        next: () => {
          this.addingItem.set(false);
          this.addItemProductId = null;
          this.addItemQuantity = 1;
          this.addItemNotes = '';
          this.addItemModifiersRemove = '';
          this.addItemModifiersAdd = '';
          this.addItemModifiersSubstitute = '';
          this.refreshEditOrder(order.id);
        },
        error: (err) => {
          this.addingItem.set(false);
          const detail = err?.error?.detail;
          this.showToast(
            typeof detail === 'string' && detail.trim()
              ? detail
              : this.translate.instant('ORDERS.FAILED_TO_ADD_ORDER_ITEM'),
            'error'
          );
        },
      });
  }

  saveEditOrderBilling() {
    const order = this.editOrder();
    if (!order) return;
    const customer = this.editOrderBillingId != null
      ? this.editOrderBillingCustomers().find(c => c.id === this.editOrderBillingId)
      : null;
    this.api.setOrderBillingCustomer(order.id, this.editOrderBillingId).subscribe({
      next: () => {
        this.orders.update(list =>
          list.map(o => o.id === order.id ? { ...o, billing_customer_id: this.editOrderBillingId, billing_customer: customer ?? undefined } : o)
        );
        this.editOrder.set(this.orders().find(o => o.id === order.id) ?? null);
        this.showToast(this.translate.instant('ORDERS.ITEM_UPDATED'), 'success');
      },
      error: () => this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_ITEM'), 'error')
    });
  }

  printEditOrderInvoice() {
    const order = this.editOrder();
    if (!order) return;
    const customer = this.editOrderBillingId != null
      ? this.editOrderBillingCustomers().find(c => c.id === this.editOrderBillingId)
      : undefined;
    if (this.fiscalInvoicingEnabled()) {
      this.api.issueOrderFiscalInvoice(order.id).subscribe({
        next: (fi) => {
          this.editOrderFiscalInvoice.set(fi);
          void this.printInvoice(order, customer ?? undefined, fi);
        },
        error: (err: { error?: { detail?: unknown } }) => {
          this.showToast(this.fiscalIssueErrorMessage(err), 'error');
        },
      });
    } else {
      void this.printInvoice(order, customer ?? undefined);
    }
    if (this.editOrderBillingId != null) {
      this.api.setOrderBillingCustomer(order.id, this.editOrderBillingId).subscribe({
        next: () => this.refreshEditOrder(order.id),
        error: () => {}
      });
    }
  }

  printEditOrderKitchen() {
    const order = this.editOrder();
    if (!order?.id) return;
    void this.printKitchenTicket(order);
  }

  async printKitchenTicket(order: Order) {
    if (!order.id) return;
    const result = await this.printBridge.tryEnqueue('kitchen', order.id, 'kitchen');
    if (result.ok) {
      this.showToast(this.translate.instant('ORDERS.PRINT_BRIDGE_SENT'), 'success');
      return;
    }
    this.showToast(this.translate.instant('ORDERS.PRINT_BRIDGE_OFFLINE'), 'error');
    const items = (order.items || []).filter((i) => !i.removed_by_customer);
    const rows = items
      .map(
        (i) =>
          `<tr><td>${i.quantity || 1}×</td><td>${this.escapeHtml(i.product_name || '')}</td></tr>`,
      )
      .join('');
    const html = `<!DOCTYPE html><html><head><title>Kitchen #${order.id}</title>
<style>body{font-family:monospace;padding:16px} h1{font-size:18px}</style></head><body>
<h1>KITCHEN #${order.id}</h1>
<p>Table: ${this.escapeHtml(order.table_name || '—')}</p>
<table>${rows}</table>
<script>window.onload=function(){window.print();window.onafterprint=function(){window.close();};}<\/script>
</body></html>`;
    const w = window.open('', '_blank');
    if (w) {
      w.document.write(html);
      w.document.close();
    }
  }

  markEditOrderAsPaid(order: Order) {
    this.closeOrderEdit();
    this.paymentModalFinishMode.set(false);
    this.orderToMarkPaid.set(order);
    this.paymentMethod = 'cash';
    this.paymentTipPercent = 0;
    this.paymentAmountPaidInput = '';
    this.paymentTipAmountInput = '';
  }

  markEditOrderFinish(order: Order) {
    this.closeOrderEdit();
    this.paymentModalFinishMode.set(true);
    this.orderToMarkPaid.set(order);
    this.paymentMethod = 'cash';
    this.paymentTipPercent = 0;
    this.paymentAmountPaidInput = '';
    this.paymentTipAmountInput = '';
  }

  getStatusLabel(status: string): string {
    return this.translate.instant(`ORDER_STATUS.${status}`) || status;
  }

  getItemStatusLabel(status: string): string {
    return this.translate.instant(`ITEM_STATUS.${status}`) || status;
  }

  /** Hide internal payment markers when showing customer order notes to staff. */
  displayOrderNotes(notes?: string | null): string | null {
    if (!notes?.trim()) return null;
    const cleaned = notes
      .split('\n')
      .filter(line => !/^\[PAID:/i.test(line.trim()))
      .join('\n')
      .trim();
    return cleaned || null;
  }

  saveEditItemNotes(orderId: number, item: OrderItem) {
    const notes = (item.notes ?? '').trim();
    this.api.updateOrderItemStaff(orderId, item.id!, { notes: notes || null }).subscribe({
      next: () => this.refreshEditOrder(orderId),
      error: () => this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_ITEM'), 'error'),
    });
  }

  hasItemCustomization(item: {
    customization_answers?: Record<string, string | number | string[]> | null;
    customization_summary?: string | null;
  }): boolean {
    if (item?.customization_summary?.trim()) return true;
    const a = item?.customization_answers;
    return !!a && typeof a === 'object' && Object.keys(a).length > 0;
  }

  hasLineModifiersItem(item: OrderItem): boolean {
    if (item?.line_modifiers_summary?.trim()) return true;
    const m = item?.line_modifiers;
    if (!m || typeof m !== 'object') return false;
    return (
      (Array.isArray(m.remove) && m.remove.length > 0) ||
      (Array.isArray(m.add) && m.add.length > 0) ||
      (Array.isArray(m.substitute) && m.substitute.length > 0)
    );
  }

  hasItemModifiersLine(item: OrderItem): boolean {
    return this.hasItemCustomization(item) || this.hasLineModifiersItem(item);
  }

  formatCustomizationItem(item: OrderItem): string {
    const snap = item.customization_summary?.trim();
    if (snap) return snap;
    return this.formatCustomizationFromAnswers(item.customization_answers);
  }

  formatLineModifiersFromJson(m: OrderLineModifiers | null | undefined): string {
    if (!m) return '';
    const parts: string[] = [];
    if (m.remove?.length) parts.push(`Remove: ${m.remove.join(', ')}`);
    if (m.add?.length) parts.push(`Add: ${m.add.join(', ')}`);
    if (m.substitute?.length) {
      parts.push(`Sub: ${m.substitute.map(s => `${s.from}→${s.to}`).join(', ')}`);
    }
    return parts.join(' · ');
  }

  formatItemModifiersLine(item: OrderItem): string {
    const c = this.formatCustomizationItem(item);
    const snap = item.line_modifiers_summary?.trim();
    const m = snap || this.formatLineModifiersFromJson(item.line_modifiers ?? undefined);
    if (c && m) return `${c} · ${m}`;
    return c || m || '';
  }

  private parseCommaSeparatedLabels(s: string): string[] {
    return s
      .split(/[,;]/)
      .map(x => x.trim())
      .filter(Boolean);
  }

  private parseSubstituteLines(s: string): { from: string; to: string }[] {
    const out: { from: string; to: string }[] = [];
    const lines = s.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
    for (const line of lines) {
      let from = '';
      let to = '';
      if (line.includes('→')) {
        const p = line.split('→');
        from = (p[0] || '').trim();
        to = (p.slice(1).join('→') || '').trim();
      } else if (line.includes('->')) {
        const p = line.split('->');
        from = (p[0] || '').trim();
        to = (p.slice(1).join('->') || '').trim();
      } else if (line.toLowerCase().includes(' to ')) {
        const idx = line.toLowerCase().indexOf(' to ');
        from = line.slice(0, idx).trim();
        to = line.slice(idx + 4).trim();
      } else if (line.includes('=')) {
        const p = line.split('=');
        from = (p[0] || '').trim();
        to = (p.slice(1).join('=') || '').trim();
      }
      if (from && to) out.push({ from, to });
    }
    return out;
  }

  buildLineModifiersFromStrings(remove: string, add: string, substitute: string): OrderLineModifiers | undefined {
    const r = this.parseCommaSeparatedLabels(remove);
    const a = this.parseCommaSeparatedLabels(add);
    const sub = this.parseSubstituteLines(substitute);
    if (r.length === 0 && a.length === 0 && sub.length === 0) return undefined;
    const lm: OrderLineModifiers = {};
    if (r.length) lm.remove = r;
    if (a.length) lm.add = a;
    if (sub.length) lm.substitute = sub;
    return lm;
  }

  fillModifierEditFields(item: OrderItem) {
    const m = item.line_modifiers;
    this.modifierEditRemove = m?.remove?.join(', ') ?? '';
    this.modifierEditAdd = m?.add?.join(', ') ?? '';
    this.modifierEditSubstitute =
      m?.substitute?.map(p => `${p.from} → ${p.to}`).join('\n') ?? '';
  }

  toggleModifierEdit(item: OrderItem) {
    if (this.modifierEditItemId === item.id) {
      this.modifierEditItemId = null;
      return;
    }
    this.modifierEditItemId = item.id ?? null;
    this.fillModifierEditFields(item);
  }

  saveItemModifiers(orderId: number, item: OrderItem) {
    if (!item.id) return;
    const lm = this.buildLineModifiersFromStrings(
      this.modifierEditRemove,
      this.modifierEditAdd,
      this.modifierEditSubstitute,
    );
    this.savingItemModifiers.set(true);
    this.api.updateOrderItemStaff(orderId, item.id, { line_modifiers: lm ?? {} }).subscribe({
      next: () => {
        this.savingItemModifiers.set(false);
        this.modifierEditItemId = null;
        this.refreshEditOrder(orderId);
        this.showToast(this.translate.instant('ORDERS.ITEM_UPDATED'), 'success');
      },
      error: () => {
        this.savingItemModifiers.set(false);
        this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_ITEM'), 'error');
      },
    });
  }

  formatCustomizationFromAnswers(
    answers: Record<string, string | number | string[]> | null | undefined
  ): string {
    if (!answers || Object.keys(answers).length === 0) return '';
    const parts: string[] = [];
    for (const v of Object.values(answers)) {
      if (Array.isArray(v)) parts.push(v.join(', '));
      else parts.push(String(v));
    }
    return parts.join(' · ');
  }

  dismissWaiterAlert(): void {
    const current = this.waiterAlert();
    if (current) {
      this.waiterAlerts.remove(current.id);
      const next = this.waiterAlerts.firstPending();
      this.waiterAlert.set(next ?? null);
    }
  }

  dismissToast() {
    if (this.toastTimeout) {
      clearTimeout(this.toastTimeout);
      this.toastTimeout = undefined;
    }
    this.toast.set(null);
  }

  showToast(message: string, type: 'success' | 'error') {
    this.dismissToast();
    this.toast.set({ message, type });
    this.toastTimeout = setTimeout(() => this.dismissToast(), 4000);
  }

  /** Open staff menu for the scoped table so waiters can start / edit an order. */
  openStaffMenuForScopedTable() {
    const tableId = this.tableScopeId();
    if (tableId == null) return;
    this.staffMenuOpening.set(true);
    this.api.getStaffMenuToken(tableId).subscribe({
      next: (res) => {
        this.staffMenuOpening.set(false);
        const url = `${window.location.origin}/menu/${res.table_token}?staff_access=${encodeURIComponent(res.token)}`;
        window.open(url, '_blank');
      },
      error: () => {
        this.staffMenuOpening.set(false);
        this.showToast(this.translate.instant('ORDERS.OPEN_MENU_ERROR'), 'error');
      },
    });
  }

  openConfirmModal(message: string, onConfirm: () => void, options?: { confirmText?: string; requireReason?: boolean }) {
    this.confirmReason = '';
    this.confirmAction.set({
      message,
      onConfirm,
      confirmText: options?.confirmText,
      requireReason: options?.requireReason
    });
  }

  requestCombineScopedOpenOrders(): void {
    const tid = this.tableScopeId();
    const open = this.unpaidOpenOrdersInScope();
    if (tid == null || open.length < 2 || this.combineInFlight()) return;
    const total = this.formatPrice(this.unpaidOpenOrdersInScopeTotalCents());
    const ids = open.map((o) => `#${o.id}`).join(', ');
    this.openConfirmModal(
      this.translate.instant('ORDERS.COMBINE_CONFIRM_MESSAGE', { count: open.length, total, ids }),
      () => this.confirmCombineScopedOpenOrders(),
      { confirmText: this.translate.instant('ORDERS.COMBINE_FOR_PAYMENT', { count: open.length }) },
    );
  }

  confirmCombineScopedOpenOrders(): void {
    const tid = this.tableScopeId();
    if (tid == null || this.combineInFlight()) return;
    this.combineInFlight.set(true);
    this.api.combineTableOpenOrders(tid).subscribe({
      next: (res) => {
        this.combineInFlight.set(false);
        this.showToast(
          this.translate.instant('ORDERS.COMBINE_SUCCESS', { id: res.order_id }),
          'success',
        );
        this.api.getOrders(this.showRemovedItems).subscribe({
          next: (orders) => {
            this.orders.set(orders);
            const combined = orders.find(o => o.id === res.order_id);
            if (combined && this.canMarkPaid()) {
              this.markAsPaid(combined);
            }
          },
          error: () => this.loadOrders(),
        });
      },
      error: (err: { error?: { detail?: string } }) => {
        this.combineInFlight.set(false);
        const detail = err?.error?.detail;
        this.showToast(
          typeof detail === 'string' && detail.trim()
            ? detail
            : this.translate.instant('ORDERS.COMBINE_FAILED'),
          'error',
        );
      },
    });
  }

  closeConfirmModal() {
    this.confirmAction.set(null);
    this.confirmReason = '';
  }

  handleConfirm() {
    const action = this.confirmAction();
    if (action) {
      action.onConfirm();
      this.closeConfirmModal();
    }
  }

  formatTime(isoString: string): string {
    // Parse date - backend sends ISO without timezone, treat as UTC
    const dateStr = isoString.endsWith('Z') || isoString.includes('+') || isoString.includes('-', 10)
      ? isoString
      : isoString + 'Z';
    const date = new Date(dateStr);
    // Use browser's local timezone for display
    const timeZone = this.getBrowserTimezone();
    return date.toLocaleTimeString(undefined, {
      hour: '2-digit',
      minute: '2-digit',
      timeZone: timeZone
    });
  }

  tenantSettings = signal<TenantSettings | null>(null);

  loadTenantSettings() {
    this.api.getTenantSettings().subscribe({
      next: (settings) => {
        this.tenantSettings.set(settings);
        const code = settings.currency_code || null;
        this.currencyCode.set(code);
        if (code) {
          this.currency.set(currencySymbolFromIsoCode(this.translate, code));
        } else {
          this.currency.set(settings.currency || '€');
        }
      },
      error: (err) => {
        console.error('Failed to load tenant settings:', err);
      }
    });
    this.loadOrderPaymentPolicy();
  }

  /** Cash-control flags for Unmark paid / soft-delete (#471 / #472). */
  loadOrderPaymentPolicy() {
    if (!this.canMarkPaid() && !this.canDeleteOrder()) {
      this.orderPaymentCanUnmark.set(false);
      this.canDeletePaidOrdersPolicy.set(false);
      return;
    }
    this.api.getOrderPaymentPolicy().subscribe({
      next: (p) => {
        this.orderPaymentCanUnmark.set(!!p.can_unmark_paid);
        this.canDeletePaidOrdersPolicy.set(!!p.can_delete_paid_orders);
      },
      error: () => {
        this.orderPaymentCanUnmark.set(false);
        this.canDeletePaidOrdersPolicy.set(false);
      },
    });
  }

  openMenuForOrder(order: Order) {
    if (order.table_id == null || order.table_token == null) return;
    this.api.getStaffMenuToken(order.table_id).subscribe({
      next: (res) => {
        const url = `${window.location.origin}/menu/${res.table_token}?staff_access=${encodeURIComponent(res.token)}`;
        window.open(url, '_blank');
      },
      error: () => this.showToast(this.translate.instant('ORDERS.OPEN_MENU_ERROR') || 'Could not open menu link', 'error')
    });
  }

  /** Open read-only customer-facing display for this table (#434). */
  openCustomerDisplay(order: Order): void {
    if (!order.table_token) {
      this.showToast(this.translate.instant('ORDERS.CUSTOMER_DISPLAY_NO_TABLE'), 'error');
      return;
    }
    window.open(`${window.location.origin}/display/${order.table_token}`, '_blank');
  }

  openFacturaModal(order: Order) {
    this.facturaModalEditMode.set(false);
    this.facturaOrder.set(order);
    this.facturaCustomerId = order.billing_customer_id ?? null;
    this.facturaEmailTo = this.prefillFacturaEmail(order);
    this.emailingFactura.set(false);
    this.facturaFiscalInvoice.set(null);
    this.api.getBillingCustomers().subscribe({
      next: list => {
        this.facturaCustomers.set(list);
        if (!this.facturaEmailTo.trim()) {
          this.facturaEmailTo = this.prefillFacturaEmail(order, list);
        }
      },
      error: () => this.facturaCustomers.set([])
    });
    this.loadFiscalAltaForOrder(order.id, 'factura');
  }

  private prefillFacturaEmail(order: Order, customers?: BillingCustomer[]): string {
    const stored = (order.invoice_email || '').trim();
    if (stored) return stored;
    const fromOrderBc = (order.billing_customer?.email || '').trim();
    if (fromOrderBc) return fromOrderBc;
    const cid = order.billing_customer_id ?? this.facturaCustomerId;
    if (cid != null) {
      const list = customers ?? this.facturaCustomers();
      const match = list.find(c => c.id === cid);
      const fromList = (match?.email || '').trim();
      if (fromList) return fromList;
    }
    return '';
  }

  onFacturaCustomerChange(): void {
    const order = this.facturaOrder();
    if (!order) return;
    // Only auto-fill when the input is empty so staff typing is not overwritten.
    if (this.facturaEmailTo.trim()) return;
    const cid = this.facturaCustomerId;
    if (cid == null) return;
    const match = this.facturaCustomers().find(c => c.id === cid);
    const email = (match?.email || '').trim();
    if (email) this.facturaEmailTo = email;
  }

  openOrderEdit(order: Order) {
    this.editOrder.set(order);
    this.editOrderBillingId = order.billing_customer_id ?? null;
    this.editOrderFiscalInvoice.set(null);
    this.addItemProductId = null;
    this.addItemQuantity = 1;
    this.addItemNotes = '';
    this.addItemModifiersRemove = '';
    this.addItemModifiersAdd = '';
    this.addItemModifiersSubstitute = '';
    this.modifierEditItemId = null;
    this.modifierEditRemove = '';
    this.modifierEditAdd = '';
    this.modifierEditSubstitute = '';
    this.api.getTenantProducts(true).subscribe({
      next: list => this.editOrderTenantProducts.set(list),
      error: () => this.editOrderTenantProducts.set([])
    });
    this.api.getBillingCustomers().subscribe({
      next: list => this.editOrderBillingCustomers.set(list),
      error: () => this.editOrderBillingCustomers.set([])
    });
    this.loadFiscalAltaForOrder(order.id, 'edit');
    if (order.table_id != null) {
      this.api.getStaffMenuToken(order.table_id).subscribe({
        next: res => { this.staffMenuToken = res.token; },
        error: () => { this.staffMenuToken = null; }
      });
    } else {
      this.staffMenuToken = null;
    }
  }

  closeOrderEdit() {
    this.editOrder.set(null);
    this.editOrderTenantProducts.set([]);
    this.editOrderBillingCustomers.set([]);
    this.editOrderFiscalInvoice.set(null);
    this.staffMenuToken = null;
    this.modifierEditItemId = null;
    this.addItemModifiersRemove = '';
    this.addItemModifiersAdd = '';
    this.addItemModifiersSubstitute = '';
  }

  openEditOrderModal(order: Order) {
    this.openOrderEdit(order);
  }

  closeFacturaModal() {
    this.facturaOrder.set(null);
    this.facturaCustomers.set([]);
    this.facturaFiscalInvoice.set(null);
    this.facturaModalEditMode.set(false);
    this.facturaEmailTo = '';
    this.emailingFactura.set(false);
  }

  emailFacturaAndClose() {
    const order = this.facturaOrder();
    if (!order?.id) return;
    const toEmail = (this.facturaEmailTo || '').trim();
    if (!toEmail || !toEmail.includes('@')) {
      this.showToast(this.translate.instant('ORDERS.EMAIL_INVOICE_INVALID'), 'error');
      return;
    }
    this.emailingFactura.set(true);
    this.api
      .sendOrderInvoiceEmail(order.id, {
        to_email: toEmail,
        billing_customer_id: this.facturaCustomerId,
      })
      .subscribe({
        next: (res) => {
          this.emailingFactura.set(false);
          const customer =
            this.facturaCustomerId != null
              ? this.facturaCustomers().find((c) => c.id === this.facturaCustomerId)
              : null;
          this.orders.update((list) =>
            list.map((o) =>
              o.id === order.id
                ? {
                    ...o,
                    invoice_email: res.to_email,
                    invoice_email_sent_at: res.sent_at,
                    billing_customer_id: this.facturaCustomerId,
                    billing_customer: customer ?? o.billing_customer,
                  }
                : o,
            ),
          );
          if (res.already_sent) {
            this.showToast(this.translate.instant('ORDERS.EMAIL_INVOICE_RESENT'), 'success');
          } else {
            this.showToast(this.translate.instant('ORDERS.EMAIL_INVOICE_SENT'), 'success');
          }
          this.closeFacturaModal();
        },
        error: (err: { status?: number; error?: { detail?: unknown } }) => {
          this.emailingFactura.set(false);
          const detail = err?.error?.detail;
          const msg =
            typeof detail === 'string' && detail.trim()
              ? detail
              : this.translate.instant('ORDERS.EMAIL_INVOICE_FAILED');
          this.showToast(msg, 'error');
        },
      });
  }

  onGridClick(event: Event) {
    const target = event.target as HTMLElement;
    const facturaBtn = target.closest('.btn-factura-row');
    const editBtn = target.closest('.btn-edit-order-row');
    const deleteBtn = target.closest('.btn-delete-order-row');
    if (editBtn) {
      const id = +(editBtn.getAttribute('data-order-id') || 0);
      const order = this.orders().find(o => o.id === id);
      if (order) this.openEditOrderModal(order);
      return;
    }
    if (facturaBtn) {
      const id = +(facturaBtn.getAttribute('data-order-id') || 0);
      const order = this.orders().find(o => o.id === id);
      if (order) this.openFacturaModal(order);
      return;
    }
    if (deleteBtn) {
      const id = +(deleteBtn.getAttribute('data-order-id') || 0);
      const order = this.orders().find(o => o.id === id);
      if (order) this.deleteOrder(order);
    }
  }

  saveFacturaCustomerAndClose() {
    const order = this.facturaOrder();
    if (!order) return;
    const customer = this.facturaCustomerId != null
      ? this.facturaCustomers().find(c => c.id === this.facturaCustomerId)
      : null;
    this.api.setOrderBillingCustomer(order.id, this.facturaCustomerId).subscribe({
      next: () => {
        this.orders.update(list =>
          list.map(o => o.id === order.id ? { ...o, billing_customer_id: this.facturaCustomerId, billing_customer: customer ?? undefined } : o)
        );
        this.showToast(this.translate.instant('ORDERS.ITEM_UPDATED') || 'Saved', 'success');
        this.closeFacturaModal();
      },
      error: () => this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_ITEM') || 'Failed to save', 'error')
    });
  }

  printFacturaAndClose() {
    const order = this.facturaOrder();
    if (!order) return;
    const customer = this.facturaCustomerId != null
      ? this.facturaCustomers().find(c => c.id === this.facturaCustomerId)
      : null;
    if (this.fiscalInvoicingEnabled()) {
      this.api.issueOrderFiscalInvoice(order.id).subscribe({
        next: (fi) => {
          this.facturaFiscalInvoice.set(fi);
          void this.printInvoice(order, customer ?? undefined, fi);
          this.afterFacturaPrintPersistCustomer(order, customer);
          this.closeFacturaModal();
        },
        error: (err: { error?: { detail?: unknown } }) => {
          this.showToast(this.fiscalIssueErrorMessage(err), 'error');
        },
      });
      return;
    }
    void this.printInvoice(order, customer ?? undefined);
    this.afterFacturaPrintPersistCustomer(order, customer);
    this.closeFacturaModal();
  }

  fiscalInvoicingEnabled(): boolean {
    const m = this.tenantSettings()?.fiscal_mode;
    return m === 'test' || m === 'live';
  }

  private tseEnabled(): boolean {
    const m = this.tenantSettings()?.tse_mode;
    return m === 'test' || m === 'live';
  }

  hasActiveFiscalAlta(fi: FiscalInvoicePublic | null | undefined): boolean {
    if (!fi) return false;
    const status = (fi.status || '').toLowerCase();
    return status !== 'cancelled' && status !== 'void';
  }

  private loadFiscalAltaForOrder(orderId: number | undefined | null, target: 'factura' | 'edit') {
    if (!orderId || !this.fiscalInvoicingEnabled()) {
      if (target === 'factura') this.facturaFiscalInvoice.set(null);
      else this.editOrderFiscalInvoice.set(null);
      return;
    }
    this.api.getOrderFiscalInvoice(orderId).subscribe({
      next: (fi) => {
        if (target === 'factura') this.facturaFiscalInvoice.set(fi);
        else this.editOrderFiscalInvoice.set(fi);
      },
      error: () => {
        if (target === 'factura') this.facturaFiscalInvoice.set(null);
        else this.editOrderFiscalInvoice.set(null);
      },
    });
  }

  cancelFiscalInvoiceForOrder(order: Order, target: 'factura' | 'edit') {
    if (!order?.id || !this.fiscalInvoicingEnabled()) return;
    this.openConfirmModal(
      this.translate.instant('ORDERS.FISCAL_ANULACION_CONFIRM'),
      () => {
        this.cancellingFiscalInvoice.set(true);
        this.api.cancelOrderFiscalInvoice(order.id!).subscribe({
          next: (fi) => {
            this.cancellingFiscalInvoice.set(false);
            if (target === 'factura') this.facturaFiscalInvoice.set(null);
            else this.editOrderFiscalInvoice.set(null);
            const num = fi?.full_number || '';
            this.showToast(
              this.translate.instant('ORDERS.FISCAL_ANULACION_DONE', { number: num }) ||
                `Fiscal cancellation issued: ${num}`,
              'success'
            );
          },
          error: (err: { error?: { detail?: unknown } }) => {
            this.cancellingFiscalInvoice.set(false);
            this.showToast(this.fiscalIssueErrorMessage(err), 'error');
          },
        });
      },
      { confirmText: this.translate.instant('ORDERS.FISCAL_ANULACION') }
    );
  }

  private fiscalIssueErrorMessage(err: { error?: { detail?: unknown } }): string {
    const d = err?.error?.detail;
    if (typeof d === 'string' && d.trim()) return d;
    return this.translate.instant('ORDERS.FISCAL_ISSUE_FAILED') || 'Could not issue fiscal invoice';
  }

  private afterFacturaPrintPersistCustomer(order: Order, customer: BillingCustomer | null | undefined) {
    if (this.facturaCustomerId != null) {
      this.api.setOrderBillingCustomer(order.id, this.facturaCustomerId).subscribe({
        next: () => {
          this.orders.update(list =>
            list.map(o =>
              o.id === order.id
                ? { ...o, billing_customer_id: this.facturaCustomerId, billing_customer: customer ?? undefined }
                : o
            )
          );
        },
        error: () => {}
      });
    }
  }

  async printInvoice(
    order: Order,
    billingCustomer?: BillingCustomer | null,
    fiscalMeta?: FiscalInvoicePublic | null
  ) {
    let tseMeta: TseTransactionPublic | null = null;
    if (order.id != null && this.tseEnabled()) {
      try {
        tseMeta = await new Promise<TseTransactionPublic | null>((resolve) => {
          this.api.getOrderTseTransaction(order.id!).subscribe({
            next: (row) => resolve(row),
            error: () => resolve(null),
          });
        });
      } catch {
        tseMeta = null;
      }
    }

    // Invoice / Factura is always a browser HTML print (#529). Optionally also enqueue a
    // thermal receipt when a LAN agent is online — never skip the browser dialog on bridge success.
    if (order.id != null) {
      const result = await this.printBridge.tryEnqueue('receipt', order.id, 'receipt');
      if (result.ok) {
        this.showToast(this.translate.instant('ORDERS.PRINT_BRIDGE_ALSO_SENT'), 'success');
      }
      // Offline / error: continue to browser invoice without a bridge toast.
    }

    const settings = this.tenantSettings();
    const tenantId = this.api.getCurrentUser()?.tenant_id;
    const logoUrl = settings?.logo_filename && tenantId
      ? this.api.getTenantLogoUrl(settings.logo_filename, tenantId)
      : null;

    const businessName = settings?.name || 'Business';
    const address = settings?.address ? `<p>${this.escapeHtml(settings.address)}</p>` : '';
    const taxLine: string[] = [];
    if (settings?.tax_id) taxLine.push(`Tax ID: ${this.escapeHtml(settings.tax_id)}`);
    if (settings?.cif) taxLine.push(`CIF: ${this.escapeHtml(settings.cif)}`);
    const taxBlock = taxLine.length ? `<p style="font-size:11px;color:#555;">${taxLine.join(' &nbsp;|&nbsp; ')}</p>` : '';

    const dateStr = order.created_at
      ? new Date(order.created_at.endsWith('Z') || order.created_at.includes('+') || order.created_at.includes('-', 10) ? order.created_at : order.created_at + 'Z').toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
      : '';

    const items = (order.items || []).filter(i => !i.removed_by_customer);
    const rows = items.map(i => {
      const lineTotal = (i.price_cents || 0) * (i.quantity || 1);
      const taxCents = i.tax_amount_cents ?? 0;
      const cust = this.formatItemModifiersLine(i);
      const nameCell = cust
        ? `${this.escapeHtml(i.product_name || '')}<br/><span style="font-size:11px;color:#555;">${this.escapeHtml(cust)}</span>`
        : this.escapeHtml(i.product_name || '');
      return `<tr>
        <td>${nameCell}</td>
        <td style="text-align:center">${i.quantity || 1}</td>
        <td style="text-align:right">${this.formatPrice(i.price_cents || 0)}</td>
        <td style="text-align:right">${taxCents > 0 ? this.formatPrice(taxCents) : '—'}</td>
        <td style="text-align:right">${this.formatPrice(lineTotal)}</td>
      </tr>`;
    }).join('');

    const subtotalCents = items.reduce(
      (s, i) => s + (i.price_cents || 0) * (i.quantity || 1),
      0
    );
    const tipAmt = order.tip_amount_cents || 0;
    const tipPct = order.tip_percent_applied;
    const surchargeAmt = order.floor_surcharge_cents || 0;
    const surchargePct = order.floor_surcharge_percent;
    const tipTaxRate = Math.min(
      100,
      Math.max(0, Math.floor(Number(settings?.tip_tax_rate_percent) || 0))
    );
    let tipTaxPart = 0;
    if (tipAmt > 0 && tipTaxRate > 0) {
      const den = 100 + tipTaxRate;
      tipTaxPart = Math.floor((tipAmt * tipTaxRate + den / 2) / den);
    }
    const tipLabel =
      tipPct != null && tipPct > 0
        ? this.translate.instant('ORDERS.INVOICE_TIP_LINE', { percent: tipPct })
        : this.translate.instant('ORDERS.TIP');
    const surchargeLabel = this.translate.instant('ORDERS.FLOOR_SURCHARGE', {
      percent: surchargePct != null ? surchargePct : '',
    });
    const surchargeTaxPart =
      surchargeAmt > 0 ? Math.floor((surchargeAmt * 21 + 121 / 2) / 121) : 0;
    const surchargeRowHtml =
      surchargeAmt > 0
        ? `<tr>
        <td colspan="3">${this.escapeHtml(surchargeLabel)}</td>
        <td style="text-align:right">${this.formatPrice(surchargeTaxPart)}</td>
        <td style="text-align:right">${this.formatPrice(surchargeAmt)}</td>
      </tr>`
        : '';
    const tipRowsHtml =
      tipAmt > 0 || surchargeAmt > 0
        ? `<tr>
        <td colspan="4" style="text-align:right;font-size:12px;color:#555;">${this.escapeHtml(this.translate.instant('ORDERS.INVOICE_SUBTOTAL'))}</td>
        <td style="text-align:right">${this.formatPrice(subtotalCents)}</td>
      </tr>
      ${surchargeRowHtml}
      ${
        tipAmt > 0
          ? `<tr>
        <td colspan="3">${this.escapeHtml(tipLabel)}</td>
        <td style="text-align:right">${tipTaxPart > 0 ? this.formatPrice(tipTaxPart) : '—'}</td>
        <td style="text-align:right">${this.formatPrice(tipAmt)}</td>
      </tr>`
          : ''
      }`
        : '';

    // Totals by tax rate for invoice breakdown
    const taxByRate: Record<number, number> = {};
    items.forEach(i => {
      const rate = i.tax_rate_percent ?? 0;
      const cents = i.tax_amount_cents ?? 0;
      if (rate > 0 && cents > 0) {
        taxByRate[rate] = (taxByRate[rate] ?? 0) + cents;
      }
    });
    if (tipTaxPart > 0) {
      taxByRate[tipTaxRate] = (taxByRate[tipTaxRate] ?? 0) + tipTaxPart;
    }
    if (surchargeTaxPart > 0) {
      taxByRate[21] = (taxByRate[21] ?? 0) + surchargeTaxPart;
    }
    const totalTaxCents = Object.values(taxByRate).reduce((a, b) => a + b, 0);
    const taxSummaryRows = Object.entries(taxByRate)
      .sort(([a], [b]) => Number(a) - Number(b))
      .map(([rate, cents]) =>
        `<tr><td colspan="4" style="text-align:right; font-size: 12px; color: #555;">IVA ${rate}%</td><td style="text-align:right">${this.formatPrice(cents)}</td></tr>`
      ).join('');

    let qrDataUrl = '';
    if (fiscalMeta?.verification_qr_content) {
      try {
        const QRCode = (await import('qrcode')).default;
        qrDataUrl = await QRCode.toDataURL(fiscalMeta.verification_qr_content, { width: 180, margin: 1 });
      } catch (e) {
        console.warn('Fiscal QR generation failed', e);
      }
    }

    let tseQrDataUrl = '';
    if (tseMeta?.qr_content) {
      try {
        const QRCode = (await import('qrcode')).default;
        tseQrDataUrl = await QRCode.toDataURL(tseMeta.qr_content, { width: 180, margin: 1 });
      } catch (e) {
        console.warn('TSE QR generation failed', e);
      }
    }

    const fiscalNumberLine = fiscalMeta
      ? `${this.escapeHtml(this.translate.instant('ORDERS.FISCAL_INVOICE_NUMBER'))}: ${this.escapeHtml(fiscalMeta.full_number)}`
      : '';
    const fiscalBlock =
      fiscalMeta != null
        ? `
  <div class="fiscal-verifactu" style="margin-top: 20px; padding: 14px; border: 1px solid #cbd5e1; border-radius: 8px; background: #f8fafc;">
    <p style="margin: 0 0 10px; font-weight: 700; font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; color: #334155;">
      ${this.escapeHtml(this.translate.instant('ORDERS.FISCAL_INVOICE_LABEL'))}
    </p>
    <p style="margin: 0 0 12px; font-size: 14px;">${fiscalNumberLine}</p>
    ${qrDataUrl ? `<div style="text-align:center;margin:8px 0;"><img src="${qrDataUrl}" alt="" width="180" height="180" /></div>` : ''}
    <p style="margin: 8px 0 0; font-size: 10px; color: #475569; line-height: 1.45; white-space: pre-wrap;">${this.escapeHtml(fiscalMeta.verification_text)}</p>
  </div>`
        : '';

    // Non-fiscal pre-cuenta / guest bill only (#475) — never with VeriFactu fiscal block.
    const precuentaDisclaimerBlock =
      fiscalMeta == null && this.shouldShowPrecuentaDisclaimer(settings)
        ? `
  <div class="precuenta-disclaimer" data-testid="precuenta-print-disclaimer" style="margin-top: 16px; padding: 12px; border: 1px dashed #64748b; border-radius: 6px; text-align: center;">
    <p style="margin: 0; font-weight: 700; font-size: 12px; text-transform: uppercase; letter-spacing: 0.03em; color: #334155;">
      ${this.escapeHtml(this.translate.instant('ORDERS.PRECUENTA_DISCLAIMER'))}
    </p>
  </div>`
        : '';

    const tseBlock =
      tseMeta != null
        ? `
  <div class="tse-kassensichv" style="margin-top: 20px; padding: 14px; border: 1px solid #cbd5e1; border-radius: 8px; background: #f8fafc;">
    <p style="margin: 0 0 10px; font-weight: 700; font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; color: #334155;">
      ${this.escapeHtml(this.translate.instant('ORDERS.TSE_LABEL'))}
    </p>
    <p style="margin: 0 0 4px; font-size: 12px;">${this.escapeHtml(this.translate.instant('ORDERS.TSE_SERIAL'))}: ${this.escapeHtml(tseMeta.tse_serial || '')}</p>
    <p style="margin: 0 0 4px; font-size: 12px;">${this.escapeHtml(this.translate.instant('ORDERS.TSE_COUNTER'))}: ${tseMeta.signature_counter}</p>
    <p style="margin: 0 0 12px; font-size: 12px;">${this.escapeHtml(this.translate.instant('ORDERS.TSE_TIME'))}: ${this.escapeHtml(tseMeta.time_start || '')}</p>
    ${tseQrDataUrl ? `<div style="text-align:center;margin:8px 0;"><img src="${tseQrDataUrl}" alt="" width="180" height="180" /></div>` : ''}
    <p style="margin: 8px 0 0; font-size: 9px; color: #64748b; word-break: break-all;">${this.escapeHtml((tseMeta.signature_value || '').slice(0, 96))}</p>
    <p style="margin: 8px 0 0; font-size: 9px; color: #94a3b8;">${this.escapeHtml(this.translate.instant('ORDERS.TSE_DISCLAIMER'))}</p>
  </div>`
        : '';
    const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>${fiscalMeta ? this.escapeHtml(fiscalMeta.full_number) : 'Invoice #' + order.id}</title>
  <style>
    * { box-sizing: border-box; }
    body { font-family: 'Segoe UI', system-ui, sans-serif; font-size: 14px; line-height: 1.4; color: #1a1a1a; max-width: 400px; margin: 0 auto; padding: 20px; }
    .header { text-align: center; margin-bottom: 24px; border-bottom: 2px solid #333; padding-bottom: 16px; }
    .header img { max-height: 56px; max-width: 180px; }
    .header h1 { margin: 8px 0 4px; font-size: 1.5rem; font-weight: 700; }
    .meta { font-size: 12px; color: #555; margin-bottom: 20px; }
    table { width: 100%; border-collapse: collapse; margin-bottom: 16px; }
    th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: #666; border-bottom: 1px solid #ddd; padding: 8px 4px; }
    th:nth-child(2) { text-align: center; }
    th:nth-child(3), th:nth-child(4), th:nth-child(5) { text-align: right; }
    td { padding: 10px 4px; border-bottom: 1px solid #eee; }
    .total-row { font-weight: 700; font-size: 1.1rem; border-top: 2px solid #333; }
    .total-row td { padding-top: 12px; }
    .footer { margin-top: 24px; font-size: 11px; color: #888; text-align: center; }
    .invoice-oss { margin-top: 24px; padding-top: 12px; border-top: 1px solid #999; font-size: 9px; color: #999; text-align: center; line-height: 1.3; }
  </style>
</head>
<body>
  <div class="header">
    ${logoUrl ? `<img src="${this.escapeHtml(logoUrl)}" alt="" />` : ''}
    <h1>${this.escapeHtml(businessName)}</h1>
    ${address}
    ${taxBlock}
  </div>
  ${billingCustomer ? `
  <div class="bill-to" style="margin-bottom: 16px; padding: 12px; background: #f8fafc; border-radius: 6px; font-size: 13px;">
    <strong style="font-size: 11px; text-transform: uppercase; color: #64748b;">${this.translate.instant('CUSTOMERS.BILL_TO')}</strong>
    <p style="margin: 6px 0 0; font-weight: 600;">${this.escapeHtml(billingCustomer.company_name || billingCustomer.name)}</p>
    ${billingCustomer.tax_id ? `<p style="margin: 2px 0 0; color: #555;">Tax ID: ${this.escapeHtml(billingCustomer.tax_id)}</p>` : ''}
    ${billingCustomer.address ? `<p style="margin: 2px 0 0; color: #555;">${this.escapeHtml(billingCustomer.address)}</p>` : ''}
    ${billingCustomer.email ? `<p style="margin: 2px 0 0; color: #555;">${this.escapeHtml(billingCustomer.email)}</p>` : ''}
  </div>
  ` : ''}
  <div class="meta">
    <strong>${this.translate.instant('ORDERS.INVOICE')}</strong>${fiscalMeta ? ' ' + this.escapeHtml(fiscalMeta.full_number) : ' #' + order.id} &nbsp;|&nbsp;
    ${this.translate.instant('ORDERS.ORDER_TIME')}: ${this.escapeHtml(dateStr)} &nbsp;|&nbsp;
    ${this.translate.instant('ORDERS.TABLE')}: ${this.escapeHtml(order.table_name || '—')}
    ${order.customer_name ? ` &nbsp;|&nbsp; ${this.translate.instant('ORDERS.CUSTOMER')}: ${this.escapeHtml(order.customer_name)}` : ''}
  </div>
  <table>
    <thead>
      <tr>
        <th>${this.translate.instant('COMMON.NAME')}</th>
        <th>${this.translate.instant('COMMON.QUANTITY')}</th>
        <th>${this.translate.instant('COMMON.PRICE')}</th>
        <th>${this.translate.instant('ORDERS.TAX')}</th>
        <th>${this.translate.instant('ORDERS.TOTAL')}</th>
      </tr>
    </thead>
    <tbody>
      ${rows}
      ${tipRowsHtml}
    </tbody>
    ${taxSummaryRows}
    ${totalTaxCents > 0 ? `<tr><td colspan="4" style="text-align:right; font-size: 12px;">${this.translate.instant('ORDERS.TOTAL_TAX')}</td><td style="text-align:right">${this.formatPrice(totalTaxCents)}</td></tr>` : ''}
    <tr class="total-row">
      <td colspan="4">${this.translate.instant('ORDERS.TOTAL')}</td>
      <td style="text-align:right">${this.formatPrice(order.total_cents || 0)}</td>
    </tr>
  </table>
  ${fiscalBlock}
  ${precuentaDisclaimerBlock}
  ${tseBlock}
  <div class="footer">${this.translate.instant('ORDERS.INVOICE_FOOTER')}</div>
  <div class="invoice-oss">${this.getInvoiceOssLine()}</div>
  <script>window.onload = function() { window.print(); window.onafterprint = function() { window.close(); }; }</script>
</body>
</html>`;

    const w = window.open('', '_blank');
    if (w) {
      w.document.write(html);
      w.document.close();
    } else {
      this.showToast(this.translate.instant('ORDERS.PRINT_POPUP_BLOCKED'), 'error');
    }
  }

  /** Non-fiscal guest bill disclaimer (#475): auto follows ES country, on/off overrides. */
  private shouldShowPrecuentaDisclaimer(settings: TenantSettings | null | undefined): boolean {
    const mode = (settings?.precuenta_print_disclaimer_mode || 'auto').toString().trim().toLowerCase();
    if (mode === 'on') return true;
    if (mode === 'off') return false;
    const cc = (settings?.country_code || settings?.fiscal_country || '').toString().trim().toUpperCase();
    return cc === 'ES';
  }

  private getInvoiceOssLine(): string {
    const prefix = this.translate.instant('ORDERS.INVOICE_OSS_PREFIX');
    const repoUrl = 'https://github.com/satisfecho/pos';
    const version = environment.version || '0.0.0';
    const commit = environment.commitHash || '';
    return `${this.escapeHtml(prefix)} · ${this.escapeHtml(repoUrl)} · v${this.escapeHtml(version)}${commit ? ` (${this.escapeHtml(commit)})` : ''}`;
  }

  private escapeHtml(s: string): string {
    const div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
  }

  formatPrice(priceCents: number): string {
    const currencySymbol = this.currency();
    const currencyCode = this.currencyCode();
    const locale = intlLocaleFromTranslate(this.translate);
    if (currencyCode) {
      return new Intl.NumberFormat(locale, {
        style: 'currency',
        currency: currencyCode,
        currencyDisplay: 'symbol'
      }).format(priceCents / 100);
    }
    return `${currencySymbol}${(priceCents / 100).toFixed(2)}`;
  }

  formatExactTime(dateString: string): string {
    if (!dateString) return 'Unknown';

    try {
      // Parse as UTC if it has timezone indicator, otherwise assume UTC
      // Backend sends ISO format without timezone, so we treat it as UTC
      const dateStr = dateString.endsWith('Z') || dateString.includes('+') || dateString.includes('-', 10)
        ? dateString
        : dateString + 'Z';
      const date = new Date(dateStr);

      if (isNaN(date.getTime())) {
        return 'Invalid date';
      }

      // Explicitly use browser's timezone for display
      const timeZone = this.getBrowserTimezone();
      return date.toLocaleString(undefined, {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: true,
        timeZone: timeZone
      });
    } catch {
      return dateString;
    }
  }

  formatOrderTime(dateString: string): string {
    if (!dateString) return 'Unknown';

    // Parse the date string - ensure it's treated as UTC if no timezone is specified
    let date: Date;
    try {
      // If the string doesn't end with Z or timezone, assume it's UTC
      const dateStr = dateString.endsWith('Z') || dateString.includes('+') || dateString.includes('-', 10)
        ? dateString
        : dateString + 'Z';
      date = new Date(dateStr);
    } catch {
      date = new Date(dateString);
    }

    // Check if date is valid
    if (isNaN(date.getTime())) {
      console.warn('Invalid date string:', dateString);
      return 'Invalid date';
    }

    const now = new Date();
    const diffMs = now.getTime() - date.getTime();

    // Handle negative differences (future dates) - shouldn't happen but just in case
    if (diffMs < 0) {
      return 'Just now';
    }

    // Calculate time differences
    const diffSeconds = Math.floor(diffMs / 1000);
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);

    // If less than 1 minute ago
    if (diffSeconds < 60) {
      return diffSeconds < 10 ? 'Just now' : `${diffSeconds}s ago`;
    }
    // If less than 1 hour ago
    if (diffMins < 60) {
      return `${diffMins}m ago`;
    }
    // If less than 24 hours ago
    if (diffHours < 24) {
      return `${diffHours}h ago`;
    }
    // If less than 7 days ago
    if (diffDays < 7) {
      return `${diffDays}d ago`;
    }
    // Otherwise show formatted date and time in local timezone
    const timeZone = this.getBrowserTimezone();
    return date.toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      timeZone: timeZone
    });
  }

  // Sort items: active (pending, preparing) on top, ready in middle, delivered at bottom
  getSortedItems(items: OrderItem[]): OrderItem[] {
    const statusOrder: Record<string, number> = {
      pending: 0,
      preparing: 1,
      ready: 2,
      delivered: 3,
      cancelled: 4
    };
    return [...items].sort((a, b) => {
      const aOrder = statusOrder[a.status || 'pending'] ?? 5;
      const bOrder = statusOrder[b.status || 'pending'] ?? 5;
      return aOrder - bOrder;
    });
  }

  // Get available status transitions for an order
  getOrderStatusTransitions(currentStatus: string): { forward: string[]; backward: string[] } {
    const transitions: Record<string, { forward: string[]; backward: string[] }> = {
      pending: { forward: ['preparing'], backward: [] },
      preparing: { forward: ['ready'], backward: ['pending'] },
      ready: { forward: ['out_for_delivery', 'completed'], backward: ['preparing'] },
      out_for_delivery: { forward: ['completed'], backward: ['ready'] },
      completed: { forward: [], backward: ['ready'] }, // Paid is handled via modal
      partially_delivered: { forward: ['completed'], backward: [] },
      paid: { forward: [], backward: [] }, // Unmark paid is a separate action (clears paid mark only)
      cancelled: { forward: [], backward: [] }
    };
    const key = (currentStatus ?? '').toString().toLowerCase();
    return transitions[key] ?? { forward: [], backward: [] };
  }

  // Get available status transitions for an item
  getItemStatusTransitions(currentStatus: string): { forward: string[]; backward: string[] } {
    const transitions: Record<string, { forward: string[]; backward: string[] }> = {
      pending: { forward: ['preparing'], backward: [] },
      preparing: { forward: ['ready'], backward: ['pending'] },
      ready: { forward: ['delivered'], backward: ['preparing'] },
      delivered: { forward: [], backward: ['ready'] },
      cancelled: { forward: [], backward: [] }
    };
    const key = (currentStatus ?? '').toString().toLowerCase();
    return transitions[key] ?? { forward: [], backward: [] };
  }

  scrollToOrder(orderId: number) {
    const el = document.getElementById(`order-card-${orderId}`);
    el?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  toggleStatusDropdown(orderId: number) {
    this.statusDropdownOpen.update(current => current === orderId ? null : orderId);
  }

  toggleItemStatusDropdown(orderId: number, itemId: number) {
    const key = `${orderId}-${itemId}`;
    this.itemStatusDropdownOpen.update(current => current === key ? null : key);
  }

  /**
   * Elevate the whole order card while either the order-level or any line-item status menu is open,
   * so the dropdown is not covered by the next card in the grid (sibling z-index / paint order).
   */
  orderCardHasOpenStatusDropdown(orderId: number): boolean {
    if (this.statusDropdownOpen() === orderId) return true;
    const key = this.itemStatusDropdownOpen();
    if (!key) return false;
    const dash = key.indexOf('-');
    if (dash <= 0) return false;
    const oid = Number(key.slice(0, dash));
    return oid === orderId;
  }

  toggleStaffUrgent(order: Order, event?: Event): void {
    event?.stopPropagation();
    if (!this.canUpdateStatus()) return;
    if (order.status === 'cancelled') return;
    const next = !order.staff_urgent;
    this.api.setOrderStaffUrgent(order.id, next).subscribe({
      next: (res) => {
        this.orders.update((list) =>
          list.map((o) => (o.id === order.id ? { ...o, staff_urgent: res.staff_urgent } : o))
        );
      },
    });
  }

  hubFulfillmentLabel(status: string): string {
    switch (status) {
      case 'prepared_at_hq':
        return 'ORDERS.HUB_PREPARED_BADGE';
      case 'preparing':
        return 'ORDERS.HUB_PREPARING_BADGE';
      case 'cancelled':
        return 'ORDERS.HUB_CANCELLED_BADGE';
      default:
        return 'ORDERS.HUB_REQUESTED_BADGE';
    }
  }

  requestHubFulfillment(order: Order): void {
    if (!this.canUpdateStatus() || !order.can_request_hub_fulfillment) return;
    this.api.createOrderHubFulfillment(order.id).subscribe({
      next: (ff) => {
        this.orders.update((list) =>
          list.map((o) =>
            o.id === order.id
              ? { ...o, hub_fulfillment: ff, can_request_hub_fulfillment: false }
              : o
          )
        );
      },
    });
  }

  updateStatus(order: Order, status: string) {
    this.statusDropdownOpen.set(null); // Close dropdown
    this.api.updateOrderStatus(order.id, status).subscribe({
      next: () => {
        // Reload so computed status / item lines match reopen remaps.
        this.loadOrders();
      },
      error: () => this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_STATUS'), 'error'),
    });
  }

  openOrderAudit(order: Order): void {
    if (!this.canViewOrderAudit()) return;
    this.orderAuditOrderId.set(order.id);
    this.orderAuditEvents.set([]);
    this.orderAuditError.set(null);
    this.orderAuditOpen.set(true);
    this.orderAuditLoading.set(true);
    this.api.getOrderChangeEvents(order.id).subscribe({
      next: (body) => {
        this.orderAuditEvents.set(body.events || []);
        this.orderAuditLoading.set(false);
      },
      error: () => {
        this.orderAuditLoading.set(false);
        this.orderAuditError.set(this.translate.instant('ORDERS.AUDIT_LOG_LOAD_ERROR'));
      },
    });
  }

  closeOrderAudit(): void {
    this.orderAuditOpen.set(false);
    this.orderAuditOrderId.set(null);
    this.orderAuditEvents.set([]);
    this.orderAuditError.set(null);
  }

  formatOrderAuditTime(iso: string | null): string {
    if (!iso) return '-';
    const d = new Date(iso);
    return isNaN(d.getTime()) ? iso : d.toLocaleString();
  }

  formatOrderAuditAction(action: string): string {
    const key = `ORDERS.AUDIT_ACTION_${(action || '').toUpperCase()}`;
    const translated = this.translate.instant(key);
    return translated !== key ? translated : action;
  }

  unmarkPaid(order: Order) {
    this.statusDropdownOpen.set(null);
    this.api.unmarkOrderPaid(order.id).subscribe({
      next: (res) => {
        this.orders.update(list =>
          list.map(o => {
            if (o.id !== order.id) return o;
            return {
              ...o,
              status: res.new_status,
              paid_at: null,
              payment_method: null
            };
          })
        );
      },
      error: (err: { status?: number }) => {
        if (err?.status === 403) {
          this.showToast(this.translate.instant('ORDERS.UNMARK_PAID_FORBIDDEN'), 'error');
        }
      },
    });
  }

  deleteOrder(order: Order) {
    const confirmKey = this.orderAffectsReports(order)
      ? 'ORDERS.DELETE_ORDER_CONFIRM_REPORTS'
      : 'ORDERS.DELETE_ORDER_CONFIRM';
    this.openConfirmModal(
      this.translate.instant(confirmKey),
      () => {
        this.api.deleteOrder(order.id).subscribe({
          next: () => {
            this.orders.update(list => list.filter(o => o.id !== order.id));
            this.showToast(this.translate.instant('ORDERS.DELETE_ORDER_DONE'), 'success');
          },
          error: (err: { error?: { detail?: unknown }; status?: number }) => {
            const detail = err?.error?.detail;
            const code =
              detail && typeof detail === 'object' && !Array.isArray(detail)
                ? (detail as { code?: string }).code
                : undefined;
            if (err?.status === 409 && code === 'strict_must_pay_required') {
              this.showToast(
                this.translate.instant('ORDERS.STRICT_MUST_PAY_BLOCKED'),
                'error',
              );
              return;
            }
            // Surface fiscal immutability (409) / cash-control 403 so staff know why.
            const msg =
              typeof detail === 'string' && detail.trim()
                ? detail
                : this.translate.instant('ORDERS.DELETE_ORDER_FAILED');
            this.showToast(msg, 'error');
          },
        });
      },
      { confirmText: this.translate.instant('ORDERS.DELETE_ORDER') }
    );
  }

  updateItemStatus(orderId: number, itemId: number, status: string) {
    this.api.updateOrderItemStatus(orderId, itemId, status).subscribe({
      next: () => {
        this.loadOrders();
      },
      error: (err) => {
        console.error('Failed to update item status:', err);
        this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_STATUS'), 'error');
      }
    });
  }

  resetItemStatus(orderId: number, itemId: number) {
    this.api.resetItemStatus(orderId, itemId).subscribe({
      next: () => {
        this.loadOrders();
      },
      error: () => {
        this.showToast(this.translate.instant('ORDERS.FAILED_TO_RESET_STATUS'), 'error');
      }
    });
  }

  cancelItemWithReason(orderId: number, itemId: number) {
    this.openConfirmModal(
      this.translate.instant('ORDERS.CANCELLATION_REASON'),
      () => {
        if (!this.confirmReason.trim()) {
          this.showToast(this.translate.instant('ORDERS.REASON_REQUIRED'), 'error');
          return;
        }
        this.api.cancelOrderItemStaff(orderId, itemId, this.confirmReason).subscribe({
          next: () => {
            this.loadOrders();
          },
          error: () => {
            this.showToast(this.translate.instant('ORDERS.FAILED_TO_CANCEL_ITEM'), 'error');
          }
        });
      },
      { requireReason: true, confirmText: this.translate.instant('COMMON.CONFIRM') }
    );
  }

  updateItemQuantity(orderId: number, itemId: number, quantity: number) {
    if (quantity <= 0) {
      this.showToast(this.translate.instant('ORDERS.QUANTITY_MIN_ERROR'), 'error');
      return;
    }
    // Debounce quantity updates to avoid too many API calls
    if (this.quantityDebounceTimeout) {
      clearTimeout(this.quantityDebounceTimeout);
    }
    this.quantityDebounceTimeout = setTimeout(() => {
      this.api.updateOrderItemQuantityStaff(orderId, itemId, quantity).subscribe({
        next: () => {
          this.loadOrders();
        },
        error: () => {
          this.showToast(this.translate.instant('ORDERS.FAILED_TO_UPDATE_ITEM'), 'error');
        }
      });
    }, 400);
  }

  removeItemStaff(orderId: number, itemId: number, itemStatus: string, onSuccess?: () => void) {
    // Reason required for ready/delivered (audit and tax)
    if (itemStatus === 'ready' || itemStatus === 'delivered') {
      this.openConfirmModal(
        this.translate.instant('ORDERS.REMOVAL_REASON'),
        () => {
          if (!this.confirmReason.trim()) {
            this.showToast(this.translate.instant('ORDERS.REMOVAL_REASON_REQUIRED'), 'error');
            return;
          }
          this.doRemoveItem(orderId, itemId, this.confirmReason, onSuccess);
        },
        { requireReason: true, confirmText: this.translate.instant('COMMON.CONFIRM') }
      );
    } else {
      this.openConfirmModal(
        this.translate.instant('ORDERS.REMOVE_ITEM_CONFIRM'),
        () => this.doRemoveItem(orderId, itemId, undefined, onSuccess),
        { confirmText: this.translate.instant('COMMON.CONFIRM') }
      );
    }
  }

  private doRemoveItem(orderId: number, itemId: number, reason?: string, onSuccess?: () => void) {
    this.api.removeOrderItemStaff(orderId, itemId, reason).subscribe({
      next: () => {
        this.showToast(this.translate.instant('ORDERS.ITEM_REMOVED'), 'success');
        this.loadOrders();
        onSuccess?.();
      },
      error: () => {
        this.showToast(this.translate.instant('ORDERS.FAILED_TO_REMOVE_ITEM'), 'error');
      }
    });
  }

  markAsPaid(order: Order) {
    this.statusDropdownOpen.set(null); // Close dropdown
    this.paymentModalFinishMode.set(false);
    this.orderToMarkPaid.set(order);
    this.paymentMethod = 'cash'; // Reset to default
    this.paymentTipPercent = 0;
    this.paymentAmountPaidInput = '';
    this.paymentTipAmountInput = '';
    this.partialPaymentAmountInput = '';
    this.partialPaymentPayerLabel = '';
    this.selectedSplitLineIds = new Set();
  }

  openFinishPaymentModal(order: Order) {
    this.statusDropdownOpen.set(null);
    this.paymentModalFinishMode.set(true);
    this.orderToMarkPaid.set(order);
    this.paymentMethod = 'cash';
    this.paymentTipPercent = 0;
    this.paymentAmountPaidInput = '';
    this.paymentTipAmountInput = '';
    this.partialPaymentAmountInput = '';
    this.partialPaymentPayerLabel = '';
    this.selectedSplitLineIds = new Set();
  }

  closePaymentModal() {
    this.orderToMarkPaid.set(null);
    this.paymentModalFinishMode.set(false);
    this.processingPayment.set(false);
    this.paymentTipPercent = 0;
    this.paymentAmountPaidInput = '';
    this.paymentTipAmountInput = '';
    this.partialPaymentAmountInput = '';
    this.partialPaymentPayerLabel = '';
    this.selectedSplitLineIds = new Set();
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
        i.id != null &&
        !i.removed_by_customer &&
        i.status !== 'cancelled' &&
        !allocated.has(i.id),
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

  confirmGuestSessionPayment(g: OrderGuestSessionGroup) {
    const order = this.orderToMarkPaid();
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
            this.showToast(this.translate.instant('COMMON.SUCCESS'), 'success');
            this.closePaymentModal();
            this.loadOrders();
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
          this.orderToMarkPaid.set(updated);
          this.showToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_RECORDED'), 'success');
          this.loadOrders();
        },
        error: (err) => {
          this.processingPayment.set(false);
          const detail = err?.error?.detail || this.translate.instant('ORDERS.FAILED_TO_MARK_PAID');
          this.showToast(
            typeof detail === 'string' ? detail : this.translate.instant('ORDERS.FAILED_TO_MARK_PAID'),
            'error',
          );
        },
      });
  }

  issuePayerFactura(order: Order, paymentId: number) {
    if (!order?.id || !paymentId || !this.fiscalInvoicingEnabled()) return;
    this.processingPayment.set(true);
    this.api.issuePaymentFiscalInvoice(order.id, paymentId).subscribe({
      next: (fi) => {
        this.processingPayment.set(false);
        this.showToast(
          `${this.translate.instant('ORDERS.PAYER_FACTURA_ISSUED')} ${fi.full_number}`,
          'success',
        );
      },
      error: (err) => {
        this.processingPayment.set(false);
        const detail = err?.error?.detail || this.translate.instant('ORDERS.FAILED_TO_MARK_PAID');
        this.showToast(typeof detail === 'string' ? detail : 'Factura error', 'error');
      },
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
    // Force change detection for Set mutations.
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

  confirmPartialPayment() {
    const order = this.orderToMarkPaid();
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
        this.showToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_AMOUNT_REQUIRED'), 'error');
        return;
      }
      if (lineTotal > remaining) {
        this.showToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_EXCEEDS'), 'error');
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
        this.showToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_AMOUNT_REQUIRED'), 'error');
        return;
      }
      if (cents > remaining) {
        this.showToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_EXCEEDS'), 'error');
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
          this.showToast(this.translate.instant('COMMON.SUCCESS'), 'success');
          this.closePaymentModal();
          this.loadOrders();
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
        this.orderToMarkPaid.set(updated);
        this.showToast(this.translate.instant('ORDERS.PARTIAL_PAYMENT_RECORDED'), 'success');
        this.loadOrders();
      },
      error: (err) => {
        this.processingPayment.set(false);
        const detail = err?.error?.detail || this.translate.instant('ORDERS.FAILED_TO_MARK_PAID');
        this.showToast(
          typeof detail === 'string' ? detail : this.translate.instant('ORDERS.FAILED_TO_MARK_PAID'),
          'error',
        );
      },
    });
  }

  orderPaymentSubtotal(order: Order): number {
    if (order.subtotal_cents != null && order.subtotal_cents >= 0) {
      return order.subtotal_cents;
    }
    const items = (order.items || []).filter(
      i => !i.removed_by_customer && i.status !== 'cancelled'
    );
    return items.reduce((s, i) => s + (i.price_cents || 0) * (i.quantity || 0), 0);
  }

  tipEntryModeOverpayment(): boolean {
    return this.tenantSettings()?.tip_entry_mode === 'overpayment';
  }

  /** Exposed for payment modal template */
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
    const order = this.orderToMarkPaid();
    if (!order) return;
    const sub = this.orderPaymentSubtotal(order);
    const paid = this.parseMoneyMajorToCents(this.paymentAmountPaidInput);
    const tip = Math.max(0, paid - sub);
    this.paymentTipAmountInput = (tip / 100).toFixed(2);
  }

  tipPresetsForPayment(): number[] {
    const s = this.tenantSettings();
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
    const order = this.orderToMarkPaid();
    if (!order) return 0;
    const discount = Math.max(0, order.loyalty_discount_cents || 0);
    return (
      Math.max(0, this.orderPaymentSubtotal(order) - discount) +
      this.parseMoneyMajorToCents(this.paymentTipAmountInput)
    );
  }

  redeemLoyaltyForPaymentOrder(): void {
    const order = this.orderToMarkPaid();
    const token = this.loyaltyRedeemToken.trim();
    if (!order || !token || this.loyaltyRedeeming()) return;
    this.loyaltyRedeeming.set(true);
    this.loyaltyRedeemError.set('');
    this.api.redeemLoyaltyOnOrder(order.id, { member_token: token }).subscribe({
      next: (res) => {
        this.loyaltyRedeeming.set(false);
        order.loyalty_discount_cents = res.discount_cents;
        order.loyalty_units_redeemed = res.units_redeemed;
        order.loyalty_membership_id = res.membership_id;
        order.total_cents = Math.max(
          0,
          this.orderPaymentSubtotal(order) - (res.discount_cents || 0),
        ) + (order.tip_amount_cents || 0);
        this.loyaltyRedeemToken = '';
        this.orderToMarkPaid.set({ ...order });
      },
      error: (err) => {
        this.loyaltyRedeeming.set(false);
        this.loyaltyRedeemError.set(err?.error?.detail || 'Redeem failed');
      },
    });
  }

  confirmMarkAsPaid() {
    const order = this.orderToMarkPaid();
    if (!order || !this.paymentMethod) return;

    if (this.tipEntryModeOverpayment()) {
      const sub = this.orderPaymentSubtotal(order);
      const paid = this.parseMoneyMajorToCents(this.paymentAmountPaidInput);
      const tip = this.parseMoneyMajorToCents(this.paymentTipAmountInput);
      if (paid < sub + tip) {
        this.showToast(
          this.translate.instant('ORDERS.OVERPAYMENT_VALIDATE') || 'Amount charged must cover subtotal and tip',
          'error'
        );
        return;
      }
      this.processingPayment.set(true);
      const opts = {
        tipEntryMode: 'overpayment' as const,
        tipAmountCents: tip,
        amountPaidCents: paid > 0 ? paid : undefined,
      };
      const req = this.paymentModalFinishMode()
        ? this.api.finishOrder(order.id, this.paymentMethod, opts)
        : this.api.markOrderPaid(order.id, this.paymentMethod, opts);
      req.subscribe({
        next: () => {
          this.processingPayment.set(false);
          this.closePaymentModal();
          this.loadOrders();
        },
        error: () => {
          this.processingPayment.set(false);
          this.showToast(
            this.translate.instant(
              this.paymentModalFinishMode() ? 'ORDERS.FAILED_TO_FINISH' : 'ORDERS.FAILED_TO_MARK_PAID'
            ),
            'error'
          );
        }
      });
      return;
    }

    this.processingPayment.set(true);
    const tip =
      this.paymentTipPercent > 0 && this.tipPresetsForPayment().includes(this.paymentTipPercent)
        ? this.paymentTipPercent
        : null;
    const presetOpts = { tipEntryMode: 'preset' as const, tipPercent: tip };
    const req = this.paymentModalFinishMode()
      ? this.api.finishOrder(order.id, this.paymentMethod, presetOpts)
      : this.api.markOrderPaid(order.id, this.paymentMethod, presetOpts);
    req.subscribe({
      next: () => {
        this.processingPayment.set(false);
        this.closePaymentModal();
        this.loadOrders();
      },
      error: () => {
        this.processingPayment.set(false);
        this.showToast(
          this.translate.instant(
            this.paymentModalFinishMode() ? 'ORDERS.FAILED_TO_FINISH' : 'ORDERS.FAILED_TO_MARK_PAID'
          ),
          'error'
        );
      }
    });
  }
}
