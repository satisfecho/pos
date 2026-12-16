import { Component, inject, OnDestroy, OnInit, computed, signal, viewChild, ChangeDetectionStrategy } from '@angular/core';
import { RouterLink } from '@angular/router';
import { CommonModule } from '@angular/common';
import { SidebarComponent } from '../shared/sidebar.component';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { PermissionService } from '../services/permission.service';
import {
  ApiService,
  OnboardingChecklist,
  OnboardingChecklistItem,
  TenantUiModuleKey,
  WorkSession,
  workSessionOpenExceedsContract,
} from '../services/api.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, SidebarComponent, RouterLink, TranslatePipe, TranslateDirective],
  template: `
    <app-sidebar>
        <div class="page-header">
          <h1>{{ 'DASHBOARD.TITLE' | translate }}</h1>
        </div>

        <div class="welcome-section">
          <h2>{{ 'DASHBOARD.WELCOME_BACK' | translate }}</h2>
          <p class="welcome-text">{{ 'DASHBOARD.WELCOME_TEXT' | translate }}</p>
        </div>

        @if (showOnboardingChecklist()) {
          <section class="onboarding-checklist" data-testid="onboarding-checklist-home">
            <div class="onboarding-checklist-header">
              <h2>{{ 'ONBOARDING_CHECKLIST.TITLE' | translate }}</h2>
              <p>{{ 'ONBOARDING_CHECKLIST.SUBTITLE' | translate }}</p>
            </div>
            <ul class="onboarding-checklist-items">
              @for (item of checklistItems(); track item.id) {
                <li [class.done]="item.done" [class.critical]="item.critical" [attr.data-testid]="'checklist-item-' + item.id">
                  <span class="checklist-status" aria-hidden="true">{{ item.done ? '✓' : '○' }}</span>
                  <a [routerLink]="checklistRouterLink(item)" [fragment]="checklistFragment(item)" class="checklist-link">
                    {{ checklistItemLabel(item) | translate }}
                    @if (!item.critical) {
                      <span class="optional-tag">{{ 'ONBOARDING_CHECKLIST.OPTIONAL' | translate }}</span>
                    }
                  </a>
                </li>
              }
            </ul>
            <div class="onboarding-checklist-actions">
              <a routerLink="/settings" fragment="setup" class="checklist-setup-link">{{ 'ONBOARDING_CHECKLIST.OPEN_SETUP' | translate }}</a>
              <button type="button" class="btn-dismiss" data-testid="checklist-dismiss" (click)="dismissChecklist()">
                {{ 'ONBOARDING_CHECKLIST.DISMISS' | translate }}
              </button>
            </div>
          </section>
        }

        <div class="quick-actions">
          <button type="button" class="action-card action-card-whats-new" (click)="openChangelog()" data-testid="dashboard-whats-new">
            <div class="action-icon action-icon-whats-new">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14,2 14,8 20,8"/>
                <line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10,9 9,9 8,9"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.WHATS_NEW_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.WHATS_NEW_DESC' | translate }}</span>
          </button>
          @if (canViewMyShift()) {
            <a routerLink="/my-shift" class="action-card" data-testid="dashboard-my-shift">
              <div class="action-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <circle cx="12" cy="12" r="10"/>
                  <path d="M12 6v6l4 2"/>
                </svg>
              </div>
              <span class="action-label">{{ 'DASHBOARD.MY_SHIFT_TITLE' | translate }}</span>
              @if (shiftStatusLoading()) {
                <span class="action-desc">{{ 'DASHBOARD.MY_SHIFT_LOADING' | translate }}</span>
              } @else if (shiftOpen(); as sh) {
                <span class="action-desc action-desc-shift-on">{{ 'DASHBOARD.MY_SHIFT_DESC_ON' | translate }}</span>
                @if (shiftExceedsContract()) {
                  <span class="action-desc action-desc-shift-overtime" data-testid="dashboard-my-shift-overtime">{{
                    'DASHBOARD.MY_SHIFT_OVERTIME' | translate
                  }}</span>
                }
              } @else {
                <span class="action-desc">{{ 'DASHBOARD.MY_SHIFT_DESC_OFF' | translate }}</span>
              }
            </a>
          }
          @if (canViewOrders()) {
          <a routerLink="/staff/orders" class="action-card">
            <div class="action-icon">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14,2 14,8 20,8"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.ORDERS_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.ORDERS_DESC' | translate }}</span>
          </a>
          }
          @if (canViewReservations() && moduleEnabled('reservations')) {
          <a routerLink="/reservations" class="action-card">
            <div class="action-icon">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>
                <line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.RESERVATIONS_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.RESERVATIONS_DESC' | translate }}</span>
          </a>
          }
          @if (canViewTables() && moduleEnabled('tables')) {
          <a routerLink="/tables" class="action-card">
            <div class="action-icon">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <rect x="3" y="3" width="7" height="7"/>
                <rect x="14" y="3" width="7" height="7"/>
                <rect x="14" y="14" width="7" height="7"/>
                <rect x="3" y="14" width="7" height="7"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.TABLES_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.TABLES_DESC' | translate }}</span>
          </a>
          }
          @if (canViewKitchenBar() && moduleEnabled('kitchen_bar')) {
          <a routerLink="/kitchen" class="action-card">
            <div class="action-icon">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <rect x="2" y="4" width="20" height="16" rx="2"/>
                <path d="M6 8h.01M10 8h.01M14 8h.01M6 12h12M6 16h8"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.KITCHEN_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.KITCHEN_DESC' | translate }}</span>
          </a>
          <a routerLink="/bar" class="action-card">
            <div class="action-icon">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 012 2v14a2 2 0 01-2 2H5a2 2 0 01-2-2V6a2 2 0 012-2z"/>
                <path d="M9 14h6M9 18h6"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.BEVERAGES_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.BEVERAGES_DESC' | translate }}</span>
          </a>
          }
          @if (canViewProducts()) {
          <a routerLink="/products" class="action-card">
            <div class="action-icon">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M21 16V8a2 2 0 00-1-1.73l-7-4a2 2 0 00-2 0l-7 4A2 2 0 003 8v8a2 2 0 001 1.73l7 4a2 2 0 002 0l7-4A2 2 0 0021 16z"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.PRODUCTS_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.PRODUCTS_DESC' | translate }}</span>
          </a>
          }
          @if (canViewProducts() && moduleEnabled('providers')) {
          <a routerLink="/catalog" class="action-card">
            <div class="action-icon">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M4 19.5A2.5 2.5 0 016.5 17H20"/>
                <path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.CATALOG_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.CATALOG_DESC' | translate }}</span>
          </a>
          }
          @if (canViewCustomers()) {
          <a routerLink="/customers" class="action-card">
            <div class="action-icon">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/>
                <circle cx="9" cy="7" r="4"/>
                <path d="M23 21v-2a4 4 0 00-3-3.87"/><path d="M16 3.13a4 4 0 010 7.75"/>
              </svg>
            </div>
            <span class="action-label">{{ 'DASHBOARD.CUSTOMERS_TITLE' | translate }}</span>
            <span class="action-desc">{{ 'DASHBOARD.CUSTOMERS_DESC' | translate }}</span>
          </a>
          }
          @if (canShowAdminSections()) {
            @if (moduleEnabled('working_plan')) {
            <a routerLink="/working-plan" class="action-card">
              <div class="action-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>
                  <line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
                </svg>
              </div>
              <span class="action-label">{{ 'DASHBOARD.WORKING_PLAN_TITLE' | translate }}</span>
              <span class="action-desc">{{ 'DASHBOARD.WORKING_PLAN_DESC' | translate }}</span>
            </a>
            }
            @if (moduleEnabled('inventory')) {
            <a routerLink="/inventory" class="action-card">
              <div class="action-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M21 16V8a2 2 0 00-1-1.73l-7-4a2 2 0 00-2 0l-7 4A2 2 0 003 8v8a2 2 0 001 1.73l7 4a2 2 0 002 0l7-4A2 2 0 0021 16z"/>
                  <polyline points="7.5 4.21 12 6.81 16.5 4.21"/>
                </svg>
              </div>
              <span class="action-label">{{ 'DASHBOARD.INVENTORY_TITLE' | translate }}</span>
              <span class="action-desc">{{ 'DASHBOARD.INVENTORY_DESC' | translate }}</span>
            </a>
            }
            @if (moduleEnabled('users')) {
            <a routerLink="/users" class="action-card">
              <div class="action-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/>
                  <circle cx="9" cy="7" r="4"/>
                  <path d="M23 21v-2a4 4 0 00-3-3.87"/><path d="M16 3.13a4 4 0 010 7.75"/>
                </svg>
              </div>
              <span class="action-label">{{ 'DASHBOARD.USERS_TITLE' | translate }}</span>
              <span class="action-desc">{{ 'DASHBOARD.USERS_DESC' | translate }}</span>
            </a>
            }
            <a routerLink="/settings" class="action-card">
              <div class="action-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <circle cx="12" cy="12" r="3"/>
                  <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-2 2 2 2 0 01-2-2v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83 0 2 2 0 010-2.83l.06-.06a1.65 1.65 0 00.33-1.82 1.65 1.65 0 00-1.51-1H3a2 2 0 01-2-2 2 2 0 012-2h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 010-2.83 2 2 0 012.83 0l.06.06a1.65 1.65 0 001.82.33H9a1.65 1.65 0 001-1.51V3a2 2 0 012-2 2 2 0 012 2v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 0 2 2 0 010 2.83l-.06.06a1.65 1.65 0 00-.33 1.82V9a1.65 1.65 0 001.51 1H21a2 2 0 012 2 2 2 0 01-2 2h-.09a1.65 1.65 0 00-1.51 1z"/>
                </svg>
              </div>
              <span class="action-label">{{ 'DASHBOARD.SETTINGS_TITLE' | translate }}</span>
              <span class="action-desc">{{ 'DASHBOARD.SETTINGS_DESC' | translate }}</span>
            </a>
          }
          @if (canViewReports()) {
            <a routerLink="/reports" class="action-card" data-testid="dashboard-reports">
              <div class="action-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>
                </svg>
              </div>
              <span class="action-label">{{ 'DASHBOARD.REPORTS_TITLE' | translate }}</span>
              <span class="action-desc">{{ 'DASHBOARD.REPORTS_DESC' | translate }}</span>
            </a>
          }
        </div>

        <div class="help-section">
          <h2 class="help-title">{{ 'DASHBOARD.HELP_TITLE' | translate }}</h2>
          <p class="help-desc">{{ 'DASHBOARD.HELP_DESC' | translate }}</p>
          <p class="help-invite">{{ 'DASHBOARD.HELP_INVITE' | translate }}</p>
          <div class="help-links">
            @for (contact of supportContacts(); track contact.display_name + contact.whatsapp) {
              <a
                class="help-link"
                [href]="whatsAppUrl(contact.whatsapp)"
                target="_blank"
                rel="noopener noreferrer"
                [attr.data-testid]="'help-whatsapp-' + contact.display_name"
              >
                {{ 'DASHBOARD.HELP_WHATSAPP' | translate: { name: contact.display_name } }}
              </a>
            }
            <a href="https://github.com/satisfecho/pos/issues" target="_blank" rel="noopener noreferrer" class="help-link">
              {{ 'DASHBOARD.HELP_ISSUES' | translate }}
            </a>
            <a href="https://github.com/satisfecho/pos/discussions" target="_blank" rel="noopener noreferrer" class="help-link">
              {{ 'DASHBOARD.HELP_DISCUSSIONS' | translate }}
            </a>
          </div>
        </div>
    </app-sidebar>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [`
    .page-header {
      margin-bottom: var(--space-6);

      h1 {
        font-size: 1.5rem;
        font-weight: 600;
        color: var(--color-text);
      }
    }

    .welcome-section {
      margin-bottom: var(--space-6);

      h2 {
        font-size: 1.75rem;
        font-weight: 600;
        color: var(--color-text);
        margin-bottom: var(--space-2);
      }

      .welcome-user {
        color: var(--color-text-muted);
        margin-bottom: var(--space-1);

        strong {
          color: var(--color-text);
        }
      }

      .welcome-text {
        color: var(--color-text-muted);
      }
    }

    .onboarding-checklist {
      margin-bottom: var(--space-6);
      padding: var(--space-5);
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-lg);
    }

    .onboarding-checklist-header {
      margin-bottom: var(--space-4);

      h2 {
        font-size: 1.25rem;
        font-weight: 600;
        color: var(--color-text);
        margin: 0 0 var(--space-1);
      }

      p {
        margin: 0;
        color: var(--color-text-muted);
        font-size: 0.9375rem;
      }
    }

    .onboarding-checklist-items {
      list-style: none;
      margin: 0 0 var(--space-4);
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: var(--space-2);
    }

    .onboarding-checklist-items li {
      display: flex;
      align-items: center;
      gap: var(--space-3);
      padding: var(--space-2) 0;
    }

    .checklist-status {
      width: 1.25rem;
      text-align: center;
      font-weight: 600;
      color: var(--color-text-muted);
    }

    .onboarding-checklist-items li.done .checklist-status {
      color: var(--color-success, #15803d);
    }

    .checklist-link {
      color: var(--color-text);
      text-decoration: none;
      font-weight: 500;
      display: inline-flex;
      align-items: center;
      gap: var(--space-2);
    }

    .checklist-link:hover {
      color: var(--color-primary);
      text-decoration: underline;
    }

    .optional-tag {
      font-size: 0.75rem;
      font-weight: 500;
      color: var(--color-text-muted);
      text-transform: uppercase;
      letter-spacing: 0.02em;
    }

    .onboarding-checklist-actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-3);
      align-items: center;
    }

    .checklist-setup-link {
      color: var(--color-primary);
      font-weight: 500;
      text-decoration: none;
    }

    .checklist-setup-link:hover {
      text-decoration: underline;
    }

    .btn-dismiss {
      border: 1px solid var(--color-border);
      background: var(--color-surface);
      color: var(--color-text-muted);
      border-radius: var(--radius-md);
      padding: var(--space-2) var(--space-3);
      font-size: 0.875rem;
      cursor: pointer;
    }

    .btn-dismiss:hover {
      border-color: var(--color-primary);
      color: var(--color-text);
    }

    .quick-actions {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); /* Increased from 200px */
      gap: var(--space-4);
    }

    .action-card {
      display: flex;
      flex-direction: column;
      padding: var(--space-5);
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-lg);
      text-decoration: none;
      transition: all 0.15s ease;

      &:hover {
        border-color: var(--color-primary);
        box-shadow: var(--shadow-md);
        transform: translateY(-2px);
      }
    }

    .action-icon {
      width: 48px;
      height: 48px;
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--color-primary-light);
      border-radius: var(--radius-md);
      color: var(--color-primary);
      margin-bottom: var(--space-4);
    }

    .action-label {
      font-size: 1rem;
      font-weight: 600;
      color: var(--color-text);
      margin-bottom: var(--space-1);
    }

    .action-desc {
      font-size: 0.875rem;
      color: var(--color-text-muted);
    }

    .action-desc-shift-on {
      color: var(--color-success, #15803d);
      font-weight: 500;
    }

    .action-desc-shift-overtime {
      display: block;
      margin-top: var(--space-1);
      color: var(--color-warning-strong, #b45309);
      font-weight: 500;
    }

    @media (max-width: 768px) {
      .quick-actions {
        grid-template-columns: 1fr;
      }
    }
    .help-section {
      margin-top: var(--space-8);
      padding: var(--space-6);
      border-radius: var(--radius-lg);
      background: linear-gradient(135deg, var(--color-primary-light) 0%, var(--color-surface) 100%);
      border: 1px solid var(--color-border);
    }

    .help-title {
      font-size: 1.25rem;
      font-weight: 600;
      color: var(--color-text);
      margin: 0 0 var(--space-2);
    }

    .help-desc {
      font-size: 0.9375rem;
      color: var(--color-text-muted);
      margin: 0 0 var(--space-2);
    }

    .help-invite {
      font-size: 0.9375rem;
      color: var(--color-text);
      margin: 0 0 var(--space-4);
      font-weight: 500;
    }

    .help-links {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-3);
    }

    .help-link {
      display: inline-flex;
      align-items: center;
      padding: var(--space-2) var(--space-4);
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      color: var(--color-primary);
      text-decoration: none;
      font-size: 0.9375rem;
      font-weight: 500;
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }

    .help-link:hover {
      border-color: var(--color-primary);
      box-shadow: var(--shadow-sm);
    }

    .action-card-whats-new {
      cursor: pointer;
      border: 1px dashed var(--color-primary);
      background: linear-gradient(135deg, var(--color-surface) 0%, var(--color-primary-light) 100%);
    }

    .action-icon-whats-new {
      background: var(--color-primary);
      color: var(--color-surface);
    }
  `]
})
export class DashboardComponent implements OnInit, OnDestroy {
  private permissions = inject(PermissionService);
  private api = inject(ApiService);
  private sidebar = viewChild.required(SidebarComponent);

  user = signal(this.api.getCurrentUser());
  supportContacts = signal<{ display_name: string; whatsapp: string }[]>([]);
  canShowAdminSections = computed(() => this.permissions.isAdmin(this.user()));
  canViewCustomers = computed(() => this.permissions.canAccessRoute(this.user(), '/customers'));
  canViewMyShift = computed(() => this.permissions.canAccessRoute(this.user(), '/my-shift'));
  canViewReservations = computed(() => this.permissions.hasPermission(this.user(), 'reservation:read'));
  canViewTables = computed(() => this.permissions.canAccessRoute(this.user(), '/tables'));
  canViewOrders = computed(() => this.permissions.canAccessRoute(this.user(), '/staff/orders'));
  canViewKitchenBar = computed(() => this.permissions.canAccessRoute(this.user(), '/kitchen'));
  canViewProducts = computed(() => this.permissions.canAccessRoute(this.user(), '/products'));
  canViewReports = computed(() => this.permissions.hasPermission(this.user(), 'report:read'));

  /** Open work session when clocked in; null when not; only loaded when `canViewMyShift`. */
  shiftOpen = signal<WorkSession | null>(null);
  shiftStatusLoading = signal(false);
  private shiftUiTick = signal(0);
  private shiftTicker: ReturnType<typeof setInterval> | null = null;

  checklist = signal<OnboardingChecklist | null>(null);
  showOnboardingChecklist = computed(() => {
    if (!this.canShowAdminSections()) return false;
    const c = this.checklist();
    return !!c && c.show_on_home;
  });
  checklistItems = computed(() => this.checklist()?.items ?? []);

  shiftExceedsContract = computed(() => {
    this.shiftUiTick();
    return workSessionOpenExceedsContract(this.shiftOpen());
  });

  ngOnInit() {
    this.api.ensureTenantUiModulesLoaded().subscribe();
    this.api.getPublicPlatformSupportContacts().subscribe({
      next: (rows) =>
        this.supportContacts.set(
          (rows || [])
            .filter((r) => r.enabled !== false && r.display_name && r.whatsapp)
            .map((r) => ({ display_name: r.display_name, whatsapp: r.whatsapp }))
        ),
      error: () => this.supportContacts.set([]),
    });
    const u = this.api.getCurrentUser();
    this.user.set(u);
    if (this.permissions.isAdmin(u)) {
      this.api.getOnboardingChecklist().subscribe({
        next: (c) => this.checklist.set(c),
        error: () => this.checklist.set(null),
      });
    }
    if (this.permissions.canAccessRoute(u, '/my-shift')) {
      this.shiftStatusLoading.set(true);
      this.api.getMyOpenWorkSession().subscribe({
        next: (s) => {
          this.shiftOpen.set(s);
          this.shiftStatusLoading.set(false);
          if (this.shiftTicker != null) {
            clearInterval(this.shiftTicker);
            this.shiftTicker = null;
          }
          if (s) {
            this.shiftTicker = setInterval(() => this.shiftUiTick.update((x) => x + 1), 60_000);
          }
        },
        error: () => {
          this.shiftOpen.set(null);
          this.shiftStatusLoading.set(false);
          if (this.shiftTicker != null) {
            clearInterval(this.shiftTicker);
            this.shiftTicker = null;
          }
        },
      });
    }
  }

  ngOnDestroy(): void {
    if (this.shiftTicker != null) {
      clearInterval(this.shiftTicker);
      this.shiftTicker = null;
    }
  }

  moduleEnabled(key: TenantUiModuleKey): boolean {
    return this.api.isUiModuleEnabled(key);
  }

  openChangelog() {
    this.sidebar().openChangelog();
  }

  whatsAppUrl(phone: string): string {
    const digits = (phone || '').replace(/\D/g, '');
    return digits ? `https://wa.me/${digits}` : '#';
  }

  checklistItemLabel(item: OnboardingChecklistItem): string {
    const key = item.id.replace(/-/g, '_').toUpperCase();
    return `ONBOARDING_CHECKLIST.ITEM_${key}`;
  }

  checklistRouterLink(item: OnboardingChecklistItem): string {
    const path = (item.link || '').split('#')[0] || '/settings';
    return path;
  }

  checklistFragment(item: OnboardingChecklistItem): string | undefined {
    const parts = (item.link || '').split('#');
    return parts.length > 1 ? parts[1] : undefined;
  }

  dismissChecklist(): void {
    this.api.dismissOnboardingChecklist().subscribe({
      next: () => {
        const cur = this.checklist();
        if (cur) {
          this.checklist.set({ ...cur, dismissed: true, show_on_home: false });
        }
      },
    });
  }
}
