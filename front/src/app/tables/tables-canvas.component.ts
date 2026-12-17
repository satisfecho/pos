import { Component, inject, signal, computed, OnInit, OnDestroy, ElementRef, ViewChild, HostListener, ChangeDetectionStrategy } from '@angular/core';
import {
  FLOOR_CANVAS_HEIGHT,
  FLOOR_CANVAS_WIDTH,
  clampCenterToCanvas,
  dockTableBesideTarget,
  findNonOverlappingDefaultPosition,
  tableCanvasBounds,
  tableCenter,
  tablesFootprintsOverlap,
} from './table-floor-layout.util';
import {
  DEFAULT_SNAP_GRID_SIZE,
  SNAP_GRID_SIZES,
  SnapGuide,
  SnapGridSize,
  isValidSnapGridSize,
  softSnapPosition,
} from './table-floor-snap.util';
import {
  DECOR_PALETTE,
  DecorPaletteItem,
  FloorDecoration,
  createDecorationFromPalette,
  decorationTransform,
  normalizeFloorDecorations,
} from './floor-decorations.util';
import { firstValueFrom } from 'rxjs';
import { finalize } from 'rxjs/operators';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { LowerCasePipe } from '@angular/common';
import {
  ApiService,
  Floor,
  CanvasTable,
  TableOperationalStatus,
  TablePaymentStatus,
  TenantSettings,
  User,
} from '../services/api.service';
import { PermissionService } from '../services/permission.service';
import { SidebarComponent } from '../shared/sidebar.component';
import { ConfirmationModalComponent } from '../shared/confirmation-modal.component';
import { FocusFirstInputDirective } from '../shared/focus-first-input.directive';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import { StaffPosPageHeaderComponent } from '../shared/staff-pos-page-header.component';
import { TablesAreaPreferenceService } from '../services/tables-area-preference.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';
import { LanguageService } from '../services/language.service';
import { HttpErrorResponse } from '@angular/common/http';
import { formatActivatedAtTime, formatElapsedActiveDuration } from './table-active-duration.util';

