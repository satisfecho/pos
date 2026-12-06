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
import { Router, RouterLink } from '@angular/router';
import { TranslateModule } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import {
  ApiService,
  CanvasTable,
  Floor,
  Reservation,
  TableOperationalStatus,
  TablePaymentStatus,
} from '../services/api.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';
import { PermissionService } from '../services/permission.service';
import { SidebarComponent } from '../shared/sidebar.component';
import { StaffPosToolbarComponent } from '../shared/staff-pos-toolbar.component';
import { FLOOR_CANVAS_HEIGHT, FLOOR_CANVAS_WIDTH, tableCenter } from './table-floor-layout.util';
import {
  FloorDecoration,
  decorationTransform,
  normalizeFloorDecorations,
} from './floor-decorations.util';
import { formatElapsedActiveDuration } from './table-active-duration.util';

/** Upcoming booked window on Waiter floor (#521). */
const RESERVATION_WINDOW_HOURS = 4;
const RESERVATION_LATE_MINUTES = 60;
const RESERVATION_DUE_MINUTES = 15;

type ReservationUrgency = 'late' | 'due' | 'soon';

interface UpcomingReservationRow {
  reservation: Reservation;
  startMs: number;
  urgency: ReservationUrgency;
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

/**
 * Read-only Waiter floor (#520/#521): live table status + upcoming reservations panel.
 * Tap table to open/start order; Seat from a due booking with an assigned table.
 * No layout edit, shape palette, or QR print chrome (setup stays on /tables*).
 */
@Component({
  selector: 'app-waiter-floor',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [SidebarComponent, StaffPosToolbarComponent, RouterLink, TranslateModule],
  template: `
    <app-sidebar>
      <div class="waiter-floor" data-testid="waiter-floor-root">
        <div class="page-header page-header--staff-flow">
          <app-staff-pos-toolbar />
          <div class="page-header-row">
            <div class="header-left">
              <h1 data-testid="waiter-floor-title">{{ 'WAITER_FLOOR.TITLE' | translate }}</h1>
              <p class="subtitle">{{ 'WAITER_FLOOR.SUBTITLE' | translate }}</p>
            </div>
            <div class="header-actions">
              @if (canManageLayout()) {
                <a routerLink="/tables/canvas" class="btn btn-ghost btn-sm" data-testid="waiter-floor-setup-link">
                  {{ 'WAITER_FLOOR.OPEN_SETUP' | translate }}
                </a>
              }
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
          </div>
        </div>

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
          }
          <div class="legend" data-testid="waiter-floor-legend">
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

        <div class="body-row">
        <div
          class="canvas-area"
          #canvasArea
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
                <filter id="wfTableShadow" x="-20%" y="-20%" width="140%" height="140%">
                  <feDropShadow dx="2" dy="3" stdDeviation="3" flood-opacity="0.18" />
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
            <div class="zoom-controls" data-testid="waiter-floor-zoom">
              <button type="button" class="zoom-btn" (click)="zoomIn()" [title]="'TABLES.ZOOM_IN' | translate">+</button>
              <button type="button" class="zoom-btn" (click)="zoomOut()" [title]="'TABLES.ZOOM_OUT' | translate">−</button>
              <button type="button" class="zoom-btn" (click)="resetView()" [title]="'TABLES.RESET_ZOOM' | translate">⟳</button>
            </div>
          }
        </div>

        <aside
          class="reservations-panel"
          data-testid="waiter-floor-reservations"
          aria-labelledby="waiter-floor-reservations-title"
        >
          <div class="reservations-panel-header">
            <h2 id="waiter-floor-reservations-title">{{ 'WAITER_FLOOR.RESERVATIONS_TITLE' | translate }}</h2>
            <span class="reservations-window-hint">{{ 'WAITER_FLOOR.RESERVATIONS_WINDOW_HINT' | translate }}</span>
          </div>
          @if (reservationsLoading() && upcomingReservations().length === 0) {
            <p class="reservations-empty" data-testid="waiter-floor-reservations-loading">
              {{ 'WAITER_FLOOR.RESERVATIONS_LOADING' | translate }}
            </p>
          } @else if (upcomingReservations().length === 0) {
            <p class="reservations-empty" data-testid="waiter-floor-reservations-empty">
              {{ 'WAITER_FLOOR.RESERVATIONS_EMPTY' | translate }}
            </p>
          } @else {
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
          }
          @if (seatError()) {
            <div class="alert alert-error reservations-seat-error" role="alert" data-testid="waiter-floor-seat-error">
              {{ seatError() }}
            </div>
          }
        </aside>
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
      padding: 0.75rem 1rem 1rem;
      box-sizing: border-box;
    }
    .page-header-row {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-start;
      justify-content: space-between;
      gap: 0.75rem;
    }
    .header-left h1 {
      margin: 0;
      font-size: 1.35rem;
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
    .floor-tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
    }
    .floor-tab {
      border: 1px solid var(--color-border, #d1d5db);
      background: var(--color-surface, #fff);
      color: var(--color-text, #111827);
      border-radius: 999px;
      padding: 0.35rem 0.85rem;
      font-size: 0.85rem;
      cursor: pointer;
    }
    .floor-tab.active {
      background: var(--color-primary, #2563eb);
      border-color: var(--color-primary, #2563eb);
      color: var(--color-on-primary, #fff);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 0.55rem 0.85rem;
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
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
    .canvas-area {
      position: relative;
      flex: 1;
      min-height: 420px;
      border-radius: 12px;
      border: 1px solid var(--color-border, #d1d5db);
      background: #1f2937;
      overflow: hidden;
      touch-action: none;
      cursor: grab;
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
      color: #e5e7eb;
      text-align: center;
      padding: 1.5rem;
    }
    .empty-state h3 {
      margin: 0;
      color: #f9fafb;
    }
    .empty-state p {
      margin: 0;
      max-width: 28rem;
      color: #d1d5db;
    }
    .zoom-controls {
      position: absolute;
      right: 0.75rem;
      bottom: 0.75rem;
      display: flex;
      gap: 0.35rem;
    }
    .zoom-btn {
      width: 2.25rem;
      height: 2.25rem;
      border-radius: 0.5rem;
      border: 1px solid rgba(255, 255, 255, 0.2);
      background: rgba(17, 24, 39, 0.85);
      color: #f9fafb;
      font-size: 1.1rem;
      cursor: pointer;
    }
    .alert-error {
      background: #fef2f2;
      color: #991b1b;
      border: 1px solid #fecaca;
      border-radius: 0.5rem;
      padding: 0.65rem 0.85rem;
    }
    .body-row {
      display: flex;
      flex: 1;
      gap: 0.75rem;
      min-height: 420px;
      align-items: stretch;
    }
    .body-row .canvas-area {
      flex: 1;
      min-width: 0;
    }
    .table-group--highlight :is(ellipse, rect) {
      stroke: #fbbf24;
      stroke-width: 4.5;
    }
    .table-group--highlight {
      filter: brightness(1.12);
    }
    .reservations-panel {
      width: min(320px, 100%);
      flex-shrink: 0;
      display: flex;
      flex-direction: column;
      gap: 0.5rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 12px;
      background: var(--color-surface, #fff);
      padding: 0.75rem;
      box-sizing: border-box;
      max-height: min(70vh, 720px);
      overflow: auto;
    }
    .reservations-panel-header h2 {
      margin: 0;
      font-size: 1rem;
      color: var(--color-text, #111827);
    }
    .reservations-window-hint {
      display: block;
      margin-top: 0.15rem;
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .reservations-empty {
      margin: 0.5rem 0 0;
      font-size: 0.875rem;
      color: var(--color-text-muted, #6b7280);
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
    .reservations-seat-error {
      margin-top: 0.25rem;
      font-size: 0.8rem;
    }
    @media (max-width: 900px) {
      .body-row {
        flex-direction: column;
      }
      .reservations-panel {
        width: 100%;
        max-height: 280px;
      }
    }
    @media (max-width: 720px) {
      .waiter-floor {
        padding: 0.5rem;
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
  private apiErr = inject(ApiErrorMessageService);
  private permissions = inject(PermissionService);
  private router = inject(Router);

  @ViewChild('canvasArea') canvasArea?: ElementRef<HTMLElement>;

  floors = signal<Floor[]>([]);
  tables = signal<CanvasTable[]>([]);
  selectedFloorId = signal<number | null>(null);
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

  viewBox = computed(() => {
    const z = this.zoom();
    const w = FLOOR_CANVAS_WIDTH / z;
    const h = FLOOR_CANVAS_HEIGHT / z;
    const x = this.panX() + (FLOOR_CANVAS_WIDTH - w) / 2;
    const y = this.panY() + (FLOOR_CANVAS_HEIGHT - h) / 2;
    return `${x} ${y} ${w} ${h}`;
  });

  ngOnInit(): void {
    this.api.getTenantSettings().subscribe({
      next: (s) => {
        this.tenantTimezone.set(s.timezone?.trim() || null);
        this.loadReservations(true);
      },
      error: () => {
        this.tenantTimezone.set(null);
        this.loadReservations(true);
      },
    });
    this.refresh();
    this.durationTimer = setInterval(() => this.nowTick.set(Date.now()), 30_000);
    this.pollTimer = setInterval(() => this.refresh(true), 20_000);
    try {
      this.api.connectWebSocket();
      this.wsSub = this.api.reservationUpdates$.subscribe(() => this.loadReservations(true));
    } catch {
      // continue without WebSocket
    }
  }

  ngOnDestroy(): void {
    if (this.durationTimer) clearInterval(this.durationTimer);
    if (this.pollTimer) clearInterval(this.pollTimer);
    this.wsSub?.unsubscribe();
  }

  canManageLayout(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'table:write');
  }

  canOpenStaffOrders(): boolean {
    const role = this.api.getCurrentUser()?.role;
    return role != null && STAFF_ORDERS_ROLES.has(role);
  }

  canWriteReservations(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'reservation:write');
  }

  canSeatReservation(r: Reservation): boolean {
    return this.canWriteReservations() && r.table_id != null && r.table_id > 0 && r.status === 'booked';
  }

  selectFloor(id: number): void {
    this.selectedFloorId.set(id);
    this.resetView();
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
        if (this.selectedFloorId() == null && floors.length > 0) {
          this.selectedFloorId.set(floors[0].id ?? null);
        } else if (
          this.selectedFloorId() != null &&
          !floors.some((f) => f.id === this.selectedFloorId())
        ) {
          this.selectedFloorId.set(floors[0]?.id ?? null);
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
      },
      error: (err) => {
        if (!quiet) {
          this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'));
        }
        this.loading.set(false);
      },
    });
    this.loadReservations(quiet);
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
    const selId = this.selectedReservationId();
    if (selId == null || table.id == null) return false;
    const row = this.upcomingReservations().find((r) => r.reservation.id === selId);
    return row?.reservation.table_id === table.id;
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
        if (this.canOpenStaffOrders()) {
          void this.router.navigate(['/staff/orders'], {
            queryParams: { focusTableId: tableId, table: tableId },
          });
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

  tableAriaLabel(table: CanvasTable): string {
    const name = table.name || `#${table.id}`;
    const status = this.operationalKey(table);
    const dur = this.openDuration(table);
    return dur ? `${name}, ${status}, ${dur}` : `${name}, ${status}`;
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
    return null;
  }

  onTableTap(event: Event, table: CanvasTable): void {
    event.preventDefault();
    event.stopPropagation();
    if (Date.now() < this.suppressTapUntil) return;
    if (!this.canOpenStaffOrders() || table.id == null) return;
    const orderTarget = this.staffOrderTarget(table);
    if (orderTarget) {
      void this.router.navigate(['/staff/orders'], {
        queryParams: { focusOrder: orderTarget.orderId, table: table.id },
      });
      return;
    }
    void this.router.navigate(['/staff/orders'], {
      queryParams: { focusTableId: table.id, table: table.id },
    });
  }

  onCanvasPointerDown(event: PointerEvent): void {
    if (event.button !== 0) return;
    const target = event.target as Element | null;
    if (target?.closest?.('.table-group')) return;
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
    this.isPanning = false;
  }

  onCanvasWheel(event: WheelEvent): void {
    event.preventDefault();
    const delta = event.deltaY > 0 ? -0.1 : 0.1;
    this.zoom.set(Math.min(2.5, Math.max(0.5, this.zoom() + delta)));
  }

  zoomIn(): void {
    this.zoom.set(Math.min(2.5, this.zoom() + 0.15));
  }

  zoomOut(): void {
    this.zoom.set(Math.max(0.5, this.zoom() - 0.15));
  }

  resetView(): void {
    this.zoom.set(1);
    this.panX.set(0);
    this.panY.set(0);
  }
}
