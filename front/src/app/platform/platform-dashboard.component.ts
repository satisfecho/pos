import { Component, inject, OnDestroy, OnInit, signal, ChangeDetectionStrategy } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { AgGridAngular } from 'ag-grid-angular';
import {
  CellClickedEvent,
  ColDef,
  ModuleRegistry,
  ClientSideRowModelModule,
  TextFilterModule,
  NumberFilterModule,
  DateFilterModule,
  PaginationModule,
  QuickFilterModule,
  themeQuartz,
  ICellRendererParams,
} from 'ag-grid-community';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import {
  ApiService,
  PlatformActiveTenant,
  PlatformInfo,
  PlatformMetrics,
  PlatformSignupAttributionResponse,
  PlatformTenantSummary,
  PlatformUsageDay,
} from '../services/api.service';

type UsageDays = 7 | 30 | 90 | 365 | 1095;
type AttributionDays = 7 | 30 | 90;

ModuleRegistry.registerModules([
  ClientSideRowModelModule,
  TextFilterModule,
  NumberFilterModule,
  DateFilterModule,
  PaginationModule,
  QuickFilterModule,
]);

@Component({
  selector: 'app-platform-dashboard',
  standalone: true,
  imports: [RouterLink, TranslatePipe, TranslateDirective, AgGridAngular],
  template: `
    <div class="platform-page">
      <header class="platform-header">
        <div>
          <h1>{{ 'PLATFORM_DASHBOARD.TITLE' | translate }}</h1>
          @if (profile()?.email) {
            <p class="platform-subtitle">{{ 'PLATFORM_DASHBOARD.SIGNED_IN_AS' | translate }} {{ profile()!.email }}</p>
          }
        </div>
        <div class="header-actions">
          <a routerLink="/platform/settings" class="btn-link">
            {{ 'PLATFORM_SETTINGS.NAV' | translate }}
          </a>
          <a routerLink="/platform/feature-digest" class="btn-link">
            {{ 'PLATFORM_DIGEST.NAV' | translate }}
          </a>
          <a routerLink="/platform/signup-congrats" class="btn-link">
            {{ 'PLATFORM_CONGRATS.NAV' | translate }}
          </a>
          <button type="button" class="btn-logout" (click)="logout()">
            {{ 'PLATFORM_DASHBOARD.LOGOUT' | translate }}
          </button>
        </div>
      </header>

      @if (loading()) {
        <p class="platform-muted">{{ 'COMMON.LOADING' | translate }}</p>
      } @else if (error()) {
        <p class="platform-error">{{ error() | translate }}</p>
      } @else if (metrics()) {
        <section class="metrics-grid">
          <article class="metric-card" data-metric="tenant_count">
            <h2>{{ 'PLATFORM_DASHBOARD.TENANT_COUNT' | translate }}</h2>
            <p class="metric-value">{{ metrics()!.tenant_count }}</p>
          </article>
          <article class="metric-card" data-metric="signups_30d">
            <h2>{{ 'PLATFORM_DASHBOARD.SIGNUPS_30D' | translate }}</h2>
            <p class="metric-value">{{ metrics()!.signups_last_30_days }}</p>
          </article>
          <article class="metric-card" data-metric="logins_total">
            <h2>{{ 'PLATFORM_DASHBOARD.LOGINS_TOTAL' | translate }}</h2>
            <p class="metric-value">{{ metrics()!.logins_total }}</p>
          </article>
          <article class="metric-card" data-metric="last_login">
            <h2>{{ 'PLATFORM_DASHBOARD.LAST_LOGIN' | translate }}</h2>
            <p class="metric-value metric-value-sm">
              @if (metrics()!.last_login_at) {
                {{ formatDate(metrics()!.last_login_at!) }}
              } @else {
                {{ 'PLATFORM_DASHBOARD.NO_LOGINS' | translate }}
              }
            </p>
          </article>
          <article class="metric-card" data-metric="logins_24h">
            <h2>{{ 'PLATFORM_DASHBOARD.LOGINS_24H' | translate }}</h2>
            <p class="metric-value">{{ metrics()!.logins_last_24_hours }}</p>
          </article>
          <article class="metric-card" data-metric="logins_7d">
            <h2>{{ 'PLATFORM_DASHBOARD.LOGINS_7D' | translate }}</h2>
            <p class="metric-value">{{ metrics()!.logins_last_7_days }}</p>
          </article>
        </section>

        <section class="platform-section usage-section" data-testid="usage-chart">
          <div class="usage-head">
            <h2>{{ 'PLATFORM_DASHBOARD.USAGE_OVER_TIME' | translate }}</h2>
            <div class="usage-period" role="group" [attr.aria-label]="'PLATFORM_DASHBOARD.USAGE_PERIOD' | translate">
              @for (d of usagePeriods; track d) {
                <button
                  type="button"
                  class="period-btn"
                  [class.active]="usageDays() === d"
                  [attr.data-testid]="'usage-days-' + d"
                  [attr.aria-pressed]="usageDays() === d"
                  (click)="setUsageDays(d)"
                  [disabled]="usageLoading()"
                >
                  {{ ('PLATFORM_DASHBOARD.USAGE_DAYS_' + d) | translate }}
                </button>
              }
            </div>
          </div>
          <p class="platform-muted section-hint">
            @if (usageDays() > 90) {
              {{ 'PLATFORM_DASHBOARD.USAGE_MONTHLY_HINT' | translate }}
            } @else {
              {{ 'PLATFORM_DASHBOARD.USAGE_DAILY_HINT' | translate }}
            }
          </p>
          @if (usageLoading() && usageSeries().length === 0) {
            <p class="platform-muted">{{ 'COMMON.LOADING' | translate }}</p>
          } @else if (usageSeries().length === 0) {
            <p class="platform-muted">{{ 'PLATFORM_DASHBOARD.USAGE_EMPTY' | translate }}</p>
          } @else {
            <div class="usage-legend">
              <span class="legend-item legend-logins">{{ 'PLATFORM_DASHBOARD.USAGE_LOGINS' | translate }}</span>
              <span class="legend-item legend-signups">{{ 'PLATFORM_DASHBOARD.USAGE_SIGNUPS' | translate }}</span>
            </div>
            <div class="usage-graph-wrap" [class.usage-loading]="usageLoading()">
              <svg
                class="usage-graph"
                [attr.viewBox]="'0 0 ' + chartWidth + ' ' + chartHeight"
                preserveAspectRatio="xMidYMid meet"
                role="img"
                [attr.aria-label]="'PLATFORM_DASHBOARD.USAGE_OVER_TIME' | translate"
              >
                <defs>
                  <linearGradient id="usageLoginsGrad" x1="0" y1="1" x2="0" y2="0">
                    <stop offset="0%" stop-color="var(--color-primary, #0d9488)" stop-opacity="0.18"/>
                    <stop offset="100%" stop-color="var(--color-primary, #0d9488)" stop-opacity="0.02"/>
                  </linearGradient>
                </defs>
                @for (tick of usageYLabels(); track tick.y) {
                  <line
                    class="usage-grid"
                    [attr.x1]="chartPad.left"
                    [attr.x2]="chartWidth - chartPad.right"
                    [attr.y1]="tick.y"
                    [attr.y2]="tick.y"
                  />
                  <text class="usage-y-label" [attr.x]="chartPad.left - 6" [attr.y]="tick.y + 4" text-anchor="end">
                    {{ tick.value }}
                  </text>
                }
                @for (tick of usageXLabels(); track tick.date) {
                  <text
                    class="usage-x-label"
                    [attr.x]="tick.x"
                    [attr.y]="chartHeight - 6"
                    [attr.text-anchor]="tick.anchor"
                  >
                    {{ tick.label }}
                  </text>
                }
                <path [attr.d]="loginsAreaPath()" fill="url(#usageLoginsGrad)" />
                <polyline [attr.points]="loginsLinePoints()" class="usage-line usage-line-logins" fill="none" />
                <polyline [attr.points]="signupsLinePoints()" class="usage-line usage-line-signups" fill="none" />
              </svg>
            </div>
          }
        </section>

        <section class="platform-section" data-testid="top-active-tenants">
          <h2>{{ 'PLATFORM_DASHBOARD.TOP_ACTIVE' | translate }}</h2>
          <p class="platform-muted section-hint">
            {{ 'PLATFORM_DASHBOARD.TOP_ACTIVE_HINT' | translate:{ days: usageDays() } }}
          </p>
          @if (topActive().length === 0) {
            <p class="platform-muted">{{ 'PLATFORM_DASHBOARD.TOP_ACTIVE_EMPTY' | translate }}</p>
          } @else {
            <ol class="top-active-list">
              @for (row of topActive(); track row.id; let i = $index) {
                <li class="top-active-item">
                  <span class="top-rank">{{ i + 1 }}</span>
                  <div class="top-main">
                    <a [routerLink]="['/platform/tenants', row.id]" class="tenant-link">{{ row.name }}</a>
                    @if (row.owner_email) {
                      <a class="top-owner" [href]="'mailto:' + row.owner_email">{{ row.owner_name || row.owner_email }}</a>
                    }
                  </div>
                  <div class="top-stats">
                    <span class="activity-count" data-testid="top-login-count">{{ row.login_count }}</span>
                    <span class="activity-last">
                      @if (row.last_login_at) {
                        {{ formatShortDate(row.last_login_at) }}
                      } @else {
                        —
                      }
                    </span>
                  </div>
                </li>
              }
            </ol>
          }
        </section>

        <section class="platform-section" data-testid="signup-attribution">
          <div class="usage-head">
            <h2>{{ 'PLATFORM_DASHBOARD.SIGNUP_SOURCES' | translate }}</h2>
            <div class="usage-period" role="group" [attr.aria-label]="'PLATFORM_DASHBOARD.ATTR_PERIOD' | translate">
              @for (d of attributionPeriods; track d) {
                <button
                  type="button"
                  class="period-btn"
                  [class.active]="attributionDays() === d"
                  [attr.data-testid]="'attr-days-' + d"
                  [attr.aria-pressed]="attributionDays() === d"
                  (click)="setAttributionDays(d)"
                  [disabled]="attributionLoading()"
                >
                  {{ ('PLATFORM_DASHBOARD.USAGE_DAYS_' + d) | translate }}
                </button>
              }
            </div>
          </div>
          <p class="platform-muted section-hint">{{ 'PLATFORM_DASHBOARD.SIGNUP_SOURCES_HINT' | translate }}</p>
          @if (attributionLoading() && !attribution()) {
            <p class="platform-muted">{{ 'COMMON.LOADING' | translate }}</p>
          } @else if (attribution()) {
            <div class="attr-summary">
              <span>{{ 'PLATFORM_DASHBOARD.ATTR_SIGNUPS' | translate }}: <strong>{{ attribution()!.signup_total }}</strong></span>
              <span>{{ 'PLATFORM_DASHBOARD.ATTR_VISITS' | translate }}: <strong>{{ attribution()!.visit_total }}</strong></span>
              <span>
                {{ 'PLATFORM_DASHBOARD.ATTR_CONVERSION' | translate }}:
                <strong>
                  @if (attribution()!.conversion_percent != null) {
                    {{ attribution()!.conversion_percent }}%
                  } @else {
                    —
                  }
                </strong>
              </span>
            </div>
            <div class="attr-bars" data-testid="attr-category-bars">
              @for (row of attribution()!.by_category; track row.category) {
                <div class="attr-bar-row">
                  <span class="attr-bar-label">{{ ('PLATFORM_DASHBOARD.ATTR_CAT_' + row.category.toUpperCase()) | translate }}</span>
                  <div class="attr-bar-track">
                    <div
                      class="attr-bar-fill"
                      [style.width.%]="categoryBarPercent(row.signups)"
                    ></div>
                  </div>
                  <span class="attr-bar-count">{{ row.signups }}</span>
                </div>
              }
            </div>
            <div class="attr-tables">
              <div class="table-wrap">
                <h3>{{ 'PLATFORM_DASHBOARD.ATTR_SOURCES_TABLE' | translate }}</h3>
                @if (attribution()!.sources.length === 0) {
                  <p class="platform-muted">{{ 'PLATFORM_DASHBOARD.ATTR_EMPTY' | translate }}</p>
                } @else {
                  <table class="platform-table">
                    <thead>
                      <tr>
                        <th>{{ 'PLATFORM_DASHBOARD.ATTR_SOURCE_NAME' | translate }}</th>
                        <th>{{ 'PLATFORM_DASHBOARD.ATTR_SIGNUPS' | translate }}</th>
                        <th>%</th>
                      </tr>
                    </thead>
                    <tbody>
                      @for (row of attribution()!.sources; track row.name) {
                        <tr>
                          <td>{{ row.name }}</td>
                          <td>{{ row.signups }}</td>
                          <td>{{ row.percent }}</td>
                        </tr>
                      }
                    </tbody>
                  </table>
                }
              </div>
              <div class="table-wrap">
                <h3>{{ 'PLATFORM_DASHBOARD.ATTR_TOP_REFERRERS' | translate }}</h3>
                @if (attribution()!.top_referrers.length === 0) {
                  <p class="platform-muted">{{ 'PLATFORM_DASHBOARD.ATTR_EMPTY' | translate }}</p>
                } @else {
                  <table class="platform-table">
                    <thead>
                      <tr>
                        <th>{{ 'PLATFORM_DASHBOARD.ATTR_REFERRER' | translate }}</th>
                        <th>{{ 'PLATFORM_DASHBOARD.ATTR_SIGNUPS' | translate }}</th>
                      </tr>
                    </thead>
                    <tbody>
                      @for (row of attribution()!.top_referrers; track row.host) {
                        <tr>
                          <td>{{ row.host }}</td>
                          <td>{{ row.signups }}</td>
                        </tr>
                      }
                    </tbody>
                  </table>
                }
              </div>
            </div>
          }
        </section>

        <section class="platform-section">
          <div class="section-head">
            <div>
              <h2>{{ 'PLATFORM_DASHBOARD.ALL_TENANTS' | translate }}</h2>
              <p class="platform-muted section-hint">{{ 'PLATFORM_DASHBOARD.ALL_TENANTS_HINT' | translate }}</p>
            </div>
            <label class="tenant-filter">
              <span class="sr-only">{{ 'PLATFORM_DASHBOARD.FILTER_TENANTS' | translate }}</span>
              <input
                type="search"
                data-testid="tenant-filter"
                [placeholder]="'PLATFORM_DASHBOARD.FILTER_PLACEHOLDER' | translate"
                [value]="quickFilter()"
                (input)="onQuickFilter($event)"
              />
            </label>
          </div>
          @if (tenants().length === 0) {
            <p class="platform-muted">{{ 'PLATFORM_DASHBOARD.NO_TENANTS' | translate }}</p>
          } @else {
            <div class="tenants-grid-wrap" data-testid="tenants-grid">
              <ag-grid-angular
                class="tenants-grid"
                style="width: 100%; height: 560px;"
                [theme]="gridTheme"
                [rowHeight]="48"
                [rowData]="tenants()"
                [columnDefs]="columnDefs"
                [defaultColDef]="defaultColDef"
                [quickFilterText]="quickFilter()"
                [pagination]="true"
                [paginationPageSize]="500"
                [paginationPageSizeSelector]="[100, 250, 500, 1000]"
                [animateRows]="true"
                [suppressCellFocus]="true"
                (cellClicked)="onTenantGridCellClicked($event)"
              />
            </div>
          }
        </section>

        <section class="platform-section">
          <h2>{{ 'PLATFORM_DASHBOARD.RECENT_LOGINS' | translate }}</h2>
          @if (metrics()!.recent_logins.length === 0) {
            <p class="platform-muted">{{ 'PLATFORM_DASHBOARD.NO_LOGINS' | translate }}</p>
          } @else {
            <div class="table-wrap">
              <table class="platform-table recent-logins-table">
                <thead>
                  <tr>
                    <th>{{ 'PLATFORM_DASHBOARD.COL_TIME' | translate }}</th>
                    <th>{{ 'PLATFORM_DASHBOARD.COL_EMAIL' | translate }}</th>
                    <th>{{ 'PLATFORM_DASHBOARD.COL_ROLE' | translate }}</th>
                    <th>{{ 'PLATFORM_DASHBOARD.COL_TENANT' | translate }}</th>
                    <th>{{ 'PLATFORM_DASHBOARD.COL_SCOPE' | translate }}</th>
                  </tr>
                </thead>
                <tbody>
                  @for (row of metrics()!.recent_logins; track row.logged_in_at) {
                    <tr>
                      <td>{{ formatDate(row.logged_in_at) }}</td>
                      <td class="cell-ellipsis" [title]="row.user_email || ''">{{ row.user_email ?? '—' }}</td>
                      <td>{{ row.role ?? '—' }}</td>
                      <td>
                        @if (row.tenant_id) {
                          <a [routerLink]="['/platform/tenants', row.tenant_id]">
                            {{ row.tenant_name || row.tenant_id }}
                          </a>
                        } @else {
                          —
                        }
                      </td>
                      <td>{{ row.login_scope ?? '—' }}</td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
          }
        </section>
      }
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Default,
  styles: [`
    .platform-page {
      min-height: 100vh;
      padding: var(--space-6);
      background: var(--color-bg);
      color: var(--color-text);
      max-width: 1200px;
      margin: 0 auto;
      box-sizing: border-box;
    }
    .platform-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: var(--space-4);
      margin-bottom: var(--space-6);
    }
    .platform-header h1 { font-size: 1.5rem; font-weight: 600; margin: 0; }
    .platform-subtitle { color: var(--color-text-muted); font-size: 0.9375rem; margin: var(--space-1) 0 0; }
    .header-actions {
      display: flex;
      align-items: center;
      gap: var(--space-3);
      flex-wrap: wrap;
    }
    .btn-link {
      padding: var(--space-2) var(--space-3);
      color: var(--color-primary, #0b5fff);
      text-decoration: none;
      font-size: 0.9375rem;
    }
    .btn-logout {
      padding: var(--space-2) var(--space-4);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      background: var(--color-surface);
      cursor: pointer;
    }
    .metrics-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
      gap: var(--space-4);
      margin-bottom: var(--space-8);
    }
    .metric-card {
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      padding: var(--space-5);
      box-shadow: var(--shadow-sm);
    }
    .metric-card h2 {
      font-size: 0.875rem;
      font-weight: 500;
      color: var(--color-text-muted);
      margin: 0 0 var(--space-2);
    }
    .metric-value { font-size: 2rem; font-weight: 600; margin: 0; }
    .metric-value-sm { font-size: 1.125rem; line-height: 1.35; word-break: break-word; }
    .platform-section { margin-bottom: var(--space-8); }
    .platform-section h2 { font-size: 1.125rem; margin: 0 0 var(--space-2); }
    .section-hint { margin: 0 0 var(--space-3); font-size: 0.875rem; }
    .section-head {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-end;
      gap: var(--space-3);
      margin-bottom: var(--space-3);
    }
    .usage-head {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: var(--space-3);
      margin-bottom: var(--space-2);
    }
    .usage-head h2 { margin-bottom: 0; }
    .usage-period {
      display: inline-flex;
      flex-wrap: wrap;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      overflow: hidden;
      background: var(--color-surface);
    }
    .period-btn {
      border: 0;
      background: transparent;
      color: var(--color-text-muted);
      font: inherit;
      font-size: 0.8125rem;
      padding: 0.4rem 0.7rem;
      cursor: pointer;
      border-right: 1px solid var(--color-border);
    }
    .period-btn:last-child { border-right: 0; }
    .period-btn.active {
      background: var(--color-primary, #0d9488);
      color: var(--color-on-primary, #fff);
    }
    .period-btn:disabled { opacity: 0.6; cursor: wait; }
    .usage-legend {
      display: flex;
      gap: var(--space-4);
      margin-bottom: var(--space-2);
      font-size: 0.8125rem;
      color: var(--color-text-muted);
    }
    .legend-item::before {
      content: '';
      display: inline-block;
      width: 0.75rem;
      height: 0.2rem;
      margin-right: 0.4rem;
      vertical-align: middle;
      border-radius: 999px;
    }
    .legend-logins::before { background: var(--color-primary, #0d9488); }
    .legend-signups::before { background: var(--color-warning, #d97706); }
    .usage-graph-wrap {
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      padding: var(--space-3) var(--space-2) var(--space-2);
      box-shadow: var(--shadow-sm);
    }
    .usage-graph-wrap.usage-loading { opacity: 0.55; }
    .usage-graph { width: 100%; height: auto; display: block; }
    .usage-grid { stroke: var(--color-border); stroke-width: 1; }
    .usage-y-label,
    .usage-x-label {
      fill: var(--color-text-muted);
      font-size: 10px;
    }
    .usage-line { stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
    .usage-line-logins { stroke: var(--color-primary, #0d9488); }
    .usage-line-signups { stroke: var(--color-warning, #d97706); stroke-dasharray: 4 3; }
    .tenant-filter {
      display: block;
      width: min(100%, 22rem);
    }
    .tenant-filter input {
      width: 100%;
      min-width: 0;
      padding: 0.45rem 0.7rem;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      background: var(--color-surface);
      color: var(--color-text);
      font-size: 0.875rem;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      border: 0;
    }
    .tenants-grid-wrap {
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow-sm);
      overflow: hidden;
    }
    .top-active-list {
      list-style: none;
      margin: 0;
      padding: 0;
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow-sm);
      overflow: hidden;
    }
    .top-active-item {
      display: grid;
      grid-template-columns: 2rem 1fr auto;
      gap: var(--space-3);
      align-items: center;
      padding: 0.65rem 0.9rem;
      border-bottom: 1px solid var(--color-border);
    }
    .top-active-item:last-child { border-bottom: 0; }
    .top-rank {
      font-weight: 700;
      color: var(--color-text-muted);
      text-align: center;
    }
    .top-main { min-width: 0; display: flex; flex-direction: column; gap: 0.15rem; }
    .top-owner {
      font-size: 0.75rem;
      color: var(--color-text-muted);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .top-stats { text-align: right; }
    .tenant-link { font-weight: 500; }
    .action-link + .action-link { margin-left: 0.5rem; }
    .tenants-grid a.tenant-link,
    .tenants-grid a.action-link,
    .tenants-grid a.owner-link {
      cursor: pointer;
      pointer-events: auto;
    }
    .activity-count { display: block; font-weight: 600; }
    .activity-last { display: block; color: var(--color-text-muted); font-size: 0.75rem; }
    /* AG Grid cellRenderer HTML sits outside emulated encapsulation (#657). */
    :host ::ng-deep .tenants-grid .ag-cell[col-id='tenant_login_count'],
    :host ::ng-deep .tenants-grid .ag-cell[col-id='tenant_login_count'] .ag-cell-wrapper,
    :host ::ng-deep .tenants-grid .ag-cell[col-id='tenant_login_count'] .ag-cell-value {
      line-height: 1.25;
      white-space: normal;
    }
    :host ::ng-deep .tenants-grid .tenant-login-stack {
      display: flex;
      flex-direction: column;
      justify-content: center;
      min-width: 0;
      line-height: 1.25;
    }
    :host ::ng-deep .tenants-grid .tenant-login-stack .activity-count {
      display: block;
      font-weight: 600;
      line-height: 1.25;
    }
    :host ::ng-deep .tenants-grid .tenant-login-stack .activity-last {
      display: block;
      color: var(--color-text-muted);
      font-size: 0.75rem;
      line-height: 1.25;
      overflow: visible;
      text-overflow: clip;
      white-space: nowrap;
    }
    :host ::ng-deep .tenants-grid .action-link + .action-link {
      margin-left: 0.75rem;
    }
    .table-wrap { overflow-x: auto; }
    .platform-table {
      width: 100%;
      border-collapse: collapse;
      background: var(--color-surface);
      border-radius: var(--radius-md);
      overflow: hidden;
      table-layout: fixed;
    }
    .platform-table th,
    .platform-table td {
      padding: 0.55rem 0.65rem;
      text-align: left;
      border-bottom: 1px solid var(--color-border);
      font-size: 0.8125rem;
      vertical-align: top;
    }
    .platform-table th { background: var(--color-bg); font-weight: 500; }
    .cell-ellipsis {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .platform-muted { color: var(--color-text-muted); }
    .platform-error { color: var(--color-error); }
    .attr-summary {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-4);
      margin: 0 0 var(--space-4);
      font-size: 0.9375rem;
    }
    .attr-bars { display: flex; flex-direction: column; gap: 0.4rem; margin-bottom: var(--space-4); }
    .attr-bar-row {
      display: grid;
      grid-template-columns: 7rem 1fr 2.5rem;
      align-items: center;
      gap: 0.5rem;
      font-size: 0.8125rem;
    }
    .attr-bar-label { color: var(--color-text-muted); }
    .attr-bar-track {
      height: 0.55rem;
      background: var(--color-border);
      border-radius: 999px;
      overflow: hidden;
    }
    .attr-bar-fill {
      height: 100%;
      background: var(--color-primary, #0d9488);
      border-radius: 999px;
      min-width: 0;
    }
    .attr-bar-count { text-align: right; font-variant-numeric: tabular-nums; }
    .attr-tables {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: var(--space-4);
    }
    .attr-tables h3 { font-size: 0.9375rem; margin: 0 0 var(--space-2); }
    @media (max-width: 800px) {
      .attr-tables { grid-template-columns: 1fr; }
      .attr-bar-row { grid-template-columns: 5.5rem 1fr 2rem; }
    }
  `]
})
export class PlatformDashboardComponent implements OnInit, OnDestroy {
  private api = inject(ApiService);
  private router = inject(Router);
  private translate = inject(TranslateService);
  private langSub?: Subscription;

  profile = signal<PlatformInfo | null>(null);
  metrics = signal<PlatformMetrics | null>(null);
  tenants = signal<PlatformTenantSummary[]>([]);
  loading = signal(true);
  error = signal('');
  quickFilter = signal('');
  usageDays = signal<UsageDays>(30);
  usageSeries = signal<PlatformUsageDay[]>([]);
  topActive = signal<PlatformActiveTenant[]>([]);
  usageLoading = signal(false);
  attributionDays = signal<AttributionDays>(30);
  attribution = signal<PlatformSignupAttributionResponse | null>(null);
  attributionLoading = signal(false);

  readonly usagePeriods: UsageDays[] = [7, 30, 90, 365, 1095];
  readonly attributionPeriods: AttributionDays[] = [7, 30, 90];
  readonly chartPad = { left: 36, right: 10, top: 12, bottom: 28 };
  readonly chartWidth = 640;
  readonly chartHeight = 200;
  readonly pageSize = 500;

  gridTheme = themeQuartz.withParams({
    backgroundColor: '#ffffff',
    foregroundColor: '#1C1917',
    headerBackgroundColor: '#F5F5F4',
    headerTextColor: '#1C1917',
    oddRowBackgroundColor: 'rgba(0, 0, 0, 0.02)',
    rowHoverColor: 'rgba(13, 148, 136, 0.06)',
    fontFamily: "'Inter', system-ui, -apple-system, sans-serif",
    borderRadius: 10,
    wrapperBorderRadius: 10,
  });

  defaultColDef: ColDef = {
    sortable: true,
    filter: true,
    resizable: true,
    floatingFilter: true,
  };

  /** Stable reference so AG Grid does not rebuild columns every change detection. */
  columnDefs: ColDef[] = [];

  ngOnInit(): void {
    this.rebuildColumnDefs();
    this.langSub = this.translate.onLangChange.subscribe(() => this.rebuildColumnDefs());
    let metricsDone = false;
    let tenantsDone = false;
    const maybeDone = () => {
      if (metricsDone && tenantsDone) this.loading.set(false);
    };

    this.api.getPlatformMe().subscribe({
      next: (p) => this.profile.set(p),
      error: () => this.error.set('PLATFORM_DASHBOARD.LOAD_FAILED'),
    });
    this.api.getPlatformMetrics(this.usageDays()).subscribe({
      next: (m) => {
        this.metrics.set(m);
        this.applyUsageFromMetrics(m);
        metricsDone = true;
        maybeDone();
      },
      error: () => {
        this.error.set('PLATFORM_DASHBOARD.LOAD_FAILED');
        this.loading.set(false);
      },
    });
    this.api.getPlatformTenants().subscribe({
      next: (list) => {
        this.tenants.set(list);
        tenantsDone = true;
        maybeDone();
      },
      error: () => {
        this.error.set('PLATFORM_DASHBOARD.LOAD_FAILED');
        this.loading.set(false);
      },
    });
    this.loadAttribution(this.attributionDays());
  }

  setAttributionDays(days: AttributionDays): void {
    if (this.attributionDays() === days || this.attributionLoading()) return;
    this.attributionDays.set(days);
    this.loadAttribution(days);
  }

  private loadAttribution(days: AttributionDays): void {
    this.attributionLoading.set(true);
    this.api.getPlatformSignupAttribution(days).subscribe({
      next: (res) => {
        this.attribution.set(res);
        if (res.days === 7 || res.days === 30 || res.days === 90) {
          this.attributionDays.set(res.days);
        }
        this.attributionLoading.set(false);
      },
      error: () => {
        this.attributionLoading.set(false);
      },
    });
  }

  categoryBarPercent(signups: number): number {
    const total = this.attribution()?.signup_total ?? 0;
    if (!total || signups <= 0) return 0;
    return Math.max(2, Math.round((100 * signups) / total));
  }

  setUsageDays(days: UsageDays): void {
    if (this.usageDays() === days || this.usageLoading()) return;
    this.usageDays.set(days);
    this.usageLoading.set(true);
    this.api.getPlatformUsage(days).subscribe({
      next: (res) => {
        this.usageSeries.set(res.usage_series ?? []);
        this.topActive.set(res.top_active_tenants ?? []);
        if (
          res.usage_days === 7 ||
          res.usage_days === 30 ||
          res.usage_days === 90 ||
          res.usage_days === 365 ||
          res.usage_days === 1095
        ) {
          this.usageDays.set(res.usage_days);
        }
        this.usageLoading.set(false);
      },
      error: () => {
        this.usageLoading.set(false);
        this.error.set('PLATFORM_DASHBOARD.LOAD_FAILED');
      },
    });
  }

  private applyUsageFromMetrics(m: PlatformMetrics): void {
    const series = m.usage_series ?? m.usage_last_30_days ?? [];
    this.usageSeries.set(series);
    this.topActive.set(m.top_active_tenants ?? []);
    if (
      m.usage_days === 7 ||
      m.usage_days === 30 ||
      m.usage_days === 90 ||
      m.usage_days === 365 ||
      m.usage_days === 1095
    ) {
      this.usageDays.set(m.usage_days);
    }
  }

  ngOnDestroy(): void {
    this.langSub?.unsubscribe();
  }

  onQuickFilter(event: Event): void {
    const value = (event.target as HTMLInputElement | null)?.value ?? '';
    this.quickFilter.set(value);
  }

  /**
   * AG Grid can steal cell focus (esp. Safari) and cancel native <a> navigation.
   * Route in-app links through Angular; open mailto / public menu explicitly.
   */
  onTenantGridCellClicked(event: CellClickedEvent<PlatformTenantSummary>): void {
    const row = event.data;
    if (!row?.id) return;
    const mouse = event.event as MouseEvent | undefined;
    const target = (mouse?.target as HTMLElement | null) ?? null;
    const anchor = target?.closest?.('a') as HTMLAnchorElement | null;
    const colId = event.column?.getColId?.() ?? '';

    if (anchor?.classList.contains('action-link') && anchor.target === '_blank') {
      mouse?.preventDefault?.();
      const href = anchor.getAttribute('href');
      if (href) window.open(href, '_blank', 'noopener,noreferrer');
      return;
    }
    if (anchor?.classList.contains('owner-link') || (colId === 'owner' && row.owner_email)) {
      mouse?.preventDefault?.();
      const email = row.owner_email;
      if (email) window.location.href = `mailto:${email}`;
      return;
    }
    if (
      colId === 'name' ||
      colId === 'actions' ||
      anchor?.classList.contains('tenant-link') ||
      (anchor?.classList.contains('action-link') && !anchor.target)
    ) {
      mouse?.preventDefault?.();
      void this.router.navigate(['/platform/tenants', row.id]);
    }
  }

  private rebuildColumnDefs(): void {
    const t = (key: string) => this.translate.instant(key);
    const suppressMouse = () => true;
    this.columnDefs = [
      {
        field: 'id',
        headerName: t('PLATFORM_DASHBOARD.COL_ID'),
        width: 90,
        filter: 'agNumberColumnFilter',
      },
      {
        field: 'name',
        headerName: t('PLATFORM_DASHBOARD.COL_NAME'),
        flex: 1.4,
        minWidth: 160,
        cellRendererParams: { suppressMouseEventHandling: suppressMouse },
        cellRenderer: (params: ICellRendererParams<PlatformTenantSummary>) => {
          const id = params.data?.id;
          const name = this.escapeHtml(params.value ?? '');
          if (id == null) return name;
          return `<a class="tenant-link" href="/platform/tenants/${id}" data-tenant-id="${id}">${name}</a>`;
        },
      },
      {
        colId: 'owner',
        headerName: t('PLATFORM_DASHBOARD.OWNER_CONTACT'),
        flex: 1.2,
        minWidth: 140,
        valueGetter: (p) => p.data?.owner_name || p.data?.owner_email || '',
        cellRendererParams: { suppressMouseEventHandling: suppressMouse },
        cellRenderer: (params: ICellRendererParams<PlatformTenantSummary>) => {
          const email = params.data?.owner_email;
          const label = this.escapeHtml(params.value || email || '');
          if (!email) {
            return `<span class="platform-muted">${this.escapeHtml(t('PLATFORM_DASHBOARD.NO_CONTACT'))}</span>`;
          }
          return `<a class="owner-link" href="mailto:${this.escapeAttr(email)}">${label || this.escapeHtml(email)}</a>`;
        },
      },
      {
        field: 'tenant_login_count',
        headerName: t('PLATFORM_DASHBOARD.COL_TENANT_LOGINS'),
        width: 148,
        sort: 'desc',
        filter: 'agNumberColumnFilter',
        cellRenderer: (params: ICellRendererParams<PlatformTenantSummary>) => {
          const count = params.value ?? 0;
          const last = params.data?.tenant_last_login_at
            ? this.formatShortDate(params.data.tenant_last_login_at)
            : '—';
          return `<span class="tenant-login-stack" data-testid="tenant-login-count"><span class="activity-count">${count}</span><span class="activity-last">${this.escapeHtml(last)}</span></span>`;
        },
      },
      {
        field: 'product_count',
        headerName: t('PLATFORM_DASHBOARD.COL_PRODUCTS'),
        width: 110,
        filter: 'agNumberColumnFilter',
      },
      {
        field: 'created_at',
        headerName: t('PLATFORM_DASHBOARD.COL_CREATED'),
        width: 120,
        valueFormatter: (p) => (p.value ? this.formatShortDate(p.value) : ''),
      },
      {
        field: 'signup_source_category',
        headerName: t('PLATFORM_DASHBOARD.COL_SIGNUP_SOURCE'),
        width: 120,
        valueFormatter: (p) => {
          const v = (p.value || '').toString().toLowerCase();
          if (!v) return '—';
          return t('PLATFORM_DASHBOARD.ATTR_CAT_' + v.toUpperCase());
        },
      },
      {
        field: 'signup_referrer_host',
        headerName: t('PLATFORM_DASHBOARD.COL_REFERRER'),
        width: 140,
        valueFormatter: (p) => p.value || '—',
      },
      {
        headerName: t('PLATFORM_DASHBOARD.COL_ACTIONS'),
        colId: 'actions',
        width: 160,
        sortable: false,
        filter: false,
        floatingFilter: false,
        cellRendererParams: { suppressMouseEventHandling: suppressMouse },
        cellRenderer: (params: ICellRendererParams<PlatformTenantSummary>) => {
          const row = params.data;
          if (!row) return '';
          const menu = this.escapeAttr(this.publicUrl('public-menu', row));
          const details = `/platform/tenants/${row.id}`;
          const menuLabel = this.escapeHtml(t('PLATFORM_DASHBOARD.LINK_MENU'));
          const detailsLabel = this.escapeHtml(t('PLATFORM_DASHBOARD.VIEW_TENANT'));
          return `<a class="action-link" href="${menu}" target="_blank" rel="noopener noreferrer">${menuLabel}</a>
            <a class="action-link" href="${details}" data-tenant-id="${row.id}">${detailsLabel}</a>`;
        },
      },
    ];
  }

  private usageMax(): number {
    const series = this.usageSeries();
    return Math.max(1, ...series.map((d) => Math.max(d.logins, d.signups)));
  }

  private seriesPoints(getter: (d: PlatformUsageDay) => number): string {
    const series = this.usageSeries();
    if (!series.length) return '';
    const max = this.usageMax();
    const w = this.chartWidth - this.chartPad.left - this.chartPad.right;
    const h = this.chartHeight - this.chartPad.top - this.chartPad.bottom;
    return series
      .map((d, i) => {
        const x = this.chartPad.left + (i / (series.length - 1 || 1)) * w;
        const y = this.chartPad.top + h - (getter(d) / max) * h;
        return `${x},${y}`;
      })
      .join(' ');
  }

  loginsLinePoints(): string {
    return this.seriesPoints((d) => d.logins);
  }

  signupsLinePoints(): string {
    return this.seriesPoints((d) => d.signups);
  }

  loginsAreaPath(): string {
    const series = this.usageSeries();
    if (!series.length) return '';
    const points = this.loginsLinePoints().split(' ');
    const w = this.chartWidth - this.chartPad.left - this.chartPad.right;
    const h = this.chartHeight - this.chartPad.top - this.chartPad.bottom;
    const baseY = this.chartPad.top + h;
    const firstX = this.chartPad.left;
    const lastX = this.chartPad.left + w;
    return `M ${firstX},${baseY} L ${points.join(' L ')} L ${lastX},${baseY} Z`;
  }

  usageYLabels(): { value: number; y: number }[] {
    const max = this.usageMax();
    const h = this.chartHeight - this.chartPad.top - this.chartPad.bottom;
    return [
      { value: max, y: this.chartPad.top },
      { value: Math.round(max / 2), y: this.chartPad.top + h / 2 },
      { value: 0, y: this.chartPad.top + h },
    ];
  }

  usageXLabels(): { date: string; label: string; x: number; anchor: 'start' | 'middle' | 'end' }[] {
    const series = this.usageSeries();
    if (!series.length) return [];
    const w = this.chartWidth - this.chartPad.left - this.chartPad.right;
    const indices =
      series.length === 1 ? [0] : [0, Math.floor((series.length - 1) / 2), series.length - 1];
    return indices.map((i, idx) => ({
      date: series[i].date,
      label: this.formatAxisDate(series[i].date),
      x: this.chartPad.left + (i / (series.length - 1 || 1)) * w,
      // Keep end ticks inside the SVG: middle-anchored last dates overflow the viewBox (#687).
      anchor:
        indices.length === 1
          ? 'start'
          : idx === 0
            ? 'start'
            : idx === indices.length - 1
              ? 'end'
              : 'middle',
    }));
  }

  formatDate(iso: string): string {
    try {
      return new Date(iso).toLocaleString();
    } catch {
      return iso;
    }
  }

  formatShortDate(iso: string): string {
    try {
      return new Date(iso).toLocaleDateString(undefined, {
        year: '2-digit',
        month: 'short',
        day: 'numeric',
      });
    } catch {
      return iso;
    }
  }

  formatAxisDate(isoDate: string): string {
    try {
      const monthly = this.usageDays() > 90;
      return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString(undefined, monthly
        ? { month: 'short', year: '2-digit' }
        : { month: 'short', day: 'numeric' });
    } catch {
      return isoDate;
    }
  }

  publicUrl(segment: string, tenant: { id: number; public_slug?: string | null }): string {
    if (segment === 'book' && tenant.public_slug?.trim()) {
      const path = `/${tenant.public_slug.trim()}/book`;
      if (typeof window === 'undefined') return path;
      return `${window.location.origin}${path}`;
    }
    // public-menu / waitlist / delivery: numeric tenant id (stable operator links).
    if (typeof window === 'undefined') return `/${segment}/${tenant.id}`;
    return `${window.location.origin}/${segment}/${tenant.id}`;
  }

  private escapeHtml(value: string): string {
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  private escapeAttr(value: string): string {
    return this.escapeHtml(value).replace(/'/g, '&#39;');
  }

  logout(): void {
    this.api.logout().subscribe(() => this.router.navigate(['/platform/login']));
  }
}