interface TableShape {
  id: string;
  nameKey: string;
  shape: 'rectangle' | 'circle' | 'oval' | 'booth' | 'bar';
  width: number;
  height: number;
  seats: number;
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

@Component({
  selector: 'app-tables-canvas',
  standalone: true,
  imports: [FormsModule, SidebarComponent, StaffPosPageHeaderComponent, RouterLink, TranslatePipe, TranslateDirective, LowerCasePipe, ConfirmationModalComponent, FocusFirstInputDirective],
  template: `
    <app-sidebar>
      <div class="canvas-container tables-canvas--tablet" data-testid="tables-canvas-root">
        <!-- Shared staff POS header (#526); sticky so view options stay visible when scrolling. -->
        <app-staff-pos-page-header [sticky]="true" testId="tables-canvas-header">
          <div class="header-left">
            <h1>{{ 'TABLES.TITLE' | translate }}</h1>
            <a routerLink="/waiter" class="btn btn-ghost btn-sm" data-testid="tables-canvas-waiter-floor-link">
              {{ 'NAV.WAITER_FLOOR' | translate }}
            </a>
            <span class="btn btn-ghost btn-sm active" aria-current="page" data-testid="view-option-floor-plan">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <rect x="3" y="3" width="18" height="18" rx="2"/>
                <line x1="9" y1="3" x2="9" y2="21"/><line x1="15" y1="3" x2="15" y2="21"/>
                <line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/>
              </svg>
              {{ 'TABLES.FLOOR_PLAN' | translate }}
            </span>
            @if (floors().length > 0) {
              <div class="view-toggle" data-testid="view-toggle">
                <a routerLink="/tables" [queryParams]="{ view: 'tiles' }" class="btn btn-ghost btn-sm" [title]="'TABLES.VIEW_TILES' | translate" data-testid="view-option-tiles">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
                    <rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>
                  </svg>
                  {{ 'TABLES.VIEW_TILES' | translate }}
                </a>
                <a routerLink="/tables" [queryParams]="{ view: 'table' }" class="btn btn-ghost btn-sm" [title]="'TABLES.VIEW_TABLE' | translate" data-testid="view-option-table">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <rect x="3" y="3" width="18" height="18" rx="1"/>
                    <line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/>
                    <line x1="9" y1="3" x2="9" y2="21"/><line x1="15" y1="3" x2="15" y2="21"/>
                  </svg>
                  {{ 'TABLES.VIEW_TABLE' | translate }}
                </a>
              </div>
            }
          </div>
          <div class="header-actions">
            @if (floors().length > 0) {
              <button type="button" class="btn btn-primary" (click)="focusAddTablePalette()" [title]="'TABLES.ADD_TABLE' | translate" data-testid="tables-canvas-add-table-btn">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                </svg>
                {{ 'TABLES.ADD_TABLE' | translate }}
              </button>
            }
            <button class="btn btn-primary" (click)="saveAllPositions()" [disabled]="!hasUnsavedChanges()">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M19 21H5a2 2 0 01-2-2V5a2 2 0 012-2h11l5 5v11a2 2 0 01-2 2z"/>
                <polyline points="17,21 17,13 7,13 7,21"/><polyline points="7,3 7,8 15,8"/>
              </svg>
              {{ 'TABLES.SAVE_LAYOUT' | translate }}
            </button>
            @if (floors().length > 0) {
              <button
                type="button"
                class="btn btn-secondary"
                [class.active]="joinPickMode()"
                (click)="toggleJoinPickMode()"
                data-testid="tables-join-pick-mode"
                [attr.aria-pressed]="joinPickMode()"
              >
                {{ (joinPickMode() ? 'TABLES.JOIN_PICK_DONE' : 'TABLES.JOIN_PICK_MODE') | translate }}
              </button>
            }
            @if (joinPickMode() && joinSelectionIds().length > 0) {
              <span class="join-pick-count" data-testid="tables-join-pick-count">
                {{ 'TABLES.JOIN_PICK_COUNT' | translate: { count: joinSelectionIds().length } }}
              </span>
            }
            @if (canJoinSelection()) {
              <button type="button" class="btn btn-primary" (click)="joinSelectedTables()" data-testid="tables-join-btn">
                {{ 'TABLES.JOIN_TABLES' | translate }}
              </button>
            }
            @if (canUnjoinFromSelection() && !joinPickMode()) {
              <button type="button" class="btn btn-secondary" (click)="unjoinSelectedGroup()" [disabled]="unjoinInFlight()" data-testid="tables-unjoin-btn">
                {{ 'TABLES.UNJOIN_TABLES' | translate }}
              </button>
            }
          </div>
        </app-staff-pos-page-header>
        <!-- Fixed-height strip: show/hide must not move the canvas (join drag uses getBoundingClientRect). -->
        <div class="canvas-status-hints" aria-live="polite">
          @if (floors().length > 0) {
            <p class="join-hint muted" [class.join-hint--pick]="joinPickMode()">
              {{ (joinPickMode() ? 'TABLES.JOIN_PICK_HINT' : 'TABLES.JOIN_HINT') | translate }}
            </p>
          }
          @if (showLayoutOverlapHint()) {
            <p class="overlap-layout-hint" role="status" data-testid="tables-layout-overlap-hint">
              {{ 'TABLES.LAYOUT_OVERLAP_HINT' | translate: { names: layoutOverlapNames() } }}
            </p>
          }
        </div>

        @if (error()) {
          <div class="error-banner">{{ error() }}</div>
        }

        <!-- Floor Tabs -->
        <div class="floor-tabs">
          @for (floor of floors(); track floor.id) {
            <button
              class="floor-tab"
              [class.active]="selectedFloorId() === floor.id"
              [class.editing]="editingFloorId() === floor.id"
              (click)="selectFloor(floor.id!)"
              (dblclick)="editFloor()"
            >
              @if (editingFloorId() === floor.id) {
                <input
                  type="text"
                  [(ngModel)]="editingFloorName"
                  (blur)="saveFloorName(floor)"
                  (keydown.enter)="saveFloorName(floor)"
                  (keydown.escape)="cancelFloorEdit()"
                  class="floor-name-input"
                  autofocus
                >
              } @else {
                {{ floor.name }}
              }
            </button>
          }
          <button class="floor-tab add-floor" (click)="addFloor()" [title]="'TABLES.ADD_FLOOR' | translate">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
            </svg>
          </button>
          @if (floors().length > 0 && selectedFloorId()) {
            <button class="floor-tab floor-action edit-action" (click)="editFloor()" [title]="'TABLES.RENAME_FLOOR' | translate">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
                <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
              </svg>
            </button>
            <button class="floor-tab floor-action danger" (click)="deleteCurrentFloor()" [title]="'TABLES.DELETE_FLOOR' | translate">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <polyline points="3,6 5,6 21,6"/>
                <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
              </svg>
            </button>
          }
          @if (pendingPlacementShape || pendingPlacementDecor) {
            <button
              class="floor-tab add-table-btn active-placement"
              (click)="pendingPlacementShape = null; pendingPlacementDecor = null"
              [title]="'TABLES.CANCEL' | translate">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M18 6L6 18M6 6l12 12"/>
              </svg>
              {{ 'TABLES.CANCEL' | translate }}
            </button>
          }
        </div>

        <!-- Main Canvas -->
        <div class="canvas-wrapper">
          <!-- Zoom Controls -->
            <div class="floor-legend" data-testid="floor-plan-legend" [attr.aria-label]="'TABLES.LEGEND_TITLE' | translate">
            <div class="floor-legend-title">{{ 'TABLES.LEGEND_TITLE' | translate }}</div>
            @for (leg of floorLegendItems; track leg.key) {
              <div class="floor-legend-row">
                <span class="floor-legend-swatch" [style.background]="leg.swatch"></span>
                <span class="floor-legend-label">{{ leg.labelKey | translate }}</span>
              </div>
            }
            <div class="floor-legend-title floor-legend-title--payment">{{ 'TABLES.LEGEND_PAYMENT_TITLE' | translate }}</div>
            @for (leg of floorPaymentLegendItems; track leg.key) {
              <div class="floor-legend-row">
                <span class="floor-legend-swatch floor-legend-swatch--chip" [style.background]="leg.swatch"></span>
                <span class="floor-legend-label">{{ leg.labelKey | translate }}</span>
              </div>
            }
          </div>
          <div class="zoom-controls" data-testid="tables-canvas-chrome">
            <button
              type="button"
              class="zoom-btn snap-toggle"
              [class.active]="snapEnabled()"
              (click)="toggleSnapEnabled()"
              [attr.aria-pressed]="snapEnabled()"
              [title]="'TABLES.SNAP_TOGGLE' | translate"
              data-testid="tables-canvas-snap-toggle"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="M3 3v6h6"/><path d="M21 3v6h-6"/><path d="M3 21v-6h6"/><path d="M21 21v-6h-6"/>
                <path d="M9 9h6v6H9z"/>
              </svg>
            </button>
            @if (snapEnabled()) {
              <label class="snap-grid-label" [attr.title]="'TABLES.SNAP_GRID_SIZE' | translate">
                <span class="sr-only">{{ 'TABLES.SNAP_GRID_SIZE' | translate }}</span>
                <select
                  class="snap-grid-select"
                  [ngModel]="snapGridSize()"
                  (ngModelChange)="setSnapGridSize($event)"
                  data-testid="tables-canvas-snap-grid"
                >
                  @for (size of snapGridSizes; track size) {
                    <option [ngValue]="size">{{ size }}px</option>
                  }
                </select>
              </label>
            }
            <button class="zoom-btn" (click)="zoomIn()" [title]="'TABLES.ZOOM_IN' | translate">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
                <line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/>
              </svg>
            </button>
            <span class="zoom-level">{{ Math.round(zoomLevel * 100) }}%</span>
            <button class="zoom-btn" (click)="zoomOut()" [title]="'TABLES.ZOOM_OUT' | translate">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
                <line x1="8" y1="11" x2="14" y2="11"/>
              </svg>
            </button>
            <button class="zoom-btn" (click)="resetZoom()" [title]="'TABLES.RESET_ZOOM' | translate">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
                <path d="M3 3v5h5"/>
              </svg>
            </button>
          </div>
          <div
            class="canvas-area"
            #canvasArea
            [class.snap-grid-active]="snapEnabled()"
            [style.background-size]="canvasGridBackgroundSize()"
            (mousedown)="onCanvasMouseDown($event)"
            (dragover)="onCanvasDragOver($event)"
            (drop)="onCanvasDrop($event)"
            (click)="onCanvasClick($event)"
            (wheel)="onCanvasWheel($event)"
          >
            @if (floors().length === 0) {
              <div class="empty-state">
                <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#666" stroke-width="1">
                  <rect x="3" y="3" width="18" height="18" rx="2"/>
                  <line x1="9" y1="3" x2="9" y2="21"/><line x1="15" y1="3" x2="15" y2="21"/>
                  <line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/>
                </svg>
                <h3>{{ 'TABLES.CREATE_FIRST_FLOOR' | translate }}</h3>
                <p>{{ 'TABLES.CREATE_FIRST_FLOOR_DESC' | translate }}</p>
                <button class="btn btn-primary" (click)="addFloor()">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                  </svg>
                  {{ 'TABLES.ADD_FLOOR' | translate }}
                </button>
              </div>
            } @else {
              <svg
                class="canvas-svg"
                #canvasSvg
                [attr.viewBox]="getViewBox()"
                preserveAspectRatio="xMidYMid meet"
                (touchstart)="onCanvasTouchStart($event)"
              >
                <!-- Professional SVG Definitions -->
                <defs>
                  <!-- Wood grain pattern for tables -->
                  <pattern id="woodGrain" patternUnits="userSpaceOnUse" width="60" height="60">
                    <rect width="60" height="60" fill="#d4c4a8"/>
                    <path d="M0 30 Q15 28 30 30 T60 30" stroke="#c9b896" stroke-width="1" fill="none" opacity="0.5"/>
                    <path d="M0 15 Q15 13 30 15 T60 15" stroke="#c9b896" stroke-width="1" fill="none" opacity="0.3"/>
                    <path d="M0 45 Q15 47 30 45 T60 45" stroke="#c9b896" stroke-width="1" fill="none" opacity="0.4"/>
                  </pattern>
                  
                  <!-- Occupied table pattern (green) -->
                  <pattern id="occupiedPattern" patternUnits="userSpaceOnUse" width="60" height="60">
                    <rect width="60" height="60" fill="#22c55e"/>
                    <path d="M0 30 Q15 28 30 30 T60 30" stroke="#16a34a" stroke-width="1" fill="none" opacity="0.3"/>
                  </pattern>
                  
                  <!-- Chair gradient (neutral gray, professional look) -->
                  <linearGradient id="chairGradient" x1="0%" y1="0%" x2="0%" y2="100%">
                    <stop offset="0%" style="stop-color:#e8e8e8"/>
                    <stop offset="100%" style="stop-color:#c0c0c0"/>
                  </linearGradient>
                  
                  <!-- Chair shadow -->
                  <filter id="chairShadow" x="-50%" y="-50%" width="200%" height="200%">
                    <feDropShadow dx="1" dy="1" stdDeviation="1" flood-opacity="0.2"/>
                  </filter>
                  
                  <!-- Table shadow - softer and more professional -->
                  <filter id="tableShadow" x="-20%" y="-20%" width="140%" height="140%">
                    <feDropShadow dx="2" dy="4" stdDeviation="4" flood-opacity="0.15"/>
                  </filter>
                  
                  <!-- Selected glow -->
                  <filter id="selectedGlow" x="-30%" y="-30%" width="160%" height="160%">
                    <feDropShadow dx="0" dy="0" stdDeviation="6" flood-color="#22c55e" flood-opacity="0.6"/>
                  </filter>
                </defs>

                <!-- Joined groups: hull + link lines (behind table shapes) -->
                @for (overlay of joinedGroupOverlays(); track overlay.groupId) {
                  <g class="joined-group-overlay" pointer-events="none">
                    <title>{{ 'TABLES.GROUP_MEMBERS' | translate }}: {{ overlay.label }}</title>
                    <rect
                      [attr.x]="overlay.x"
                      [attr.y]="overlay.y"
                      [attr.width]="overlay.width"
                      [attr.height]="overlay.height"
                      rx="10"
                      fill="rgba(168, 85, 247, 0.08)"
                      stroke="#a855f7"
                      stroke-width="2"
                      stroke-dasharray="7 5"
                    />
                    @for (link of overlay.links; track $index) {
                      <line
                        [attr.x1]="link.x1"
                        [attr.y1]="link.y1"
                        [attr.x2]="link.x2"
                        [attr.y2]="link.y2"
                        stroke="#a855f7"
                        stroke-width="3"
                        stroke-linecap="round"
                        opacity="0.75"
                      />
                    }
                  </g>
                }

                <!-- Soft-snap guides while dragging (#534) -->
                @if (snapGuides().length > 0) {
                  <g class="snap-guides" pointer-events="none" data-testid="tables-canvas-snap-guides">
                    @for (guide of snapGuides(); track $index) {
                      @if (guide.orientation === 'vertical') {
                        <line
                          [attr.x1]="guide.position"
                          y1="0"
                          [attr.x2]="guide.position"
                          [attr.y2]="canvasHeight"
                          class="snap-guide-line"
                          [class.snap-guide-align]="guide.kind === 'align'"
                        />
                      } @else {
                        <line
                          x1="0"
                          [attr.y1]="guide.position"
                          [attr.x2]="canvasWidth"
                          [attr.y2]="guide.position"
                          class="snap-guide-line"
                          [class.snap-guide-align]="guide.kind === 'align'"
                        />
                      }
                    }
                  </g>
                }

                <!-- Floor decorations (walls/plants) — behind tables; visual only (#524) -->
                @for (decor of decorationsOnCurrentFloor(); track decor.id) {
                  <g
                    class="floor-decor"
                    [class.selected]="selectedDecoration()?.id === decor.id"
                    [class.dragging]="isDraggingDecoration && draggedDecoration?.id === decor.id"
                    [attr.transform]="decorationGroupTransform(decor)"
                    [attr.data-testid]="'floor-decor-' + decor.kind + '-' + decor.id"
                    (mousedown)="onDecorationMouseDown($event, decor)"
                    (touchstart)="onDecorationTouchStart($event, decor)"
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
                        opacity="0.92"
                      />
                    } @else {
                      <circle [attr.r]="plantOuterRadius(decor)" fill="#166534" opacity="0.35" />
                      <circle [attr.r]="plantMidRadius(decor)" fill="#22c55e" opacity="0.85" />
                      <circle [attr.r]="plantInnerRadius(decor)" fill="#14532d" opacity="0.9" />
                    }
                    @if (selectedDecoration()?.id === decor.id) {
                      <rect
                        [attr.x]="-decor.width / 2 - 4"
                        [attr.y]="-decor.height / 2 - 4"
                        [attr.width]="decor.width + 8"
                        [attr.height]="decor.height + 8"
                        fill="none"
                        stroke="#22c55e"
                        stroke-width="2"
                        stroke-dasharray="5 4"
                        rx="4"
                        pointer-events="none"
                      />
                    }
                  </g>
                }

                <!-- Tables (compact name + capacity; tablet floor — no per-chair icons) -->
                @for (table of tablesOnCurrentFloor(); track table.id) {
                  <g
                    class="table-group"
                    [class.selected]="isTableVisualSelected(table)"
                    [class.join-picked]="isTableJoinPicked(table)"
                    [class.join-proximity-hint]="joinProximityTargetId() === table.id"
                    [class.joined]="!!table.table_group_id"
                    [class.layout-overlap]="isTableInLayoutOverlap(table)"
                    [class.dragging]="isDragging && draggedTable?.id === table.id"
                    [attr.transform]="tableGroupTransform(table)"
                    (mousedown)="onTableMouseDown($event, table)"
                    (dblclick)="onTableDoubleClick($event, table)"
                    (touchstart)="onTableTouchStart($event, table)"
                  >
                    <!-- Table shape with shadow -->
                    <g [attr.filter]="isTableVisualSelected(table) ? 'url(#selectedGlow)' : 'url(#tableShadow)'">
                      @if (table.shape === 'circle') {
                        <ellipse
                          cx="0" cy="0"
                          [attr.rx]="(table.width || 80) / 2"
                          [attr.ry]="(table.height || 80) / 2"
                          [attr.fill]="tableSurfaceFill(table)"
                          [attr.stroke]="tableSurfaceStroke(table)"
                          [attr.stroke-width]="tableSurfaceStrokeWidth(table)"
                        />
                      } @else if (table.shape === 'oval') {
                        <ellipse
                          cx="0" cy="0"
                          [attr.rx]="(table.width || 120) / 2"
                          [attr.ry]="(table.height || 70) / 2"
                          [attr.fill]="tableSurfaceFill(table)"
                          [attr.stroke]="tableSurfaceStroke(table)"
                          [attr.stroke-width]="tableSurfaceStrokeWidth(table)"
                        />
                      } @else if (table.shape === 'booth') {
                        <rect
                          [attr.x]="-((table.width || 100) / 2)"
                          [attr.y]="-((table.height || 80) / 2)"
                          [attr.width]="table.width || 100"
                          [attr.height]="table.height || 80"
                          rx="4"
                          [attr.fill]="tableSurfaceFill(table)"
                          [attr.stroke]="tableSurfaceStroke(table)"
                          [attr.stroke-width]="tableSurfaceStrokeWidth(table)"
                        />
                        <line
                          [attr.x1]="-((table.width || 100) / 2) + 5"
                          [attr.y1]="-((table.height || 80) / 2) + 8"
                          [attr.x2]="((table.width || 100) / 2) - 5"
                          [attr.y2]="-((table.height || 80) / 2) + 8"
                          [attr.stroke]="tableSurfaceStroke(table)"
                          stroke-width="1"
                          opacity="0.45"
                        />
                        <line
                          [attr.x1]="-((table.width || 100) / 2) + 5"
                          [attr.y1]="((table.height || 80) / 2) - 8"
                          [attr.x2]="((table.width || 100) / 2) - 5"
                          [attr.y2]="((table.height || 80) / 2) - 8"
                          [attr.stroke]="tableSurfaceStroke(table)"
                          stroke-width="1"
                          opacity="0.45"
                        />
                      } @else if (table.shape === 'bar') {
                        <rect
                          [attr.x]="-((table.width || 160) / 2)"
                          [attr.y]="-((table.height || 40) / 2)"
                          [attr.width]="table.width || 160"
                          [attr.height]="table.height || 40"
                          rx="4"
                          [attr.fill]="tableSurfaceFill(table)"
                          [attr.stroke]="tableSurfaceStroke(table)"
                          [attr.stroke-width]="tableSurfaceStrokeWidth(table)"
                        />
                        <line
                          [attr.x1]="-((table.width || 160) / 2) + 4"
                          [attr.y1]="-((table.height || 40) / 2) + 4"
                          [attr.x2]="((table.width || 160) / 2) - 4"
                          [attr.y2]="-((table.height || 40) / 2) + 4"
                          [attr.stroke]="tableSurfaceStroke(table)"
                          stroke-width="2"
                          stroke-linecap="round"
                          opacity="0.5"
                        />
                      } @else {
                        <rect
                          [attr.x]="-((table.width || 100) / 2)"
                          [attr.y]="-((table.height || 70) / 2)"
                          [attr.width]="table.width || 100"
                          [attr.height]="table.height || 70"
                          rx="4"
                          [attr.fill]="tableSurfaceFill(table)"
                          [attr.stroke]="tableSurfaceStroke(table)"
                          [attr.stroke-width]="tableSurfaceStrokeWidth(table)"
                        />
                      }
                    </g>
                    <text
                      class="table-caption"
                      text-anchor="middle"
                      [attr.fill]="tableCaptionFill(table)"
                      font-weight="600"
                      font-size="11"
                    >
                      <tspan x="0" dy="-0.2em">{{ tableCaptionName(table) }}</tspan>
                      <tspan x="0" dy="1.15em" font-size="10" font-weight="500" opacity="0.92">— {{ tableSeatLabel(table) }}</tspan>
                    </text>
                    @if (showPaymentChip(table)) {
                      <g
                        [attr.transform]="tablePaymentChipTransform(table)"
                        pointer-events="none"
                        class="table-payment-chip"
                      >
                        <title>{{ paymentChipLabelKey(table) | translate }}</title>
                        <rect
                          [attr.x]="paymentChipRectX(table)"
                          [attr.y]="paymentChipRectY(table)"
                          [attr.width]="paymentChipWidth(table)"
                          [attr.height]="paymentChipHeight(table)"
                          rx="3"
                          [attr.fill]="paymentChipFill(table)"
                          stroke="rgba(0,0,0,0.2)"
                          stroke-width="1"
                        />
                        <text
                          text-anchor="middle"
                          dominant-baseline="central"
                          fill="#fafafa"
                          [attr.font-size]="paymentChipFontSize(table)"
                          font-weight="600"
                        >
                          {{ paymentChipLabelKey(table) | translate }}
                        </text>
                      </g>
                    }
                    @if (getWaiterInitials(table)) {
                      <g [attr.transform]="'translate(' + ((table.width || 100) / 2 - 10) + ',' + (-((table.height || 70) / 2) - 4) + ')'">
                        <circle r="10" [attr.fill]="getWaiterColor(table)" opacity="0.9"/>
                        <text text-anchor="middle" dominant-baseline="middle" fill="white" font-size="9" font-weight="600">
                          {{ getWaiterInitials(table) }}
                        </text>
                      </g>
                    }
                    @if (groupSiblingHasActivity(table)) {
                      <g [attr.transform]="'translate(' + (-((table.width || 100) / 2) + 10) + ',' + (-((table.height || 70) / 2) + 12) + ')'">
                        <title>{{ 'TABLES.GROUP_SIBLING_FLOOR_DOT' | translate }}</title>
                        <circle r="5" fill="#f59e0b" opacity="0.95"/>
                      </g>
                    }
                  </g>
                }

                <!-- Drop preview ghost (while dragging from palette) -->
                @if (dragPreview(); as preview) {
                  <g
                    [attr.transform]="'translate(' + preview.x + ',' + preview.y + ')'"
                    opacity="0.45"
                    style="pointer-events: none;"
                  >
                    @if (preview.shape.shape === 'circle') {
                      <ellipse cx="0" cy="0"
                        [attr.rx]="preview.shape.width / 2"
                        [attr.ry]="preview.shape.height / 2"
                        fill="url(#woodGrain)" stroke="#8b7355" stroke-width="2"/>
                    } @else if (preview.shape.shape === 'oval') {
                      <ellipse cx="0" cy="0"
                        [attr.rx]="preview.shape.width / 2"
                        [attr.ry]="preview.shape.height / 2"
                        fill="url(#woodGrain)" stroke="#8b7355" stroke-width="2"/>
                    } @else if (preview.shape.shape === 'bar') {
                      <rect
                        [attr.x]="-(preview.shape.width / 2)"
                        [attr.y]="-(preview.shape.height / 2)"
                        [attr.width]="preview.shape.width"
                        [attr.height]="preview.shape.height"
                        rx="4" fill="#5c4033" stroke="#3d2817" stroke-width="2"/>
                    } @else {
                      <rect
                        [attr.x]="-(preview.shape.width / 2)"
                        [attr.y]="-(preview.shape.height / 2)"
                        [attr.width]="preview.shape.width"
                        [attr.height]="preview.shape.height"
                        rx="4" fill="url(#woodGrain)" stroke="#8b7355" stroke-width="2"/>
                    }
                  </g>
                }
              </svg>
            }
          </div>

          <!-- Properties Panel (shown when table selected) - Bottom sheet on mobile -->
          @if (selectedDecoration(); as selDecor) {
            <div class="properties-panel-backdrop" (click)="selectedDecoration.set(null)"></div>
            <div class="properties-panel expanded" data-testid="floor-decor-panel">
              <div class="panel-header">
                <div class="panel-title">
                  <h3>{{ (selDecor.kind === 'wall' ? 'TABLES.DECOR_WALL' : 'TABLES.DECOR_PLANT') | translate }}</h3>
                  <span class="status-badge">{{ 'TABLES.DECOR_VISUAL_ONLY' | translate }}</span>
                </div>
                <button class="close-btn" type="button" (click)="selectedDecoration.set(null)" [attr.aria-label]="'COMMON.CLOSE' | translate">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg>
                </button>
              </div>
              <div class="panel-body">
                <p class="waiter-inherited-panel">{{ 'TABLES.DECOR_HINT' | translate }}</p>
                <div class="form-group" style="margin-top:0.75rem;">
                  <label>{{ 'TABLES.DECOR_WIDTH' | translate }}</label>
                  <input
                    type="number"
                    min="8"
                    max="800"
                    [ngModel]="selDecor.width"
                    (ngModelChange)="updateSelectedDecorationSize($event, selDecor.height)"
                    data-testid="floor-decor-width"
                  />
                </div>
                <div class="form-group">
                  <label>{{ 'TABLES.DECOR_HEIGHT' | translate }}</label>
                  <input
                    type="number"
                    min="8"
                    max="800"
                    [ngModel]="selDecor.height"
                    (ngModelChange)="updateSelectedDecorationSize(selDecor.width, $event)"
                    data-testid="floor-decor-height"
                  />
                </div>
                <div class="panel-actions" style="display:flex;flex-wrap:wrap;gap:0.5rem;margin-top:0.75rem;">
                  <button type="button" class="btn btn-ghost btn-sm" (click)="rotateSelectedDecoration()" data-testid="floor-decor-rotate">
                    {{ 'TABLES.DECOR_ROTATE' | translate }}
                  </button>
                  <button type="button" class="btn btn-danger btn-sm" (click)="deleteSelectedDecoration()" data-testid="floor-decor-delete">
                    {{ 'COMMON.DELETE' | translate }}
                  </button>
                </div>
              </div>
            </div>
          } @else if (selectedTable()) {
            <div class="properties-panel-backdrop" (click)="selectedTable.set(null); joinSelectionIds.set([])"></div>
            <div class="properties-panel" [class.expanded]="propertiesPanelExpanded">
              <!-- Drag handle for mobile -->
              <div class="panel-drag-handle" (click)="propertiesPanelExpanded = !propertiesPanelExpanded">
                <span class="drag-indicator"></span>
              </div>
              <div class="panel-header">
                  <div class="panel-title-row">
                  <h3>{{ selectedTableName }}</h3>
                  <div class="panel-badges">
                    <div
                      class="status-badge"
                      [class.op-available]="operationalKey(selectedTable()!) === 'available'"
                      [class.op-reserved]="operationalKey(selectedTable()!) === 'reserved'"
                      [class.op-occupied]="operationalKey(selectedTable()!) === 'occupied'"
                      [class.op-open-order]="operationalKey(selectedTable()!) === 'open_order'"
                      [class.op-ready-serve]="operationalKey(selectedTable()!) === 'ready_to_serve'"
                    >
                      {{ operationalStatusLabelKey(selectedTable()!) | translate }}
                    </div>
                    @if (paymentStatusKey(selectedTable()!) !== 'none') {
                      <div
                        class="status-badge"
                        [class.op-payment-pending]="paymentStatusKey(selectedTable()!) === 'pending'"
                        [class.op-paid]="paymentStatusKey(selectedTable()!) === 'paid'"
                      >
                        {{ paymentStatusLabelKey(selectedTable()!) | translate }}
                      </div>
                    }
                  </div>
                </div>
                <button class="close-btn" (click)="selectedTable.set(null); joinSelectionIds.set([])">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M18 6L6 18M6 6l12 12"/>
                  </svg>
                </button>
              </div>
              <div class="panel-body">
                @if (selectedActiveSessionMeta(); as meta) {
                  <p class="panel-active-session" data-testid="table-active-duration">
                    {{ 'TABLES.ACTIVE_SESSION_META' | translate: meta }}
                  </p>
                }
                @if (selectedTable()?.table_group_id) {
                  <p class="panel-group-line">{{ 'TABLES.GROUP_MEMBERS' | translate }}: {{ groupLineForSelected() }}</p>
                  <button
                    type="button"
                    class="btn btn-secondary panel-order-btn"
                    (click)="unjoinSelectedGroup()"
                    [disabled]="unjoinInFlight()"
                    data-testid="tables-unjoin-panel-btn"
                  >
                    {{ 'TABLES.UNJOIN_TABLES' | translate }}
                  </button>
                }
                <div class="form-row">
                  <div class="form-group">
                    <label>{{ 'TABLES.NAME' | translate }}</label>
                    <input
                      type="text"
                      [(ngModel)]="selectedTableName"
                      (ngModelChange)="onSelectedTableNameInput($event)"
                      (blur)="updateSelectedTable()"
                    >
                  </div>
                  <div class="form-group">
                    <label>{{ 'TABLES.SEATS' | translate }}</label>
                    <input type="number" min="1" max="20" [(ngModel)]="selectedTableSeats" (blur)="updateSelectedTable()">
                  </div>
                </div>
                <div class="form-group">
                    <label>{{ 'TABLES.ASSIGNED_WAITER' | translate }}</label>
                  @if (canManageTableAssignments()) {
                    <select class="panel-select" (change)="onCanvasWaiterAssign($event)">
                      <option value="" [selected]="!selectedTable()?.assigned_waiter_id">{{ 'TABLES.UNASSIGNED' | translate }}</option>
                      @for (w of waiters(); track w.id) {
                        <option [value]="w.id" [selected]="selectedTable()?.assigned_waiter_id === w.id">{{ w.full_name || w.email }}</option>
                      }
                    </select>
                    @if (!selectedTable()?.assigned_waiter_id && selectedTable()?.effective_waiter_name) {
                      <div class="waiter-inherited-panel">{{ 'TABLES.SECTION_DEFAULT' | translate }}: {{ selectedTable()?.effective_waiter_name }}</div>
                    }
                  } @else {
                    <div class="panel-waiter-readonly">
                      @if (selectedTable()?.assigned_waiter_id) {
                        {{ selectedTable()?.assigned_waiter_name || selectedTable()?.effective_waiter_name || '—' }}
                      } @else if (selectedTable()?.effective_waiter_name) {
                        {{ 'TABLES.SECTION_DEFAULT' | translate }}: {{ selectedTable()?.effective_waiter_name }}
                      } @else {
                        {{ 'TABLES.UNASSIGNED' | translate }}
                      }
                    </div>
                  }
                </div>
                @if (canOpenStaffOrders() && selectedTable()?.id != null) {
                  <div class="panel-order-link">
                    @if (panelStaffOrderTarget(); as orderTarget) {
                      <a
                        class="btn btn-primary panel-order-btn"
                        routerLink="/staff/orders"
                        [queryParams]="{ focusOrder: orderTarget.orderId, table: selectedTable()!.id }"
                        data-testid="canvas-open-order-btn">
                        {{ 'TABLES.OPEN_STAFF_ORDER' | translate }}
                      </a>
                    } @else {
                      <a
                        class="btn btn-primary panel-order-btn"
                        routerLink="/staff/orders"
                        [queryParams]="{ focusTableId: selectedTable()!.id, table: selectedTable()!.id }"
                        data-testid="canvas-table-orders-btn">
                        {{ 'TABLES.VIEW_TABLE_ORDERS' | translate }}
                      </a>
                    }
                  </div>
                }
                <button class="delete-btn" (click)="deleteSelectedTable()">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polyline points="3,6 5,6 21,6"/>
                    <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
                  </svg>
                  {{ 'TABLES.DELETE' | translate }}
                </button>
              </div>
            </div>
          }

          <!-- Shape Palette (shown when no table/décor selected) -->
          @if (!selectedTable() && !selectedDecoration() && floors().length > 0 && selectedFloorId()) {
            <div class="shape-palette" #shapePalette>
              <div class="palette-header">
                <h3>{{ 'TABLES.ADD_TABLE' | translate }}</h3>
                <span class="palette-hint">{{ 'TABLES.DRAG_HINT' | translate }}</span>
              </div>
              <div class="palette-shapes">
                @for (shape of tableShapes; track shape.id) {
                  <div
                    class="palette-shape"
                    [class.active-placement]="pendingPlacementShape?.id === shape.id"
                    draggable="true"
                    (dragstart)="onShapeDragStart($event, shape)"
                    (dragend)="onShapeDragEnd()"
                    (touchstart)="onShapeTouchStart($event, shape)"
                    (click)="onShapeTap(shape)"
                  >
                    <div class="shape-preview">
                      @if (shape.shape === 'rectangle') {
                        <div class="preview-rect"></div>
                      } @else if (shape.shape === 'circle') {
                        <div class="preview-circle"></div>
                      } @else if (shape.shape === 'oval') {
                        <div class="preview-oval"></div>
                      } @else if (shape.shape === 'booth') {
                        <div class="preview-booth"></div>
                      } @else if (shape.shape === 'bar') {
                        <div class="preview-bar"></div>
                      }
                    </div>
                    <div class="palette-shape-labels">
                      <span class="palette-shape-name">{{ shape.nameKey | translate }}</span>
                      <small class="palette-shape-seats">{{ shape.seats }} {{ 'TABLES.SEATS' | translate | lowercase }}</small>
                    </div>
                  </div>
                }
              </div>
              <div class="palette-header" style="margin-top:0.75rem;">
                <h3>{{ 'TABLES.ADD_DECOR' | translate }}</h3>
                <span class="palette-hint">{{ 'TABLES.DECOR_DRAG_HINT' | translate }}</span>
              </div>
              <div class="palette-shapes" data-testid="floor-decor-palette">
                @for (decor of decorPalette; track decor.id) {
                  <div
                    class="palette-shape"
                    [class.active-placement]="pendingPlacementDecor?.id === decor.id"
                    draggable="true"
                    (dragstart)="onDecorDragStart($event, decor)"
                    (dragend)="onDecorDragEnd()"
                    (touchstart)="onDecorTouchStart($event, decor)"
                    (click)="onDecorTap(decor)"
                    [attr.data-testid]="'floor-decor-palette-' + decor.kind"
                  >
                    <div class="shape-preview">
                      @if (decor.kind === 'wall') {
                        <div class="preview-bar" style="height:8px;background:#6b7280;"></div>
                      } @else {
                        <div class="preview-circle" style="background:#22c55e;border-color:#166534;"></div>
                      }
                    </div>
                    <div class="palette-shape-labels">
                      <span class="palette-shape-name">{{ decor.nameKey | translate }}</span>
                      <small class="palette-shape-seats">{{ 'TABLES.DECOR_VISUAL_ONLY' | translate }}</small>
                    </div>
                  </div>
                }
              </div>
            </div>
          }
        </div>

        <!-- Confirmation Modal -->
        @if (confirmationModal().show) {
          <app-confirmation-modal
            [title]="confirmationModal().title"
            [message]="confirmationModal().message"
            [messageParams]="confirmationModal().messageParams ?? {}"
            [confirmText]="confirmationModal().confirmText"
            [cancelText]="confirmationModal().cancelText"
            [confirmBtnClass]="confirmationModal().confirmBtnClass"
            (confirm)="onConfirmationConfirm()"
            (cancel)="onConfirmationCancel()"
          ></app-confirmation-modal>
        }

        <!-- Reassign orders/reservations to another table before delete -->
        @if (reassignTableModal()) {
          <div class="modal-overlay">
            <div class="modal-content reassign-modal" (click)="$event.stopPropagation()" appFocusFirstInput>
              <div class="modal-header">
                <h3>{{ 'TABLES.REASSIGN_AND_DELETE_TITLE' | translate }}</h3>
                <button type="button" class="close-btn" (click)="cancelReassign()" aria-label="Close">
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg>
                </button>
              </div>
              <div class="modal-body">
                <p class="reassign-message">{{ 'TABLES.REASSIGN_AND_DELETE_MESSAGE' | translate }}</p>
                <label class="reassign-label">{{ 'TABLES.REASSIGN_TO_TABLE' | translate }}</label>
                <select class="reassign-select" [ngModel]="reassignTargetTableId()" (ngModelChange)="reassignTargetTableId.set($event)">
                  @for (t of otherTablesForReassign(); track t.id) {
                    <option [ngValue]="t.id">{{ t.name }}</option>
                  }
                </select>
              </div>
              <div class="modal-footer">
                <button type="button" class="btn btn-ghost" (click)="cancelReassign()">{{ 'COMMON.CANCEL' | translate }}</button>
                <button type="button" class="btn btn-primary" (click)="doReassignAndDelete()" [disabled]="!reassignTargetTableId()">
                  {{ 'TABLES.REASSIGN_AND_DELETE' | translate }}
                </button>
              </div>
            </div>
          </div>
        }
      </div>
    </app-sidebar>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [`
    /* Fixed-height strip: overlap banner overlays in-place so it never reflows the canvas. */
    .canvas-status-hints {
      position: relative;
      height: 1.5rem;
      margin: 0 0 0 12px;
      flex-shrink: 0;
      box-sizing: border-box;
    }
    .join-hint {
      font-size: 12px;
      margin: 0;
      line-height: 1.5rem;
      opacity: 0.75;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .join-hint--pick {
      opacity: 1;
      color: var(--color-primary, #4f46e5);
      font-weight: 600;
    }
    .join-pick-count {
      align-self: center;
      font-size: 0.8125rem;
      font-weight: 600;
      color: var(--text-muted, #64748b);
      padding: 0 4px;
    }
    .btn.active[data-testid='tables-join-pick-mode'],
    button.btn.active[aria-pressed='true'] {
      outline: 2px solid var(--color-primary, #4f46e5);
      outline-offset: 1px;
    }
    .overlap-layout-hint {
      position: absolute;
      left: 0;
      right: 12px;
      top: 0;
      z-index: 5;
      font-size: 12px;
      margin: 0;
      padding: 4px 10px;
      line-height: 1.25;
      border-radius: var(--radius-sm);
      background: rgba(234, 179, 8, 0.95);
      border: 1px solid rgba(234, 179, 8, 0.45);
      color: #713f12;
      box-shadow: var(--shadow-sm);
    }
    .table-group.layout-overlap :is(ellipse, rect) {
      stroke: #eab308 !important;
      stroke-width: 3px;
    }
    .panel-group-line {
      font-size: 13px;
      margin: 0 0 12px;
      color: var(--text-muted, #64748b);
    }
    .panel-active-session {
      font-size: 0.8125rem;
      margin: 0 0 12px;
      color: var(--text-muted, #64748b);
    }
    .canvas-container {
      display: flex;
      flex-direction: column;
      height: calc(100vh - 2rem);
      gap: var(--space-3);
    }

    /* Tablet floor plan: dark canvas + high-contrast status colors */
    .canvas-container.tables-canvas--tablet {
      --tables-canvas-bg: #101318;
      --tables-canvas-grid: rgba(255, 255, 255, 0.06);
    }
    /* Header + floor tabs: keep theme light/neutral; dark styling only on .canvas-area below */
    .canvas-container.tables-canvas--tablet .canvas-area {
      background:
        linear-gradient(var(--tables-canvas-grid) 1px, transparent 1px),
        linear-gradient(90deg, var(--tables-canvas-grid) 1px, transparent 1px),
        var(--tables-canvas-bg);
    }
    .canvas-container.tables-canvas--tablet .empty-state {
      background: var(--tables-canvas-bg);
    }

    .floor-legend {
      position: absolute;
      top: var(--space-3);
      left: var(--space-3);
      z-index: 15;
      background: rgba(16, 19, 24, 0.94);
      border: 1px solid #2d3540;
      border-radius: var(--radius-md);
      padding: var(--space-2) var(--space-3);
      max-width: min(240px, 46vw);
      font-size: 0.75rem;
      color: #e5e7eb;
      box-shadow: var(--shadow-md);
      pointer-events: none;
    }
    .floor-legend-title {
      font-weight: 600;
      margin-bottom: 6px;
      font-size: 0.6875rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: #9ca3af;
    }
    .floor-legend-row {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 3px 0;
    }
    .floor-legend-swatch {
      width: 14px;
      height: 14px;
      border-radius: 3px;
      flex-shrink: 0;
      border: 1px solid rgba(255, 255, 255, 0.12);
    }
    .floor-legend-label {
      line-height: 1.25;
    }
    .floor-legend-title--payment {
      margin-top: 8px;
      margin-bottom: 4px;
      font-size: 0.625rem;
    }
    .floor-legend-swatch--chip {
      border-radius: 4px;
      height: 10px;
    }

    .panel-badges {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }

    .status-badge.op-available {
      background: rgba(75, 85, 99, 0.35);
      color: #e5e7eb;
    }
    .status-badge.op-reserved {
      background: rgba(217, 119, 6, 0.25);
      color: #fcd34d;
    }
    .status-badge.op-occupied {
      background: rgba(5, 150, 105, 0.25);
      color: #6ee7b7;
    }
    .status-badge.op-open-order {
      background: rgba(37, 99, 235, 0.28);
      color: #bfdbfe;
    }
    .status-badge.op-ready-serve {
      background: rgba(124, 58, 237, 0.28);
      color: #ddd6fe;
    }
    .status-badge.op-payment-pending {
      background: rgba(234, 88, 12, 0.28);
      color: #fed7aa;
    }
    .status-badge.op-paid {
      background: rgba(5, 150, 105, 0.28);
      color: #6ee7b7;
    }

    .table-caption {
      pointer-events: none;
    }

    /* Title/actions projected into app-staff-pos-page-header (#526). */
    .header-left {
      display: flex;
      align-items: center;
      gap: var(--space-4);
    }

    .header-left h1 {
      font-size: 1.5rem;
      font-weight: 600;
      color: var(--color-text);
      margin: 0;
    }

    .view-toggle { display: flex; gap: 2px; }
    .view-toggle .btn { display: inline-flex; align-items: center; gap: 6px; text-decoration: none; }
    .header-left .btn.active { background: var(--color-bg); color: var(--color-text); font-weight: 500; cursor: default; }

    .header-actions {
      display: flex;
      align-items: center;
      gap: var(--space-3);
    }

    .header-actions .btn-secondary.active {
      border-color: color-mix(in srgb, var(--color-primary, #6366f1) 55%, transparent);
      background: color-mix(in srgb, var(--color-primary, #6366f1) 14%, transparent);
    }

    .error-banner {
      background: rgba(220, 38, 38, 0.1);
      color: var(--color-error);
      padding: var(--space-3) var(--space-4);
      border-radius: var(--radius-md);
      margin-bottom: var(--space-3);
      border: 1px solid rgba(220, 38, 38, 0.15);
    }

    .btn {
      display: inline-flex;
      align-items: center;
      gap: var(--space-2);
      padding: var(--space-3) var(--space-4);
      border: none;
      border-radius: var(--radius-md);
      font-size: 0.875rem;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.15s ease;
      text-decoration: none;
    }
    .btn-primary { background: var(--color-primary); color: white; }
    .btn-primary:hover:not(:disabled) { background: var(--color-primary-hover); }
    .btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }

    .modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.4); display: flex; align-items: center; justify-content: center; z-index: 1000; }
    .modal-content.reassign-modal { background: var(--color-surface); border-radius: var(--radius-lg); max-width: 400px; width: 90%; box-shadow: var(--shadow-xl); overflow: hidden; }
    .reassign-modal .modal-header { display: flex; justify-content: space-between; align-items: center; padding: var(--space-4); border-bottom: 1px solid var(--color-border); }
    .reassign-modal .modal-header h3 { margin: 0; font-size: 1.125rem; font-weight: 600; }
    .reassign-modal .close-btn { background: none; border: none; color: var(--color-text-muted); cursor: pointer; padding: var(--space-1); border-radius: var(--radius-sm); }
    .reassign-modal .close-btn:hover { color: var(--color-text); background: var(--color-bg); }
    .reassign-modal .modal-body { padding: var(--space-4); }
    .reassign-modal .reassign-message { margin: 0 0 var(--space-4); color: var(--color-text-muted); font-size: 0.9375rem; }
    .reassign-modal .reassign-label { display: block; font-size: 0.875rem; font-weight: 500; margin-bottom: var(--space-2); }
    .reassign-modal .reassign-select { width: 100%; padding: var(--space-2) var(--space-3); border: 1px solid var(--color-border); border-radius: var(--radius-md); font-size: 0.9375rem; background: var(--color-surface); color: var(--color-text); }
    .reassign-modal .modal-footer { display: flex; justify-content: flex-end; gap: var(--space-2); padding: var(--space-4); border-top: 1px solid var(--color-border); }
    .btn-secondary { background: var(--color-bg); color: var(--color-text); border: 1px solid var(--color-border); }
    .btn-secondary:hover:not(:disabled) { background: var(--color-border); }
    .btn-ghost { background: transparent; color: var(--color-text-muted); }
    .btn-ghost:hover { background: var(--color-bg); color: var(--color-text); }
    .btn-sm { padding: var(--space-2) var(--space-3); font-size: 0.8125rem; }

    /* Floor Tabs - matches app style */
    .floor-tabs {
      display: flex;
      gap: var(--space-1);
      padding: var(--space-2);
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-lg);
      overflow-x: auto;
      margin-bottom: var(--space-4);
    }

    .floor-tab {
      padding: var(--space-2) var(--space-4);
      min-height: 44px;
      min-width: 44px;
      border: none;
      background: transparent;
      color: var(--color-text-muted);
      border-radius: var(--radius-md);
      cursor: pointer;
      font-size: 0.875rem;
      font-weight: 500;
      transition: all 0.15s ease;
      white-space: nowrap;
      position: relative;
    }
    .floor-tab:hover { background: var(--color-bg); color: var(--color-text); }
    .floor-tab.active {
      background: var(--color-primary);
      color: white;
    }
    .floor-tab.active.editing {
      background: transparent;
      color: var(--color-text);
      border: 1px solid var(--color-primary);
    }
    .floor-tab.add-floor {
      padding: var(--space-2);
      color: var(--color-text-muted);
    }
    .floor-tab.floor-action {
      padding: var(--space-2);
    }
    .floor-tab.floor-action.edit-action {
      /* Position right next to the add-floor button (no margin-left: auto) */
    }
    .floor-tab.floor-action.danger {
      margin-left: auto;
    }
    .floor-tab.floor-action.danger:hover {
      background: rgba(220, 38, 38, 0.1);
      color: var(--color-error);
    }
    .floor-tab.add-table-btn {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      background: var(--color-primary);
      color: white;
    }
    .floor-tab.add-table-btn:hover {
      background: var(--color-primary-hover);
    }

    .floor-name-input {
      width: auto;
      min-width: 60px;
      max-width: 150px;
      padding: var(--space-1) var(--space-2);
      border: none;
      border-bottom: 1px solid var(--color-primary);
      border-radius: 0;
      font-size: 0.875rem;
      font-weight: 500;
      background: transparent;
      color: var(--color-text);
      outline: none;
    }
    .floor-name-input:focus {
      border-bottom-width: 2px;
    }

    /* Canvas Area */
    .canvas-wrapper {
      flex: 1;
      display: flex;
      position: relative;
      min-height: 0;
    }

    .canvas-area {
      flex: 1;
      background:
        linear-gradient(rgba(0,0,0,0.06) 1px, transparent 1px),
        linear-gradient(90deg, rgba(0,0,0,0.06) 1px, transparent 1px),
        var(--color-bg);
      background-size: 48px 48px, 48px 48px, auto;
      overflow: hidden;
      position: relative;
      touch-action: none; /* Prevent browser handling of touch gestures */
      cursor: grab;
    }
    .canvas-area:active {
      cursor: grabbing;
    }

    /* Zoom Controls — top-right on mobile (palette is bottom strip); bottom-left on desktop (palette is top-right) */
    .zoom-controls {
      position: absolute;
      top: var(--space-3);
      right: var(--space-4);
      bottom: auto;
      left: auto;
      display: flex;
      align-items: center;
      gap: var(--space-2);
      background: var(--color-surface);
      padding: var(--space-2);
      border-radius: var(--radius-md);
      border: 1px solid var(--color-border);
      box-shadow: var(--shadow-md);
      z-index: 50;
    }

    .zoom-btn {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 44px;
      height: 44px;
      border: none;
      background: transparent;
      color: var(--color-text-muted);
      border-radius: var(--radius-sm);
      cursor: pointer;
      transition: all 0.15s;
    }
    .zoom-btn:hover {
      background: var(--color-bg);
      color: var(--color-text);
    }
    .zoom-btn:active {
      transform: scale(0.95);
    }

    .zoom-level {
      min-width: 50px;
      text-align: center;
      font-size: 0.8125rem;
      font-weight: 500;
      color: var(--color-text-muted);
    }

    .zoom-btn.snap-toggle.active {
      background: var(--color-bg);
      color: var(--color-primary, #16a34a);
    }
    .snap-grid-label {
      display: flex;
      align-items: center;
      margin: 0;
    }
    .snap-grid-select {
      height: 36px;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-sm);
      background: var(--color-bg);
      color: var(--color-text);
      font-size: 0.75rem;
      padding: 0 6px;
      cursor: pointer;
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
    .snap-guide-line {
      stroke: rgba(34, 197, 94, 0.55);
      stroke-width: 1;
      stroke-dasharray: 4 4;
    }
    .snap-guide-line.snap-guide-align {
      stroke: rgba(96, 165, 250, 0.7);
      stroke-dasharray: 6 3;
    }

    .empty-state {
      position: absolute;
      inset: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      background: var(--color-bg);
      color: var(--color-text);
    }
    .empty-state h3 {
      margin: 1.5rem 0 0.5rem;
      font-size: 1.25rem;
      font-weight: 600;
    }
    .empty-state p {
      margin: 0 0 1.5rem;
      color: var(--color-text-muted);
    }

    .canvas-svg {
      width: 100%;
      height: 100%;
      display: block;
      user-select: none; /* Prevent text selection */
      -webkit-user-select: none;
    }

    .table-group {
      cursor: grab;
      /* No transition - makes dragging instant and smooth */
    }
    .table-group:active {
      cursor: grabbing;
    }
    .table-group:hover {
      filter: brightness(1.05);
    }
    .table-group.selected {
      filter: drop-shadow(0 0 8px rgba(34, 197, 94, 0.6));
    }
    .floor-decor {
      cursor: grab;
    }
    .floor-decor:active,
    .floor-decor.dragging {
      cursor: grabbing;
    }
    .floor-decor.selected {
      filter: drop-shadow(0 0 4px rgba(34, 197, 94, 0.55));
    }


    /* Touch/drag state for mobile */
    .table-group.dragging {
      cursor: grabbing;
      filter: brightness(1.1) drop-shadow(0 0 12px rgba(34, 197, 94, 0.8));
    }
    .table-group.join-proximity-hint :is(ellipse, rect) {
      stroke: #c084fc !important;
      stroke-width: 3px;
    }
    .table-group.join-picked :is(ellipse, rect) {
      stroke: #4f46e5 !important;
      stroke-width: 3.5px;
      filter: drop-shadow(0 0 4px rgba(79, 70, 229, 0.55));
    }
    .table-group.joined :is(ellipse, rect) {
      stroke: #a855f7 !important;
    }
    .joined-group-overlay {
      pointer-events: none;
    }

    /* Properties Panel - Mobile-first (Bottom Sheet) */
    .properties-panel-backdrop {
      display: none;
    }

    .properties-panel {
      position: fixed;
      bottom: 0;
      left: 0;
      right: 0;
      background: var(--color-surface);
      border-radius: var(--radius-lg) var(--radius-lg) 0 0;
      border: 1px solid var(--color-border);
      border-bottom: none;
      box-shadow: 0 -4px 24px rgba(0,0,0,0.15);
      z-index: 100;
      transform: translateY(0);
      transition: transform 0.3s ease;
      max-height: 50vh;
      overflow-y: auto;
    }

    .panel-drag-handle {
      display: flex;
      justify-content: center;
      padding: var(--space-2) 0;
      cursor: pointer;
    }

    .drag-indicator {
      width: 40px;
      height: 4px;
      background: var(--color-border);
      border-radius: 2px;
    }

    .panel-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 0 var(--space-4) var(--space-3);
    }

    .panel-title-row {
      display: flex;
      align-items: center;
      gap: var(--space-3);
    }

    .panel-header h3 {
      margin: 0;
      font-size: 1.125rem;
      font-weight: 600;
      color: var(--color-text);
    }

    .status-badge {
      padding: var(--space-1) var(--space-2);
      border-radius: var(--radius-sm);
      font-size: 0.75rem;
      font-weight: 600;
      background: #e8dcc8;
      color: #5a4a3a;
    }
    .status-badge.occupied {
      background: var(--color-success-light);
      color: var(--color-success);
    }

    .status-badge.reserved {
      background: #fef3c7;
      color: #b45309;
    }

    .close-btn {
      padding: var(--space-2);
      background: transparent;
      border: none;
      color: var(--color-text-muted);
      cursor: pointer;
      border-radius: var(--radius-sm);
      transition: all 0.15s;
    }
    .close-btn:hover {
      background: var(--color-bg);
      color: var(--color-text);
    }

    .panel-body {
      padding: 0 var(--space-4) var(--space-4);
      display: flex;
      flex-direction: column;
      gap: var(--space-3);
    }

    .form-row {
      display: flex;
      gap: var(--space-3);
    }

    .form-group {
      flex: 1;
      display: flex;
      flex-direction: column;
      gap: var(--space-1);
    }
    .form-group label {
      font-size: 0.6875rem;
      font-weight: 600;
      color: var(--color-text-muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    .form-group input {
      padding: var(--space-2) var(--space-3);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      font-size: 0.9375rem;
      background: var(--color-bg);
    }
    .form-group input:focus {
      outline: none;
      border-color: var(--color-primary);
      box-shadow: 0 0 0 2px var(--color-primary-light);
    }

    .delete-btn {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: var(--space-2);
      padding: var(--space-2) var(--space-3);
      background: rgba(220, 38, 38, 0.1);
      color: var(--color-error);
      border: none;
      border-radius: var(--radius-md);
      font-size: 0.8125rem;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .delete-btn:hover { background: rgba(220, 38, 38, 0.15); }

    .panel-order-link {
      margin-top: var(--space-1);
    }
    .panel-order-btn {
      width: 100%;
      justify-content: center;
      text-decoration: none;
      box-sizing: border-box;
    }

    .panel-select {
      width: 100%;
      padding: var(--space-2);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-sm);
      font-size: 0.8125rem;
      background: var(--color-surface);
      color: var(--color-text);
    }

    .panel-waiter-readonly {
      width: 100%;
      padding: var(--space-2);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-sm);
      font-size: 0.8125rem;
      background: var(--color-bg);
      color: var(--color-text);
    }

    .waiter-inherited-panel {
      margin-top: var(--space-1);
      font-size: 0.75rem;
      color: var(--color-text-muted);
    }

    /* Shape Palette - Mobile-first: horizontal strip at bottom of canvas */
    .shape-palette {
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      background: var(--color-surface);
      border-top: 1px solid var(--color-border);
      box-shadow: 0 -2px 12px rgba(0,0,0,0.1);
      z-index: 10;
      padding: var(--space-2) var(--space-3);
    }

    .palette-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: var(--space-2);
    }
    .palette-header h3 {
      font-size: 0.8125rem;
      font-weight: 600;
      margin: 0;
      color: var(--color-text);
    }
    .palette-hint {
      font-size: 0.6875rem;
      color: var(--color-text-muted);
    }

    .palette-shapes {
      display: flex;
      gap: var(--space-2);
      overflow-x: auto;
      padding-bottom: calc(var(--space-1) + var(--space-4));
      -webkit-overflow-scrolling: touch;
    }
    .palette-shapes::-webkit-scrollbar { height: 3px; }
    .palette-shapes::-webkit-scrollbar-thumb { background: var(--color-border); border-radius: 2px; }

    .palette-shape {
      flex: 0 0 auto;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 2px;
      padding: var(--space-2);
      border: 1.5px solid var(--color-border);
      border-radius: var(--radius-md);
      cursor: grab;
      min-width: 64px;
      background: var(--color-surface);
      transition: border-color 0.15s, background 0.15s, transform 0.1s;
      touch-action: none;
    }
    .palette-shape:hover {
      border-color: var(--color-primary);
      background: var(--color-bg);
    }
    .palette-shape:active {
      cursor: grabbing;
      transform: scale(0.95);
    }
    .palette-shape.active-placement {
      border-color: var(--color-primary);
      background: var(--color-primary-light, rgba(211, 82, 51, 0.08));
      box-shadow: 0 0 0 2px var(--color-primary-light, rgba(211, 82, 51, 0.15));
    }

    .palette-shape-labels {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 1px;
      min-width: 0;
      max-width: 100%;
    }
    .palette-shape-name,
    .palette-shape-seats {
      display: block;
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .palette-shape-name {
      font-size: 0.6875rem;
      font-weight: 500;
      color: var(--color-text);
    }
    .palette-shape-seats {
      font-size: 0.5625rem;
      color: var(--color-text-muted);
    }

    .palette-shape-ghost {
      box-shadow: 0 8px 24px rgba(0,0,0,0.2);
      border-color: var(--color-primary);
      background: var(--color-surface);
      border-radius: var(--radius-md);
    }

    .add-table-btn.active-placement {
      background: var(--color-primary);
      color: white;
      border-color: var(--color-primary);
    }

    .shape-preview {
      width: 44px;
      height: 44px;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    .preview-rect {
      width: 40px;
      height: 26px;
      background: #e8dcc8;
      border: 2px solid #d4c4a8;
      border-radius: 4px;
    }
    .preview-circle {
      width: 32px;
      height: 32px;
      background: #e8dcc8;
      border: 2px solid #d4c4a8;
      border-radius: 50%;
    }
    .preview-oval {
      width: 40px;
      height: 26px;
      background: #e8dcc8;
      border: 2px solid #d4c4a8;
      border-radius: 50%;
    }
    .preview-booth {
      width: 36px;
      height: 28px;
      background: #e8dcc8;
      border: 2px solid #d4c4a8;
      border-radius: 4px;
      position: relative;
    }
    .preview-booth::before,
    .preview-booth::after {
      content: '';
      position: absolute;
      left: 3px;
      right: 3px;
      height: 2px;
      background: #c9b896;
      border-radius: 1px;
    }
    .preview-booth::before { top: 3px; }
    .preview-booth::after { bottom: 3px; }
    .preview-bar {
      width: 44px;
      height: 18px;
      background: #5c4033;
      border: 2px solid #3d2817;
      border-radius: 4px;
      position: relative;
    }
    .preview-bar::before {
      content: '';
      position: absolute;
      top: 2px;
      left: 3px;
      right: 3px;
      height: 2px;
      background: #8b6914;
      border-radius: 1px;
    }

    /* ========== DESKTOP STYLES (min-width: 768px) ========== */
    @media (min-width: 768px) {
      .header-actions {
        flex-direction: row;
      }

      .floor-tabs {
        padding: var(--space-2);
      }

      .floor-tab {
        padding: var(--space-2) var(--space-4);
      }

      /* Properties Panel - Desktop: Right sidebar */
      .properties-panel-backdrop {
        display: none;
      }

      .properties-panel {
        position: absolute;
        top: 1rem;
        right: 1rem;
        bottom: auto;
        left: auto;
        width: 280px;
        max-height: none;
        border-radius: var(--radius-lg);
        border: 1px solid var(--color-border);
        box-shadow: 0 4px 16px rgba(0,0,0,0.1);
        z-index: 10;
      }

      .panel-drag-handle {
        display: none;
      }

      .panel-header {
        padding: var(--space-4);
        border-bottom: 1px solid var(--color-border);
      }

      .panel-body {
        padding: var(--space-4);
        gap: var(--space-3);
      }

      .form-row {
        flex-direction: column;
        gap: var(--space-3);
      }

      .delete-btn {
        padding: var(--space-3);
        font-size: 0.875rem;
      }

      /* Shape Palette - Desktop: vertical sidebar */
      .shape-palette {
        position: absolute;
        top: 1rem;
        right: 1rem;
        bottom: auto;
        left: auto;
        width: 180px;
        max-height: calc(100% - 2rem);
        border-radius: var(--radius-lg);
        border: 1px solid var(--color-border);
        border-top: none;
        box-shadow: 0 4px 16px rgba(0,0,0,0.1);
        padding: var(--space-3);
        overflow-y: auto;
      }

      .zoom-controls {
        bottom: var(--space-4);
        left: var(--space-4);
        right: auto;
        top: auto;
      }

      .palette-shapes {
        flex-direction: column;
        overflow-x: visible;
        padding-bottom: var(--space-2);
      }

      .palette-shape {
        flex-direction: row;
        align-items: center;
        gap: var(--space-2);
        min-width: 0;
        width: 100%;
        padding: var(--space-2) var(--space-3);
      }

      .palette-shape-labels {
        flex: 1 1 auto;
        align-items: flex-start;
        min-width: 0;
      }

      .shape-preview {
        width: 36px;
        height: 36px;
      }

      .preview-rect { width: 32px; height: 20px; }
      .preview-circle { width: 28px; height: 28px; }
      .preview-oval { width: 32px; height: 20px; }
      .preview-booth { width: 30px; height: 24px; }
      .preview-booth::before, .preview-booth::after { height: 2px; left: 3px; right: 3px; }
      .preview-booth::before { top: 3px; }
      .preview-booth::after { bottom: 3px; }
      .preview-bar { width: 36px; height: 14px; }
      .preview-bar::before { top: 2px; left: 3px; right: 3px; }
    }
  `]
})
export class TablesCanvasComponent implements OnInit, OnDestroy {
  private api = inject(ApiService);
  private translate = inject(TranslateService);
  private permissions = inject(PermissionService);
  private router = inject(Router);
  private tablesArea = inject(TablesAreaPreferenceService);
  private apiErr = inject(ApiErrorMessageService);
  private language = inject(LanguageService);

  @ViewChild('canvasArea') canvasAreaRef!: ElementRef;
  @ViewChild('canvasSvg') canvasSvgRef!: ElementRef<SVGSVGElement>;
  @ViewChild('shapePalette') shapePaletteRef?: ElementRef<HTMLElement>;

  error = signal('');
  floors = signal<Floor[]>([]);
  tables = signal<CanvasTable[]>([]);
  selectedFloorId = signal<number | null>(null);
  selectedTable = signal<CanvasTable | null>(null);
  tenantSettings = signal<TenantSettings | null>(null);
  /** Ticks so live active-session duration refreshes without a full reload. */
  private nowTick = signal(Date.now());
  private activeDurationTimer: ReturnType<typeof setInterval> | null = null;
  /**
   * Multi-select for Join: Ctrl/Cmd+click on desktop, or tap while Join pick mode is on
   * (tablet-friendly; no modifier keys).
   */
  joinSelectionIds = signal<number[]>([]);
  /** Tap-to-pick mode for joining many tables on tablet / touch. */
  joinPickMode = signal(false);
  /** Prevents duplicate DELETE /table-group calls (stale id → 404 / error banner). */
  unjoinInFlight = signal(false);

  /** Pairs of tables on the current floor whose footprints overlap (layout warning). */
  layoutOverlapPairs = computed(() => {
    const floorId = this.selectedFloorId();
    const onFloor = this.tables().filter(t => t.floor_id === floorId || (!t.floor_id && !floorId));
    const pairs: { a: CanvasTable; b: CanvasTable }[] = [];
    for (let i = 0; i < onFloor.length; i++) {
      for (let j = i + 1; j < onFloor.length; j++) {
        if (tablesFootprintsOverlap(onFloor[i], onFloor[j])) {
          pairs.push({ a: onFloor[i], b: onFloor[j] });
        }
      }
    }
    return pairs;
  });

  layoutOverlapNames = computed(() => {
    const names = new Set<string>();
    for (const { a, b } of this.layoutOverlapPairs()) {
      if (a.name) names.add(a.name);
      if (b.name) names.add(b.name);
    }
    return Array.from(names).sort((x, y) => x.localeCompare(y)).join(', ');
  });

  layoutOverlappingTableIds = computed(() => {
    const ids = new Set<number>();
    for (const { a, b } of this.layoutOverlapPairs()) {
      if (a.id != null) ids.add(a.id);
      if (b.id != null) ids.add(b.id);
    }
    return ids;
  });

  /**
   * Overlap banner while dragging for join would insert/remove DOM and shift the canvas under the
   * pointer (flicker / false unjoin). Hide during drag; reserved strip still keeps layout stable.
   */
  showLayoutOverlapHint = computed(() => {
    if (this.tableDragActive()) return false;
    return this.layoutOverlapPairs().length > 0;
  });
  editingFloorId = signal<number | null>(null);
  editingFloorName = '';
  hasUnsavedChanges = signal(false);

  /** Bumps on each layout mutation so in-flight saves can detect concurrent edits and re-persist. */
  private layoutMutationEpoch = 0;
  private readonly layoutAutoSaveDebounceMs = 550;
  private layoutAutoSaveTimer: ReturnType<typeof setTimeout> | null = null;
  /** Serializes layout PUTs so concurrent flush + debounce coalesce. */
  private layoutSaveTail: Promise<void> = Promise.resolve();

  selectedTableName = '';
  selectedTableSeats = 4;
  waiters = signal<User[]>([]);

  // Shape palette drag state
  dragPreview = signal<{ shape: TableShape; x: number; y: number } | null>(null);
  private draggedShapeId: string | null = null;
  private touchDragClone: HTMLElement | null = null;
  pendingPlacementShape: TableShape | null = null;

  /** Floor décor palette (walls/plants) (#524) */
  decorPalette = DECOR_PALETTE;
  selectedDecoration = signal<FloorDecoration | null>(null);
  pendingPlacementDecor: DecorPaletteItem | null = null;
  private draggedDecorId: string | null = null;
  isDraggingDecoration = false;
  draggedDecoration: FloorDecoration | null = null;
  private decorDragOffset = { x: 0, y: 0 };

  // Confirmation Modal State
  confirmationModal = signal<{
    show: boolean;
    title: string;
    message: string;
    messageParams?: Record<string, string>;
    confirmText: string;
    cancelText: string;
    confirmBtnClass: string;
    action: 'deleteFloor' | 'deleteTable' | 'joinTables' | null;
    joinPairIds?: number[];
    /** Staff confirmed joining multiple live parties (orders stay per table). */
    allowMultipleOccupied?: boolean;
  }>({
    show: false,
    title: '',
    message: '',
    messageParams: undefined,
    confirmText: 'COMMON.YES',
    cancelText: 'COMMON.NO',
    confirmBtnClass: 'btn-primary',
    action: null,
    joinPairIds: undefined,
    allowMultipleOccupied: false,
  });

  reassignTableModal = signal<CanvasTable | null>(null);
  reassignTargetTableId = signal<number | null>(null);
  otherTablesForReassign = computed(() => {
    const table = this.reassignTableModal();
    if (!table?.id) return [];
    return this.tables().filter(t => t.id !== table.id);
  });

  canvasWidth = FLOOR_CANVAS_WIDTH;
  canvasHeight = FLOOR_CANVAS_HEIGHT;

  // Mobile UI state
  propertiesPanelExpanded = false;
  isDragging = false;
  /** Signal mirror of `isDragging` so overlap-hint computed can hide during join drag. */
  tableDragActive = signal(false);
  draggedTable: CanvasTable | null = null;
  private dragOffset = { x: 0, y: 0 };

  // Soft snap prefs (#534) — device-local; default on with 20px grid
  private static readonly SNAP_STORAGE_KEY = 'tables-canvas.snap.v1';
  readonly snapGridSizes = SNAP_GRID_SIZES;
  snapEnabled = signal(true);
  snapGridSize = signal<SnapGridSize>(DEFAULT_SNAP_GRID_SIZE);
  /** Active align/grid guides while dragging (cleared on drop). */
  snapGuides = signal<SnapGuide[]>([]);

  // Zoom and pan state
  zoomLevel = 1;
  private panOffset = { x: 0, y: 0 };
  private minZoom = 0.5;
  private maxZoom = 2;
  /** First time floors + tables are ready, fit the canvas so all tables are in view (not on every `loadData` refresh). */
  private initialViewFitDone = false;
  /** True after the first `getTablesWithStatus` response (avoids fitting “empty” before tables load). */
  private tablesSnapshotReceived = false;
  private readonly viewFitPadding = 48;
  private lastPinchDistance = 0;
  private isPanning = false;
  private lastPanPosition = { x: 0, y: 0 };
  Math = Math; // Expose Math for template

  /** Target table id while dragging — another table whose footprint overlaps the dragged table in canvas space (join gesture). */
  joinProximityTargetId = signal<number | null>(null);
  /** Require overlap with the same candidate for this long before release opens the join dialog (reduces accidental joins). */
  private readonly joinProximityMinHoldMs = 160;
  private joinProximityCandidateId: number | null = null;
  private joinProximityCandidateSince: number | null = null;

  /**
   * Positions of all tables on the current floor when a table drag starts.
   * Used to restore layout if the join dialog is cancelled or the join API fails.
   */
  private preJoinGesturePositions: Map<number, { x: number; y: number }> | null = null;
  /**
   * After a successful drag-to-join, dock the moved table beside its partner (no snap-back to
   * the pre-drag spot) and persist that layout on the next `loadData()` apply.
   */
  private pendingPostJoinLayoutApply: Map<number, { x: number; y: number }> | null = null;

  tableShapes: TableShape[] = [
    { id: 'square4', nameKey: 'TABLES.SHAPE_SQUARE_4', shape: 'rectangle', width: 80, height: 80, seats: 4 },
    { id: 'rect4', nameKey: 'TABLES.SHAPE_RECT_4', shape: 'rectangle', width: 100, height: 70, seats: 4 },
    { id: 'rect6', nameKey: 'TABLES.SHAPE_RECT_6', shape: 'rectangle', width: 140, height: 70, seats: 6 },
    { id: 'circle4', nameKey: 'TABLES.SHAPE_ROUND_4', shape: 'circle', width: 80, height: 80, seats: 4 },
    { id: 'circle6', nameKey: 'TABLES.SHAPE_ROUND_6', shape: 'circle', width: 100, height: 100, seats: 6 },
    { id: 'oval6', nameKey: 'TABLES.SHAPE_OVAL_6', shape: 'oval', width: 120, height: 70, seats: 6 },
    { id: 'booth4', nameKey: 'TABLES.SHAPE_BOOTH_4', shape: 'booth', width: 100, height: 80, seats: 4 },
    { id: 'bar4', nameKey: 'TABLES.SHAPE_BAR_4', shape: 'bar', width: 160, height: 50, seats: 4 }
  ];

  ngOnInit() {
    this.tablesArea.setArea('canvas');
    this.restoreSnapPrefs();
    this.loadData();
    this.api.getTenantSettings().subscribe({
      next: s => this.tenantSettings.set(s),
      error: () => this.tenantSettings.set(null),
    });
    this.activeDurationTimer = setInterval(() => this.nowTick.set(Date.now()), 30_000);
    this.api.waitForInitialAuthCheck().subscribe(() => {
      if (this.canManageTableAssignments()) {
        this.api.getWaiters().subscribe({
          next: w => this.waiters.set(w),
          error: () => {}
        });
      }
    });
    // Mouse event listeners
    document.addEventListener('mousemove', this.onMouseMove);
    document.addEventListener('mouseup', this.onMouseUp);
    // Touch event listeners for mobile
    document.addEventListener('touchmove', this.onTouchMove, { passive: false });
    document.addEventListener('touchend', this.onTouchEnd);
    document.addEventListener('touchcancel', this.onTouchEnd);
  }

  ngOnDestroy() {
    if (this.activeDurationTimer) {
      clearInterval(this.activeDurationTimer);
      this.activeDurationTimer = null;
    }
    this.clearLayoutAutoSaveTimer();
    document.removeEventListener('mousemove', this.onMouseMove);
    document.removeEventListener('mouseup', this.onMouseUp);
    document.removeEventListener('touchmove', this.onTouchMove);
    document.removeEventListener('touchend', this.onTouchEnd);
    document.removeEventListener('touchcancel', this.onTouchEnd);
  }

  /** Live duration + start time for the selected active table session. */
  selectedActiveSessionMeta(): { duration: string; time: string } | null {
    const table = this.selectedTable();
    if (!table?.is_active || !table.activated_at) return null;
    const duration = formatElapsedActiveDuration(table.activated_at, this.nowTick());
    const time = formatActivatedAtTime(
      table.activated_at,
      this.language.currentLocale(),
      this.tenantSettings()?.timezone,
    );
    if (!duration || !time) return null;
    return { duration, time };
  }

  /** Router `canDeactivate`: try to save; if save fails, optional browser confirm to discard. */
  confirmCanDeactivate(): boolean | Promise<boolean> {
    if (!this.hasUnsavedChanges()) return true;
    return this.flushLayoutSave().then(ok => {
      if (ok) return true;
      return window.confirm(this.translate.instant('TABLES.LEAVE_UNSAVED_LAYOUT'));
    });
  }

  @HostListener('window:beforeunload', ['$event'])
  onBeforeUnload(event: BeforeUnloadEvent): void {
    if (this.hasUnsavedChanges()) {
      event.preventDefault();
      event.returnValue = '';
    }
  }

  loadData() {
    this.error.set('');
    this.api.getFloors().subscribe({
      next: floors => {
        this.floors.set(
          floors.map(f => ({
            ...f,
            decorations: normalizeFloorDecorations(f.decorations),
          }))
        );
        if (floors.length > 0 && !this.selectedFloorId()) {
          this.selectedFloorId.set(floors[0].id!);
        }
        const selId = this.selectedDecoration()?.id;
        if (selId) {
          const still = this.decorationsOnCurrentFloor().find(d => d.id === selId) ?? null;
          this.selectedDecoration.set(still);
        }
        this.tryInitialViewFit();
      },
      error: err => {
        this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'));
        this.floors.set([]);
      }
    });

    this.api.getTablesWithStatus().subscribe({
      next: tables => {
        this.tablesSnapshotReceived = true;
        this.tables.set(tables);
        this.applyPendingJoinGestureLayout();
        this.syncSelectedTableAfterTablesLoad(this.tables());
        this.tryInitialViewFit();
      },
      error: err => {
        this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'));
        this.tablesSnapshotReceived = true;
        this.tables.set([]);
        this.pendingPostJoinLayoutApply = null;
        this.preJoinGesturePositions = null;
      }
    });
  }

  /**
   * After drag-to-join succeeds, place the moved table beside its partner and auto-save layout
   * so the join stays visible on the floor plan.
   */
  private applyPendingJoinGestureLayout(): void {
    const apply = this.pendingPostJoinLayoutApply;
    this.pendingPostJoinLayoutApply = null;
    this.preJoinGesturePositions = null;
    if (!apply?.size) return;
    this.tables.update(ts =>
      ts.map(t => {
        if (t.id == null) return t;
        const p = apply.get(t.id);
        return p ? { ...t, x_position: p.x, y_position: p.y } : t;
      })
    );
    this.markLayoutDirty();
  }

  /** Build docked positions for a successful join pair (before `loadData` reloads server coords). */
  private preparePostJoinDockLayout(ids: number[]): void {
    const members = ids
      .map(id => this.tables().find(t => t.id === id))
      .filter((t): t is CanvasTable => !!t && t.id != null);
    if (members.length < 2) {
      this.pendingPostJoinLayoutApply = null;
      return;
    }
    const snap = this.preJoinGesturePositions;
    let moved = members[0];
    let maxDelta = -1;
    for (const m of members) {
      const p = snap?.get(m.id!);
      const dx = (m.x_position ?? 0) - (p?.x ?? m.x_position ?? 0);
      const dy = (m.y_position ?? 0) - (p?.y ?? m.y_position ?? 0);
      const d = Math.hypot(dx, dy);
      if (d > maxDelta) {
        maxDelta = d;
        moved = m;
      }
    }
    const target = members.find(m => m.id !== moved.id) ?? members[1];
    const docked = dockTableBesideTarget(moved, target, undefined, this.canvasWidth, this.canvasHeight);
    const apply = new Map<number, { x: number; y: number }>();
    apply.set(moved.id!, docked);
    apply.set(target.id!, { x: target.x_position ?? 0, y: target.y_position ?? 0 });
    this.pendingPostJoinLayoutApply = apply;
  }

  /** Snapshot floor positions when the user starts moving a table (for cancel/error restore). */
  private capturePreJoinGestureLayout(): void {
    const floorId = this.selectedFloorId();
    const m = new Map<number, { x: number; y: number }>();
    for (const t of this.tables()) {
      if (t.id == null) continue;
      if (!(t.floor_id === floorId || (!t.floor_id && !floorId))) continue;
      m.set(t.id, { x: t.x_position ?? 0, y: t.y_position ?? 0 });
    }
    this.preJoinGesturePositions = m;
  }

  /** Used when the join confirmation modal is dismissed: restore floor layout from drag-start snapshot. */
  private restorePreJoinGestureLayoutFromSnapshot(): void {
    const snap = this.preJoinGesturePositions;
    if (!snap?.size) return;
    this.tables.update(ts =>
      ts.map(t => {
        if (t.id == null) return t;
        const p = snap.get(t.id);
        if (!p) return t;
        return { ...t, x_position: p.x, y_position: p.y };
      })
    );
    this.markLayoutDirty();
  }

  /** After tables are reloaded, keep the side panel / header in sync (avoids stale group ids after unjoin/join). */
  private syncSelectedTableAfterTablesLoad(tables: CanvasTable[]): void {
    const sel = this.selectedTable();
    if (sel?.id == null) return;
    const fresh = tables.find(t => t.id === sel.id);
    if (fresh) {
      this.selectedTable.set(fresh);
      this.selectedTableName = fresh.name;
      this.selectedTableSeats = fresh.seat_count || 4;
    } else {
      this.selectedTable.set(null);
    }
  }

  tablesOnCurrentFloor() {
    const floorId = this.selectedFloorId();
    return this.tables().filter(t => t.floor_id === floorId || (!t.floor_id && !floorId));
  }

  decorationsOnCurrentFloor(): FloorDecoration[] {
    const floorId = this.selectedFloorId();
    const floor = this.floors().find(f => f.id === floorId);
    return normalizeFloorDecorations(floor?.decorations);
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

  private setDecorationsOnCurrentFloor(next: FloorDecoration[]): void {
    const floorId = this.selectedFloorId();
    if (floorId == null) return;
    this.floors.update(fs =>
      fs.map(f => (f.id === floorId ? { ...f, decorations: next } : f))
    );
    const sel = this.selectedDecoration();
    if (sel) {
      this.selectedDecoration.set(next.find(d => d.id === sel.id) ?? null);
    }
    this.markLayoutDirty();
  }

  selectFloor(id: number) {
    if (id === this.selectedFloorId()) return;
    const apply = () => {
      this.selectedFloorId.set(id);
      this.selectedTable.set(null);
      this.selectedDecoration.set(null);
      this.joinSelectionIds.set([]);
      this.joinPickMode.set(false);
      this.fitViewToCurrentFloorTables();
    };
    if (!this.hasUnsavedChanges()) {
      apply();
      return;
    }
    void this.flushLayoutSave().then(ok => {
      if (ok) apply();
    });
  }

  /** Focus the add-table shape palette (used by header Add Table button). */
  focusAddTablePalette() {
    this.selectedTable.set(null);
    this.selectedDecoration.set(null);
    this.joinSelectionIds.set([]);
    if (this.floors().length > 0 && !this.selectedFloorId()) {
      this.selectedFloorId.set(this.floors()[0].id!);
    }
    setTimeout(() => {
      this.shapePaletteRef?.nativeElement?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' });
    }, 100);
  }

  addFloor() {
    this.error.set('');
    const floorNumber = this.floors().length + 1;
    const name = this.translate.instant('TABLES.DEFAULT_FLOOR_NAME', { number: floorNumber });
    this.api.createFloor(name).subscribe({
      next: floor => {
        this.floors.update(f => [...f, floor]);
        this.selectedFloorId.set(floor.id!);
        this.fitViewToCurrentFloorTables();
      },
      error: err => this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'))
    });
  }

  editFloor() {
    const floor = this.floors().find(f => f.id === this.selectedFloorId());
    if (floor) {
      this.editingFloorId.set(floor.id!);
      this.editingFloorName = floor.name;
    }
  }

  saveFloorName(floor: Floor) {
    if (this.editingFloorName && this.editingFloorName !== floor.name) {
      this.error.set('');
      this.api.updateFloor(floor.id!, { name: this.editingFloorName }).subscribe({
        next: updated => {
          this.floors.update(floors => floors.map(f => f.id === updated.id ? updated : f));
        },
        error: err => this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'))
      });
    }
    this.editingFloorId.set(null);
  }

  cancelFloorEdit() {
    this.editingFloorId.set(null);
  }

  deleteCurrentFloor() {
    const id = this.selectedFloorId();
    if (!id) return;

    this.confirmationModal.set({
      show: true,
      title: 'TABLES.DELETE_FLOOR',
      message: 'TABLES.DELETE_FLOOR_CONFIRM',
      confirmText: 'COMMON.DELETE',
      cancelText: 'COMMON.CANCEL',
      confirmBtnClass: 'btn-danger',
      action: 'deleteFloor'
    });
  }

  private confirmDeleteFloor() {
    const id = this.selectedFloorId();
    if (!id) return;

    this.error.set('');
    this.api.deleteFloor(id).subscribe({
      next: () => {
        this.floors.update(floors => floors.filter(f => f.id !== id));
        const remaining = this.floors();
        this.selectedFloorId.set(remaining.length > 0 ? remaining[0].id! : null);
        this.fitViewToCurrentFloorTables();
      },
      error: err => this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'))
    });
  }

  /** Matches legend swatches and table fills (dark tablet floor) — service phase only. */
  readonly floorLegendItems: { key: TableOperationalStatus; swatch: string; labelKey: string }[] = [
    { key: 'available', swatch: '#4b5563', labelKey: 'TABLES.OP_AVAILABLE' },
    { key: 'reserved', swatch: '#d97706', labelKey: 'TABLES.OP_RESERVED' },
    { key: 'occupied', swatch: '#059669', labelKey: 'TABLES.OP_OCCUPIED' },
    { key: 'open_order', swatch: '#2563eb', labelKey: 'TABLES.OP_OPEN_ORDER' },
    { key: 'ready_to_serve', swatch: '#7c3aed', labelKey: 'TABLES.OP_READY_TO_SERVE' },
  ];

  /** Bottom chip on floor SVG (payment / collection), separate from table fill. */
  readonly floorPaymentLegendItems: { key: 'pending' | 'paid'; swatch: string; labelKey: string }[] = [
    { key: 'pending', swatch: '#ea580c', labelKey: 'TABLES.LEGEND_PAYMENT_PENDING' },
    { key: 'paid', swatch: '#059669', labelKey: 'TABLES.LEGEND_PAYMENT_PAID' },
  ];

  operationalKey(table: CanvasTable): TableOperationalStatus {
    const op = table.operational_status as string | undefined;
    // Legacy: bill_issued used to drive fill; treat as kitchen-ready for color.
    if (op === 'bill_issued') return 'ready_to_serve';
    if (op) return op as TableOperationalStatus;
    if (table.status === 'reserved') return 'reserved';
    if (table.status === 'occupied') return 'occupied';
    return 'available';
  }

  operationalStatusLabelKey(table: CanvasTable): string {
    const m: Record<TableOperationalStatus, string> = {
      available: 'TABLES.OP_AVAILABLE',
      reserved: 'TABLES.OP_RESERVED',
      occupied: 'TABLES.OP_OCCUPIED',
      open_order: 'TABLES.OP_OPEN_ORDER',
      ready_to_serve: 'TABLES.OP_READY_TO_SERVE',
    };
    return m[this.operationalKey(table)];
  }

  paymentStatusKey(table: CanvasTable): TablePaymentStatus {
    return table.payment_status ?? 'none';
  }

  paymentStatusLabelKey(table: CanvasTable): string {
    const p = this.paymentStatusKey(table);
    if (p === 'pending') return 'TABLES.PAYMENT_PENDING';
    if (p === 'paid') return 'TABLES.PAID';
    return '';
  }

  /** Show bottom payment chip when API signals bill/payment or paid-linked session. */
  showPaymentChip(table: CanvasTable): boolean {
    const p = this.paymentStatusKey(table);
    return p === 'pending' || p === 'paid';
  }

  private tableShapeWidthForChip(table: CanvasTable): number {
    if (table.width != null && table.width > 0) return table.width;
    const s = table.shape;
    if (s === 'circle') return 80;
    if (s === 'oval') return 120;
    if (s === 'bar') return 160;
    return 100;
  }

  private tableShapeHeightForChip(table: CanvasTable): number {
    if (table.height != null && table.height > 0) return table.height;
    const s = table.shape;
    if (s === 'circle') return 80;
    if (s === 'oval') return 70;
    if (s === 'bar') return 40;
    if (s === 'booth') return 80;
    return 70;
  }

  /**
   * Places the payment pill so its vertical center sits on the table shape's bottom edge
   * (half overlapping the fill, half extending below), per floor-plan spec.
   */
  tablePaymentChipTransform(table: CanvasTable): string {
    const h = this.tableShapeHeightForChip(table);
    return `translate(0,${h / 2})`;
  }

  /** Pill height: smaller on compact shapes to limit overlap with neighbors. */
  paymentChipHeight(table: CanvasTable): number {
    const h = this.tableShapeHeightForChip(table);
    return Math.min(16, Math.max(12, Math.round(h * 0.2)));
  }

  paymentChipRectY(table: CanvasTable): number {
    return -this.paymentChipHeight(table) / 2;
  }

  paymentChipFontSize(table: CanvasTable): number {
    return this.paymentChipHeight(table) <= 13 ? 7 : 8;
  }

  paymentChipWidth(table: CanvasTable): number {
    return Math.min(120, this.tableShapeWidthForChip(table) * 0.92);
  }

  paymentChipRectX(table: CanvasTable): number {
    return -this.paymentChipWidth(table) / 2;
  }

  paymentChipFill(table: CanvasTable): string {
    return this.paymentStatusKey(table) === 'paid' ? '#059669' : '#ea580c';
  }

  paymentChipLabelKey(table: CanvasTable): string {
    return this.paymentStatusKey(table) === 'paid' ? 'TABLES.PAID' : 'TABLES.PAYMENT_PENDING';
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
    if (table.table_group_id) {
      return '#a855f7';
    }
    return this.opColors(this.operationalKey(table)).stroke;
  }

  tableSurfaceStrokeWidth(table: CanvasTable): number {
    return table.table_group_id ? 3.5 : 2;
  }

  /** Dashed hull + link lines for each joined set on the current floor. */
  joinedGroupOverlays(): Array<{
    groupId: number;
    label: string;
    x: number;
    y: number;
    width: number;
    height: number;
    links: Array<{ x1: number; y1: number; x2: number; y2: number }>;
  }> {
    const byGroup = new Map<number, CanvasTable[]>();
    for (const t of this.tablesOnCurrentFloor()) {
      if (t.table_group_id == null || t.id == null) continue;
      const list = byGroup.get(t.table_group_id) ?? [];
      list.push(t);
      byGroup.set(t.table_group_id, list);
    }
    const pad = 14;
    const out: Array<{
      groupId: number;
      label: string;
      x: number;
      y: number;
      width: number;
      height: number;
      links: Array<{ x1: number; y1: number; x2: number; y2: number }>;
    }> = [];
    for (const [groupId, members] of byGroup) {
      if (members.length < 2) continue;
      let left = Infinity;
      let right = -Infinity;
      let top = Infinity;
      let bottom = -Infinity;
      for (const m of members) {
        const b = tableCanvasBounds(m);
        left = Math.min(left, b.left);
        right = Math.max(right, b.right);
        top = Math.min(top, b.top);
        bottom = Math.max(bottom, b.bottom);
      }
      const sorted = [...members].sort((a, b) => {
        const ax = a.x_position ?? 0;
        const bx = b.x_position ?? 0;
        if (ax !== bx) return ax - bx;
        return (a.y_position ?? 0) - (b.y_position ?? 0);
      });
      const links: Array<{ x1: number; y1: number; x2: number; y2: number }> = [];
      for (let i = 0; i < sorted.length - 1; i++) {
        const ca = tableCenter(sorted[i]);
        const cb = tableCenter(sorted[i + 1]);
        links.push({ x1: ca.x, y1: ca.y, x2: cb.x, y2: cb.y });
      }
      out.push({
        groupId,
        label: sorted.map(t => t.name || '?').join(' + '),
        x: left - pad,
        y: top - pad,
        width: Math.max(0, right - left + pad * 2),
        height: Math.max(0, bottom - top + pad * 2),
        links,
      });
    }
    return out;
  }

  tableCaptionFill(table: CanvasTable): string {
    const k = this.operationalKey(table);
    return k === 'reserved' ? '#fef3c7' : '#f9fafb';
  }

  /** Short table name for the canvas label (avoid multi-line overflow on small shapes). */
  tableCaptionName(table: CanvasTable): string {
    const raw = (table.name || '').trim();
    if (raw.length <= 14) return raw || '?';
    return raw.slice(0, 12) + '…';
  }

  tableSeatLabel(table: CanvasTable): string {
    const n = table.group_seat_total ?? table.seat_count ?? 0;
    return String(n);
  }

  isTableJoinPicked(table: CanvasTable): boolean {
    const id = table.id;
    if (id == null) return false;
    return this.joinSelectionIds().includes(id);
  }

  isTableVisualSelected(table: CanvasTable): boolean {
    if (this.selectedTable()?.id === table.id) return true;
    return this.isTableJoinPicked(table);
  }

  groupLineForSelected(): string {
    const st = this.selectedTable();
    if (!st?.group_member_ids?.length) return '';
    return st.group_member_ids
      .map(id => this.tables().find(t => t.id === id)?.name || '?')
      .join(' + ');
  }

  /** True when another member of the same joined group has an active session or open order (staff hint on floor). */
  groupSiblingHasActivity(table: CanvasTable): boolean {
    if (!table.table_group_id || table.id == null) return false;
    const gid = table.table_group_id;
    return this.tables().some(t => {
      if (t.id == null || t.id === table.id || t.table_group_id !== gid) return false;
      if (t.is_active) return true;
      const oid = t.active_order_id;
      return oid != null && oid > 0;
    });
  }

  canJoinSelection(): boolean {
    const ids = this.joinSelectionIds();
    if (ids.length < 2) return false;
    const floorId = this.selectedFloorId();
    const picked = ids.map(i => this.tables().find(t => t.id === i)).filter((t): t is CanvasTable => !!t);
    if (picked.length !== ids.length) return false;
    const floors = new Set(picked.map(t => t.floor_id));
    if (floors.size !== 1) return false;
    if (floors.values().next().value !== floorId) return false;
    const groupIds = new Set(
      picked.map(t => t.table_group_id).filter((g): g is number => g != null && g > 0),
    );
    if (groupIds.size > 1) return false;
    if (groupIds.size === 1 && !picked.some(t => !t.table_group_id)) return false;
    return true;
  }

  toggleJoinPickMode(): void {
    const next = !this.joinPickMode();
    this.joinPickMode.set(next);
    this.joinSelectionIds.set([]);
    if (!next) return;
    this.error.set('');
  }

  private toggleTableInJoinSelection(table: CanvasTable): void {
    const id = table.id;
    if (id == null) return;
    this.joinSelectionIds.update(ids => {
      const set = new Set(ids);
      if (set.has(id)) set.delete(id);
      else set.add(id);
      return Array.from(set).sort((a, b) => a - b);
    });
    this.selectedTable.set(table);
    this.selectedTableName = table.name;
    this.selectedTableSeats = table.seat_count || 4;
  }

  /** Approximate backend _table_has_live_party for pre-confirm UX. */
  private tableHasLiveParty(table: CanvasTable): boolean {
    if (table.is_active) return true;
    if (table.active_order_id != null && table.active_order_id > 0) return true;
    const op = (table.operational_status || '').toLowerCase();
    return op === 'occupied' || op === 'seated';
  }

  /** Tables that count as busy for the join result (includes full existing group when expanding). */
  private busyTablesForJoin(ids: number[]): CanvasTable[] {
    const resultIds = new Set(ids);
    for (const id of ids) {
      const t = this.tables().find(x => x.id === id);
      if (t?.group_member_ids?.length) {
        for (const mid of t.group_member_ids) resultIds.add(mid);
      }
    }
    const busy: CanvasTable[] = [];
    for (const id of resultIds) {
      const t = this.tables().find(x => x.id === id);
      if (t && this.tableHasLiveParty(t)) busy.push(t);
    }
    return busy;
  }

  private openJoinAnywayConfirm(ids: number[], busy: CanvasTable[]): void {
    const names = busy
      .map(t => (t.name || '').trim() || `#${t.id}`)
      .filter(Boolean)
      .join(', ');
    this.confirmationModal.set({
      show: true,
      title: 'TABLES.JOIN_ANYWAY_TITLE',
      message: 'TABLES.JOIN_ANYWAY_MESSAGE',
      messageParams: { names },
      confirmText: 'TABLES.JOIN_ANYWAY',
      cancelText: 'COMMON.CANCEL',
      confirmBtnClass: 'btn-primary',
      action: 'joinTables',
      joinPairIds: [...ids].sort((a, b) => a - b),
      allowMultipleOccupied: true,
    });
  }

  canUnjoinFromSelection(): boolean {
    return !!this.selectedTable()?.table_group_id;
  }

  joinSelectedTables(): void {
    const ids = [...this.joinSelectionIds()].sort((a, b) => a - b);
    if (ids.length < 2) return;
    const busy = this.busyTablesForJoin(ids);
    if (busy.length > 1) {
      this.openJoinAnywayConfirm(ids, busy);
      return;
    }
    this.runCreateTableGroup(ids, false);
  }

  private runCreateTableGroup(ids: number[], allowMultipleOccupied: boolean): void {
    const proceed = () => {
      this.error.set('');
      this.api.createTableGroup(ids, { allowMultipleOccupied }).subscribe({
        next: () => {
          this.joinSelectionIds.set([]);
          this.joinPickMode.set(false);
          this.loadData();
        },
        error: (err: { error?: { detail?: string } }) =>
          this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED')),
      });
    };
    if (!this.hasUnsavedChanges()) {
      proceed();
      return;
    }
    void this.flushLayoutSave().then(ok => {
      if (ok) proceed();
    });
  }

  unjoinSelectedGroup(): void {
    if (this.unjoinInFlight()) return;
    const gid = this.selectedTable()?.table_group_id;
    if (gid == null) return;
    const proceed = () => {
      this.error.set('');
      this.unjoinInFlight.set(true);
      this.api
        .deleteTableGroup(gid)
        .pipe(finalize(() => this.unjoinInFlight.set(false)))
        .subscribe({
          next: () => {
            this.joinSelectionIds.set([]);
            this.loadData();
          },
          error: (err: { error?: { detail?: string } }) =>
            this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED')),
        });
    };
    if (!this.hasUnsavedChanges()) {
      proceed();
      return;
    }
    void this.flushLayoutSave().then(ok => {
      if (ok) proceed();
    });
  }

  isTableInLayoutOverlap(table: CanvasTable): boolean {
    const id = table.id;
    return id != null && this.layoutOverlappingTableIds().has(id);
  }

  /** SVG `transform` for a table (positions live in `tables()` during drag). */
  tableGroupTransform(table: CanvasTable): string {
    const { x: bx, y: by } = tableCenter(table);
    return `translate(${bx},${by})`;
  }

  private resetJoinProximityGesture(): void {
    this.joinProximityCandidateId = null;
    this.joinProximityCandidateSince = null;
    this.joinProximityTargetId.set(null);
  }

  /** Keep boolean + signal in sync (overlap hint must react while dragging). */
  private setTableDragging(active: boolean, table: CanvasTable | null = null): void {
    this.isDragging = active;
    this.tableDragActive.set(active);
    this.draggedTable = active ? table : null;
  }

  /**
   * While dragging `dragged`, find the closest other table on the same floor whose footprint
   * overlaps the dragged table (canvas coordinates only).
   */
  private findJoinProximityTarget(dragged: CanvasTable): CanvasTable | null {
    if (dragged.id == null) return null;
    const da = tableCanvasBounds(dragged);
    let best: CanvasTable | null = null;
    let bestDist = Infinity;
    for (const t of this.tablesOnCurrentFloor()) {
      if (t.id == null || t.id === dragged.id) continue;
      // Expand: free ↔ one existing group. Never merge two different groups.
      if (dragged.table_group_id && t.table_group_id) continue;
      if (!tablesFootprintsOverlap(dragged, t)) continue;
      const db = tableCanvasBounds(t);
      const dist = Math.hypot(da.cx - db.cx, da.cy - db.cy);
      if (dist < bestDist) {
        bestDist = dist;
        best = t;
      }
    }
    return best;
  }

  private canJoinPair(a: CanvasTable, b: CanvasTable): boolean {
    if (a.id == null || b.id == null || a.id === b.id) return false;
    if (a.table_group_id && b.table_group_id) return false;
    const floorId = this.selectedFloorId();
    if ((a.floor_id ?? null) !== (floorId ?? null) || (b.floor_id ?? null) !== (floorId ?? null)) return false;
    return true;
  }

  private updateJoinProximityDuringDrag(draggedId: number): void {
    const fresh = this.tables().find(t => t.id === draggedId);
    if (!fresh) return;
    const candidate = this.findJoinProximityTarget(fresh);
    const cid = candidate?.id ?? null;
    if (cid !== this.joinProximityCandidateId) {
      this.joinProximityCandidateId = cid;
      this.joinProximityCandidateSince = cid ? Date.now() : null;
    }
    this.joinProximityTargetId.set(cid);
  }

  /** After drag release: if overlap + hold time satisfied, show join confirmation (no API until confirm). */
  private finishTableDragInteraction(): void {
    const dragged = this.draggedTable;
    const fresh = dragged?.id != null ? this.tables().find(t => t.id === dragged.id) : null;

    let joinCandidate: CanvasTable | null = null;
    let heldLongEnough = false;
    if (fresh) {
      joinCandidate = this.findJoinProximityTarget(fresh);
      heldLongEnough =
        !!joinCandidate &&
        joinCandidate.id === this.joinProximityCandidateId &&
        this.joinProximityCandidateSince != null &&
        Date.now() - this.joinProximityCandidateSince >= this.joinProximityMinHoldMs;
    }

    document.body.style.userSelect = '';
    document.body.style.cursor = '';

    this.setTableDragging(false);

    this.resetJoinProximityGesture();

    if (!dragged?.id) {
      this.preJoinGesturePositions = null;
      return;
    }

    if (fresh && joinCandidate && heldLongEnough && this.canJoinPair(fresh, joinCandidate)) {
      this.openJoinTablesModal(fresh, joinCandidate);
    } else {
      this.preJoinGesturePositions = null;
    }
  }

  private openJoinTablesModal(a: CanvasTable, b: CanvasTable): void {
    if (a.id == null || b.id == null) return;
    const ids = [a.id, b.id].sort((x, y) => x - y);
    const busy = this.busyTablesForJoin(ids);
    if (busy.length > 1) {
      this.openJoinAnywayConfirm(ids, busy);
      return;
    }
    this.confirmationModal.set({
      show: true,
      title: 'TABLES.JOIN_TABLES_CONFIRM_TITLE',
      message: 'TABLES.JOIN_TABLES_CONFIRM_MESSAGE',
      messageParams: { tableA: a.name || '?', tableB: b.name || '?' },
      confirmText: 'TABLES.JOIN_TABLES',
      cancelText: 'COMMON.CANCEL',
      confirmBtnClass: 'btn-primary',
      action: 'joinTables',
      joinPairIds: ids,
      allowMultipleOccupied: false,
    });
  }

  // Waiter assignment helpers
  private waiterColors = ['#6366f1', '#ec4899', '#f59e0b', '#10b981', '#3b82f6', '#8b5cf6', '#ef4444', '#14b8a6'];

  /** Owner/admin: can change assignment via user list API (requires user:read). */
  canManageTableAssignments(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'table:write');
  }

  /** Matches `/staff/orders` route guard — show floor-plan → orders shortcuts only when allowed. */
  canOpenStaffOrders(): boolean {
    const role = this.api.getCurrentUser()?.role;
    return role != null && STAFF_ORDERS_ROLES.has(role);
  }

  /**
   * Active order for the selected table, or a joined sibling's active order
   * (free joined tables often have no active_order_id of their own).
   */
  panelStaffOrderTarget = computed((): { orderId: number; tableId: number } | null => {
    const selected = this.selectedTable();
    if (selected?.id == null) return null;
    const selectedOrderId = selected.active_order_id;
    if (selectedOrderId != null && selectedOrderId > 0) {
      return { orderId: selectedOrderId, tableId: selected.id };
    }
    const memberIds = selected.group_member_ids ?? [];
    for (const id of memberIds) {
      if (id == null || id === selected.id) continue;
      const sib = this.tables().find(t => t.id === id);
      const sibOrderId = sib?.active_order_id;
      if (sib?.id != null && sibOrderId != null && sibOrderId > 0) {
        return { orderId: sibOrderId, tableId: sib.id };
      }
    }
    return null;
  });

  getWaiterInitials(table: CanvasTable): string | null {
    const name = table.effective_waiter_name || table.assigned_waiter_name;
    if (!name) return null;
    const parts = name.trim().split(/\s+/);
    if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    return name.substring(0, 2).toUpperCase();
  }

  getWaiterColor(table: CanvasTable): string {
    const id = table.effective_waiter_id || table.assigned_waiter_id || 0;
    return this.waiterColors[id % this.waiterColors.length];
  }

  onCanvasWaiterAssign(event: Event) {
    const select = event.target as HTMLSelectElement;
    const waiterId = select.value ? Number(select.value) : null;
    const table = this.selectedTable();
    if (!table?.id) return;
    this.api.assignWaiterToTable(table.id, waiterId).subscribe({
      next: (res: any) => {
        this.tables.update(tables => tables.map(t =>
          t.id === table.id
            ? { ...t, assigned_waiter_id: res.assigned_waiter_id, assigned_waiter_name: res.assigned_waiter_name, effective_waiter_id: res.assigned_waiter_id, effective_waiter_name: res.assigned_waiter_name }
            : t
        ));
        this.selectedTable.update(st => st ? { ...st, assigned_waiter_id: res.assigned_waiter_id, assigned_waiter_name: res.assigned_waiter_name } : st);
      },
      error: (err: any) => this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'))
    });
  }

  /**
   * Zoom/pan so the current floor’s tables fit in the viewport with padding; empty floor → full canvas at 1×.
   * Used on floor switch, new/remaining floor after delete, reset control, and once on first load.
   */
  private fitViewToCurrentFloorTables(): void {
    const floorId = this.selectedFloorId();
    const floorTables = this.tables().filter(
      t => t.floor_id === floorId || (!t.floor_id && !floorId)
    );
    if (floorTables.length === 0) {
      this.zoomLevel = 1;
      this.panOffset = { x: 0, y: 0 };
      return;
    }
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    for (const t of floorTables) {
      const b = tableCanvasBounds(t);
      minX = Math.min(minX, b.left);
      minY = Math.min(minY, b.top);
      maxX = Math.max(maxX, b.right);
      maxY = Math.max(maxY, b.bottom);
    }
    const pad = this.viewFitPadding;
    const contentW = Math.max(maxX - minX + 2 * pad, 1);
    const contentH = Math.max(maxY - minY + 2 * pad, 1);
    const zoomW = this.canvasWidth / contentW;
    const zoomH = this.canvasHeight / contentH;
    let z = Math.min(zoomW, zoomH, this.maxZoom);
    z = Math.max(z, this.minZoom);
    this.zoomLevel = z;
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    this.panOffset = {
      x: cx - this.canvasWidth / 2,
      y: cy - this.canvasHeight / 2,
    };
  }

  private tryInitialViewFit(): void {
    if (this.initialViewFitDone) return;
    if (!this.tablesSnapshotReceived || !this.floors().length || !this.selectedFloorId()) return;
    this.fitViewToCurrentFloorTables();
    this.initialViewFitDone = true;
  }

  // Zoom and pan methods
  getViewBox(): string {
    const viewWidth = this.canvasWidth / this.zoomLevel;
    const viewHeight = this.canvasHeight / this.zoomLevel;
    // Center the viewport
    const x = (this.canvasWidth - viewWidth) / 2 + this.panOffset.x;
    const y = (this.canvasHeight - viewHeight) / 2 + this.panOffset.y;
    return `${x} ${y} ${viewWidth} ${viewHeight}`;
  }

  /** CSS background-size for the floor grid; follows snap grid when snap is on (#534). */
  canvasGridBackgroundSize(): string {
    const px = this.snapEnabled() ? this.snapGridSize() : 48;
    return `${px}px ${px}px, ${px}px ${px}px, auto`;
  }

  toggleSnapEnabled(): void {
    this.snapEnabled.update(v => !v);
    if (!this.snapEnabled()) {
      this.snapGuides.set([]);
    }
    this.persistSnapPrefs();
  }

  setSnapGridSize(value: unknown): void {
    const n = typeof value === 'string' ? Number(value) : value;
    if (!isValidSnapGridSize(n)) return;
    this.snapGridSize.set(n);
    this.persistSnapPrefs();
  }

  private restoreSnapPrefs(): void {
    try {
      if (typeof window === 'undefined' || !window.localStorage) return;
      const raw = window.localStorage.getItem(TablesCanvasComponent.SNAP_STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as { enabled?: unknown; gridSize?: unknown };
      if (typeof parsed.enabled === 'boolean') {
        this.snapEnabled.set(parsed.enabled);
      }
      if (isValidSnapGridSize(parsed.gridSize)) {
        this.snapGridSize.set(parsed.gridSize);
      }
    } catch {
      /* ignore corrupt prefs */
    }
  }

  private persistSnapPrefs(): void {
    try {
      if (typeof window === 'undefined' || !window.localStorage) return;
      window.localStorage.setItem(
        TablesCanvasComponent.SNAP_STORAGE_KEY,
        JSON.stringify({ enabled: this.snapEnabled(), gridSize: this.snapGridSize() })
      );
    } catch {
      /* ignore quota / private mode */
    }
  }

  private clearSnapGuides(): void {
    if (this.snapGuides().length > 0) {
      this.snapGuides.set([]);
    }
  }

  /** Neighbour centers on the current floor (exclude the object being dragged). */
  private snapAlignTargets(excludeTableId?: number | null, excludeDecorId?: string | null) {
    const targets: Array<{ x: number; y: number }> = [];
    for (const t of this.tablesOnCurrentFloor()) {
      if (excludeTableId != null && t.id === excludeTableId) continue;
      targets.push({ x: t.x_position ?? 0, y: t.y_position ?? 0 });
    }
    for (const d of this.decorationsOnCurrentFloor()) {
      if (excludeDecorId != null && d.id === excludeDecorId) continue;
      targets.push({ x: d.x, y: d.y });
    }
    return targets;
  }

  /**
   * Soft-snap then clamp. Alt/Option disables snap for this move (mouse only).
   */
  private applySoftSnapAndClamp(
    rawX: number,
    rawY: number,
    footprint: { width: number; height: number },
    opts: {
      altKey?: boolean;
      excludeTableId?: number | null;
      excludeDecorId?: string | null;
    } = {}
  ): { x: number; y: number } {
    const snapOn = this.snapEnabled() && !opts.altKey;
    const snapped = softSnapPosition({
      x: rawX,
      y: rawY,
      enabled: snapOn,
      gridSize: this.snapGridSize(),
      alignTargets: snapOn
        ? this.snapAlignTargets(opts.excludeTableId, opts.excludeDecorId)
        : [],
    });
    this.snapGuides.set(snapped.guides);
    return clampCenterToCanvas(
      snapped.x,
      snapped.y,
      footprint.width,
      footprint.height,
      this.canvasWidth,
      this.canvasHeight
    );
  }

  zoomIn() {
    this.setZoom(this.zoomLevel * 1.1);
  }

  zoomOut() {
    this.setZoom(this.zoomLevel / 1.1);
  }

  resetZoom() {
    this.fitViewToCurrentFloorTables();
  }

  private setZoom(level: number) {
    this.zoomLevel = Math.max(this.minZoom, Math.min(this.maxZoom, level));
  }

  onCanvasWheel(event: WheelEvent) {
    // Prevent page zoom, only zoom canvas
    event.preventDefault();

    const zoomFactor = event.deltaY > 0 ? 0.95 : 1.05;
    this.setZoom(this.zoomLevel * zoomFactor);
  }

  // Pinch-to-zoom for touch devices
  onCanvasTouchStart(event: TouchEvent) {
    if (event.touches.length === 2) {
      // Two-finger pinch start
      event.preventDefault();
      const touch1 = event.touches[0];
      const touch2 = event.touches[1];
      this.lastPinchDistance = Math.hypot(
        touch2.clientX - touch1.clientX,
        touch2.clientY - touch1.clientY
      );
    }
  }

  private onPinchMove = (event: TouchEvent) => {
    if (event.touches.length !== 2 || this.lastPinchDistance === 0) return;

    event.preventDefault();
    const touch1 = event.touches[0];
    const touch2 = event.touches[1];
    const currentDistance = Math.hypot(
      touch2.clientX - touch1.clientX,
      touch2.clientY - touch1.clientY
    );

    const scale = currentDistance / this.lastPinchDistance;
    this.setZoom(this.zoomLevel * scale);
    this.lastPinchDistance = currentDistance;
  };

  // Shape palette drag handlers
  onShapeDragStart(event: DragEvent, shape: TableShape) {
    this.draggedShapeId = shape.id;
    event.dataTransfer!.effectAllowed = 'copy';
    event.dataTransfer!.setData('text/plain', shape.id);
    const preview = (event.target as HTMLElement).querySelector('.shape-preview') as HTMLElement;
    if (preview && event.dataTransfer) {
      event.dataTransfer.setDragImage(preview, preview.offsetWidth / 2, preview.offsetHeight / 2);
    }
  }

  onShapeDragEnd() {
    this.draggedShapeId = null;
    this.dragPreview.set(null);
  }

  onCanvasDragOver(event: DragEvent) {
    event.preventDefault();
    event.dataTransfer!.dropEffect = 'copy';
    if (this.draggedShapeId) {
      const shape = this.tableShapes.find(s => s.id === this.draggedShapeId);
      if (shape) {
        const svgPoint = this.getSvgPoint(event.clientX, event.clientY);
        if (svgPoint) {
          this.dragPreview.set({ shape, x: svgPoint.x, y: svgPoint.y });
        }
      }
    }
  }

  onCanvasDrop(event: DragEvent) {
    event.preventDefault();
    this.dragPreview.set(null);
    const shapeId = event.dataTransfer?.getData('text/plain');
    if (!shapeId || !this.selectedFloorId()) return;
    const svgPoint = this.getSvgPoint(event.clientX, event.clientY);
    if (!svgPoint) return;
    const decor = this.decorPalette.find(d => d.id === shapeId);
    if (decor) {
      const { x, y } = clampCenterToCanvas(
        svgPoint.x,
        svgPoint.y,
        decor.width,
        decor.height,
        this.canvasWidth,
        this.canvasHeight
      );
      this.addDecorationAtPosition(decor, x, y);
      this.draggedDecorId = null;
      return;
    }
    const shape = this.tableShapes.find(s => s.id === shapeId);
    if (!shape) return;
    const { x, y } = clampCenterToCanvas(
      svgPoint.x,
      svgPoint.y,
      shape.width,
      shape.height,
      this.canvasWidth,
      this.canvasHeight
    );
    this.addTableAtPosition(shape, x, y);
    this.draggedShapeId = null;
  }

  onShapeTap(shape: TableShape) {
    this.pendingPlacementDecor = null;
    this.pendingPlacementShape = this.pendingPlacementShape?.id === shape.id ? null : shape;
  }

  onDecorDragStart(event: DragEvent, decor: DecorPaletteItem) {
    this.draggedDecorId = decor.id;
    this.pendingPlacementShape = null;
    event.dataTransfer!.effectAllowed = 'copy';
    event.dataTransfer!.setData('text/plain', decor.id);
    const preview = (event.target as HTMLElement).querySelector('.shape-preview') as HTMLElement;
    if (preview && event.dataTransfer) {
      event.dataTransfer.setDragImage(preview, preview.offsetWidth / 2, preview.offsetHeight / 2);
    }
  }

  onDecorDragEnd() {
    this.draggedDecorId = null;
  }

  onDecorTap(decor: DecorPaletteItem) {
    this.pendingPlacementShape = null;
    this.pendingPlacementDecor = this.pendingPlacementDecor?.id === decor.id ? null : decor;
  }

  onDecorTouchStart(event: TouchEvent, decor: DecorPaletteItem) {
    if (event.touches.length !== 1) return;
    event.preventDefault();
    this.pendingPlacementShape = null;
    const touch = event.touches[0];
    const target = event.currentTarget as HTMLElement;
    const clone = target.cloneNode(true) as HTMLElement;
    clone.classList.add('palette-shape-ghost');
    clone.style.position = 'fixed';
    clone.style.left = `${touch.clientX - 30}px`;
    clone.style.top = `${touch.clientY - 30}px`;
    clone.style.pointerEvents = 'none';
    clone.style.zIndex = '9999';
    clone.style.opacity = '0.85';
    document.body.appendChild(clone);
    this.touchDragClone = clone;
    this.draggedDecorId = decor.id;

    const onMove = (e: TouchEvent) => {
      e.preventDefault();
      const t = e.touches[0];
      clone.style.left = `${t.clientX - 30}px`;
      clone.style.top = `${t.clientY - 30}px`;
    };

    const onEnd = (e: TouchEvent) => {
      const t = e.changedTouches[0];
      clone.remove();
      this.touchDragClone = null;
      document.removeEventListener('touchmove', onMove);
      document.removeEventListener('touchend', onEnd);
      document.removeEventListener('touchcancel', onEnd);
      if (!this.selectedFloorId()) {
        this.draggedDecorId = null;
        return;
      }
      const svgPoint = this.getSvgPoint(t.clientX, t.clientY);
      if (svgPoint) {
        const { x, y } = clampCenterToCanvas(
          svgPoint.x,
          svgPoint.y,
          decor.width,
          decor.height,
          this.canvasWidth,
          this.canvasHeight
        );
        this.addDecorationAtPosition(decor, x, y);
      }
      this.draggedDecorId = null;
    };

    document.addEventListener('touchmove', onMove, { passive: false });
    document.addEventListener('touchend', onEnd);
    document.addEventListener('touchcancel', onEnd);
  }

  addDecorationAtPosition(item: DecorPaletteItem, x: number, y: number): void {
    if (!this.selectedFloorId()) return;
    const next = [...this.decorationsOnCurrentFloor(), createDecorationFromPalette(item, x, y)];
    this.setDecorationsOnCurrentFloor(next);
    this.pendingPlacementDecor = null;
  }

  onDecorationMouseDown(event: MouseEvent, decor: FloorDecoration) {
    event.preventDefault();
    event.stopPropagation();
    this.selectedTable.set(null);
    this.joinSelectionIds.set([]);
    this.selectedDecoration.set(decor);
    this.isDraggingDecoration = true;
    this.draggedDecoration = decor;
    document.body.style.userSelect = 'none';
    document.body.style.cursor = 'grabbing';
    const svgPoint = this.getSvgPoint(event.clientX, event.clientY);
    if (svgPoint) {
      this.decorDragOffset = { x: svgPoint.x - decor.x, y: svgPoint.y - decor.y };
    }
  }

  onDecorationTouchStart(event: TouchEvent, decor: FloorDecoration) {
    if (event.touches.length !== 1) return;
    const touch = event.touches[0];
    event.preventDefault();
    this.selectedTable.set(null);
    this.joinSelectionIds.set([]);
    this.selectedDecoration.set(decor);
    this.isDraggingDecoration = true;
    this.draggedDecoration = decor;
    const svgPoint = this.getSvgPoint(touch.clientX, touch.clientY);
    if (svgPoint) {
      this.decorDragOffset = { x: svgPoint.x - decor.x, y: svgPoint.y - decor.y };
    }
  }

  rotateSelectedDecoration(): void {
    const sel = this.selectedDecoration();
    if (!sel) return;
    const nextRot = ((sel.rotation || 0) + 15) % 360;
    this.setDecorationsOnCurrentFloor(
      this.decorationsOnCurrentFloor().map(d =>
        d.id === sel.id ? { ...d, rotation: nextRot } : d
      )
    );
  }

  updateSelectedDecorationSize(width: number | string, height: number | string): void {
    const sel = this.selectedDecoration();
    if (!sel) return;
    const w = Math.max(8, Math.min(800, Number(width) || sel.width));
    const h = Math.max(8, Math.min(800, Number(height) || sel.height));
    this.setDecorationsOnCurrentFloor(
      this.decorationsOnCurrentFloor().map(d =>
        d.id === sel.id ? { ...d, width: w, height: h } : d
      )
    );
  }

  deleteSelectedDecoration(): void {
    const sel = this.selectedDecoration();
    if (!sel) return;
    this.setDecorationsOnCurrentFloor(this.decorationsOnCurrentFloor().filter(d => d.id !== sel.id));
    this.selectedDecoration.set(null);
  }

  private finishDecorationDrag(): void {
    this.isDraggingDecoration = false;
    this.draggedDecoration = null;
    document.body.style.cursor = '';
    document.body.style.userSelect = '';
  }

  onShapeTouchStart(event: TouchEvent, shape: TableShape) {
    if (event.touches.length !== 1) return;
    event.preventDefault();
    const touch = event.touches[0];
    const target = event.currentTarget as HTMLElement;
    const clone = target.cloneNode(true) as HTMLElement;
    clone.classList.add('palette-shape-ghost');
    clone.style.position = 'fixed';
    clone.style.left = `${touch.clientX - 30}px`;
    clone.style.top = `${touch.clientY - 30}px`;
    clone.style.pointerEvents = 'none';
    clone.style.zIndex = '9999';
    clone.style.opacity = '0.85';
    document.body.appendChild(clone);
    this.touchDragClone = clone;
    this.draggedShapeId = shape.id;

    const onMove = (e: TouchEvent) => {
      e.preventDefault();
      const t = e.touches[0];
      clone.style.left = `${t.clientX - 30}px`;
      clone.style.top = `${t.clientY - 30}px`;
      const svgPoint = this.getSvgPoint(t.clientX, t.clientY);
      if (svgPoint) {
        this.dragPreview.set({ shape, x: svgPoint.x, y: svgPoint.y });
      }
    };

    const onEnd = (e: TouchEvent) => {
      const t = e.changedTouches[0];
      clone.remove();
      this.touchDragClone = null;
      this.dragPreview.set(null);
      this.draggedShapeId = null;
      const canvasEl = this.canvasAreaRef?.nativeElement as HTMLElement;
      if (canvasEl) {
        const rect = canvasEl.getBoundingClientRect();
        if (t.clientX >= rect.left && t.clientX <= rect.right &&
            t.clientY >= rect.top && t.clientY <= rect.bottom) {
          const svgPoint = this.getSvgPoint(t.clientX, t.clientY);
          if (svgPoint) {
            const { x, y } = clampCenterToCanvas(
              svgPoint.x,
              svgPoint.y,
              shape.width,
              shape.height,
              this.canvasWidth,
              this.canvasHeight
            );
            this.addTableAtPosition(shape, x, y);
          }
        }
      }
      document.removeEventListener('touchmove', onMove);
      document.removeEventListener('touchend', onEnd);
      document.removeEventListener('touchcancel', onEnd);
    };

    document.addEventListener('touchmove', onMove, { passive: false });
    document.addEventListener('touchend', onEnd);
    document.addEventListener('touchcancel', onEnd);
  }

  private addTableAtPosition(shape: TableShape, x: number, y: number) {
    this.error.set('');
    if (!this.selectedFloorId() || this.floors().length === 0) return;
    const floorId = this.selectedFloorId()!;
    const onFloor = this.tables().filter(t => t.floor_id === floorId || (!t.floor_id && !floorId));
    let placeX = x;
    let placeY = y;
    const probe = {
      x_position: placeX,
      y_position: placeY,
      width: shape.width,
      height: shape.height,
      shape: shape.shape,
    };
    if (onFloor.some(t => tablesFootprintsOverlap(probe, t))) {
      const fallback = findNonOverlappingDefaultPosition(
        onFloor,
        shape.width,
        shape.height,
        shape.shape,
        this.canvasWidth,
        this.canvasHeight
      );
      placeX = fallback.x;
      placeY = fallback.y;
    }
    const tableNumber = this.tables().length + 1;
    const tableName = this.translate.instant('TABLES.DEFAULT_TABLE_NAME', { number: tableNumber });
    this.api.createTable(tableName, floorId).subscribe({
      next: table => {
        this.api.updateTable(table.id!, {
          x_position: placeX,
          y_position: placeY,
          shape: shape.shape,
          width: shape.width,
          height: shape.height,
          seat_count: shape.seats
        }).subscribe({
          next: updated => {
            const canvasTable: CanvasTable = { ...updated, status: 'available' };
            this.tables.update(t => [...t, canvasTable]);
          },
          error: err => this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'))
        });
      },
      error: err => this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'))
    });
  }

  /** Double-click: open staff orders scoped to this table (same as panel link). */
  onTableDoubleClick(event: MouseEvent, table: CanvasTable) {
    event.preventDefault();
    event.stopPropagation();
    this.setTableDragging(false);
    this.resetJoinProximityGesture();
    this.isPanning = false;
    document.body.style.cursor = '';
    document.body.style.userSelect = '';
    if (!this.canOpenStaffOrders() || table.id == null) return;
    void this.router.navigate(['/staff/orders'], {
      queryParams: { focusTableId: table.id, table: table.id },
    });
  }

  onTableMouseDown(event: MouseEvent, table: CanvasTable) {
    event.preventDefault(); // Prevent text selection
    event.stopPropagation();

    if (this.joinPickMode() || event.ctrlKey || event.metaKey) {
      this.toggleTableInJoinSelection(table);
      this.setTableDragging(false);
      return;
    }

    this.joinSelectionIds.set([]);
    this.selectedDecoration.set(null);
    this.selectedTable.set(table);
    this.selectedTableName = table.name;
    this.selectedTableSeats = table.seat_count || 4;

    this.setTableDragging(true, table);
    this.capturePreJoinGestureLayout();
    this.resetJoinProximityGesture();
    document.body.style.userSelect = 'none'; // Prevent text selection globally
    document.body.style.cursor = 'grabbing';

    // Get SVG coordinates using native transformation
    const svgPoint = this.getSvgPoint(event.clientX, event.clientY);
    if (svgPoint) {
      this.dragOffset = {
        x: svgPoint.x - (table.x_position ?? 0),
        y: svgPoint.y - (table.y_position ?? 0)
      };
    }
  }

  // Touch start handler for mobile
  onTableTouchStart(event: TouchEvent, table: CanvasTable) {
    if (event.touches.length !== 1) return; // Only single touch

    const touch = event.touches[0];
    event.preventDefault(); // Prevent scrolling while dragging

    if (this.joinPickMode()) {
      this.toggleTableInJoinSelection(table);
      this.propertiesPanelExpanded = false;
      this.setTableDragging(false);
      return;
    }

    this.joinSelectionIds.set([]);
    this.selectedDecoration.set(null);
    this.selectedTable.set(table);
    this.selectedTableName = table.name;
    this.selectedTableSeats = table.seat_count || 4;
    this.propertiesPanelExpanded = false; // Start collapsed on mobile

    this.setTableDragging(true, table);
    this.capturePreJoinGestureLayout();
    this.resetJoinProximityGesture();

    const svgPoint = this.getSvgPoint(touch.clientX, touch.clientY);
    if (svgPoint) {
      this.dragOffset = {
        x: svgPoint.x - (table.x_position ?? 0),
        y: svgPoint.y - (table.y_position ?? 0)
      };
    }
  }

  // Convert screen coordinates to SVG viewBox coordinates
  private getSvgPoint(clientX: number, clientY: number): { x: number; y: number } | null {
    if (!this.canvasSvgRef?.nativeElement) return null;

    const svg = this.canvasSvgRef.nativeElement;
    const point = svg.createSVGPoint();
    point.x = clientX;
    point.y = clientY;

    // Get the inverse of the screen CTM to convert screen coords to SVG coords
    const ctm = svg.getScreenCTM();
    if (!ctm) return null;

    const svgPoint = point.matrixTransform(ctm.inverse());
    return { x: svgPoint.x, y: svgPoint.y };
  }

  // Canvas mousedown - start panning if not clicking on a table/décor
  onCanvasMouseDown(event: MouseEvent) {
    // Only pan with left mouse button and when not clicking on a table
    if (event.button !== 0) return;
    const target = event.target as HTMLElement;
    if (target.closest('.table-group') || target.closest('.floor-decor')) return;

    // Start panning
    this.isPanning = true;
    this.lastPanPosition = { x: event.clientX, y: event.clientY };
    document.body.style.cursor = 'grabbing';
    event.preventDefault();
  }

  onMouseMove = (event: MouseEvent) => {
    // Handle canvas panning
    if (this.isPanning) {
      const dx = (event.clientX - this.lastPanPosition.x) / this.zoomLevel;
      const dy = (event.clientY - this.lastPanPosition.y) / this.zoomLevel;

      this.panOffset.x -= dx;
      this.panOffset.y -= dy;

      this.lastPanPosition = { x: event.clientX, y: event.clientY };
      return;
    }

    if (this.isDraggingDecoration && this.draggedDecoration) {
      const svgPoint = this.getSvgPoint(event.clientX, event.clientY);
      if (!svgPoint) return;
      const { x, y } = this.applySoftSnapAndClamp(
        svgPoint.x - this.decorDragOffset.x,
        svgPoint.y - this.decorDragOffset.y,
        { width: this.draggedDecoration.width, height: this.draggedDecoration.height },
        { altKey: event.altKey, excludeDecorId: this.draggedDecoration.id }
      );
      const id = this.draggedDecoration.id;
      this.setDecorationsOnCurrentFloor(
        this.decorationsOnCurrentFloor().map(d => (d.id === id ? { ...d, x, y } : d))
      );
      this.draggedDecoration = { ...this.draggedDecoration, x, y };
      return;
    }

    // Handle table dragging
    if (!this.isDragging || !this.draggedTable) return;

    const svgPoint = this.getSvgPoint(event.clientX, event.clientY);
    if (!svgPoint) return;

    const { x: clampedX, y: clampedY } = this.applySoftSnapAndClamp(
      svgPoint.x - this.dragOffset.x,
      svgPoint.y - this.dragOffset.y,
      {
        width: this.draggedTable.width ?? 100,
        height: this.draggedTable.height ?? 70,
      },
      { altKey: event.altKey, excludeTableId: this.draggedTable.id }
    );

    const tid = this.draggedTable.id;
    if (tid != null) {
      this.tables.update(tables =>
        tables.map(t =>
          t.id === tid ? { ...t, x_position: clampedX, y_position: clampedY } : t
        )
      );
      this.markLayoutDirty();
      this.updateJoinProximityDuringDrag(tid);
    }
  };

  onMouseUp = () => {
    // Stop panning
    if (this.isPanning) {
      this.isPanning = false;
      document.body.style.cursor = '';
      return;
    }

    if (this.isDraggingDecoration) {
      this.clearSnapGuides();
      this.finishDecorationDrag();
      return;
    }

    if (this.isDragging && this.draggedTable) {
      this.clearSnapGuides();
      this.finishTableDragInteraction();
      return;
    }

    this.clearSnapGuides();
    this.setTableDragging(false);
  };

  // Touch move handler for mobile dragging and pinch-to-zoom
  onTouchMove = (event: TouchEvent) => {
    // Handle pinch-to-zoom with 2 fingers
    if (event.touches.length === 2 && this.lastPinchDistance > 0) {
      event.preventDefault();
      const touch1 = event.touches[0];
      const touch2 = event.touches[1];
      const currentDistance = Math.hypot(
        touch2.clientX - touch1.clientX,
        touch2.clientY - touch1.clientY
      );

      const scale = currentDistance / this.lastPinchDistance;
      this.setZoom(this.zoomLevel * scale);
      this.lastPinchDistance = currentDistance;
      return;
    }

    if (this.isDraggingDecoration && this.draggedDecoration && event.touches.length === 1) {
      event.preventDefault();
      const touch = event.touches[0];
      const svgPoint = this.getSvgPoint(touch.clientX, touch.clientY);
      if (!svgPoint) return;
      const { x, y } = this.applySoftSnapAndClamp(
        svgPoint.x - this.decorDragOffset.x,
        svgPoint.y - this.decorDragOffset.y,
        { width: this.draggedDecoration.width, height: this.draggedDecoration.height },
        { excludeDecorId: this.draggedDecoration.id }
      );
      const id = this.draggedDecoration.id;
      this.setDecorationsOnCurrentFloor(
        this.decorationsOnCurrentFloor().map(d => (d.id === id ? { ...d, x, y } : d))
      );
      this.draggedDecoration = { ...this.draggedDecoration, x, y };
      return;
    }

    // Handle single-finger table drag
    if (!this.isDragging || !this.draggedTable) return;
    if (event.touches.length !== 1) return;

    event.preventDefault(); // Prevent scrolling while dragging

    const touch = event.touches[0];
    const svgPoint = this.getSvgPoint(touch.clientX, touch.clientY);
    if (!svgPoint) return;

    const { x: clampedX, y: clampedY } = this.applySoftSnapAndClamp(
      svgPoint.x - this.dragOffset.x,
      svgPoint.y - this.dragOffset.y,
      {
        width: this.draggedTable.width ?? 100,
        height: this.draggedTable.height ?? 70,
      },
      { excludeTableId: this.draggedTable.id }
    );

    const tid = this.draggedTable.id;
    if (tid != null) {
      this.tables.update(tables =>
        tables.map(t =>
          t.id === tid ? { ...t, x_position: clampedX, y_position: clampedY } : t
        )
      );
      this.markLayoutDirty();
      this.updateJoinProximityDuringDrag(tid);
    }
  };

  // Touch end handler for mobile
  onTouchEnd = () => {
    this.clearSnapGuides();
    if (this.isDraggingDecoration) {
      this.finishDecorationDrag();
    } else if (this.isDragging && this.draggedTable) {
      this.finishTableDragInteraction();
    } else {
      this.setTableDragging(false);
      this.resetJoinProximityGesture();
    }
    this.lastPinchDistance = 0; // Reset pinch tracking
  };

  onCanvasClick(event: MouseEvent) {
    const target = event.target as HTMLElement;
    if (target.closest('.table-group') || target.closest('.floor-decor')) return;
    // Tap-to-place: if a shape is pending, place it at click position
    if (this.pendingPlacementShape) {
      const svgPoint = this.getSvgPoint(event.clientX, event.clientY);
      if (svgPoint) {
        const shape = this.pendingPlacementShape;
        const { x, y } = clampCenterToCanvas(
          svgPoint.x,
          svgPoint.y,
          shape.width,
          shape.height,
          this.canvasWidth,
          this.canvasHeight
        );
        this.addTableAtPosition(shape, x, y);
      }
      this.pendingPlacementShape = null;
      return;
    }
    if (this.pendingPlacementDecor) {
      const svgPoint = this.getSvgPoint(event.clientX, event.clientY);
      if (svgPoint) {
        const decor = this.pendingPlacementDecor;
        const { x, y } = clampCenterToCanvas(
          svgPoint.x,
          svgPoint.y,
          decor.width,
          decor.height,
          this.canvasWidth,
          this.canvasHeight
        );
        this.addDecorationAtPosition(decor, x, y);
      }
      this.pendingPlacementDecor = null;
      return;
    }
    this.selectedTable.set(null);
    this.selectedDecoration.set(null);
  }

  /** Keeps canvas labels and panel title in sync while typing; persistence still runs on blur. */
  onSelectedTableNameInput(name: string): void {
    const id = this.selectedTable()?.id;
    if (id == null) return;
    this.tables.update(ts => ts.map(t => (t.id === id ? { ...t, name } : t)));
    this.selectedTable.update(st => (st && st.id === id ? { ...st, name } : st));
  }

  updateSelectedTable() {
    const table = this.selectedTable();
    if (!table?.id) return;

    this.error.set('');
    this.api.updateTable(table.id, {
      name: this.selectedTableName,
      seat_count: this.selectedTableSeats
    }).subscribe({
      next: updated => {
        // IMPORTANT:
        // Do not overwrite local layout fields (x/y/shape/etc) with the server response.
        // Otherwise, if the user has unsaved drag changes, editing properties would "jump"
        // back to the DB-stored position (often the initial center).
        this.tables.update(tables =>
          tables.map(t => {
            if (t.id !== updated.id) return t;
            return {
              ...t,
              name: updated.name,
              seat_count: updated.seat_count
            };
          })
        );
        this.selectedTable.update(t => {
          if (!t) return null;
          return {
            ...t,
            name: updated.name,
            seat_count: updated.seat_count
          };
        });
      },
      error: err => this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'))
    });
  }

  deleteSelectedTable() {
    const table = this.selectedTable();
    if (!table?.id) return;

    this.confirmationModal.set({
      show: true,
      title: 'TABLES.DELETE_TABLE',
      message: 'TABLES.DELETE_TABLE_CONFIRM',
      confirmText: 'COMMON.DELETE',
      cancelText: 'COMMON.CANCEL',
      confirmBtnClass: 'btn-danger',
      action: 'deleteTable'
    });
  }

  private confirmDeleteTable() {
    const table = this.selectedTable();
    if (!table?.id) return;

    const runDelete = () => {
      this.error.set('');
      this.api.deleteTable(table.id!).subscribe({
        next: () => {
          this.tables.update(tables => tables.filter(t => t.id !== table.id));
          this.selectedTable.set(null);
        },
        error: err => {
          const d = err.error?.detail;
          const code =
            d && typeof d === 'object' && !Array.isArray(d) && 'code' in d
              ? (d as { code?: string }).code
              : undefined;
          if (err.status === 400 && code === 'table_has_orders') {
            this.confirmationModal.update(m => ({ ...m, show: false }));
            this.reassignTableModal.set(table);
            const other = this.tables().filter(t => t.id !== table.id);
            this.reassignTargetTableId.set(other.length > 0 ? other[0].id ?? null : null);
          } else {
            this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'));
          }
        },
      });
    };
    if (!this.hasUnsavedChanges()) {
      runDelete();
      return;
    }
    void this.flushLayoutSave().then(ok => {
      if (ok) runDelete();
    });
  }

  cancelReassign() {
    this.reassignTableModal.set(null);
    this.reassignTargetTableId.set(null);
  }

  doReassignAndDelete() {
    const table = this.reassignTableModal();
    const targetId = this.reassignTargetTableId();
    if (!table?.id || targetId == null) return;
    const proceed = () => {
      this.api.deleteTable(table.id!, targetId).subscribe({
        next: () => {
          this.tables.update(tables => tables.filter(t => t.id !== table.id));
          this.selectedTable.set(null);
          this.cancelReassign();
        },
        error: err => this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED')),
      });
    };
    if (!this.hasUnsavedChanges()) {
      proceed();
      return;
    }
    void this.flushLayoutSave().then(ok => {
      if (ok) proceed();
    });
  }

  onConfirmationConfirm() {
    const m = this.confirmationModal();
    const action = m.action;
    if (action === 'deleteFloor') {
      this.confirmDeleteFloor();
    } else if (action === 'deleteTable') {
      this.confirmDeleteTable();
    } else if (action === 'joinTables' && m.joinPairIds && m.joinPairIds.length >= 2) {
      const ids = m.joinPairIds;
      const allowMultipleOccupied = !!m.allowMultipleOccupied;
      const proceed = () => {
        this.error.set('');
        this.preparePostJoinDockLayout(ids);
        this.api.createTableGroup(ids, { allowMultipleOccupied }).subscribe({
          next: () => {
            this.joinSelectionIds.set([]);
            this.joinPickMode.set(false);
            this.loadData();
          },
          error: (err: { error?: { detail?: string } }) => {
            this.pendingPostJoinLayoutApply = null;
            this.restorePreJoinGestureLayoutFromSnapshot();
            this.preJoinGesturePositions = null;
            this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'));
          },
        });
      };
      if (!this.hasUnsavedChanges()) {
        proceed();
      } else {
        void this.flushLayoutSave().then(ok => {
          if (ok) proceed();
          else {
            this.pendingPostJoinLayoutApply = null;
            this.restorePreJoinGestureLayoutFromSnapshot();
            this.preJoinGesturePositions = null;
          }
        });
      }
      // Do not call `onConfirmationCancel()` here — it would clear dock apply / snapshot
      // before `loadData()` places the joined pair.
      this.confirmationModal.update(modal => ({
        ...modal,
        show: false,
        action: null,
        joinPairIds: undefined,
        messageParams: undefined,
      }));
      return;
    }
    this.onConfirmationCancel();
  }

  onConfirmationCancel() {
    const m = this.confirmationModal();
    if (m.action === 'joinTables') {
      this.restorePreJoinGestureLayoutFromSnapshot();
    }
    this.preJoinGesturePositions = null;
    this.pendingPostJoinLayoutApply = null;
    this.confirmationModal.update(modal => ({
      ...modal,
      show: false,
      action: null,
      joinPairIds: undefined,
      messageParams: undefined,
    }));
  }

  private markLayoutDirty(): void {
    this.layoutMutationEpoch++;
    this.hasUnsavedChanges.set(true);
    this.scheduleLayoutAutoSave();
  }

  private clearLayoutAutoSaveTimer(): void {
    if (this.layoutAutoSaveTimer != null) {
      clearTimeout(this.layoutAutoSaveTimer);
      this.layoutAutoSaveTimer = null;
    }
  }

  private scheduleLayoutAutoSave(): void {
    this.clearLayoutAutoSaveTimer();
    this.layoutAutoSaveTimer = setTimeout(() => {
      this.layoutAutoSaveTimer = null;
      void this.flushLayoutSave();
    }, this.layoutAutoSaveDebounceMs);
  }

  /** Persists current-floor table positions; coalesces with other callers via `layoutSaveTail`. */
  flushLayoutSave(): Promise<boolean> {
    this.clearLayoutAutoSaveTimer();
    const p = this.layoutSaveTail.then(() => this.performOneLayoutSaveRound());
    this.layoutSaveTail = p.then(
      () => {},
      () => {}
    );
    return p;
  }

  private async performOneLayoutSaveRound(): Promise<boolean> {
    if (!this.hasUnsavedChanges()) return true;
    const epochAtStart = this.layoutMutationEpoch;
    const tables = this.tablesOnCurrentFloor().filter(t => t.id != null);
    const floorId = this.selectedFloorId();
    const decorations = this.decorationsOnCurrentFloor();
    try {
      const jobs: Promise<unknown>[] = tables.map(t =>
        firstValueFrom(
          this.api.updateTable(t.id!, {
            x_position: t.x_position,
            y_position: t.y_position,
          })
        )
      );
      if (floorId != null) {
        jobs.push(
          firstValueFrom(
            this.api.updateFloor(floorId, { decorations })
          )
        );
      }
      if (jobs.length === 0) {
        this.hasUnsavedChanges.set(false);
        return true;
      }
      await Promise.all(jobs);
    } catch (err: unknown) {
      this.error.set(
        this.apiErr.fromHttpError(err as HttpErrorResponse | { error?: unknown; status?: number }, 'COMMON.API_REQUEST_FAILED')
      );
      return false;
    }
    if (this.layoutMutationEpoch !== epochAtStart) {
      return this.performOneLayoutSaveRound();
    }
    this.error.set('');
    this.hasUnsavedChanges.set(false);
    return true;
  }

  saveAllPositions(): void {
    void this.flushLayoutSave();
  }

}
