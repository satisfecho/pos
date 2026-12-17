import { Component, inject, signal, OnInit, OnDestroy, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import {
  ApiService,
  OnboardingChecklist,
  PersonalProviderPatch,
  Provider,
  ProviderCreate,
  ProviderProduct,
  ProviderProductCreate,
  Tax,
  TenantActivityEvent,
  TenantSettings,
  DEFAULT_TENANT_UI_MODULES,
  TenantUiModuleKey,
  OpeningHoursBaselineRow,
  OpeningHoursOverrideRow,
} from '../services/api.service';
import { SidebarComponent } from '../shared/sidebar.component';
import { FocusFirstInputDirective } from '../shared/focus-first-input.directive';
import { TranslationsComponent } from '../translations/translations.component';
import { KitchenStationsSettingsComponent } from './kitchen-stations-settings.component';
import { ServiceRunSettingsComponent } from './service-run-settings.component';
import { LoyaltySettingsComponent } from './loyalty-settings.component';
import { PrintSettingsComponent } from './print-settings.component';
import { McpSettingsComponent } from './mcp-settings.component';
import { PromoSettingsComponent } from './promo-settings.component';
import { RestaurantGroupSettingsComponent } from './restaurant-group-settings.component';
import { DeliveryIntegrationsSettingsComponent } from './delivery-integrations-settings.component';
import { SocialPostsSettingsComponent } from './social-posts-settings.component';
import { NewsletterSettingsComponent } from './newsletter-settings.component';
import { ContractTemplatesSettingsComponent } from './contract-templates-settings.component';
import { PermissionService } from '../services/permission.service';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import { MAX_IMAGE_UPLOAD_BYTES, MAX_IMAGE_UPLOAD_MB } from '../shared/image-upload-limits';
import {
  SETTINGS_SECTION_ALIASES,
  SETTINGS_SECTION_HASH,
  SETTINGS_SECTION_IDS,
  searchSettingsRegistry,
  type SettingsSearchHit,
  type SettingsSearchRegistryEntry,
  type SettingsSectionId,
} from './settings-search-registry';

@Component({
  selector: 'app-settings',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    SidebarComponent,
    FocusFirstInputDirective,
    TranslatePipe, TranslateDirective,
    TranslationsComponent,
    KitchenStationsSettingsComponent,
    ServiceRunSettingsComponent,
    LoyaltySettingsComponent,
    PrintSettingsComponent,
    McpSettingsComponent,
    PromoSettingsComponent,
    RestaurantGroupSettingsComponent,
    DeliveryIntegrationsSettingsComponent,
    ContractTemplatesSettingsComponent,
    SocialPostsSettingsComponent,
    NewsletterSettingsComponent,
  ],
  template: `
    <app-sidebar>
      <div class="page-header">
        <h1>{{ 'SETTINGS.TITLE' | translate }}</h1>
      </div>

      <div class="settings-layout" data-testid="settings-layout">
      <!-- Vertical settings menu (desktop sidebar; stacked/scrollable on narrow viewports) -->
      <nav class="settings-nav" data-testid="settings-nav" [attr.aria-label]="'SETTINGS.SECTION_NAV_ARIA' | translate">
        <div class="settings-nav-search" data-testid="settings-search">
          <label class="settings-nav-search-label" for="settings-search-input">{{ 'SETTINGS.SEARCH_LABEL' | translate }}</label>
          <input
            id="settings-search-input"
            type="search"
            class="settings-nav-search-input"
            data-testid="settings-search-input"
            autocomplete="off"
            [attr.aria-controls]="'settings-search-results'"
            [attr.aria-expanded]="settingsSearchActive()"
            [placeholder]="'SETTINGS.SEARCH_PLACEHOLDER' | translate"
            [ngModel]="settingsSearchInput()"
            (ngModelChange)="onSettingsSearchInput($event)"
            (keydown)="onSettingsSearchKeydown($event)"
            name="settingsSearch"
          />
        </div>
        @if (settingsSearchActive()) {
          <div
            id="settings-search-results"
            class="settings-nav-results"
            data-testid="settings-search-results"
            role="listbox"
            [attr.aria-label]="'SETTINGS.SEARCH_RESULTS_ARIA' | translate"
          >
            @if (settingsSearchResults().length === 0) {
              <p class="settings-nav-empty" data-testid="settings-search-empty">{{ 'SETTINGS.SEARCH_NO_RESULTS' | translate }}</p>
            } @else {
              @for (hit of settingsSearchResults(); track hit.trackId; let i = $index) {
                <button
                  type="button"
                  class="settings-nav-item settings-nav-result"
                  role="option"
                  [class.active]="i === 0 && activeSection() === hit.sectionId"
                  [attr.data-testid]="'settings-search-hit-' + hit.sectionId"
                  (click)="selectSearchHit(hit)"
                >
                  <span class="settings-search-hit-title">{{ hit.titleKey | translate }}</span>
                  @if (hit.fieldLabelKey) {
                    <span class="settings-search-hit-field">{{ hit.fieldLabelKey | translate }}</span>
                  }
                </button>
              }
            }
          </div>
        } @else {
        <div class="settings-nav-list">
          <button 
            type="button" 
            class="settings-nav-item" 
            [class.active]="activeSection() === 'general'"
            (click)="selectSection('general')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="3" width="7" height="7"/>
              <rect x="14" y="3" width="7" height="7"/>
              <rect x="14" y="14" width="7" height="7"/>
              <rect x="3" y="14" width="7" height="7"/>
            </svg>
            <span>{{ 'SETTINGS.BUSINESS_PROFILE' | translate }}</span>
          </button>

          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-setup-tab"
            [class.active]="activeSection() === 'setup'"
            (click)="selectSection('setup')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M9 11l3 3L22 4"/>
              <path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>
            </svg>
            <span>{{ 'SETTINGS.SETUP_TAB' | translate }}</span>
          </button>

          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-navigation-tab"
            [class.active]="activeSection() === 'navigation'"
            (click)="selectSection('navigation')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M4 6h16M4 12h16M4 18h10"/>
            </svg>
            <span>{{ 'SETTINGS.NAVIGATION_UI_TAB' | translate }}</span>
          </button>

          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-access-rights-tab"
            [class.active]="activeSection() === 'access-rights'"
            (click)="selectSection('access-rights')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
              <path d="M9 12l2 2 4-4"/>
            </svg>
            <span>{{ 'SETTINGS.ACCESS_RIGHTS_TAB' | translate }}</span>
          </button>
          
          <button 
            type="button" 
            class="settings-nav-item" 
            data-testid="settings-contact-tab"
            [class.active]="activeSection() === 'contact'"
            (click)="selectSection('contact')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M22 16.92v3a2 2 0 01-2.18 2 19.79 19.79 0 01-8.63-3.07 19.5 19.5 0 01-6-6 19.79 19.79 0 01-3.07-8.67A2 2 0 014.11 2h3a2 2 0 012 1.72 12.84 12.84 0 00.7 2.81 2 2 0 01-.45 2.11L8.09 9.91a16 16 0 006 6l1.27-1.27a2 2 0 012.11-.45 12.84 12.84 0 002.81.7A2 2 0 0122 16.92z"/>
            </svg>
            <span>{{ 'SETTINGS.CONTACT_INFO' | translate }}</span>
          </button>
          
          <button 
            type="button" 
            class="settings-nav-item" 
            data-testid="settings-hours-tab"
            [class.active]="activeSection() === 'hours'"
            (click)="selectSection('hours')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"/>
              <polyline points="12 6 12 12 16 14"/>
            </svg>
            <span>{{ 'SETTINGS.OPENING_HOURS' | translate }}</span>
          </button>
          
          <button 
            type="button" 
            class="settings-nav-item" 
            data-testid="settings-payments-tab"
            [class.active]="activeSection() === 'payments'"
            (click)="selectSection('payments')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="1" y="4" width="22" height="16" rx="2" ry="2"/>
              <line x1="1" y1="10" x2="23" y2="10"/>
            </svg>
            <span>{{ 'SETTINGS.PAYMENT_SETTINGS' | translate }}</span>
          </button>
          
          <button 
            type="button" 
            class="settings-nav-item" 
            [class.active]="activeSection() === 'email'"
            (click)="selectSection('email')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>
              <polyline points="22,6 12,13 2,6"/>
            </svg>
            <span>{{ 'SETTINGS.EMAIL_SETTINGS' | translate }}</span>
          </button>
          <button 
            type="button" 
            class="settings-nav-item" 
            [class.active]="activeSection() === 'reservations'"
            (click)="selectSection('reservations')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>
              <line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>
            </svg>
            <span>{{ 'SETTINGS.RESERVATIONS' | translate }}</span>
          </button>
          @if (contractTemplatesTabVisible()) {
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-contract-templates-tab"
            [class.active]="activeSection() === 'contract-templates'"
            (click)="selectSection('contract-templates')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
              <polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
            </svg>
            <span>{{ 'SETTINGS.CONTRACT_TEMPLATES_TAB' | translate }}</span>
          </button>
          }
          
          <button 
            type="button" 
            class="settings-nav-item"
            data-testid="settings-taxes-tab"
            [class.active]="activeSection() === 'taxes'"
            (click)="selectSection('taxes')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 010 7H6"/>
            </svg>
            <span>{{ 'SETTINGS.TAXES' | translate }}</span>
          </button>
          @if (settingsModuleTabVisible('kitchen_bar')) {
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-kitchen-stations-tab"
            [class.active]="activeSection() === 'kitchen-stations'"
            (click)="selectSection('kitchen-stations')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="3" width="7" height="18" rx="1"/><rect x="14" y="8" width="7" height="13" rx="1"/>
            </svg>
            <span>{{ 'SETTINGS.KITCHEN_STATIONS_TAB' | translate }}</span>
          </button>
          }
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-service-run-tab"
            [class.active]="activeSection() === 'service-run'"
            (click)="selectSection('service-run')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>
            </svg>
            <span>{{ 'SETTINGS.NAV_SERVICE_RUN' | translate }}</span>
          </button>
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-loyalty-tab"
            [class.active]="activeSection() === 'loyalty'"
            (click)="selectSection('loyalty')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 2l3 7h7l-5.5 4.5L18 21l-6-4-6 4 1.5-7.5L2 9h7z"/>
            </svg>
            <span>{{ 'SETTINGS.LOYALTY_TAB' | translate }}</span>
          </button>

          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-printing-tab"
            [class.active]="activeSection() === 'printing'"
            (click)="selectSection('printing')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="6 9 6 2 18 2 18 9"/>
              <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/>
              <rect x="6" y="14" width="12" height="8"/>
            </svg>
            <span>{{ 'SETTINGS.PRINTING_TAB' | translate }}</span>
          </button>
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-mcp-tab"
            [class.active]="activeSection() === 'mcp'"
            (click)="selectSection('mcp')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 2L2 7l10 5 10-5-10-5z"/>
              <path d="M2 17l10 5 10-5"/>
              <path d="M2 12l10 5 10-5"/>
            </svg>
            <span>{{ 'SETTINGS.MCP_TAB' | translate }}</span>
          </button>
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-promos-tab"
            [class.active]="activeSection() === 'promos'"
            (click)="selectSection('promos')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M20.59 13.41l-7.17 7.17a2 2 0 01-2.83 0L2 12V2h10l8.59 8.59a2 2 0 010 2.82z"/>
              <line x1="7" y1="7" x2="7.01" y2="7"/>
            </svg>
            <span>{{ 'SETTINGS.PROMOS_TAB' | translate }}</span>
          </button>
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-delivery-tab"
            [class.active]="activeSection() === 'delivery'"
            (click)="selectSection('delivery')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M21 16V8a2 2 0 00-1-1.73l-7-4a2 2 0 00-2 0l-7 4A2 2 0 003 8v8a2 2 0 001 1.73l7 4a2 2 0 002 0l7-4A2 2 0 0021 16z"/>
              <polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>
            </svg>
            <span>{{ 'SETTINGS.DELIVERY_TAB' | translate }}</span>
          </button>
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-social-posts-tab"
            [class.active]="activeSection() === 'social-posts'"
            (click)="selectSection('social-posts')"
          >
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M4 4h16v12H4z M8 20h8M12 16v4"/>
              <circle cx="9" cy="9" r="1.5"/><circle cx="15" cy="9" r="1.5"/><path d="M9 13h6"/>
            </svg>
            <span>{{ 'SETTINGS.SOCIAL_POSTS_TAB' | translate }}</span>
          </button>
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-newsletter-tab"
            [class.active]="activeSection() === 'newsletter'"
            (click)="selectSection('newsletter')"
          >
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M4 4h16v16H4z"/>
              <path d="M4 8l8 5 8-5"/>
            </svg>
            <span>{{ 'SETTINGS.NEWSLETTER_TAB' | translate }}</span>
          </button>
          @if (settingsModuleTabVisible('providers')) {
          <button 
            type="button" 
            class="settings-nav-item" 
            data-testid="settings-providers-tab"
            [class.active]="activeSection() === 'providers'"
            (click)="selectSection('providers')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/>
              <circle cx="12" cy="7" r="4"/>
            </svg>
            <span>{{ 'SETTINGS.PROVIDERS' | translate }}</span>
          </button>
          }
          <button 
            type="button" 
            class="settings-nav-item" 
            [class.active]="activeSection() === 'translations'"
            (click)="selectSection('translations')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"/>
              <line x1="2" y1="12" x2="22" y2="12"/>
              <path d="M12 2a15.3 15.3 0 014 10 15.3 15.3 0 01-4 10 15.3 15.3 0 01-4-10 15.3 15.3 0 014-10z"/>
            </svg>
            <span>{{ 'SETTINGS.TRANSLATIONS_TITLE' | translate }}</span>
          </button>
          <button 
            type="button" 
            class="settings-nav-item" 
            [class.active]="activeSection() === 'security'"
            (click)="selectSection('security')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
              <path d="M7 11V7a5 5 0 0110 0v4"/>
            </svg>
            <span>{{ 'SETTINGS.SECURITY' | translate }}</span>
          </button>
          @if (isTenantOwnerOrAdmin()) {
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-restaurant-group-tab"
            [class.active]="activeSection() === 'restaurant-group'"
            (click)="selectSection('restaurant-group')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z"/>
              <polyline points="9 22 9 12 15 12 15 22"/>
            </svg>
            <span>{{ 'SETTINGS.RESTAURANT_GROUP_TAB' | translate }}</span>
          </button>
          }
          @if (isTenantOwner()) {
          <button
            type="button"
            class="settings-nav-item"
            data-testid="settings-data-privacy-tab"
            [class.active]="activeSection() === 'data-privacy'"
            (click)="selectSection('data-privacy')">
            <svg class="settings-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
            </svg>
            <span>{{ 'SETTINGS.DATA_AND_PRIVACY_TAB' | translate }}</span>
          </button>
          }
        </div>
        }
      </nav>

      <div class="content">
        @if (loading()) {
          <div class="loading-state">
            <div class="spinner"></div>
            <p>{{ 'SETTINGS.LOADING_SETTINGS' | translate }}</p>
          </div>
        } @else if (activeSection() === 'navigation') {
          <div class="section" data-testid="settings-navigation-section">
            <div class="section-header">
              <h2>{{ 'SETTINGS.UI_MODULES_TITLE' | translate }}</h2>
              <p>{{ 'SETTINGS.UI_MODULES_HINT' | translate }}</p>
            </div>
            <form (ngSubmit)="saveSettings()" class="settings-form">
              @for (row of uiModuleRows; track row.key) {
                <div class="form-group checkbox-row">
                  <label class="switch">
                    <input
                      type="checkbox"
                      [id]="'ui_mod_' + row.key"
                      [(ngModel)]="formData.ui_modules![row.key]"
                      [name]="'ui_mod_' + row.key"
                    />
                    <span class="slider round"></span>
                  </label>
                  <div>
                    <label class="check-label" [attr.for]="'ui_mod_' + row.key">{{ row.labelKey | translate }}</label>
                    <p class="hint">{{ row.descKey | translate }}</p>
                  </div>
                </div>
              }
              <div class="divider"></div>
              <h3 class="subsection-title">{{ 'SETTINGS.STAFF_HOME_MODE' | translate }}</h3>
              <p class="hint">{{ 'SETTINGS.STAFF_HOME_MODE_HINT' | translate }}</p>
              <div class="form-group">
                <label for="staff_home_mode">{{ 'SETTINGS.STAFF_HOME_MODE' | translate }}</label>
                <select
                  id="staff_home_mode"
                  name="staff_home_mode"
                  [(ngModel)]="formData.staff_home_mode"
                  data-testid="settings-staff-home-mode"
                >
                  <option value="dashboard">{{ 'SETTINGS.STAFF_HOME_DASHBOARD' | translate }}</option>
                  <option value="tables_canvas">{{ 'SETTINGS.STAFF_HOME_TABLES_CANVAS' | translate }}</option>
                  <option value="waiter_floor">{{ 'SETTINGS.STAFF_HOME_WAITER_FLOOR' | translate }}</option>
                </select>
              </div>
              <div class="divider"></div>
              <h3 class="subsection-title">{{ 'SETTINGS.WAITER_FLOOR_RECENT_ORDERS' | translate }}</h3>
              <p class="hint">{{ 'SETTINGS.WAITER_FLOOR_RECENT_ORDERS_HINT' | translate }}</p>
              <div class="form-group">
                <label for="waiter_floor_recent_orders_limit">{{
                  'SETTINGS.WAITER_FLOOR_RECENT_ORDERS_LIMIT' | translate
                }}</label>
                <input
                  type="number"
                  id="waiter_floor_recent_orders_limit"
                  name="waiter_floor_recent_orders_limit"
                  class="form-input"
                  min="0"
                  max="20"
                  [(ngModel)]="formData.waiter_floor_recent_orders_limit"
                  data-testid="settings-waiter-floor-recent-orders-limit"
                />
              </div>
              <div class="form-actions">
                <button type="button" class="btn btn-secondary" (click)="cancel()">{{ 'SETTINGS.CANCEL' | translate }}</button>
                <button type="submit" class="btn btn-primary" [disabled]="saving()">
                  {{ saving() ? ('SETTINGS.SAVING' | translate) : ('SETTINGS.SAVE_CHANGES' | translate) }}
                </button>
              </div>
              @if (error()) {
                <div class="toast error">
                  <span>{{ error() }}</span>
                  <button type="button" class="toast-close" (click)="dismissErrorToast()" aria-label="Dismiss">×</button>
                </div>
              }
              @if (success()) {
                <div class="toast success">
                  <span>{{ success() }}</span>
                  <button type="button" class="toast-close" (click)="dismissSuccessToast()" aria-label="Dismiss">×</button>
                </div>
              }
            </form>
          </div>
        } @else if (activeSection() === 'access-rights') {
          <div class="section" data-testid="settings-access-rights-section">
            <div class="section-header">
              <h2>{{ 'SETTINGS.ACCESS_RIGHTS_TITLE' | translate }}</h2>
              <p>{{ 'SETTINGS.ACCESS_RIGHTS_HINT' | translate }}</p>
            </div>
            <form (ngSubmit)="saveSettings()" class="settings-form">
              <h3 class="subsection-title">{{ 'SETTINGS.ACCESS_UNMARK_PAID_TITLE' | translate }}</h3>
              <p class="hint">{{ 'SETTINGS.ACCESS_UNMARK_PAID_HINT' | translate }}</p>
              @for (role of unmarkPaidRoleOptions; track role) {
                <div class="form-group checkbox-row">
                  <label class="switch">
                    <input
                      type="checkbox"
                      [id]="'unmark_role_' + role"
                      [checked]="isUnmarkPaidRoleEnabled(role)"
                      [disabled]="role === 'owner'"
                      (change)="toggleUnmarkPaidRole(role, $event)"
                      [attr.data-testid]="'settings-unmark-role-' + role"
                    />
                    <span class="slider round"></span>
                  </label>
                  <div>
                    <label class="check-label" [attr.for]="'unmark_role_' + role">
                      {{ ('USERS.ROLES.' + role.toUpperCase()) | translate }}
                      @if (role === 'owner') {
                        <span class="optional">({{ 'SETTINGS.ACCESS_ROLE_ALWAYS' | translate }})</span>
                      }
                    </label>
                  </div>
                </div>
              }

              <div class="divider"></div>

              <h3 class="subsection-title">{{ 'SETTINGS.ACCESS_DELETE_PAID_TITLE' | translate }}</h3>
              <div class="form-group checkbox-row">
                <label class="switch">
                  <input
                    type="checkbox"
                    [(ngModel)]="formData.delete_paid_orders_owner_only"
                    name="delete_paid_orders_owner_only"
                    data-testid="settings-delete-paid-orders-owner-only"
                  />
                  <span class="slider round"></span>
                </label>
                <div>
                  <label class="check-label">{{ 'SETTINGS.DELETE_PAID_ORDERS_OWNER_ONLY' | translate }}</label>
                  <p class="hint">{{ 'SETTINGS.DELETE_PAID_ORDERS_OWNER_ONLY_HINT' | translate }}</p>
                </div>
              </div>

              <div class="form-actions">
                <button type="button" class="btn btn-secondary" (click)="cancel()">{{ 'SETTINGS.CANCEL' | translate }}</button>
                <button type="submit" class="btn btn-primary" [disabled]="saving()">
                  {{ saving() ? ('SETTINGS.SAVING' | translate) : ('SETTINGS.SAVE_CHANGES' | translate) }}
                </button>
              </div>
              @if (error()) {
                <div class="toast error">
                  <span>{{ error() }}</span>
                  <button type="button" class="toast-close" (click)="dismissErrorToast()" aria-label="Dismiss">×</button>
                </div>
              }
              @if (success()) {
                <div class="toast success">
                  <span>{{ success() }}</span>
                  <button type="button" class="toast-close" (click)="dismissSuccessToast()" aria-label="Dismiss">×</button>
                </div>
              }
            </form>
          </div>
        } @else if (activeSection() === 'taxes') {
          <!-- Taxes (IVA) Section -->
          <div class="section" data-testid="settings-taxes-section">
            <div class="section-header">
              <h2>{{ 'SETTINGS.TAXES' | translate }}</h2>
              <p>{{ 'SETTINGS.TAXES_SUBTITLE' | translate }}</p>
            </div>
            <div class="form-card" style="margin-bottom: 1rem;">
              <form (ngSubmit)="saveDefaultTax()" class="settings-form">
                <div class="form-group">
                  <label for="default_tax_id">{{ 'SETTINGS.DEFAULT_TAX' | translate }}</label>
                  <select
                    id="default_tax_id"
                    data-testid="settings-default-tax-select"
                    [(ngModel)]="formData.default_tax_id"
                    name="default_tax_id"
                  >
                    <option [ngValue]="null">{{ 'SETTINGS.NO_DEFAULT_TAX' | translate }}</option>
                    @for (t of taxes(); track t.id) {
                      <option [ngValue]="t.id">{{ t.name }} ({{ t.rate_percent }}%)</option>
                    }
                  </select>
                  <small class="field-hint">{{ 'SETTINGS.DEFAULT_TAX_HINT' | translate }}</small>
                </div>
                <div class="form-group" style="margin-top: 1rem;">
                  <label for="price_display_mode">{{ 'SETTINGS.PRICE_DISPLAY_MODE' | translate }}</label>
                  <select
                    id="price_display_mode"
                    data-testid="settings-price-display-mode"
                    [(ngModel)]="formData.price_display_mode"
                    name="price_display_mode"
                  >
                    <option value="inclusive">{{ 'SETTINGS.PRICE_DISPLAY_INCLUSIVE' | translate }}</option>
                    <option value="exclusive">{{ 'SETTINGS.PRICE_DISPLAY_EXCLUSIVE' | translate }}</option>
                  </select>
                  <small class="field-hint">{{ 'SETTINGS.PRICE_DISPLAY_HINT' | translate }}</small>
                </div>
                <div class="form-group" style="margin-top: 1rem;">
                  <label for="billing_customer_import_match">{{ 'SETTINGS.BILLING_CUSTOMER_IMPORT_MATCH' | translate }}</label>
                  <select
                    id="billing_customer_import_match"
                    data-testid="settings-billing-customer-import-match"
                    [(ngModel)]="formData.billing_customer_import_match"
                    name="billing_customer_import_match"
                  >
                    <option value="email_then_tax_id">{{ 'SETTINGS.BILLING_CUSTOMER_IMPORT_EMAIL_THEN_TAX' | translate }}</option>
                    <option value="tax_id_then_email">{{ 'SETTINGS.BILLING_CUSTOMER_IMPORT_TAX_THEN_EMAIL' | translate }}</option>
                  </select>
                  <small class="field-hint">{{ 'SETTINGS.BILLING_CUSTOMER_IMPORT_MATCH_HINT' | translate }}</small>
                </div>
                <div class="form-actions" style="margin-top: 0.75rem;">
                  <button
                    type="submit"
                    class="btn btn-primary"
                    data-testid="settings-default-tax-save"
                    [disabled]="saving()"
                  >
                    {{ saving() ? ('SETTINGS.SAVING' | translate) : ('SETTINGS.SAVE_CHANGES' | translate) }}
                  </button>
                </div>
              </form>
              @if (error()) {
                <div class="toast error">
                  <span>{{ error() }}</span>
                  <button type="button" class="toast-close" (click)="dismissErrorToast()" aria-label="Dismiss">×</button>
                </div>
              }
              @if (success()) {
                <div class="toast success">
                  <span>{{ success() }}</span>
                  <button type="button" class="toast-close" (click)="dismissSuccessToast()" aria-label="Dismiss">×</button>
                </div>
              }
            </div>
            <div class="taxes-list">
              <table class="settings-table">
                <thead>
                  <tr>
                    <th>{{ 'SETTINGS.TAX_NAME' | translate }}</th>
                    <th>{{ 'SETTINGS.TAX_RATE' | translate }}</th>
                    <th>{{ 'SETTINGS.TAX_VALID_FROM' | translate }}</th>
                    <th>{{ 'SETTINGS.TAX_VALID_TO' | translate }}</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  @for (t of taxes(); track t.id) {
                    <tr>
                      <td>{{ t.name }}</td>
                      <td>{{ t.rate_percent }}%</td>
                      <td>{{ t.valid_from }}</td>
                      <td>{{ t.valid_to || '—' }}</td>
                      <td>
                        <button type="button" class="btn btn-sm btn-secondary" (click)="deleteTax(t.id)" [disabled]="settings()?.default_tax_id === t.id">
                          {{ 'COMMON.DELETE' | translate }}
                        </button>
                      </td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
            <div class="form-card" style="margin-top: 1rem;">
              <h3>{{ 'SETTINGS.ADD_TAX' | translate }}</h3>
              <form (ngSubmit)="addTax()" class="form-inline">
                <input type="text" [(ngModel)]="newTaxName" name="newTaxName" [placeholder]="'SETTINGS.TAX_NAME_PLACEHOLDER' | translate" required />
                <input type="number" min="0" max="100" [(ngModel)]="newTaxRate" name="newTaxRate" placeholder="10" style="width: 4rem;" />
                <span>%</span>
                <input type="date" [(ngModel)]="newTaxValidFrom" name="newTaxValidFrom" required />
                <input type="date" [(ngModel)]="newTaxValidTo" name="newTaxValidTo" placeholder="Optional" />
                <button type="submit" class="btn btn-primary">{{ 'SETTINGS.ADD_TAX_BUTTON' | translate }}</button>
              </form>
              @if (taxError()) {
                <p class="field-error">{{ taxError() }}</p>
              }
            </div>
          </div>
        } @else if (activeSection() === 'providers') {
          <!-- Providers Section -->
          <div class="section" data-testid="settings-providers-section">
            <div class="section-header">
              <h2>{{ 'SETTINGS.PROVIDERS' | translate }}</h2>
              <p>{{ 'SETTINGS.PROVIDERS_SUBTITLE' | translate }}</p>
            </div>
            @if (providersLoading()) {
              <div class="loading-state"><div class="spinner"></div><p>{{ 'SETTINGS.LOADING_SETTINGS' | translate }}</p></div>
            } @else {
              <div class="form-card" style="margin-bottom: 1rem;">
                <button type="button" class="btn btn-primary" data-testid="settings-add-provider-btn" (click)="openAddProviderModal()">{{ 'SETTINGS.ADD_PROVIDER' | translate }}</button>
              </div>
              @if (providers().length > 0) {
                <table class="settings-table" data-testid="settings-providers-table">
                  <thead>
                    <tr>
                      <th>{{ 'SETTINGS.PROVIDER_NAME' | translate }}</th>
                      <th>{{ 'SETTINGS.PROVIDER_TYPE' | translate }}</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    @for (p of providers(); track p.id) {
                      <tr>
                        <td>{{ p.name }}</td>
                        <td>{{ isOwnProvider(p) ? ('SETTINGS.PROVIDER_PERSONAL' | translate) : ('SETTINGS.PROVIDER_CATALOG' | translate) }}</td>
                        <td>
                          @if (isOwnProvider(p)) {
                            <button type="button" class="btn btn-sm btn-secondary" (click)="openEditProviderModal(p)" data-testid="settings-edit-provider-btn">{{ 'SETTINGS.EDIT_PROVIDER' | translate }}</button>
                            <button type="button" class="btn btn-sm btn-secondary" (click)="openAddProductModal(p)" style="margin-left: 0.25rem;">{{ 'SETTINGS.ADD_PRODUCT_TO_PROVIDER' | translate }}</button>
                            <button type="button" class="btn btn-sm btn-secondary" (click)="toggleProviderProducts(p)" style="margin-left: 0.25rem;">
                              {{ (p.id != null && providerProductsExpanded().has(p.id)) ? ('SETTINGS.HIDE_PRODUCTS' | translate) : ('SETTINGS.SHOW_PRODUCTS' | translate) }}
                            </button>
                          }
                        </td>
                      </tr>
                      @if (isOwnProvider(p) && p.id != null && providerProductsExpanded().has(p.id)) {
                        <tr>
                          <td colspan="3" style="padding-left: 1.5rem;">
                            @if ((providerProductsMap()[p.id] || []).length === 0) {
                              <span class="hint">{{ 'SETTINGS.NO_PRODUCTS_YET' | translate }}</span>
                            } @else {
                              <ul class="provider-products-list">
                                @for (prod of providerProductsMap()[p.id] || []; track prod.id) {
                                  <li>{{ prod.name }} – {{ formatProviderPrice(prod.price_cents) }}</li>
                                }
                              </ul>
                            }
                          </td>
                        </tr>
                      }
                    }
                  </tbody>
                </table>
              }
              @if (providersError()) {
                <p class="field-error">{{ providersError() }}</p>
              }
            }
          </div>
          <!-- Add Provider Modal -->
          @if (showAddProviderModal()) {
            <div class="modal-overlay">
              <div class="modal-content" (click)="$event.stopPropagation()" appFocusFirstInput>
                <div class="modal-header">
                  <h3>{{ 'SETTINGS.ADD_PROVIDER' | translate }}</h3>
                  <button type="button" class="btn-icon" (click)="closeAddProviderModal()">×</button>
                </div>
                <form (ngSubmit)="saveProvider()">
                  <div class="modal-body">
                    <div class="form-group">
                      <label for="newProviderName">{{ 'SETTINGS.PROVIDER_NAME' | translate }} *</label>
                      <input id="newProviderName" type="text" [(ngModel)]="newProviderName" name="newProviderName" required />
                    </div>
                    <div class="form-group">
                      <label for="newProviderPhone">{{ 'SETTINGS.PROVIDER_PHONE' | translate }}</label>
                      <input id="newProviderPhone" type="text" [(ngModel)]="newProviderPhone" name="newProviderPhone" />
                    </div>
                    <div class="form-group">
                      <label for="newProviderEmail">{{ 'SETTINGS.PROVIDER_EMAIL' | translate }}</label>
                      <input id="newProviderEmail" type="email" [(ngModel)]="newProviderEmail" name="newProviderEmail" />
                    </div>
                    @if (providerError()) {
                      <p class="field-error">{{ providerError() }}</p>
                    }
                  </div>
                  <div class="modal-actions">
                    <button type="button" class="btn btn-secondary" (click)="closeAddProviderModal()">{{ 'COMMON.CANCEL' | translate }}</button>
                    <button type="submit" class="btn btn-primary">{{ 'COMMON.SAVE' | translate }}</button>
                  </div>
                </form>
              </div>
            </div>
          }
          <!-- Edit Personal Provider Modal -->
          @if (showEditProviderModal()) {
            <div class="modal-overlay">
              <div class="modal-content" (click)="$event.stopPropagation()" appFocusFirstInput>
                <div class="modal-header">
                  <h3>{{ 'SETTINGS.EDIT_PROVIDER' | translate }}</h3>
                  <button type="button" class="btn-icon" (click)="closeEditProviderModal()">×</button>
                </div>
                <form (ngSubmit)="saveEditedProvider()">
                  <div class="modal-body">
                    <div class="form-group">
                      <label for="editProviderName">{{ 'SETTINGS.PROVIDER_NAME' | translate }} *</label>
                      <input id="editProviderName" type="text" [(ngModel)]="editProviderName" name="editProviderName" required />
                    </div>
                    <div class="form-group">
                      <label for="editProviderUrl">{{ 'SETTINGS.PROVIDER_URL_OPTIONAL' | translate }}</label>
                      <input id="editProviderUrl" type="text" [(ngModel)]="editProviderUrl" name="editProviderUrl" />
                    </div>
                    <div class="form-group">
                      <label for="editProviderPhone">{{ 'SETTINGS.PROVIDER_PHONE' | translate }}</label>
                      <input id="editProviderPhone" type="text" [(ngModel)]="editProviderPhone" name="editProviderPhone" />
                    </div>
                    <div class="form-group">
                      <label for="editProviderEmail">{{ 'SETTINGS.PROVIDER_EMAIL' | translate }}</label>
                      <input id="editProviderEmail" type="email" [(ngModel)]="editProviderEmail" name="editProviderEmail" />
                    </div>
                    <div class="form-group checkbox-small">
                      <input id="editProviderActive" type="checkbox" [(ngModel)]="editProviderActive" name="editProviderActive" />
                      <label for="editProviderActive">{{ 'SETTINGS.PROVIDER_ACTIVE' | translate }}</label>
                    </div>
                    @if (editProviderError()) {
                      <p class="field-error">{{ editProviderError() }}</p>
                    }
                  </div>
                  <div class="modal-actions">
                    <button type="button" class="btn btn-secondary" (click)="closeEditProviderModal()">{{ 'COMMON.CANCEL' | translate }}</button>
                    <button type="submit" class="btn btn-primary">{{ 'COMMON.SAVE' | translate }}</button>
                  </div>
                </form>
              </div>
            </div>
          }
          <!-- Add Product to Provider Modal -->
          @if (showAddProductModal()) {
            <div class="modal-overlay">
              <div class="modal-content" (click)="$event.stopPropagation()" appFocusFirstInput>
                <div class="modal-header">
                  <h3>{{ 'SETTINGS.ADD_PRODUCT_TO_PROVIDER' | translate }} – {{ selectedProviderForProduct()?.name }}</h3>
                  <button type="button" class="btn-icon" (click)="closeAddProductModal()">×</button>
                </div>
                <form (ngSubmit)="saveProviderProduct()">
                  <div class="modal-body">
                    <div class="form-group">
                      <label for="newProductName">{{ 'SETTINGS.PRODUCT_NAME' | translate }} *</label>
                      <input id="newProductName" type="text" [(ngModel)]="newProductName" name="newProductName" required />
                    </div>
                    <div class="form-group">
                      <label for="newProductPrice">{{ 'SETTINGS.PRODUCT_PRICE_CENTS' | translate }}</label>
                      <input id="newProductPrice" type="number" min="0" [(ngModel)]="newProductPrice" name="newProductPrice" placeholder="0" />
                    </div>
                    <div class="form-group">
                      <label for="newProductCategory">{{ 'SETTINGS.PRODUCT_CATEGORY_OPTIONAL' | translate }}</label>
                      <input id="newProductCategory" type="text" [(ngModel)]="newProductCategory" name="newProductCategory" placeholder="e.g. Supplies" />
                    </div>
                    <div class="form-group checkbox-small">
                      <input id="newProductOnSale" type="checkbox" [(ngModel)]="newProductOnSale" name="newProductOnSale" />
                      <label for="newProductOnSale">{{ 'SETTINGS.PRODUCT_ON_SALE' | translate }}</label>
                    </div>
                    @if (providerProductError()) {
                      <p class="field-error">{{ providerProductError() }}</p>
                    }
                  </div>
                  <div class="modal-actions">
                    <button type="button" class="btn btn-secondary" (click)="closeAddProductModal()">{{ 'COMMON.CANCEL' | translate }}</button>
                    <button type="submit" class="btn btn-primary">{{ 'COMMON.SAVE' | translate }}</button>
                  </div>
                </form>
              </div>
            </div>
          }
        } @else if (activeSection() === 'restaurant-group') {
          <app-restaurant-group-settings />
        } @else if (activeSection() === 'kitchen-stations') {
          <app-kitchen-stations-settings />
        } @else if (activeSection() === 'service-run') {
          <app-service-run-settings />
        } @else if (activeSection() === 'loyalty') {
          <app-loyalty-settings />
        } @else if (activeSection() === 'printing') {
          <app-print-settings />
        } @else if (activeSection() === 'mcp') {
          <app-mcp-settings />
        } @else if (activeSection() === 'promos') {
          <app-promo-settings />
        } @else if (activeSection() === 'social-posts') {
          <app-social-posts-settings />
        } @else if (activeSection() === 'newsletter') {
          <app-newsletter-settings />
        } @else if (activeSection() === 'contract-templates') {
          <app-contract-templates-settings />
        } @else if (activeSection() === 'translations') {
          <!-- Translations Section (Independent) -->
            <div class="section">
              <div class="section-header">
                <h2>{{ 'SETTINGS.TRANSLATIONS_TITLE' | translate }}</h2>
                <p>{{ 'SETTINGS.TRANSLATIONS_SUBTITLE' | translate }}</p>
              </div>
              <app-translations></app-translations>
            </div>
          } @else if (activeSection() === 'security') {
          <!-- Security (OTP) Section -->
          <div class="section" data-testid="settings-security-section">
            <div class="section-header">
              <h2>{{ 'SETTINGS.SECURITY' | translate }}</h2>
              <p>{{ 'SETTINGS.SECURITY_SUBTITLE' | translate }}</p>
            </div>
            @if (isTenantOwnerOrAdmin()) {
            <div class="form-card" style="margin-bottom: 1rem;" data-testid="settings-require-staff-otp">
              <h3>{{ 'SETTINGS.OTP_ENFORCE_TITLE' | translate }}</h3>
              <p class="hint">{{ 'SETTINGS.OTP_ENFORCE_HINT' | translate }}</p>
              <label class="switch">
                <input
                  type="checkbox"
                  [ngModel]="!!settings()?.require_staff_otp"
                  (ngModelChange)="onRequireStaffOtpChange($event)"
                  [disabled]="requireStaffOtpSaving()"
                  name="requireStaffOtp"
                  data-testid="require-staff-otp-toggle"
                />
                <span class="slider"></span>
              </label>
            </div>
            }
            @if (otpStatusLoading()) {
              <div class="loading-state"><div class="spinner"></div><p>{{ 'SETTINGS.LOADING_SETTINGS' | translate }}</p></div>
            } @else if (otpRecoveryCodes()?.length) {
              <div class="form-card" data-testid="otp-recovery-codes-panel">
                <h3>{{ 'SETTINGS.OTP_RECOVERY_TITLE' | translate }}</h3>
                <p class="hint">{{ 'SETTINGS.OTP_RECOVERY_HINT' | translate }}</p>
                <ul class="otp-recovery-list" data-testid="otp-recovery-codes-list">
                  @for (code of otpRecoveryCodes(); track code) {
                    <li><code>{{ code }}</code></li>
                  }
                </ul>
                <div class="otp-secret-row" style="margin-top: 0.75rem;">
                  <button type="button" class="btn btn-secondary btn-sm" data-testid="otp-recovery-copy" (click)="copyOtpRecoveryCodes()">
                    {{
                      otpRecoveryCopied()
                        ? ('SETTINGS.OTP_RECOVERY_COPIED' | translate)
                        : ('SETTINGS.OTP_RECOVERY_COPY_ALL' | translate)
                    }}
                  </button>
                  <button type="button" class="btn btn-secondary btn-sm" data-testid="otp-recovery-download" (click)="downloadOtpRecoveryCodes()">
                    {{ 'SETTINGS.OTP_RECOVERY_DOWNLOAD' | translate }}
                  </button>
                </div>
                <div class="form-group checkbox-row" style="margin-top: 1rem;">
                  <label class="checkbox-label">
                    <input
                      type="checkbox"
                      [(ngModel)]="otpRecoverySavedConfirm"
                      name="otpRecoverySavedConfirm"
                      data-testid="otp-recovery-saved-confirm"
                    />
                    {{ 'SETTINGS.OTP_RECOVERY_SAVED_CONFIRM' | translate }}
                  </label>
                </div>
                <button
                  type="button"
                  class="btn btn-primary"
                  data-testid="otp-recovery-continue"
                  (click)="dismissOtpRecoveryCodes()"
                  [disabled]="!otpRecoverySavedConfirm"
                >
                  {{ 'SETTINGS.OTP_RECOVERY_CONTINUE' | translate }}
                </button>
                @if (otpError()) {
                  <p class="field-error">{{ otpError() }}</p>
                }
              </div>
            } @else if (otpSetupResult()) {
              <div class="form-card">
                <h3>{{ 'SETTINGS.OTP_SCAN_OR_ENTER' | translate }}</h3>
                <p class="hint">{{ 'SETTINGS.OTP_ADD_TO_APP' | translate }}</p>
                <div class="otp-secret-row">
                  <code class="otp-secret" data-testid="otp-secret-value">{{ otpSetupResult()?.secret }}</code>
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    data-testid="otp-secret-copy"
                    (click)="copyOtpSecret()"
                  >
                    {{
                      otpSecretCopied()
                        ? ('SETTINGS.OTP_SECRET_COPIED' | translate)
                        : ('COMMON.COPY' | translate)
                    }}
                  </button>
                </div>
                <div class="form-group" style="margin-top: 1rem;">
                  <label for="otp-confirm-code">{{ 'SETTINGS.OTP_ENTER_CODE' | translate }}</label>
                  <input id="otp-confirm-code" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="6" [(ngModel)]="otpConfirmCode" name="otpConfirmCode" data-testid="otp-confirm-code" [placeholder]="'SETTINGS.OTP_CODE_PLACEHOLDER' | translate" />
                  <button type="button" class="btn btn-primary" data-testid="otp-confirm-submit" (click)="confirmOtpEnable()" [disabled]="!otpConfirmCode || otpConfirmCode.length !== 6 || otpConfirming()">
                    {{ otpConfirming() ? ('SETTINGS.OTP_CONFIRMING' | translate) : ('SETTINGS.OTP_ENABLE' | translate) }}
                  </button>
                  <button type="button" class="btn btn-secondary" (click)="cancelOtpSetup()">{{ 'COMMON.CANCEL' | translate }}</button>
                </div>
                @if (otpError()) {
                  <p class="field-error">{{ otpError() }}</p>
                }
              </div>
            } @else if (otpStatus()?.otp_enabled) {
              <div class="form-card">
                <p class="otp-enabled-msg">{{ 'SETTINGS.OTP_ENABLED' | translate }}</p>
                <p class="hint" data-testid="otp-recovery-remaining">
                  {{
                    'SETTINGS.OTP_RECOVERY_REMAINING'
                      | translate: { count: otpStatus()?.recovery_codes_remaining ?? 0 }
                  }}
                </p>
                <div class="form-group" style="margin-top: 1rem;">
                  <label for="otp-regen-password">{{ 'SETTINGS.OTP_RECOVERY_REGENERATE_PASSWORD' | translate }}</label>
                  <input
                    id="otp-regen-password"
                    type="password"
                    autocomplete="current-password"
                    [(ngModel)]="otpRegenPassword"
                    name="otpRegenPassword"
                    data-testid="otp-regen-password"
                    [placeholder]="'AUTH.PASSWORD' | translate"
                  />
                  <button
                    type="button"
                    class="btn btn-secondary"
                    data-testid="otp-regen-submit"
                    (click)="regenerateOtpRecoveryCodes()"
                    [disabled]="!otpRegenPassword.trim() || otpRegenerating()"
                  >
                    {{
                      otpRegenerating()
                        ? ('SETTINGS.OTP_RECOVERY_REGENERATING' | translate)
                        : ('SETTINGS.OTP_RECOVERY_REGENERATE' | translate)
                    }}
                  </button>
                </div>
                @if (otpStatus()?.can_disable_otp !== false && !otpStatus()?.require_staff_otp) {
                  <div class="form-group" style="margin-top: 1.25rem;">
                    <label for="otp-disable-password">{{ 'SETTINGS.OTP_DISABLE_ENTER_PASSWORD' | translate }}</label>
                    <input
                      id="otp-disable-password"
                      type="password"
                      autocomplete="current-password"
                      [(ngModel)]="otpDisablePassword"
                      name="otpDisablePassword"
                      data-testid="otp-disable-password"
                      [placeholder]="'AUTH.PASSWORD' | translate"
                    />
                    <button
                      type="button"
                      class="btn btn-secondary"
                      data-testid="otp-disable-submit"
                      (click)="disableOtp()"
                      [disabled]="!otpDisablePassword.trim() || otpDisabling()"
                    >
                      {{ otpDisabling() ? ('SETTINGS.OTP_DISABLING' | translate) : ('SETTINGS.OTP_DISABLE' | translate) }}
                    </button>
                  </div>
                } @else {
                  <p class="hint" style="margin-top: 1rem;">{{ 'SETTINGS.OTP_ENFORCE_ON_HINT' | translate }}</p>
                  <div class="form-group" style="margin-top: 0.75rem;">
                    <label for="otp-reset-password">{{ 'SETTINGS.OTP_RESET_ENTER_PASSWORD' | translate }}</label>
                    <input
                      id="otp-reset-password"
                      type="password"
                      autocomplete="current-password"
                      [(ngModel)]="otpDisablePassword"
                      name="otpResetPassword"
                      data-testid="otp-reset-password"
                      [placeholder]="'AUTH.PASSWORD' | translate"
                    />
                    <button
                      type="button"
                      class="btn btn-secondary"
                      data-testid="otp-reset-submit"
                      (click)="resetOtp()"
                      [disabled]="!otpDisablePassword.trim() || otpDisabling()"
                    >
                      {{ otpDisabling() ? ('SETTINGS.OTP_RESETTING' | translate) : ('SETTINGS.OTP_RESET' | translate) }}
                    </button>
                  </div>
                }
                @if (otpError()) {
                  <p class="field-error">{{ otpError() }}</p>
                }
              </div>
            } @else {
              <div class="form-card">
                <p class="hint">{{ 'SETTINGS.OTP_DESCRIPTION' | translate }}</p>
                <button type="button" class="btn btn-primary" (click)="startOtpSetup()" [disabled]="otpSettingUp()">
                  {{ otpSettingUp() ? ('SETTINGS.OTP_SETTING_UP' | translate) : ('SETTINGS.OTP_ENABLE_BUTTON' | translate) }}
                </button>
                @if (otpError()) {
                  <p class="field-error">{{ otpError() }}</p>
                }
              </div>
            }
            <div
              class="form-card"
              style="margin-top: 1.5rem;"
              data-testid="settings-passkeys-card"
              data-settings-anchor="passkeys"
            >
              <h3>{{ 'SETTINGS.PASSKEYS_TITLE' | translate }}</h3>
              <p class="hint">{{ 'SETTINGS.PASSKEYS_MANAGE_IN_ACCOUNT' | translate }}</p>
              <button
                type="button"
                class="btn btn-primary"
                data-testid="settings-passkeys-account-link"
                (click)="goToAccountSecurity()"
              >
                {{ 'SETTINGS.PASSKEYS_ACCOUNT_LINK' | translate }}
              </button>
            </div>
            @if (isTenantOwnerOrAdmin()) {
              <div class="form-card" style="margin-top: 1.5rem;" data-testid="settings-activity-audit">
                <h3>{{ 'SETTINGS.ACTIVITY_AUDIT_TITLE' | translate }}</h3>
                <p class="hint">{{ 'SETTINGS.ACTIVITY_AUDIT_HINT' | translate }}</p>
                <div class="activity-audit-filters">
                  <div class="form-group">
                    <label for="settings-activity-from">{{ 'REPORTS.FROM' | translate }}</label>
                    <input
                      id="settings-activity-from"
                      type="date"
                      [ngModel]="activityFromDate()"
                      (ngModelChange)="activityFromDate.set($event)"
                      name="activityFromDate"
                      data-testid="settings-activity-from"
                    />
                  </div>
                  <div class="form-group">
                    <label for="settings-activity-to">{{ 'REPORTS.TO' | translate }}</label>
                    <input
                      id="settings-activity-to"
                      type="date"
                      [ngModel]="activityToDate()"
                      (ngModelChange)="activityToDate.set($event)"
                      name="activityToDate"
                      data-testid="settings-activity-to"
                    />
                  </div>
                  <div class="form-group">
                    <label for="settings-activity-category">{{ 'SETTINGS.ACTIVITY_AUDIT_CATEGORY' | translate }}</label>
                    <select
                      id="settings-activity-category"
                      [ngModel]="activityFilterCategory()"
                      (ngModelChange)="activityFilterCategory.set($event); loadActivityEvents()"
                      name="activityFilterCategory"
                      data-testid="settings-activity-category"
                    >
                      <option value="">{{ 'SETTINGS.ACTIVITY_CAT_ALL' | translate }}</option>
                      <option value="login">{{ 'SETTINGS.ACTIVITY_CAT_LOGIN' | translate }}</option>
                      <option value="staff">{{ 'SETTINGS.ACTIVITY_CAT_STAFF' | translate }}</option>
                      <option value="floor">{{ 'SETTINGS.ACTIVITY_CAT_FLOOR' | translate }}</option>
                      <option value="cash">{{ 'SETTINGS.ACTIVITY_CAT_CASH' | translate }}</option>
                    </select>
                  </div>
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    data-testid="settings-activity-refresh"
                    (click)="loadActivityEvents()"
                    [disabled]="activityEventsLoading()"
                  >
                    {{
                      activityEventsLoading()
                        ? ('COMMON.LOADING' | translate)
                        : ('SETTINGS.ACTIVITY_AUDIT_REFRESH' | translate)
                    }}
                  </button>
                </div>
                @if (activityEventsError()) {
                  <p class="field-error">{{ activityEventsError() }}</p>
                }
                @if (activityEventsLoading()) {
                  <p class="muted">{{ 'COMMON.LOADING' | translate }}</p>
                } @else if (activityEvents().length === 0) {
                  <p class="muted">{{ 'SETTINGS.ACTIVITY_AUDIT_EMPTY' | translate }}</p>
                } @else {
                  <div class="activity-audit-table-wrap">
                    <table class="activity-audit-table" data-testid="settings-activity-table">
                      <thead>
                        <tr>
                          <th>{{ 'SETTINGS.ACTIVITY_COL_WHEN' | translate }}</th>
                          <th>{{ 'SETTINGS.ACTIVITY_COL_ACTION' | translate }}</th>
                          <th>{{ 'SETTINGS.ACTIVITY_COL_ACTOR' | translate }}</th>
                          <th>{{ 'SETTINGS.ACTIVITY_COL_SUMMARY' | translate }}</th>
                        </tr>
                      </thead>
                      <tbody>
                        @for (ev of activityEvents(); track ev.id) {
                          <tr>
                            <td>{{ formatActivityTime(ev.created_at) }}</td>
                            <td>{{ formatActivityAction(ev.action) }}</td>
                            <td>{{ ev.actor_name || ('SETTINGS.ACTIVITY_ACTOR_UNKNOWN' | translate) }}</td>
                            <td>{{ ev.summary }}</td>
                          </tr>
                        }
                      </tbody>
                    </table>
                  </div>
                }
              </div>
            }
            <div class="form-card clock-qr-card" style="margin-top: 1.5rem;" data-testid="settings-clock-qr-card">
              <h3>{{ 'SETTINGS.CLOCK_QR_TITLE' | translate }}</h3>
              <p class="hint">{{ 'SETTINGS.CLOCK_QR_DESC' | translate }}</p>
              @if (settings()?.clock_qr_active) {
                <p class="muted">{{ 'SETTINGS.CLOCK_QR_ACTIVE' | translate }}</p>
              } @else {
                <p class="muted">{{ 'SETTINGS.CLOCK_QR_OFF' | translate }}</p>
              }
              @if (settings()?.clock_qr_active && settings()?.clock_qr_downloadable === false) {
                <p class="hint" style="margin-top: 0.5rem;">{{ 'SETTINGS.CLOCK_QR_LEGACY_REGENERATE_HINT' | translate }}</p>
              }
              <div class="form-group checkbox-row" style="margin-top: 1rem;">
                <label class="switch">
                  <input
                    type="checkbox"
                    [(ngModel)]="formData.clock_qr_location_verify"
                    name="clock_qr_location_verify"
                    (change)="saveClockQrLocationVerify()"
                  />
                  <span class="slider round"></span>
                </label>
                <div>
                  <span class="check-label">{{ 'SETTINGS.CLOCK_QR_LOCATION_VERIFY' | translate }}</span>
                  <p class="hint">{{ 'SETTINGS.CLOCK_QR_LOCATION_VERIFY_HINT' | translate }}</p>
                </div>
              </div>
              <div class="form-actions" style="margin-top: 1rem;">
                <button type="button" class="btn btn-primary" (click)="regenerateClockQr()" [disabled]="clockQrBusy()">
                  {{ 'SETTINGS.CLOCK_QR_REGENERATE' | translate }}
                </button>
                <button
                  type="button"
                  class="btn btn-secondary"
                  (click)="disableClockQr()"
                  [disabled]="clockQrBusy() || !settings()?.clock_qr_active">
                  {{ 'SETTINGS.CLOCK_QR_DISABLE' | translate }}
                </button>
              </div>
              @if (clockQrTokenLoading()) {
                <p class="hint" style="margin-top: 1rem;">{{ 'SETTINGS.CLOCK_QR_TOKEN_LOADING' | translate }}</p>
              } @else if (clockQrLastToken()) {
                <p class="hint" style="margin-top: 1rem;">{{ 'SETTINGS.CLOCK_QR_URL_HINT' | translate }}</p>
                <code class="otp-secret" style="word-break: break-all;">{{ clockQrLastToken() }}</code>
                <div class="clock-qr-token-actions" style="margin-top: 0.5rem; display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center;">
                  <button type="button" class="btn btn-secondary btn-sm" (click)="copyClockQrToken()">{{ 'COMMON.COPY' | translate }}</button>
                  @if (settings()?.clock_qr_active) {
                    <button
                      type="button"
                      class="btn btn-secondary btn-sm"
                      data-testid="settings-download-clock-qr-png"
                      (click)="downloadClockQrForPrinting()"
                      [disabled]="clockQrDownloadBusy()">
                      {{ clockQrDownloadBusy() ? ('COMMON.LOADING' | translate) : ('SETTINGS.CLOCK_QR_DOWNLOAD_PRINT' | translate) }}
                    </button>
                  }
                </div>
              }
            </div>
          </div>
          } @else if (activeSection() === 'data-privacy') {
          <div class="section" data-testid="settings-data-privacy-section">
            <div class="section-header">
              <h2>{{ 'SETTINGS.DATA_EXPORT_TITLE' | translate }}</h2>
              <p>{{ 'SETTINGS.DATA_EXPORT_DESC' | translate }}</p>
            </div>
            <div class="form-card data-export-card">
              <button
                type="button"
                class="btn btn-primary"
                data-testid="settings-download-export"
                (click)="downloadTenantDataExport()"
                [disabled]="dataExporting()">
                {{ dataExporting() ? ('SETTINGS.DATA_EXPORTING' | translate) : ('SETTINGS.DATA_EXPORT_BUTTON' | translate) }}
              </button>
            </div>
            <div class="danger-zone">
              <h2>{{ 'SETTINGS.DANGER_ZONE_TITLE' | translate }}</h2>
              <p class="danger-lede">{{ 'SETTINGS.DANGER_ZONE_DESC' | translate }}</p>
              <div class="form-group">
                <label for="purge-confirm-name">{{ 'SETTINGS.PURGE_CONFIRM_LABEL' | translate }}</label>
                <input
                  id="purge-confirm-name"
                  type="text"
                  name="purgeConfirmName"
                  [(ngModel)]="purgeConfirmTenantName"
                  [placeholder]="settings()?.name || ('SETTINGS.PURGE_PLACEHOLDER' | translate)"
                  autocomplete="off"
                  data-testid="settings-purge-confirm-input"
                />
              </div>
              @if (purgeError()) {
                <p class="field-error">{{ purgeError() }}</p>
              }
              <button
                type="button"
                class="btn btn-danger-outline"
                data-testid="settings-purge-button"
                (click)="purgeTenantForever()"
                [disabled]="purging() || !purgeConfirmTenantName.trim()">
                {{ purging() ? ('SETTINGS.PURGING' | translate) : ('SETTINGS.PURGE_BUTTON' | translate) }}
              </button>
            </div>
          </div>
          } @else {
            <!-- Tenant Settings Sections (Shared Form) -->
            <form (ngSubmit)="saveSettings()" class="settings-form">

              <!-- Setup / onboarding checklist (#463) -->
              @if (activeSection() === 'setup') {
                <div class="section" data-testid="settings-setup-section">
                  <div class="section-header">
                    <h2>{{ 'SETTINGS.SETUP_TITLE' | translate }}</h2>
                    <p>{{ 'SETTINGS.SETUP_SUBTITLE' | translate }}</p>
                  </div>
                  @if (onboardingChecklist(); as cl) {
                    <ul class="setup-checklist" data-testid="settings-setup-checklist">
                      @for (item of cl.items; track item.id) {
                        <li [class.done]="item.done">
                          <span class="setup-status" aria-hidden="true">{{ item.done ? '✓' : '○' }}</span>
                          <a [href]="item.link" (click)="onSetupItemClick($event, item.link)">
                            {{ setupItemLabel(item.id) | translate }}
                            @if (!item.critical) {
                              <span class="optional-tag">{{ 'ONBOARDING_CHECKLIST.OPTIONAL' | translate }}</span>
                            }
                          </a>
                        </li>
                      }
                    </ul>
                    <div class="form-group checkbox-group">
                      <label>
                        <input
                          type="checkbox"
                          [(ngModel)]="formData.cash_only_payments_ack"
                          name="cash_only_payments_ack_setup"
                          data-testid="cash-only-ack-setup"
                        />
                        {{ 'SETTINGS.CASH_ONLY_ACK' | translate }}
                      </label>
                      <p class="hint">{{ 'SETTINGS.CASH_ONLY_ACK_HINT' | translate }}</p>
                    </div>
                    <div class="setup-actions">
                      @if (cl.dismissed) {
                        <button type="button" class="btn-secondary" data-testid="checklist-undismiss" (click)="undismissChecklist()">
                          {{ 'SETTINGS.SETUP_SHOW_ON_HOME' | translate }}
                        </button>
                      } @else {
                        <p class="hint">{{ 'SETTINGS.SETUP_VISIBLE_ON_HOME' | translate }}</p>
                        <button type="button" class="btn-secondary" data-testid="checklist-dismiss-setup" (click)="dismissChecklistFromSetup()">
                          {{ 'ONBOARDING_CHECKLIST.DISMISS' | translate }}
                        </button>
                      }
                    </div>
                  } @else {
                    <p class="hint">{{ 'SETTINGS.SETUP_LOADING' | translate }}</p>
                  }
                </div>
              }

              <!-- General Section -->
              @if (activeSection() === 'general') {
                <div class="section">
                  <div class="section-header">
                    <h2>{{ 'SETTINGS.BUSINESS_PROFILE' | translate }}</h2>
                    <p>{{ 'SETTINGS.SUBTITLE' | translate }}</p>
                  </div>
                  
                  <!-- Logo -->
                  <div class="form-group">
                    <label>{{ 'SETTINGS.LOGO' | translate }}</label>
                    <div class="logo-upload-wrapper">
                      @if (logoPreview() || settings()?.logo_filename) {
                        <div class="current-logo">
                          <img [src]="getDisplayLogoSrc()" alt="Logo" />
                          <button type="button" class="btn-icon-danger" (click)="removeLogo()" title="{{ 'SETTINGS.REMOVE_LOGO' | translate }}">✕</button>
                        </div>
                      }
                      <div class="upload-controls">
                        <input
                          type="file"
                          id="logo-upload"
                          accept="image/jpeg,image/png,image/webp,image/avif,image/svg+xml,.svg"
                          (change)="onLogoSelected($event)"
                          hidden
                        />
                        <label for="logo-upload" class="btn btn-secondary">
                          {{ 'SETTINGS.UPLOAD_LOGO' | translate }}
                        </label>
                        <span class="hint">{{ 'SETTINGS.UPLOAD_LOGO_HINT' | translate }}</span>
                      </div>
                    </div>
                  </div>

                  <!-- Header background image -->
                  <div class="form-group">
                    <label>{{ 'SETTINGS.HEADER_BACKGROUND' | translate }}</label>
                    <div class="logo-upload-wrapper">
                      @if (headerBackgroundPreview() || settings()?.header_background_filename) {
                        <div class="current-logo header-bg-preview">
                          <img [src]="getHeaderBackgroundDisplaySrc()" alt="Header background" />
                          <button type="button" class="btn-icon-danger" (click)="removeHeaderBackground()" title="{{ 'SETTINGS.REMOVE_HEADER_BACKGROUND' | translate }}">✕</button>
                        </div>
                      }
                      <div class="upload-controls">
                        <input
                          type="file"
                          id="header-bg-upload"
                          accept="image/jpeg,image/png,image/webp,image/avif"
                          (change)="onHeaderBackgroundSelected($event)"
                          hidden
                        />
                        <label for="header-bg-upload" class="btn btn-secondary">
                          {{ 'SETTINGS.UPLOAD_HEADER_BACKGROUND' | translate }}
                        </label>
                        <span class="hint">{{ 'SETTINGS.HEADER_BACKGROUND_HINT' | translate }}</span>
                      </div>
                    </div>
                  </div>

                  <!-- Basic Info -->
                  <div class="form-row">
                    <div class="form-group">
                      <label for="name">{{ 'SETTINGS.BUSINESS_NAME' | translate }} *</label>
                      <input type="text" id="name" [(ngModel)]="formData.name" name="name" required />
                    </div>

                    <div class="form-group">
                      <label for="business_type">{{ 'SETTINGS.BUSINESS_TYPE' | translate }}</label>
                      <select id="business_type" [(ngModel)]="formData.business_type" name="business_type">
                        <option [value]="null">{{ 'SETTINGS.SELECT_BUSINESS_TYPE' | translate }}</option>
                        <option value="restaurant">{{ 'SETTINGS.BUSINESS_TYPE_RESTAURANT' | translate }}</option>
                        <option value="bar">{{ 'SETTINGS.BUSINESS_TYPE_BAR' | translate }}</option>
                        <option value="cafe">{{ 'SETTINGS.BUSINESS_TYPE_CAFE' | translate }}</option>
                        <option value="retail">{{ 'SETTINGS.BUSINESS_TYPE_RETAIL' | translate }}</option>
                      </select>
                    </div>
                  </div>

                  <div class="form-group">
                    <label for="description">{{ 'SETTINGS.DESCRIPTION' | translate }}</label>
                    <textarea id="description" [(ngModel)]="formData.description" name="description" rows="3"></textarea>
                  </div>

                  <div class="form-group">
                    <label for="public_background_color">{{ 'SETTINGS.PUBLIC_BACKGROUND_COLOR' | translate }}</label>
                    <div class="background-color-row">
                      <input
                        type="color"
                        id="public_background_color"
                        [value]="publicBackgroundColorPickerValue()"
                        (input)="onPublicBackgroundColorPicked($any($event.target).value)"
                        class="color-input"
                        data-testid="settings-public-background-color"
                      />
                      <input
                        type="text"
                        [(ngModel)]="formData.public_background_color"
                        (ngModelChange)="onPublicBackgroundHexModelChange($event)"
                        name="public_background_color_hex"
                        placeholder="#1E22AA"
                        class="hex-input"
                        data-testid="settings-public-background-color-hex"
                        (blur)="normalizePublicBackgroundHex()"
                      />
                      <button
                        type="button"
                        class="btn btn-secondary btn-sm"
                        (click)="applyPublicBackgroundRal5002Preset()"
                        [attr.title]="'SETTINGS.PRESET_RAL5002_TITLE' | translate"
                        data-testid="settings-preset-ral5002"
                      >
                        {{ 'SETTINGS.PRESET_RAL5002' | translate }}
                      </button>
                    </div>
                    <small class="field-hint">{{ 'SETTINGS.PUBLIC_BACKGROUND_COLOR_HINT' | translate }}</small>
                  </div>

                  <div class="form-group">
                    <label for="public_primary_color">{{ 'SETTINGS.PUBLIC_PRIMARY_COLOR' | translate }}</label>
                    <div class="background-color-row">
                      <input
                        type="color"
                        id="public_primary_color"
                        [value]="formData.public_primary_color || '#2563EB'"
                        (input)="formData.public_primary_color = $any($event.target).value"
                        class="color-input"
                        data-testid="settings-public-primary-color"
                      />
                      <input
                        type="text"
                        [(ngModel)]="formData.public_primary_color"
                        name="public_primary_color_hex"
                        placeholder="#2563EB"
                        class="hex-input"
                        data-testid="settings-public-primary-color-hex"
                      />
                      <button
                        type="button"
                        class="btn btn-secondary btn-sm"
                        (click)="formData.public_primary_color = '#2563EB'"
                        [attr.title]="'SETTINGS.PRESET_PRIMARY_BLUE' | translate"
                      >
                        {{ 'SETTINGS.PRESET_PRIMARY_BLUE' | translate }}
                      </button>
                      <button
                        type="button"
                        class="btn btn-secondary btn-sm"
                        (click)="formData.public_primary_color = '#16A34A'"
                        [attr.title]="'SETTINGS.PRESET_PRIMARY_GREEN' | translate"
                      >
                        {{ 'SETTINGS.PRESET_PRIMARY_GREEN' | translate }}
                      </button>
                    </div>
                    <small class="field-hint">{{ 'SETTINGS.PUBLIC_PRIMARY_COLOR_HINT' | translate }}</small>
                  </div>

                  <div class="form-group">
                    <label for="timezone">{{ 'SETTINGS.TIMEZONE' | translate }}</label>
                    <div class="timezone-select-wrapper">
                      <input
                        type="text"
                        id="timezone-search"
                        [(ngModel)]="timezoneSearch"
                        name="timezoneSearch"
                        [placeholder]="'SETTINGS.SEARCH_TIMEZONE' | translate"
                        (focus)="timezoneDropdownOpen = true"
                        (blur)="timezoneDropdownOpen = false"
                        (input)="filterTimezones()"
                        autocomplete="off"
                      />
                      @if (timezoneDropdownOpen && filteredTimezones.length > 0) {
                        <div class="timezone-dropdown">
                          @for (tz of filteredTimezones; track tz) {
                            <div
                              class="timezone-option"
                              [class.selected]="formData.timezone === tz"
                              (mousedown)="selectTimezone(tz)">
                              {{ tz }}
                            </div>
                          }
                        </div>
                      }
                    </div>
                    @if (formData.timezone) {
                      <small class="field-hint">{{ formData.timezone }}</small>
                    } @else {
                      <small class="field-hint field-warning">{{ 'SETTINGS.TIMEZONE_NOT_SET' | translate }}</small>
                    }
                  </div>

                  <div class="form-group">
                    <label for="country_code">{{ 'SETTINGS.COUNTRY_CODE' | translate }}</label>
                    <input
                      type="text"
                      id="country_code"
                      name="country_code"
                      [(ngModel)]="formData.country_code"
                      maxlength="2"
                      [placeholder]="'ES'"
                      class="country-code-input"
                      autocomplete="off"
                    />
                    <small class="field-hint">{{ 'SETTINGS.COUNTRY_CODE_HINT' | translate }}</small>
                  </div>

                  <div class="divider"></div>

                  <h3>{{ 'SETTINGS.LOCATION_VERIFICATION' | translate }}</h3>
                  <p class="section-desc">{{ 'SETTINGS.LOCATION_VERIFICATION_DESC' | translate }}</p>

                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.location_check_enabled" name="location_check_enabled">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.ENABLE_LOCATION_CHECK' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.ENABLE_LOCATION_CHECK_HINT' | translate }}</p>
                    </div>
                  </div>

                  @if (formData.location_check_enabled) {
                    <div class="location-settings">
                      <div class="form-row">
                        <div class="form-group">
                          <label>{{ 'SETTINGS.LATITUDE' | translate }}</label>
                          <input type="number" step="0.000001" [(ngModel)]="formData.latitude" name="latitude" placeholder="e.g. 41.385064" />
                        </div>
                        <div class="form-group">
                          <label>{{ 'SETTINGS.LONGITUDE' | translate }}</label>
                          <input type="number" step="0.000001" [(ngModel)]="formData.longitude" name="longitude" placeholder="e.g. 2.173404" />
                        </div>
                      </div>
                      <div class="form-group">
                        <label>{{ 'SETTINGS.LOCATION_RADIUS' | translate }}</label>
                        <input type="number" [(ngModel)]="formData.location_radius_meters" name="location_radius_meters" placeholder="100" />
                        <p class="hint">{{ 'SETTINGS.LOCATION_RADIUS_HINT' | translate }}</p>
                      </div>
                      <button type="button" class="btn btn-secondary btn-sm" (click)="useCurrentLocation()">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                          <circle cx="12" cy="12" r="10"/>
                          <circle cx="12" cy="12" r="3"/>
                        </svg>
                        {{ 'SETTINGS.USE_CURRENT_LOCATION' | translate }}
                      </button>
                    </div>
                  }
                </div>
              }

              <!-- Contact Section -->
              @if (activeSection() === 'contact') {
                <div class="section">
                  <div class="section-header">
                    <h2>{{ 'SETTINGS.CONTACT_INFO' | translate }}</h2>
                    <p>{{ 'SETTINGS.CONTACT_INFO_SUBTITLE' | translate }}</p>
                  </div>
                  
                  <div class="form-row">
                    <div class="form-group">
                      <label for="phone">{{ 'SETTINGS.PHONE' | translate }}</label>
                      <input type="tel" id="phone" [(ngModel)]="formData.phone" name="phone" />
                    </div>
                    <div class="form-group">
                      <label for="whatsapp">{{ 'SETTINGS.WHATSAPP' | translate }}</label>
                      <input type="tel" id="whatsapp" [(ngModel)]="formData.whatsapp" name="whatsapp" />
                    </div>
                  </div>
                  
                  <div class="form-group">
                    <label for="email">{{ 'SETTINGS.EMAIL' | translate }}</label>
                    <input type="email" id="email" [(ngModel)]="formData.email" name="email" />
                  </div>
                  
                  <div class="form-group">
                    <label for="address">{{ 'SETTINGS.ADDRESS' | translate }}</label>
                    <input type="text" id="address" [(ngModel)]="formData.address" name="address" />
                  </div>

                  <div class="form-row">
                    <div class="form-group">
                      <label for="city">{{ 'SETTINGS.CITY' | translate }}</label>
                      <input type="text" id="city" [(ngModel)]="formData.city" name="city" />
                    </div>
                    <div class="form-group">
                      <label for="public_slug">{{ 'SETTINGS.PUBLIC_SLUG' | translate }}</label>
                      <input
                        type="text"
                        id="public_slug"
                        [(ngModel)]="formData.public_slug"
                        name="public_slug"
                        data-testid="settings-public-slug"
                        autocomplete="off"
                      />
                      <small class="field-hint">{{ 'SETTINGS.PUBLIC_SLUG_HINT' | translate }}</small>
                    </div>
                  </div>

                  <div class="form-group">
                    <label for="custom_domain">{{ 'SETTINGS.CUSTOM_DOMAIN' | translate }}</label>
                    <input
                      type="text"
                      id="custom_domain"
                      [(ngModel)]="formData.custom_domain"
                      name="custom_domain"
                      data-testid="settings-custom-domain"
                      autocomplete="off"
                      [placeholder]="'SETTINGS.CUSTOM_DOMAIN_PLACEHOLDER' | translate"
                    />
                    <small class="field-hint">{{ 'SETTINGS.CUSTOM_DOMAIN_HINT' | translate }}</small>
                    @if (customDomainStatus() === 'pending') {
                      <div class="form-description" data-testid="settings-custom-domain-pending">
                        <p>
                          <strong>{{ 'SETTINGS.CUSTOM_DOMAIN_STATUS_PENDING' | translate }}</strong>
                          {{ 'SETTINGS.CUSTOM_DOMAIN_VERIFY_INTRO' | translate }}
                        </p>
                        <p>
                          {{ 'SETTINGS.CUSTOM_DOMAIN_DNS_TXT' | translate }}
                          <code>{{ customDomainTxtName() || '—' }}</code>
                          =
                          <code>{{ customDomainChallenge() || '—' }}</code>
                        </p>
                        <p>
                          {{ 'SETTINGS.CUSTOM_DOMAIN_HTTP_FILE' | translate }}
                          <code>{{ customDomainHttpPath() || '/.well-known/satisfecho-domain-verification' }}</code>
                          {{ 'SETTINGS.CUSTOM_DOMAIN_HTTP_BODY' | translate }}
                          <code>{{ customDomainChallenge() || '—' }}</code>
                        </p>
                        <button
                          type="button"
                          class="btn btn-secondary"
                          data-testid="settings-custom-domain-verify"
                          [disabled]="customDomainVerifying()"
                          (click)="verifyCustomDomain()"
                        >
                          {{
                            customDomainVerifying()
                              ? ('SETTINGS.CUSTOM_DOMAIN_VERIFYING' | translate)
                              : ('SETTINGS.CUSTOM_DOMAIN_VERIFY_BTN' | translate)
                          }}
                        </button>
                        @if (customDomainVerifyError()) {
                          <p class="field-error" role="alert">{{ customDomainVerifyError() }}</p>
                        }
                      </div>
                    }
                    @if (customDomainStatus() === 'verified') {
                      <p class="field-hint" data-testid="settings-custom-domain-verified">
                        {{ 'SETTINGS.CUSTOM_DOMAIN_STATUS_VERIFIED' | translate }}
                      </p>
                    }
                    <label for="public_layout_template">{{ 'SETTINGS.PUBLIC_LAYOUT_TEMPLATE' | translate }}</label>
                    <select
                      id="public_layout_template"
                      name="public_layout_template"
                      [(ngModel)]="formData.public_layout_template"
                      data-testid="settings-public-layout-template"
                    >
                      <option value="menu_first">{{ 'SETTINGS.PUBLIC_LAYOUT_MENU_FIRST' | translate }}</option>
                      <option value="storefront">{{ 'SETTINGS.PUBLIC_LAYOUT_STOREFRONT' | translate }}</option>
                    </select>
                    <small class="field-hint">{{ 'SETTINGS.PUBLIC_LAYOUT_TEMPLATE_HINT' | translate }}</small>
                    @if (formData.public_layout_template === 'storefront') {
                      <p class="field-hint">{{ 'SETTINGS.STOREFRONT_NAV_HINT' | translate }}</p>
                      <label class="check-label">
                        <input
                          type="checkbox"
                          [(ngModel)]="formData.storefront_nav_about"
                          name="storefront_nav_about"
                          data-testid="settings-storefront-nav-about"
                        />
                        {{ 'SETTINGS.STOREFRONT_NAV_ABOUT' | translate }}
                      </label>
                      <label class="check-label">
                        <input
                          type="checkbox"
                          [(ngModel)]="formData.storefront_nav_book"
                          name="storefront_nav_book"
                          data-testid="settings-storefront-nav-book"
                        />
                        {{ 'SETTINGS.STOREFRONT_NAV_BOOK' | translate }}
                      </label>
                      <label class="check-label">
                        <input
                          type="checkbox"
                          [(ngModel)]="formData.storefront_nav_waitlist"
                          name="storefront_nav_waitlist"
                          data-testid="settings-storefront-nav-waitlist"
                        />
                        {{ 'SETTINGS.STOREFRONT_NAV_WAITLIST' | translate }}
                      </label>
                    }
                  </div>
                  
                  <div class="form-group">
                    <label for="website">{{ 'SETTINGS.WEBSITE' | translate }}</label>
                    <input type="url" id="website" [(ngModel)]="formData.website" name="website" />
                  </div>

                  <div class="form-group">
                    <label for="public_google_review_url">{{ 'SETTINGS.PUBLIC_GOOGLE_REVIEW_URL' | translate }}</label>
                    <input
                      type="url"
                      id="public_google_review_url"
                      [(ngModel)]="formData.public_google_review_url"
                      name="public_google_review_url"
                      (ngModelChange)="autoGenerateReviewUrlFromPlaceId()"
                      [placeholder]="'SETTINGS.PUBLIC_GOOGLE_REVIEW_PLACEHOLDER' | translate"
                    />
                    @if (publicGoogleReviewUrlEmpty()) {
                      <div class="form-description">
                        <p>{{ 'SETTINGS.PUBLIC_GOOGLE_REVIEW_DESCRIPTION' | translate }}</p>
                        <p>{{ 'SETTINGS.PUBLIC_GOOGLE_REVIEW_INSTRUCTIONS' | translate }}</p>
                      </div>
                    }
                    <small class="field-hint">
                      @if (publicGoogleReviewAutoHint()) {
                        {{ 'SETTINGS.PUBLIC_GOOGLE_REVIEW_HINT' | translate }}
                      }
                      @if (publicGoogleReviewUrlHint()) {
                        {{ 'SETTINGS.PUBLIC_GOOGLE_REVIEW_URL_HINT' | translate }}
                      }
                    </small>
                  </div>

                  <div class="form-group">
                    <label for="public_google_maps_url">{{ 'SETTINGS.PUBLIC_GOOGLE_MAPS_URL' | translate }}</label>
                    <input
                      type="url"
                      id="public_google_maps_url"
                      [(ngModel)]="formData.public_google_maps_url"
                      name="public_google_maps_url"
                      [placeholder]="'SETTINGS.PUBLIC_GOOGLE_MAPS_PLACEHOLDER' | translate"
                    />
                    <small class="field-hint">{{ 'SETTINGS.PUBLIC_GOOGLE_MAPS_HINT' | translate }}</small>
                  </div>

                  <div class="form-group">
                    <label for="public_openstreetmap_url">{{ 'SETTINGS.PUBLIC_OPENSTREETMAP_URL' | translate }}</label>
                    <input
                      type="url"
                      id="public_openstreetmap_url"
                      [(ngModel)]="formData.public_openstreetmap_url"
                      name="public_openstreetmap_url"
                      [placeholder]="'SETTINGS.PUBLIC_OPENSTREETMAP_PLACEHOLDER' | translate"
                    />
                    <small class="field-hint">{{ 'SETTINGS.PUBLIC_OPENSTREETMAP_HINT' | translate }}</small>
                  </div>

                  <div class="form-group">
                    <label for="public_terms_of_service_url">{{ 'SETTINGS.PUBLIC_TERMS_OF_SERVICE_URL' | translate }}</label>
                    <input
                      type="url"
                      id="public_terms_of_service_url"
                      [(ngModel)]="formData.public_terms_of_service_url"
                      name="public_terms_of_service_url"
                      [placeholder]="'SETTINGS.PUBLIC_TERMS_OF_SERVICE_PLACEHOLDER' | translate"
                    />
                    <small class="field-hint">{{ 'SETTINGS.PUBLIC_TERMS_OF_SERVICE_HINT' | translate }}</small>
                  </div>

                  <div class="form-group">
                    <label for="public_privacy_policy_url">{{ 'SETTINGS.PUBLIC_PRIVACY_POLICY_URL' | translate }}</label>
                    <input
                      type="url"
                      id="public_privacy_policy_url"
                      [(ngModel)]="formData.public_privacy_policy_url"
                      name="public_privacy_policy_url"
                      [placeholder]="'SETTINGS.PUBLIC_PRIVACY_POLICY_PLACEHOLDER' | translate"
                    />
                    <small class="field-hint">{{ 'SETTINGS.PUBLIC_PRIVACY_POLICY_HINT' | translate }}</small>
                  </div>

                  <div class="form-row">
                    <div class="form-group">
                      <label for="tax_id">{{ 'SETTINGS.TAX_ID' | translate }}</label>
                      <input type="text" id="tax_id" [(ngModel)]="formData.tax_id" name="tax_id" [placeholder]="'SETTINGS.TAX_ID_PLACEHOLDER' | translate" />
                    </div>
                    <div class="form-group">
                      <label for="cif">{{ 'SETTINGS.CIF' | translate }}</label>
                      <input type="text" id="cif" [(ngModel)]="formData.cif" name="cif" [placeholder]="'SETTINGS.CIF_PLACEHOLDER' | translate" />
                    </div>
                  </div>
                  <div class="form-group">
                    <label for="ccc">{{ 'SETTINGS.CCC' | translate }}</label>
                    <input
                      type="text"
                      id="ccc"
                      [(ngModel)]="formData.ccc"
                      name="ccc"
                      [placeholder]="'SETTINGS.CCC_PLACEHOLDER' | translate"
                      autocomplete="off"
                    />
                    <small class="field-hint">{{ 'SETTINGS.CCC_HINT' | translate }}</small>
                  </div>
                </div>
              }

              <!-- Hours Section -->
              @if (activeSection() === 'hours') {
                <div class="section" data-testid="settings-hours-section">
                  <div class="section-header">
                    <h2>{{ 'SETTINGS.OPENING_HOURS' | translate }}</h2>
                    <p>{{ 'SETTINGS.OPENING_HOURS_SUBTITLE' | translate }}</p>
                  </div>
                  @if (getOpeningHoursSummary()) {
                    <div class="opening-hours-summary">
                      <span class="summary-label">{{ 'SETTINGS.OPENING_HOURS' | translate }}:</span>
                      <span class="summary-text">{{ getOpeningHoursSummary() }}</span>
                    </div>
                  }
                  <div class="copy-to-other-days">
                    <label>{{ 'SETTINGS.COPY_FROM_DAY' | translate }}</label>
                    <select [(ngModel)]="copyFromDayKey" name="copyFromDay">
                      @for (day of daysOfWeek; track day.key) {
                        <option [value]="day.key">{{ day.label | translate }}</option>
                      }
                    </select>
                    <button type="button" class="btn btn-secondary btn-sm" (click)="copyDayToOtherDays(copyFromDayKey)">
                      {{ 'SETTINGS.COPY_TO_OTHER_DAYS' | translate }}
                    </button>
                  </div>
                  <div class="hours-grid">
                    @for (day of daysOfWeek; track day.key) {
                      <div class="day-row" [class.closed]="openingHours[day.key]?.closed">
                        <div class="day-header">
                          <label class="switch">
                            <input
                              type="checkbox"
                              [checked]="!openingHours[day.key]?.closed"
                              (change)="toggleDayClosed(day.key, $event)"
                            />
                            <span class="slider round"></span>
                          </label>
                          <span class="day-name">{{ day.label | translate }}</span>
                        </div>

                        @if (!openingHours[day.key]?.closed) {
                          <div class="hours-inputs">
                            @if (!openingHours[day.key]?.hasBreak) {
                              <div class="time-range">
                                <select [ngModel]="openingHours[day.key]?.open || '09:00'" (ngModelChange)="setOpeningHourValue(day.key, 'open', $event)" [name]="'open-' + day.key">
                                  @for (t of timeOptions; track t) {
                                    <option [value]="t">{{ t }}</option>
                                  }
                                </select>
                                <span>–</span>
                                <select [ngModel]="openingHours[day.key]?.close || '22:00'" (ngModelChange)="setOpeningHourValue(day.key, 'close', $event)" [name]="'close-' + day.key">
                                  @for (t of timeOptions; track t) {
                                    <option [value]="t">{{ t }}</option>
                                  }
                                </select>
                              </div>
                              <div class="service-label-field">
                                <label [for]="'svc-label-' + day.key">{{ 'SETTINGS.SERVICE_LABEL' | translate }}</label>
                                <input
                                  type="text"
                                  [id]="'svc-label-' + day.key"
                                  [name]="'svc-label-' + day.key"
                                  [ngModel]="openingHours[day.key]?.serviceLabel || ''"
                                  (ngModelChange)="setServiceLabelValue(day.key, 'serviceLabel', $event)"
                                  [placeholder]="'SETTINGS.SERVICE_LABEL_PLACEHOLDER' | translate"
                                  maxlength="64"
                                />
                              </div>
                            } @else {
                              <div class="split-shifts">
                                <div class="shift">
                                  <span class="shift-label">{{ 'SETTINGS.MORNING_SHIFT' | translate }}</span>
                                  <select [ngModel]="$safeNavigationMigration(openingHours[day.key]?.morningOpen)" (ngModelChange)="setOpeningHourValue(day.key, 'morningOpen', $event)" [name]="'mo-' + day.key">
                                    @for (t of timeOptions; track t) {
                                      <option [value]="t">{{ t }}</option>
                                    }
                                  </select>
                                  <span>–</span>
                                  <select [ngModel]="$safeNavigationMigration(openingHours[day.key]?.morningClose)" (ngModelChange)="setOpeningHourValue(day.key, 'morningClose', $event)" [name]="'mc-' + day.key">
                                    @for (t of timeOptions; track t) {
                                      <option [value]="t">{{ t }}</option>
                                    }
                                  </select>
                                  <input
                                    type="text"
                                    class="shift-service-label"
                                    [name]="'ml-' + day.key"
                                    [ngModel]="openingHours[day.key]?.morningLabel || ''"
                                    (ngModelChange)="setServiceLabelValue(day.key, 'morningLabel', $event)"
                                    [placeholder]="'SETTINGS.MORNING_LABEL_PLACEHOLDER' | translate"
                                    [attr.aria-label]="'SETTINGS.MORNING_LABEL' | translate"
                                    maxlength="64"
                                  />
                                </div>
                                <div class="shift">
                                  <span class="shift-label">{{ 'SETTINGS.EVENING_SHIFT' | translate }}</span>
                                  <select [ngModel]="$safeNavigationMigration(openingHours[day.key]?.eveningOpen)" (ngModelChange)="setOpeningHourValue(day.key, 'eveningOpen', $event)" [name]="'eo-' + day.key">
                                    @for (t of timeOptions; track t) {
                                      <option [value]="t">{{ t }}</option>
                                    }
                                  </select>
                                  <span>–</span>
                                  <select [ngModel]="$safeNavigationMigration(openingHours[day.key]?.eveningClose)" (ngModelChange)="setOpeningHourValue(day.key, 'eveningClose', $event)" [name]="'ec-' + day.key">
                                    @for (t of timeOptions; track t) {
                                      <option [value]="t">{{ t }}</option>
                                    }
                                  </select>
                                  <input
                                    type="text"
                                    class="shift-service-label"
                                    [name]="'el-' + day.key"
                                    [ngModel]="openingHours[day.key]?.eveningLabel || ''"
                                    (ngModelChange)="setServiceLabelValue(day.key, 'eveningLabel', $event)"
                                    [placeholder]="'SETTINGS.EVENING_LABEL_PLACEHOLDER' | translate"
                                    [attr.aria-label]="'SETTINGS.EVENING_LABEL' | translate"
                                    maxlength="64"
                                  />
                                </div>
                              </div>
                            }
                            <div class="break-option">
                              <label class="checkbox-small">
                                <input type="checkbox" [checked]="$safeNavigationMigration(openingHours[day.key]?.hasBreak)" (change)="toggleBreak(day.key, $event)">
                                {{ 'SETTINGS.HAS_BREAK' | translate }}
                              </label>
                            </div>
                            <div class="personnel-per-shift">
                              <span class="personnel-label">{{ 'SETTINGS.PERSONNEL_PER_SHIFT' | translate }}</span>
                              <div class="personnel-inputs">
                                @for (role of staffRoleKeys; track role.key) {
                                  <div class="personnel-field">
                                    <label [for]="'staff-' + day.key + '-' + role.key">{{ role.labelKey | translate }}</label>
                                    <input type="number" [id]="'staff-' + day.key + '-' + role.key"
                                      [value]="getStaffRequired(day.key, role.key)"
                                      (input)="setStaffRequired(day.key, role.key, $any($event.target).value)"
                                      min="0" max="99" class="input-number" />
                                  </div>
                                }
                              </div>
                            </div>
                          </div>
                        } @else {
                          <span class="closed-badge">{{ 'SETTINGS.CLOSED' | translate }}</span>
                        }
                      </div>
                    }
                  </div>

                  <div class="divider"></div>
                  <div class="section-header">
                    <h3>{{ 'SETTINGS.OPENING_HOURS_PLANNED_TITLE' | translate }}</h3>
                    <p>{{ 'SETTINGS.OPENING_HOURS_PLANNED_HELP' | translate }}</p>
                  </div>

                  <div class="oh-schedule-card">
                    <h4>{{ 'SETTINGS.OPENING_HOURS_BASELINE_SECTION' | translate }}</h4>
                    <p class="hint">{{ 'SETTINGS.OPENING_HOURS_BASELINE_HINT' | translate }}</p>
                    <div class="form-row oh-schedule-form">
                      <div class="form-group">
                        <label for="baseline_eff">{{ 'SETTINGS.OPENING_HOURS_EFFECTIVE_FROM' | translate }}</label>
                        <input id="baseline_eff" type="date" [(ngModel)]="baselineScheduleEffectiveDate" name="baseline_eff" />
                      </div>
                      <div class="form-group flex-grow">
                        <label for="baseline_note">{{ 'SETTINGS.OPENING_HOURS_BASELINE_NOTE' | translate }}</label>
                        <input id="baseline_note" type="text" [(ngModel)]="baselineScheduleNote" name="baseline_note" />
                      </div>
                      <button type="button" class="btn btn-secondary" (click)="addBaselineSchedule()" [disabled]="saving()">
                        {{ 'SETTINGS.OPENING_HOURS_ADD_BASELINE' | translate }}
                      </button>
                    </div>
                    <h4>{{ 'SETTINGS.OPENING_HOURS_BASELINES_LIST' | translate }}</h4>
                    @if (loadingOpeningHoursSchedule()) {
                      <p>{{ 'COMMON.LOADING' | translate }}</p>
                    } @else if (openingHoursScheduleBaselines().length === 0) {
                      <p class="hint">{{ 'SETTINGS.OPENING_HOURS_NO_BASELINES' | translate }}</p>
                    } @else {
                      <table class="oh-schedule-table">
                        <thead>
                          <tr>
                            <th>{{ 'SETTINGS.OPENING_HOURS_EFFECTIVE_FROM' | translate }}</th>
                            <th>{{ 'SETTINGS.OPENING_HOURS_NOTE_SHORT' | translate }}</th>
                            <th></th>
                          </tr>
                        </thead>
                        <tbody>
                          @for (b of openingHoursScheduleBaselines(); track b.id) {
                            <tr>
                              <td>{{ b.effective_from }}</td>
                              <td>{{ b.note || '—' }}</td>
                              <td>
                                <button type="button" class="btn btn-link danger" (click)="deleteBaselineSchedule(b.id)">
                                  {{ 'COMMON.DELETE' | translate }}
                                </button>
                              </td>
                            </tr>
                          }
                        </tbody>
                      </table>
                    }
                  </div>

                  <div class="oh-schedule-card">
                    <h4>{{ 'SETTINGS.OPENING_HOURS_OVERRIDE_SECTION' | translate }}</h4>
                    <p class="hint">{{ 'SETTINGS.OPENING_HOURS_OVERRIDE_HINT' | translate }}</p>
                    <div class="form-group checkbox-row">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="overrideClosedOnly" name="override_closed" />
                        <span class="slider round"></span>
                      </label>
                      <span>{{ 'SETTINGS.OPENING_HOURS_OVERRIDE_CLOSED' | translate }}</span>
                    </div>
                    <div class="form-row oh-schedule-form">
                      <div class="form-group">
                        <label for="ov_from">{{ 'SETTINGS.OPENING_HOURS_DATE_FROM' | translate }}</label>
                        <input id="ov_from" type="date" [(ngModel)]="overrideDateFrom" name="ov_from" />
                      </div>
                      <div class="form-group">
                        <label for="ov_to">{{ 'SETTINGS.OPENING_HOURS_DATE_TO' | translate }}</label>
                        <input id="ov_to" type="date" [(ngModel)]="overrideDateTo" name="ov_to" />
                      </div>
                      <div class="form-group flex-grow">
                        <label for="ov_note">{{ 'SETTINGS.OPENING_HOURS_BASELINE_NOTE' | translate }}</label>
                        <input id="ov_note" type="text" [(ngModel)]="overrideScheduleNote" name="ov_note" />
                      </div>
                      <button type="button" class="btn btn-secondary" (click)="addOverrideSchedule()" [disabled]="saving()">
                        {{ 'SETTINGS.OPENING_HOURS_ADD_OVERRIDE' | translate }}
                      </button>
                    </div>
                    <h4>{{ 'SETTINGS.OPENING_HOURS_OVERRIDES_LIST' | translate }}</h4>
                    @if (loadingOpeningHoursSchedule()) {
                      <p>{{ 'COMMON.LOADING' | translate }}</p>
                    } @else if (openingHoursScheduleOverrides().length === 0) {
                      <p class="hint">{{ 'SETTINGS.OPENING_HOURS_NO_OVERRIDES' | translate }}</p>
                    } @else {
                      <table class="oh-schedule-table">
                        <thead>
                          <tr>
                            <th>{{ 'SETTINGS.OPENING_HOURS_DATE_FROM' | translate }}</th>
                            <th>{{ 'SETTINGS.OPENING_HOURS_DATE_TO' | translate }}</th>
                            <th>{{ 'SETTINGS.OPENING_HOURS_OVERRIDE_TYPE' | translate }}</th>
                            <th>{{ 'SETTINGS.OPENING_HOURS_NOTE_SHORT' | translate }}</th>
                            <th></th>
                          </tr>
                        </thead>
                        <tbody>
                          @for (o of openingHoursScheduleOverrides(); track o.id) {
                            <tr>
                              <td>{{ o.date_from }}</td>
                              <td>{{ o.date_to }}</td>
                              <td>{{ o.closed ? ('SETTINGS.OPENING_HOURS_TYPE_CLOSED' | translate) : ('SETTINGS.OPENING_HOURS_TYPE_HOURS' | translate) }}</td>
                              <td>{{ o.note || '—' }}</td>
                              <td>
                                <button type="button" class="btn btn-link danger" (click)="deleteOverrideSchedule(o.id)">
                                  {{ 'COMMON.DELETE' | translate }}
                                </button>
                              </td>
                            </tr>
                          }
                        </tbody>
                      </table>
                    }
                  </div>
                </div>
              }

              <!-- Payments Section -->
              @if (activeSection() === 'payments') {
                <div class="section">
                  <div class="section-header">
                    <h2>{{ 'SETTINGS.PAYMENT_SETTINGS' | translate }}</h2>
                    <p>{{ 'SETTINGS.PAYMENT_SETTINGS_SUBTITLE' | translate }}</p>
                  </div>
                  
                  <div class="form-group">
                    <label for="currency_code">{{ 'SETTINGS.SELECT_CURRENCY' | translate }}</label>
                    <select
                      id="currency_code"
                      [(ngModel)]="formData.currency_code"
                      (ngModelChange)="onTenantCurrencyCodeChange()"
                      name="currency_code"
                      class="input-medium">
                      @for (c of currencySelectOptions(); track c) {
                        <option [value]="c">{{ c }}</option>
                      }
                    </select>
                    <p class="hint">{{ 'SETTINGS.CURRENCY_HINT' | translate }}</p>
                  </div>
                  
                  <div class="divider"></div>
                  
                  <h3>Stripe Integration</h3>
                  <div class="form-group">
                    <label>{{ 'SETTINGS.STRIPE_PUBLISHABLE_KEY' | translate }}</label>
                    <input type="text" [(ngModel)]="formData.stripe_publishable_key" name="stripe_publishable_key" class="code-input" />
                  </div>
                  <div class="form-group">
                    <label>{{ 'SETTINGS.STRIPE_SECRET_KEY' | translate }}</label>
                    <input type="password" [(ngModel)]="formData.stripe_secret_key" name="stripe_secret_key" placeholder="••••••••••••••••" />
                  </div>
                  <div class="form-group">
                    <label>{{ 'SETTINGS.STRIPE_WEBHOOK_SECRET' | translate }}</label>
                    <input type="password" [(ngModel)]="formData.stripe_webhook_secret" name="stripe_webhook_secret" placeholder="••••••••••••••••" />
                    <p class="hint">{{ 'SETTINGS.STRIPE_WEBHOOK_SECRET_HINT' | translate }}</p>
                    @if (settings()?.id) {
                      <p class="hint"><code>/api/public/webhooks/stripe/{{ settings()?.id }}</code></p>
                    }
                  </div>
                  <div class="form-group checkbox-group">
                    <label>
                      <input
                        type="checkbox"
                        [(ngModel)]="formData.stripe_crypto_enabled"
                        name="stripe_crypto_enabled"
                      />
                      {{ 'SETTINGS.STRIPE_CRYPTO_ENABLED' | translate }}
                    </label>
                    <p class="hint">{{ 'SETTINGS.STRIPE_CRYPTO_ENABLED_HINT' | translate }}</p>
                  </div>

                  <h3>{{ 'SETTINGS.REVOLUT_INTEGRATION' | translate }}</h3>
                  <div class="form-group">
                    <label>{{ 'SETTINGS.REVOLUT_MERCHANT_SECRET' | translate }}</label>
                    <input type="password" [(ngModel)]="formData.revolut_merchant_secret" name="revolut_merchant_secret" placeholder="••••••••••••••••" />
                    <p class="hint">{{ 'SETTINGS.REVOLUT_MERCHANT_SECRET_HINT' | translate }}</p>
                  </div>
                  <div class="form-group">
                    <label>{{ 'SETTINGS.REVOLUT_WEBHOOK_SECRET' | translate }}</label>
                    <input type="password" [(ngModel)]="formData.revolut_webhook_secret" name="revolut_webhook_secret" placeholder="••••••••••••••••" />
                    <p class="hint">{{ 'SETTINGS.REVOLUT_WEBHOOK_SECRET_HINT' | translate }}</p>
                    @if (settings()?.id) {
                      <p class="hint"><code>/api/public/webhooks/revolut/{{ settings()?.id }}</code></p>
                    }
                  </div>

                  <div class="form-group checkbox-group">
                    <label>
                      <input
                        type="checkbox"
                        [(ngModel)]="formData.cash_only_payments_ack"
                        name="cash_only_payments_ack"
                        data-testid="cash-only-ack-payments"
                      />
                      {{ 'SETTINGS.CASH_ONLY_ACK' | translate }}
                    </label>
                    <p class="hint">{{ 'SETTINGS.CASH_ONLY_ACK_HINT' | translate }}</p>
                  </div>

                  @if (showVeriFactuFiscalPrep()) {
                    <div class="divider"></div>
                    <h3>{{ 'SETTINGS.FISCAL_INVOICING_TITLE' | translate }}</h3>
                    <p class="hint">{{ 'SETTINGS.FISCAL_INVOICING_DESC' | translate }}</p>
                    @if (formData.fiscal_live_platform_ready) {
                      <p class="hint" data-testid="fiscal-live-ready-hint">{{ 'SETTINGS.FISCAL_LIVE_READY_HINT' | translate }}</p>
                    } @else if (!formData.fiscal_live_unlock) {
                      <p class="hint" data-testid="fiscal-live-locked-hint">{{ 'SETTINGS.FISCAL_LIVE_LOCKED_HINT' | translate }}</p>
                    } @else {
                      <p class="hint" data-testid="fiscal-live-creds-hint">{{ 'SETTINGS.FISCAL_LIVE_CREDS_MISSING_HINT' | translate }}</p>
                    }
                    <div class="form-group">
                      <label for="fiscal_mode">{{ 'SETTINGS.FISCAL_MODE' | translate }}</label>
                      <select id="fiscal_mode" class="form-select" [(ngModel)]="formData.fiscal_mode" name="fiscal_mode" data-testid="fiscal-mode-select">
                        <option value="off">{{ 'SETTINGS.FISCAL_MODE_OFF' | translate }}</option>
                        <option value="test">{{ 'SETTINGS.FISCAL_MODE_TEST' | translate }}</option>
                        <option value="live">{{ 'SETTINGS.FISCAL_MODE_LIVE' | translate }}</option>
                      </select>
                    </div>
                    <div class="form-group">
                      <label for="fiscal_invoice_series">{{ 'SETTINGS.FISCAL_SERIES' | translate }}</label>
                      <input
                        type="text"
                        id="fiscal_invoice_series"
                        [(ngModel)]="formData.fiscal_invoice_series"
                        name="fiscal_invoice_series"
                        maxlength="32"
                        class="input-medium"
                      />
                      <p class="hint">{{ 'SETTINGS.FISCAL_SERIES_HINT' | translate }}</p>
                    </div>
                    <div class="form-group">
                      <label for="fiscal_aeat_api_secret">{{ 'SETTINGS.FISCAL_AEAT_SECRET' | translate }}</label>
                      <input
                        type="password"
                        id="fiscal_aeat_api_secret"
                        [(ngModel)]="formData.fiscal_aeat_api_secret"
                        name="fiscal_aeat_api_secret"
                        placeholder="••••••••••••••••"
                        autocomplete="off"
                      />
                      <p class="hint">{{ 'SETTINGS.FISCAL_AEAT_SECRET_HINT' | translate }}</p>
                    </div>
                  }

                  @if (showGermanyTsePrep()) {
                    <div class="divider"></div>
                    <h3>{{ 'SETTINGS.TSE_TITLE' | translate }}</h3>
                    <p class="hint">{{ 'SETTINGS.TSE_DESC' | translate }}</p>
                    @if (formData.tse_live_platform_ready) {
                      <p class="hint" data-testid="tse-live-ready-hint">{{ 'SETTINGS.TSE_LIVE_READY_HINT' | translate }}</p>
                    } @else if (!formData.tse_live_unlock) {
                      <p class="hint" data-testid="tse-live-locked-hint">{{ 'SETTINGS.TSE_LIVE_LOCKED_HINT' | translate }}</p>
                    } @else {
                      <p class="hint" data-testid="tse-live-creds-hint">{{ 'SETTINGS.TSE_LIVE_CREDS_MISSING_HINT' | translate }}</p>
                    }
                    <div class="form-group">
                      <label for="fiscal_country">{{ 'SETTINGS.FISCAL_COUNTRY' | translate }}</label>
                      <input
                        type="text"
                        id="fiscal_country"
                        [(ngModel)]="formData.fiscal_country"
                        name="fiscal_country"
                        maxlength="2"
                        class="input-small"
                        placeholder="DE"
                      />
                      <p class="hint">{{ 'SETTINGS.FISCAL_COUNTRY_HINT' | translate }}</p>
                    </div>
                    <div class="form-group">
                      <label for="tse_mode">{{ 'SETTINGS.TSE_MODE' | translate }}</label>
                      <select id="tse_mode" class="form-select" [(ngModel)]="formData.tse_mode" name="tse_mode">
                        <option value="off">{{ 'SETTINGS.TSE_MODE_OFF' | translate }}</option>
                        <option value="test">{{ 'SETTINGS.TSE_MODE_TEST' | translate }}</option>
                        <option value="live">{{ 'SETTINGS.TSE_MODE_LIVE' | translate }}</option>
                      </select>
                    </div>
                    <div class="form-group">
                      <label for="tse_client_id">{{ 'SETTINGS.TSE_CLIENT_ID' | translate }}</label>
                      <input
                        type="text"
                        id="tse_client_id"
                        [(ngModel)]="formData.tse_client_id"
                        name="tse_client_id"
                        maxlength="128"
                        class="input-medium"
                        autocomplete="off"
                      />
                      <p class="hint">{{ 'SETTINGS.TSE_CLIENT_ID_HINT' | translate }}</p>
                    </div>
                    <div class="form-group">
                      <label for="tse_api_secret">{{ 'SETTINGS.TSE_API_SECRET' | translate }}</label>
                      <input
                        type="password"
                        id="tse_api_secret"
                        [(ngModel)]="formData.tse_api_secret"
                        name="tse_api_secret"
                        placeholder="••••••••••••••••"
                        autocomplete="off"
                      />
                      <p class="hint">{{ 'SETTINGS.TSE_API_SECRET_HINT' | translate }}</p>
                    </div>
                  }
                  
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.immediate_payment_required" name="immediate_payment_required">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.IMMEDIATE_PAYMENT' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.IMMEDIATE_PAYMENT_HINT' | translate }}</p>
                    </div>
                  </div>

                  <div class="form-group checkbox-row" data-testid="settings-strict-must-pay">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.strict_must_pay_to_close" name="strict_must_pay_to_close">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.STRICT_MUST_PAY' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.STRICT_MUST_PAY_HINT' | translate }}</p>
                    </div>
                  </div>
                  @if (formData.strict_must_pay_to_close) {
                    <div class="form-group checkbox-row" style="margin-left: 1.5rem;">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.strict_must_pay_dine_in" name="strict_must_pay_dine_in">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.STRICT_MUST_PAY_DINE_IN' | translate }}</label>
                      </div>
                    </div>
                    <div class="form-group checkbox-row" style="margin-left: 1.5rem;">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.strict_must_pay_takeaway" name="strict_must_pay_takeaway">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.STRICT_MUST_PAY_TAKEAWAY' | translate }}</label>
                      </div>
                    </div>
                    <div class="form-group checkbox-row" style="margin-left: 1.5rem;">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.strict_must_pay_delivery" name="strict_must_pay_delivery">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.STRICT_MUST_PAY_DELIVERY' | translate }}</label>
                        <p class="hint">{{ 'SETTINGS.STRICT_MUST_PAY_DELIVERY_HINT' | translate }}</p>
                      </div>
                    </div>
                    <div class="form-group checkbox-row" style="margin-left: 1.5rem;">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.strict_must_pay_allow_override" name="strict_must_pay_allow_override">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.STRICT_MUST_PAY_OVERRIDE' | translate }}</label>
                        <p class="hint">{{ 'SETTINGS.STRICT_MUST_PAY_OVERRIDE_HINT' | translate }}</p>
                      </div>
                    </div>
                  }

                  <p class="hint" data-testid="settings-access-rights-payments-hint">
                    {{ 'SETTINGS.ACCESS_RIGHTS_PAYMENTS_HINT' | translate }}
                    <button type="button" class="link-btn" (click)="selectSection('access-rights')">
                      {{ 'SETTINGS.ACCESS_RIGHTS_TAB' | translate }}
                    </button>
                  </p>

                  <div class="divider"></div>

                  <h3>{{ 'SETTINGS.TIP_PRESETS_TITLE' | translate }}</h3>
                  <p class="hint">{{ 'SETTINGS.TIP_PRESETS_HINT' | translate }}</p>
                  <div class="form-row" style="display: flex; flex-wrap: wrap; gap: 12px;">
                    @for (idx of [0, 1, 2, 3]; track idx) {
                      <div class="form-group" style="min-width: 100px;">
                        <label [attr.for]="'tip_preset_' + idx">{{ 'SETTINGS.TIP_PRESET_LABEL' | translate: { n: idx + 1 } }}</label>
                        <input
                          type="number"
                          [id]="'tip_preset_' + idx"
                          min="0"
                          max="100"
                          [(ngModel)]="tipPresetEdit[idx]"
                          [name]="'tip_preset_' + idx"
                          class="input-small"
                        />
                      </div>
                    }
                  </div>
                  <div class="form-group">
                    <label for="tip_tax_rate_percent">{{ 'SETTINGS.TIP_TAX_RATE' | translate }}</label>
                    <input
                      type="number"
                      id="tip_tax_rate_percent"
                      min="0"
                      max="100"
                      [(ngModel)]="formData.tip_tax_rate_percent"
                      name="tip_tax_rate_percent"
                      class="input-small"
                    />
                    <p class="hint">{{ 'SETTINGS.TIP_TAX_RATE_HINT' | translate }}</p>
                  </div>
                  <div class="form-group">
                    <label for="tip_entry_mode">{{ 'SETTINGS.TIP_ENTRY_MODE' | translate }}</label>
                    <select
                      id="tip_entry_mode"
                      class="form-select"
                      [(ngModel)]="formData.tip_entry_mode"
                      name="tip_entry_mode"
                    >
                      <option value="preset">{{ 'SETTINGS.TIP_ENTRY_MODE_PRESET' | translate }}</option>
                      <option value="overpayment">{{ 'SETTINGS.TIP_ENTRY_MODE_OVERPAYMENT' | translate }}</option>
                    </select>
                    <p class="hint">{{ 'SETTINGS.TIP_ENTRY_MODE_HINT' | translate }}</p>
                  </div>
                </div>
              }

              <!-- Delivery Section (first-party + marketplace integrations) -->
              @if (activeSection() === 'delivery') {
                <div class="section" data-testid="settings-delivery-section">
                  <div class="section-header">
                    <h2>{{ 'SETTINGS.DELIVERY_TAB' | translate }}</h2>
                    <p>{{ 'SETTINGS.DELIVERY_SECTION_SUBTITLE' | translate }}</p>
                  </div>

                  <h3>{{ 'SETTINGS.SATISFECHO_DELIVERY_TITLE' | translate }}</h3>
                  <p class="section-desc">{{ 'SETTINGS.SATISFECHO_DELIVERY_DESC' | translate }}</p>
                  <div class="form-group">
                    <label for="delivery_fee_cents">{{ 'SETTINGS.DELIVERY_FEE_CENTS' | translate }}</label>
                    <input
                      type="number"
                      id="delivery_fee_cents"
                      min="0"
                      step="1"
                      [(ngModel)]="formData.delivery_fee_cents"
                      name="delivery_fee_cents"
                      placeholder="0"
                    />
                    <p class="hint">{{ 'SETTINGS.DELIVERY_FEE_HINT' | translate }}</p>
                  </div>
                  <div class="form-group">
                    <label for="delivery_radius_meters">{{ 'SETTINGS.DELIVERY_RADIUS' | translate }}</label>
                    <input
                      type="number"
                      id="delivery_radius_meters"
                      min="0"
                      step="1"
                      [(ngModel)]="formData.delivery_radius_meters"
                      name="delivery_radius_meters"
                      placeholder="0"
                    />
                    <p class="hint">{{ 'SETTINGS.DELIVERY_RADIUS_HINT' | translate }}</p>
                  </div>
                  <div class="form-group">
                    <label for="delivery_postal_codes">{{ 'SETTINGS.DELIVERY_POSTAL_CODES' | translate }}</label>
                    <textarea
                      id="delivery_postal_codes"
                      rows="3"
                      [(ngModel)]="formData.delivery_postal_codes"
                      name="delivery_postal_codes"
                      [placeholder]="'SETTINGS.DELIVERY_POSTAL_CODES_PH' | translate"
                    ></textarea>
                    <p class="hint">{{ 'SETTINGS.DELIVERY_POSTAL_CODES_HINT' | translate }}</p>
                  </div>
                  <div class="form-group checkbox-group">
                    <label class="checkbox-label">
                      <input
                        type="checkbox"
                        id="delivery_auto_assign_enabled"
                        [(ngModel)]="formData.delivery_auto_assign_enabled"
                        name="delivery_auto_assign_enabled"
                      />
                      {{ 'SETTINGS.DELIVERY_AUTO_ASSIGN' | translate }}
                    </label>
                    <p class="hint">{{ 'SETTINGS.DELIVERY_AUTO_ASSIGN_HINT' | translate }}</p>
                  </div>
                  <p class="hint">{{ 'SETTINGS.DELIVERY_MAP_HINT' | translate }}</p>

                  <div class="divider"></div>
                  <app-delivery-integrations-settings />
                </div>
              }

              <!-- Reservations Section -->
              @if (activeSection() === 'reservations') {
                <div class="section">
                  <div class="section-header">
                    <h2>{{ 'SETTINGS.RESERVATIONS' | translate }}</h2>
                    <p>{{ 'SETTINGS.RESERVATIONS_SUBTITLE' | translate }}</p>
                  </div>
                  <div class="form-group">
                    <label>{{ 'SETTINGS.RESERVATION_PREPAYMENT' | translate }}</label>
                    <div class="form-row prepayment-amount-row">
                      @if (getPrepaymentMinorDigits() === 0) {
                        <div class="form-group">
                          <label for="reservation_prepayment_major">{{ 'SETTINGS.PREPAYMENT_WHOLE_AMOUNT_LABEL' | translate }}</label>
                          <input
                            type="number"
                            id="reservation_prepayment_major"
                            min="0"
                            step="1"
                            [(ngModel)]="prepaymentMajorUnits"
                            name="reservation_prepayment_major"
                            (ngModelChange)="applyPrepaymentPartsToCents()"
                          />
                          <span class="prepayment-currency-hint">{{ getPrepaymentCurrencyLabel() }}</span>
                        </div>
                      } @else {
                        <div class="form-group">
                          <label for="reservation_prepayment_major">{{ 'SETTINGS.PREPAYMENT_MAJOR_LABEL' | translate }}</label>
                          <input
                            type="number"
                            id="reservation_prepayment_major"
                            min="0"
                            step="1"
                            [(ngModel)]="prepaymentMajorUnits"
                            name="reservation_prepayment_major"
                            (ngModelChange)="applyPrepaymentPartsToCents()"
                          />
                          <span class="prepayment-currency-hint">{{ getPrepaymentCurrencyLabel() }}</span>
                        </div>
                        <div class="form-group">
                          <label for="reservation_prepayment_minor">{{
                            'SETTINGS.PREPAYMENT_MINOR_LABEL' | translate: { max: prepaymentMinorMax() }
                          }}</label>
                          <input
                            type="number"
                            id="reservation_prepayment_minor"
                            min="0"
                            [max]="prepaymentMinorMax()"
                            step="1"
                            [(ngModel)]="prepaymentMinorUnits"
                            name="reservation_prepayment_minor"
                            (ngModelChange)="applyPrepaymentPartsToCents()"
                          />
                        </div>
                      }
                    </div>
                    <small class="field-hint">{{ 'SETTINGS.RESERVATION_PREPAYMENT_HINT' | translate }}</small>
                  </div>
                  <div class="form-group">
                    <label for="reservation_prepayment_text">{{ 'SETTINGS.RESERVATION_PREPAYMENT_TEXT' | translate }}</label>
                    <textarea id="reservation_prepayment_text" [(ngModel)]="formData.reservation_prepayment_text" name="reservation_prepayment_text" rows="3" [placeholder]="'SETTINGS.RESERVATION_PREPAYMENT_TEXT_PLACEHOLDER' | translate"></textarea>
                    <small class="field-hint">{{ 'SETTINGS.RESERVATION_PREPAYMENT_TEXT_HINT' | translate }}</small>
                  </div>
                  <div class="form-group">
                    <label for="reservation_cancellation_policy">{{ 'SETTINGS.RESERVATION_CANCELLATION_POLICY' | translate }}</label>
                    <textarea id="reservation_cancellation_policy" [(ngModel)]="formData.reservation_cancellation_policy" name="reservation_cancellation_policy" rows="2" [placeholder]="'SETTINGS.RESERVATION_CANCELLATION_POLICY_PLACEHOLDER' | translate"></textarea>
                  </div>
                  <div class="form-group">
                    <label for="reservation_arrival_tolerance_minutes">{{ 'SETTINGS.RESERVATION_ARRIVAL_TOLERANCE' | translate }}</label>
                    <input type="number" id="reservation_arrival_tolerance_minutes" min="0" max="120" [(ngModel)]="formData.reservation_arrival_tolerance_minutes" name="reservation_arrival_tolerance_minutes" placeholder="15" />
                    <small class="field-hint">{{ 'SETTINGS.RESERVATION_ARRIVAL_TOLERANCE_HINT' | translate }}</small>
                  </div>
                  <div class="form-group">
                    <label for="reservation_average_table_turn_minutes">{{ 'SETTINGS.RESERVATION_AVG_TABLE_TURN' | translate }}</label>
                    <input type="number" id="reservation_average_table_turn_minutes" min="0" max="1440" [(ngModel)]="formData.reservation_average_table_turn_minutes" name="reservation_average_table_turn_minutes" placeholder="60" />
                    <small class="field-hint">{{ 'SETTINGS.RESERVATION_AVG_TABLE_TURN_HINT' | translate }}</small>
                  </div>
                  <div class="form-group">
                    <label for="reservation_slot_minutes">{{ 'SETTINGS.RESERVATION_SLOT_MINUTES' | translate }}</label>
                    <input type="number" id="reservation_slot_minutes" min="0" max="120" [(ngModel)]="formData.reservation_slot_minutes" name="reservation_slot_minutes" placeholder="15" />
                    <small class="field-hint">{{ 'SETTINGS.RESERVATION_SLOT_MINUTES_HINT' | translate }}</small>
                  </div>
                  <div class="form-group">
                    <label for="reservation_max_guests_per_slot">{{ 'SETTINGS.RESERVATION_MAX_GUESTS_PER_SLOT' | translate }}</label>
                    <input type="number" id="reservation_max_guests_per_slot" min="0" max="500" [(ngModel)]="formData.reservation_max_guests_per_slot" name="reservation_max_guests_per_slot" placeholder="" />
                    <small class="field-hint">{{ 'SETTINGS.RESERVATION_MAX_GUESTS_PER_SLOT_HINT' | translate }}</small>
                  </div>
                  <div class="form-group">
                    <label for="reservation_walk_in_tables_reserved">{{ 'SETTINGS.RESERVATION_WALK_IN_TABLES' | translate }}</label>
                    <input type="number" id="reservation_walk_in_tables_reserved" min="0" max="99" [(ngModel)]="formData.reservation_walk_in_tables_reserved" name="reservation_walk_in_tables_reserved" placeholder="0" />
                    <small class="field-hint">{{ 'SETTINGS.RESERVATION_WALK_IN_TABLES_HINT' | translate }}</small>
                  </div>
                  <div class="form-group">
                    <label for="reservation_dress_code">{{ 'SETTINGS.RESERVATION_DRESS_CODE' | translate }}</label>
                    <input type="text" id="reservation_dress_code" [(ngModel)]="formData.reservation_dress_code" name="reservation_dress_code" [placeholder]="'SETTINGS.RESERVATION_DRESS_CODE_PLACEHOLDER' | translate" />
                  </div>
                  <h3 class="subsection-title">{{ 'SETTINGS.REMINDER_SCHEDULE' | translate }}</h3>
                  <p class="subsection-desc">{{ 'SETTINGS.REMINDER_SCHEDULE_DESC' | translate }}</p>
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.reservation_reminder_24h_enabled" name="reservation_reminder_24h_enabled">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.RESERVATION_REMINDER_24H' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.RESERVATION_REMINDER_24H_HINT' | translate }}</p>
                    </div>
                  </div>
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.reservation_reminder_2h_enabled" name="reservation_reminder_2h_enabled">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.RESERVATION_REMINDER_2H' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.RESERVATION_REMINDER_2H_HINT' | translate }}</p>
                    </div>
                  </div>
                  <h3 class="subsection-title">{{ 'SETTINGS.RESERVATION_AGENT_TITLE' | translate }}</h3>
                  <p class="subsection-desc">{{ 'SETTINGS.RESERVATION_AGENT_DESC' | translate }}</p>
                  @if (!formData.reservation_agent_platform_configured) {
                    <p class="hint" data-testid="reservation-agent-platform-hint">{{ 'SETTINGS.RESERVATION_AGENT_PLATFORM_HINT' | translate }}</p>
                  } @else if (formData.reservation_agent_platform_allowlisted === false) {
                    <p class="hint" data-testid="reservation-agent-allowlist-hint">{{ 'SETTINGS.RESERVATION_AGENT_ALLOWLIST_HINT' | translate }}</p>
                  }
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.reservation_agent_enabled" name="reservation_agent_enabled" data-testid="reservation-agent-enabled">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.RESERVATION_AGENT_ENABLED' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.RESERVATION_AGENT_ENABLED_HINT' | translate }}</p>
                    </div>
                  </div>
                  @if (formData.reservation_agent_enabled) {
                    <div class="form-group checkbox-row">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.reservation_agent_voice_enabled" name="reservation_agent_voice_enabled">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.RESERVATION_AGENT_VOICE' | translate }}</label>
                        <p class="hint">{{ 'SETTINGS.RESERVATION_AGENT_VOICE_HINT' | translate }}</p>
                      </div>
                    </div>
                    <div class="form-group checkbox-row">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.reservation_agent_chat_enabled" name="reservation_agent_chat_enabled">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.RESERVATION_AGENT_CHAT' | translate }}</label>
                        <p class="hint">{{ 'SETTINGS.RESERVATION_AGENT_CHAT_HINT' | translate }}</p>
                      </div>
                    </div>
                    <p class="hint">
                      <a [href]="reservationAgentJoinUrl()" target="_blank" rel="noopener noreferrer">{{ 'SETTINGS.RESERVATION_AGENT_TEST_LINK' | translate }}</a>
                    </p>
                  }
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.post_visit_thank_you_email_enabled" name="post_visit_thank_you_email_enabled">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.POST_VISIT_THANK_YOU_EMAIL' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.POST_VISIT_THANK_YOU_EMAIL_HINT' | translate }}</p>
                    </div>
                  </div>
                  <h3 class="subsection-title">{{ 'SETTINGS.CAREERS' | translate }}</h3>
                  <p class="subsection-desc">{{ 'SETTINGS.CAREERS_DESC' | translate }}</p>
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.careers_enabled" name="careers_enabled" />
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.CAREERS_ENABLED' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.CAREERS_ENABLED_HINT' | translate }}</p>
                    </div>
                  </div>
                  @if (formData.careers_enabled) {
                    <div class="form-group">
                      <label for="careers_why_text">{{ 'SETTINGS.CAREERS_WHY' | translate }}</label>
                      <textarea
                        id="careers_why_text"
                        [(ngModel)]="formData.careers_why_text"
                        name="careers_why_text"
                        rows="4"
                        maxlength="8000"
                        [placeholder]="'SETTINGS.CAREERS_WHY_PLACEHOLDER' | translate"
                      ></textarea>
                    </div>
                    <div class="form-group">
                      <label for="careers_retention_days">{{ 'SETTINGS.CAREERS_RETENTION' | translate }}</label>
                      <input
                        id="careers_retention_days"
                        type="number"
                        min="30"
                        max="730"
                        [(ngModel)]="formData.careers_retention_days"
                        name="careers_retention_days"
                      />
                      <small class="field-hint">{{ 'SETTINGS.CAREERS_RETENTION_HINT' | translate }}</small>
                    </div>
                    <p class="hint">
                      {{ 'SETTINGS.CAREERS_PUBLIC_URL' | translate }}:
                      <code>/careers/{{ formData.id || '…' }}</code>
                    </p>
                  }

                  <h3 class="subsection-title">{{ 'SETTINGS.GUEST_BIRTHDAY' | translate }}</h3>
                  <p class="subsection-desc">{{ 'SETTINGS.GUEST_BIRTHDAY_DESC' | translate }}</p>
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.guest_birthday_capture_enabled" name="guest_birthday_capture_enabled">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.GUEST_BIRTHDAY_CAPTURE' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.GUEST_BIRTHDAY_CAPTURE_HINT' | translate }}</p>
                    </div>
                  </div>
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.guest_birthday_marketing_enabled" name="guest_birthday_marketing_enabled">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.GUEST_BIRTHDAY_MARKETING' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.GUEST_BIRTHDAY_MARKETING_HINT' | translate }}</p>
                    </div>
                  </div>
                  @if (formData.guest_birthday_marketing_enabled) {
                    <div class="form-group">
                      <label for="guest_birthday_consent_text">{{ 'SETTINGS.GUEST_BIRTHDAY_CONSENT_TEXT' | translate }}</label>
                      <textarea
                        id="guest_birthday_consent_text"
                        [(ngModel)]="formData.guest_birthday_consent_text"
                        name="guest_birthday_consent_text"
                        rows="2"
                        [placeholder]="'SETTINGS.GUEST_BIRTHDAY_CONSENT_PLACEHOLDER' | translate"
                      ></textarea>
                      <small class="field-hint">{{ 'SETTINGS.GUEST_BIRTHDAY_CONSENT_HINT' | translate }}</small>
                    </div>
                  }

                  <h3 class="subsection-title">{{ 'SETTINGS.SMS_MARKETING' | translate }}</h3>
                  <p class="subsection-desc">{{ 'SETTINGS.SMS_MARKETING_DESC' | translate }}</p>
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input
                        type="checkbox"
                        [(ngModel)]="formData.sms_marketing_enabled"
                        name="sms_marketing_enabled"
                        data-testid="settings-sms-marketing-enabled"
                      />
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.SMS_MARKETING_ENABLED' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.SMS_MARKETING_ENABLED_HINT' | translate }}</p>
                    </div>
                  </div>
                  @if (formData.sms_marketing_enabled) {
                    <div class="form-group">
                      <label for="sms_consent_text">{{ 'SETTINGS.SMS_CONSENT_TEXT' | translate }}</label>
                      <textarea
                        id="sms_consent_text"
                        [(ngModel)]="formData.sms_consent_text"
                        name="sms_consent_text"
                        rows="2"
                        data-testid="settings-sms-consent-text"
                        [placeholder]="'SETTINGS.SMS_CONSENT_PLACEHOLDER' | translate"
                      ></textarea>
                      <small class="field-hint">{{ 'SETTINGS.SMS_CONSENT_HINT' | translate }}</small>
                    </div>
                    <div class="form-group checkbox-row">
                      <label class="switch">
                        <input
                          type="checkbox"
                          [(ngModel)]="formData.sms_win_back_enabled"
                          name="sms_win_back_enabled"
                          data-testid="settings-sms-win-back-enabled"
                        />
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.SMS_WIN_BACK_ENABLED' | translate }}</label>
                        <p class="hint">{{ 'SETTINGS.SMS_WIN_BACK_ENABLED_HINT' | translate }}</p>
                      </div>
                    </div>
                    <div class="form-group">
                      <label for="sms_win_back_days">{{ 'SETTINGS.SMS_WIN_BACK_DAYS' | translate }}</label>
                      <input
                        id="sms_win_back_days"
                        type="number"
                        min="14"
                        max="365"
                        [(ngModel)]="formData.sms_win_back_days"
                        name="sms_win_back_days"
                        data-testid="settings-sms-win-back-days"
                      />
                      <small class="field-hint">{{ 'SETTINGS.SMS_WIN_BACK_DAYS_HINT' | translate }}</small>
                    </div>
                    <div class="form-group">
                      <label for="sms_twilio_from">{{ 'SETTINGS.SMS_TWILIO_FROM' | translate }}</label>
                      <input
                        id="sms_twilio_from"
                        type="tel"
                        [(ngModel)]="formData.sms_twilio_from"
                        name="sms_twilio_from"
                        data-testid="settings-sms-twilio-from"
                        [placeholder]="'SETTINGS.SMS_TWILIO_FROM_PLACEHOLDER' | translate"
                      />
                      <small class="field-hint">{{ 'SETTINGS.SMS_TWILIO_FROM_HINT' | translate }}</small>
                    </div>
                  }
                </div>
              }

              <!-- Email (SMTP) Section -->
              @if (activeSection() === 'email') {
                <div class="section">
                  <div class="section-header">
                    <h2>{{ 'SETTINGS.EMAIL_SETTINGS' | translate }}</h2>
                    <p>{{ 'SETTINGS.EMAIL_SETTINGS_SUBTITLE' | translate }}</p>
                  </div>
                  <div class="form-group">
                    <label for="smtp_host">{{ 'SETTINGS.SMTP_HOST' | translate }}</label>
                    <input type="text" id="smtp_host" [(ngModel)]="formData.smtp_host" name="smtp_host" [placeholder]="'SETTINGS.SMTP_HOST_PLACEHOLDER' | translate" />
                  </div>
                  <div class="form-row">
                    <div class="form-group">
                      <label for="smtp_port">{{ 'SETTINGS.SMTP_PORT' | translate }}</label>
                      <input type="number" id="smtp_port" [(ngModel)]="formData.smtp_port" name="smtp_port" [placeholder]="'SETTINGS.SMTP_PORT_PLACEHOLDER' | translate" min="1" max="65535" />
                    </div>
                    <div class="form-group checkbox-row">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.smtp_use_tls" name="smtp_use_tls">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.SMTP_USE_TLS' | translate }}</label>
                      </div>
                    </div>
                  </div>
                  <div class="form-group">
                    <label for="smtp_user">{{ 'SETTINGS.SMTP_USER' | translate }}</label>
                    <input type="text" id="smtp_user" [(ngModel)]="formData.smtp_user" name="smtp_user" [placeholder]="'SETTINGS.SMTP_USER_PLACEHOLDER' | translate" />
                  </div>
                  <div class="form-group">
                    <label for="smtp_password">{{ 'SETTINGS.SMTP_PASSWORD' | translate }}</label>
                    <input type="password" id="smtp_password" [(ngModel)]="formData.smtp_password" name="smtp_password" [placeholder]="'SETTINGS.SMTP_PASSWORD_PLACEHOLDER' | translate" />
                  </div>
                  <div class="form-group">
                    <label for="email_from">{{ 'SETTINGS.EMAIL_FROM' | translate }}</label>
                    <input type="email" id="email_from" [(ngModel)]="formData.email_from" name="email_from" [placeholder]="'SETTINGS.EMAIL_PLACEHOLDER' | translate" />
                  </div>
                  <div class="form-group">
                    <label for="email_from_name">{{ 'SETTINGS.EMAIL_FROM_NAME' | translate }}</label>
                    <input
                      type="text"
                      id="email_from_name"
                      [(ngModel)]="formData.email_from_name"
                      name="email_from_name"
                      [placeholder]="emailFromNamePlaceholder()"
                    />
                    <p class="hint">{{ 'SETTINGS.EMAIL_FROM_NAME_HINT' | translate }}</p>
                  </div>
                  <div class="form-group smtp-test-row">
                    <button
                      type="button"
                      class="btn btn-secondary"
                      data-testid="smtp-test-send"
                      [disabled]="smtpTestSending() || saving()"
                      (click)="sendSmtpTestEmail()"
                    >
                      {{
                        smtpTestSending()
                          ? ('SETTINGS.SMTP_TEST_SENDING' | translate)
                          : ('SETTINGS.SMTP_TEST_SEND' | translate)
                      }}
                    </button>
                    <p class="hint">{{ 'SETTINGS.SMTP_TEST_SEND_HINT' | translate }}</p>
                  </div>
                  <div class="section-header" style="margin-top: 1.5rem;">
                    <h3>{{ 'SETTINGS.WHATSAPP_REMINDER_TITLE' | translate }}</h3>
                    <p>{{ 'SETTINGS.WHATSAPP_REMINDER_SUBTITLE' | translate }}</p>
                  </div>
                  <p class="hint">{{ 'SETTINGS.WHATSAPP_TWILIO_HINT' | translate }}</p>
                  <div class="form-group">
                    <label for="whatsapp_content_sid">{{ 'SETTINGS.WHATSAPP_CONTENT_SID' | translate }}</label>
                    <input
                      type="text"
                      id="whatsapp_content_sid"
                      [(ngModel)]="formData.whatsapp_content_sid"
                      name="whatsapp_content_sid"
                      data-testid="settings-whatsapp-content-sid"
                      autocomplete="off"
                      [placeholder]="'SETTINGS.WHATSAPP_CONTENT_SID_PLACEHOLDER' | translate"
                    />
                    <small class="field-hint">{{ 'SETTINGS.WHATSAPP_CONTENT_SID_HINT' | translate }}</small>
                  </div>
                  <div class="form-group">
                    <label for="whatsapp_twilio_account_sid">{{ 'SETTINGS.WHATSAPP_TWILIO_ACCOUNT_SID' | translate }}</label>
                    <input
                      type="text"
                      id="whatsapp_twilio_account_sid"
                      [(ngModel)]="formData.whatsapp_twilio_account_sid"
                      name="whatsapp_twilio_account_sid"
                      data-testid="settings-whatsapp-twilio-sid"
                      autocomplete="off"
                    />
                  </div>
                  <div class="form-group">
                    <label for="whatsapp_twilio_auth_token">{{ 'SETTINGS.WHATSAPP_TWILIO_AUTH_TOKEN' | translate }}</label>
                    <input
                      type="password"
                      id="whatsapp_twilio_auth_token"
                      [(ngModel)]="formData.whatsapp_twilio_auth_token"
                      name="whatsapp_twilio_auth_token"
                      data-testid="settings-whatsapp-twilio-token"
                      autocomplete="new-password"
                      [placeholder]="'SETTINGS.WHATSAPP_TWILIO_AUTH_TOKEN_PLACEHOLDER' | translate"
                    />
                  </div>
                  <div class="form-group">
                    <label for="whatsapp_twilio_from">{{ 'SETTINGS.WHATSAPP_TWILIO_FROM' | translate }}</label>
                    <input
                      type="tel"
                      id="whatsapp_twilio_from"
                      [(ngModel)]="formData.whatsapp_twilio_from"
                      name="whatsapp_twilio_from"
                      data-testid="settings-whatsapp-twilio-from"
                      [placeholder]="'SETTINGS.WHATSAPP_TWILIO_FROM_PLACEHOLDER' | translate"
                    />
                  </div>
                  <div class="section-header" style="margin-top: 1.5rem;">
                    <h3>{{ 'SETTINGS.RESERVATION_CONFIRMATION_EMAIL_TITLE' | translate }}</h3>
                    <p>{{ 'SETTINGS.RESERVATION_CONFIRMATION_EMAIL_DESC' | translate }}</p>
                  </div>
                  <div class="form-group">
                    <label for="reservation_confirmation_email_subject">{{ 'SETTINGS.RESERVATION_CONFIRMATION_SUBJECT' | translate }}</label>
                    <input type="text" id="reservation_confirmation_email_subject" [(ngModel)]="formData.reservation_confirmation_email_subject" name="reservation_confirmation_email_subject" [placeholder]="'SETTINGS.RESERVATION_CONFIRMATION_SUBJECT_PLACEHOLDER' | translate" />
                  </div>
                  <div class="form-group">
                    <label for="reservation_confirmation_email_body">{{ 'SETTINGS.RESERVATION_CONFIRMATION_BODY' | translate }}</label>
                    <textarea id="reservation_confirmation_email_body" [(ngModel)]="formData.reservation_confirmation_email_body" name="reservation_confirmation_email_body" rows="14"></textarea>
                    <p class="hint">{{ 'SETTINGS.RESERVATION_CONFIRMATION_BODY_HINT' | translate }}</p>
                  </div>
                  <div class="form-group smtp-test-row">
                    <button
                      type="button"
                      class="btn btn-secondary"
                      data-testid="reservation-confirmation-test-send"
                      [disabled]="reservationConfirmationTestSending() || saving()"
                      (click)="sendReservationConfirmationTestEmail()"
                    >
                      {{
                        reservationConfirmationTestSending()
                          ? ('SETTINGS.RESERVATION_CONFIRMATION_TEST_SENDING' | translate)
                          : ('SETTINGS.RESERVATION_CONFIRMATION_TEST_SEND' | translate)
                      }}
                    </button>
                    <p class="hint">{{ 'SETTINGS.RESERVATION_CONFIRMATION_TEST_SEND_HINT' | translate }}</p>
                  </div>
                  <div class="section-header" style="margin-top: 1.5rem;">
                    <h3>{{ 'SETTINGS.DAILY_OWNER_DIGEST_TITLE' | translate }}</h3>
                    <p>{{ 'SETTINGS.DAILY_OWNER_DIGEST_DESC' | translate }}</p>
                  </div>
                  <div class="form-group checkbox-row">
                    <label class="switch">
                      <input type="checkbox" [(ngModel)]="formData.daily_owner_digest_enabled" name="daily_owner_digest_enabled">
                      <span class="slider round"></span>
                    </label>
                    <div>
                      <label class="check-label">{{ 'SETTINGS.DAILY_OWNER_DIGEST_ENABLED' | translate }}</label>
                      <p class="hint">{{ 'SETTINGS.DAILY_OWNER_DIGEST_ENABLED_HINT' | translate }}</p>
                    </div>
                  </div>
                  @if (formData.daily_owner_digest_enabled) {
                    <div class="form-group">
                      <label for="daily_owner_digest_send_time">{{ 'SETTINGS.DAILY_OWNER_DIGEST_SEND_TIME' | translate }}</label>
                      <input
                        type="time"
                        id="daily_owner_digest_send_time"
                        [(ngModel)]="formData.daily_owner_digest_send_time"
                        name="daily_owner_digest_send_time"
                      />
                      <p class="hint">{{ 'SETTINGS.DAILY_OWNER_DIGEST_SEND_TIME_HINT' | translate }}</p>
                    </div>
                    <div class="form-group checkbox-row">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.daily_owner_digest_include_unpaid" name="daily_owner_digest_include_unpaid">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.DAILY_OWNER_DIGEST_INCLUDE_UNPAID' | translate }}</label>
                      </div>
                    </div>
                    <div class="form-group checkbox-row">
                      <label class="switch">
                        <input type="checkbox" [(ngModel)]="formData.daily_owner_digest_include_low_stock" name="daily_owner_digest_include_low_stock">
                        <span class="slider round"></span>
                      </label>
                      <div>
                        <label class="check-label">{{ 'SETTINGS.DAILY_OWNER_DIGEST_INCLUDE_LOW_STOCK' | translate }}</label>
                      </div>
                    </div>
                    <div class="form-group">
                      <label for="daily_owner_digest_extra_emails">{{ 'SETTINGS.DAILY_OWNER_DIGEST_EXTRA_EMAILS' | translate }}</label>
                      <input
                        type="text"
                        id="daily_owner_digest_extra_emails"
                        [(ngModel)]="formData.daily_owner_digest_extra_emails"
                        name="daily_owner_digest_extra_emails"
                        [placeholder]="'SETTINGS.DAILY_OWNER_DIGEST_EXTRA_EMAILS_PLACEHOLDER' | translate"
                      />
                      <p class="hint">{{ 'SETTINGS.DAILY_OWNER_DIGEST_EXTRA_EMAILS_HINT' | translate }}</p>
                    </div>
                  }
                </div>
              }

              <!-- Form Actions -->
              <div class="form-actions">
                <button type="button" class="btn btn-secondary" (click)="cancel()">{{ 'SETTINGS.CANCEL' | translate }}</button>
                <button type="submit" class="btn btn-primary" [disabled]="saving()">
                  {{ saving() ? ('SETTINGS.SAVING' | translate) : ('SETTINGS.SAVE_CHANGES' | translate) }}
                </button>
              </div>
              
              @if (error()) {
                <div class="toast error">
                  <span>{{ error() }}</span>
                  <button type="button" class="toast-close" (click)="dismissErrorToast()" aria-label="Dismiss">×</button>
                </div>
              }
              @if (success()) {
                <div class="toast success">
                  <span>{{ success() }}</span>
                  <button type="button" class="toast-close" (click)="dismissSuccessToast()" aria-label="Dismiss">×</button>
                </div>
              }
              
            </form>
          }
      </div>
      </div>
    </app-sidebar>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [`
    /* ==========================================
       MOBILE-FIRST RESPONSIVE SETTINGS STYLES
       ========================================== */
    
    /* Page Header */
    .page-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: var(--space-4);

      h1 {
        font-size: 1.25rem;
        font-weight: 600;
        color: var(--color-text);
        margin: 0;
      }
    }

    button.link-btn {
      display: inline;
      padding: 0;
      margin: 0 0 0 0.25rem;
      border: none;
      background: none;
      color: var(--color-primary, #0d9488);
      font: inherit;
      text-decoration: underline;
      cursor: pointer;
    }
    
    @media (min-width: 640px) {
      .page-header h1 {
        font-size: 1.5rem;
      }
    }

    /* ==========================================
       SETTINGS NAV - Vertical menu (Invoice Ninja–style)
       ========================================== */
    .settings-layout {
      display: flex;
      flex-direction: column;
      gap: var(--space-4);
      align-items: stretch;
    }

    .settings-nav {
      flex-shrink: 0;
      display: flex;
      flex-direction: column;
      gap: var(--space-2);
    }

    .settings-nav-search {
      display: flex;
      flex-direction: column;
      gap: var(--space-1);
    }

    .settings-nav-search-label {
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

    .settings-nav-search-input {
      width: 100%;
      box-sizing: border-box;
      padding: var(--space-2) var(--space-3);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      background: var(--color-surface);
      color: var(--color-text);
      font-size: 0.875rem;
      min-height: 44px;
    }

    .settings-nav-search-input:focus {
      outline: 2px solid var(--color-primary);
      outline-offset: 1px;
    }

    .settings-nav-list,
    .settings-nav-results {
      display: flex;
      flex-direction: column;
      gap: var(--space-1);
      max-height: min(40vh, 20rem);
      overflow-y: auto;
      -webkit-overflow-scrolling: touch;
      padding: var(--space-1);
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
    }

    .settings-nav-empty {
      margin: 0;
      padding: var(--space-3);
      color: var(--color-text-muted);
      font-size: 0.875rem;
    }

    .settings-nav-result {
      flex-direction: column;
      align-items: flex-start;
      gap: 0.15rem;
      white-space: normal;
    }

    .settings-search-hit-title {
      font-weight: 500;
    }

    .settings-search-hit-field {
      font-size: 0.75rem;
      opacity: 0.85;
    }

    .settings-field-highlight {
      outline: 2px solid var(--color-primary);
      outline-offset: 4px;
      transition: outline-color 0.2s ease;
    }

    .settings-nav-item {
      display: flex;
      align-items: center;
      justify-content: flex-start;
      gap: var(--space-2);
      width: 100%;
      padding: var(--space-2) var(--space-3);
      background: transparent;
      border: 1px solid transparent;
      border-radius: var(--radius-md);
      color: var(--color-text-muted);
      font-size: 0.875rem;
      font-weight: 500;
      text-align: left;
      white-space: nowrap;
      cursor: pointer;
      transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
      min-height: 44px;
    }

    .settings-nav-item:hover {
      color: var(--color-text);
      background: var(--color-bg, rgba(0, 0, 0, 0.04));
      border-color: var(--color-border);
    }

    .settings-nav-item.active {
      background: var(--color-primary);
      border-color: var(--color-primary);
      color: white;
    }

    .settings-nav-icon {
      width: 18px;
      height: 18px;
      flex-shrink: 0;
    }

    .settings-layout > .content {
      flex: 1;
      min-width: 0;
    }

    @media (min-width: 900px) {
      .settings-layout {
        flex-direction: row;
        align-items: flex-start;
        gap: var(--space-5);
      }

      .settings-nav {
        width: 15.5rem;
        position: sticky;
        top: var(--space-4);
      }

      .settings-nav-list,
      .settings-nav-results {
        max-height: calc(100vh - 8.5rem);
      }
    }

    /* ==========================================
       SECTION STYLING
       ========================================== */
    .content {
      /* Full width container */
    }

    .section {
      margin-bottom: var(--space-5);
    }
    
    @media (min-width: 640px) {
      .section {
        margin-bottom: var(--space-6);
      }
    }

    .section-header {
      margin-bottom: var(--space-4);
      padding-bottom: var(--space-3);
      border-bottom: 1px solid var(--color-border);

      h2 {
        font-size: 1.125rem;
        font-weight: 600;
        margin: 0 0 var(--space-1) 0;
        color: var(--color-text);
      }

      p {
        color: var(--color-text-muted);
        font-size: 0.8125rem;
        margin: 0;
      }
    }
    
    @media (min-width: 640px) {
      .section-header {
        margin-bottom: var(--space-5);
        padding-bottom: var(--space-4);
      }
      
      .section-header h2 {
        font-size: 1.25rem;
      }
      
      .section-header p {
        font-size: 0.875rem;
      }
    }

    /* ==========================================
       FORM ELEMENTS - Mobile First
       ========================================== */
    .form-row {
      display: flex;
      flex-direction: column;
      gap: var(--space-3);
    }

    @media (min-width: 640px) {
      .form-row {
        flex-direction: row;
        gap: var(--space-4);
      }
      
      .form-row .form-group {
        flex: 1;
      }
    }

    .prepayment-amount-row .form-group {
      margin-bottom: 0;
    }

    .prepayment-currency-hint {
      font-size: 0.8125rem;
      color: var(--color-text-muted);
    }

    .form-group {
      display: flex;
      flex-direction: column;
      gap: var(--space-2);
      margin-bottom: var(--space-3);

      label {
        font-size: 0.875rem;
        font-weight: 500;
        color: var(--color-text);
      }

      /* Keep checkboxes/radios compact; full-width rules are for text fields only. */
      input:not([type='checkbox']):not([type='radio']),
      select,
      textarea {
        width: 100%;
        padding: var(--space-3);
        border: 1px solid var(--color-border);
        border-radius: var(--radius-md);
        font-size: 1rem; /* 16px prevents zoom on iOS */
        background: var(--color-surface);
        color: var(--color-text);
        min-height: 44px; /* Touch-friendly */

        &:focus {
          outline: none;
          border-color: var(--color-primary);
          box-shadow: 0 0 0 3px var(--color-primary-light);
        }
      }

      input[type='checkbox'],
      input[type='radio'] {
        width: 1.125rem;
        height: 1.125rem;
        min-height: unset;
        margin: 0;
        padding: 0;
        flex-shrink: 0;
        border: none;
        background: transparent;
        accent-color: var(--color-primary);
        cursor: pointer;
        vertical-align: middle;
      }

      textarea {
        resize: vertical;
        min-height: 100px;
      }

      .input-short {
        max-width: 100%;
      }

      .code-input {
        font-family: monospace;
        font-size: 0.875rem;
      }
    }

    .checkbox-group > label {
      display: inline-flex;
      align-items: flex-start;
      gap: var(--space-2);
      margin-bottom: 0;
      font-weight: 500;
      line-height: 1.4;
      cursor: pointer;
    }

    .checkbox-group > label input[type='checkbox'] {
      margin-top: 0.15rem;
    }

    .background-color-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--space-2);
    }
    .background-color-row .color-input {
      width: 44px;
      height: 44px;
      padding: 2px;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      cursor: pointer;
    }
    .background-color-row .hex-input {
      flex: 1;
      min-width: 100px;
      font-family: monospace;
    }

    .header-bg-preview {
      max-width: 320px;
    }
    .header-bg-preview img {
      width: 100%;
      height: auto;
      max-height: 120px;
      object-fit: cover;
    }

    @media (min-width: 640px) {
      .form-group {
        margin-bottom: var(--space-4);
      }
      
      .form-group input:not([type='checkbox']):not([type='radio']),
      .form-group select,
      .form-group textarea {
        font-size: 0.9375rem;
      }
      
      .form-group .input-short {
        max-width: 120px;
      }
    }

    .hint {
      font-size: 0.75rem;
      color: var(--color-text-muted);
      line-height: 1.4;
    }
    
    @media (min-width: 640px) {
      .hint {
        font-size: 0.8125rem;
      }
    }

    .setup-checklist {
      list-style: none;
      margin: 0 0 var(--space-4);
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: var(--space-2);
    }

    .setup-checklist li {
      display: flex;
      align-items: center;
      gap: var(--space-3);
    }

    .setup-status {
      width: 1.25rem;
      text-align: center;
      font-weight: 600;
      color: var(--color-text-muted);
    }

    .setup-checklist li.done .setup-status {
      color: var(--color-success, #15803d);
    }

    .setup-checklist a {
      color: var(--color-text);
      text-decoration: none;
      font-weight: 500;
      display: inline-flex;
      align-items: center;
      gap: var(--space-2);
    }

    .setup-checklist a:hover {
      color: var(--color-primary);
      text-decoration: underline;
    }

    .setup-checklist .optional-tag {
      font-size: 0.75rem;
      font-weight: 500;
      color: var(--color-text-muted);
      text-transform: uppercase;
    }

    .setup-actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-3);
      align-items: center;
      margin-top: var(--space-3);
    }

    .smtp-test-row {
      margin-top: var(--space-2);
    }

    .smtp-test-row .btn {
      align-self: flex-start;
    }

    /* ==========================================
       LOGO UPLOAD - Mobile First
       ========================================== */
    .logo-upload-wrapper {
      display: flex;
      flex-direction: column;
      gap: var(--space-4);
      align-items: center;
    }
    
    @media (min-width: 480px) {
      .logo-upload-wrapper {
        flex-direction: row;
        align-items: flex-start;
      }
    }

    .current-logo {
      position: relative;
      width: 120px;
      height: 120px;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      padding: var(--space-2);
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--color-surface);
      flex-shrink: 0;

      img {
        max-width: 100%;
        max-height: 100%;
        object-fit: contain;
      }

      .btn-icon-danger {
        position: absolute;
        top: -10px;
        right: -10px;
        width: 28px;
        height: 28px;
        border-radius: 50%;
        background: var(--color-error);
        color: white;
        border: none;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 14px;
        touch-action: manipulation;
      }
    }
    
    @media (min-width: 640px) {
      .current-logo {
        width: 100px;
        height: 100px;
      }
      
      .current-logo .btn-icon-danger {
        width: 24px;
        height: 24px;
        top: -8px;
        right: -8px;
        font-size: 12px;
      }
    }

    .upload-controls {
      display: flex;
      flex-direction: column;
      gap: var(--space-2);
      align-items: center;
      text-align: center;
    }
    
    @media (min-width: 480px) {
      .upload-controls {
        align-items: flex-start;
        text-align: left;
      }
    }

    /* ==========================================
       OPENING HOURS - Mobile First
       ========================================== */
    .opening-hours-summary {
      background: var(--color-bg);
      border-radius: var(--radius-md);
      padding: var(--space-3) var(--space-4);
      margin-bottom: var(--space-4);
      border: 1px solid var(--color-border);
      .summary-label { font-weight: 600; color: var(--color-text-muted); font-size: 0.875rem; margin-right: var(--space-2); }
      .summary-text { font-size: 0.9375rem; color: var(--color-text); }
    }
    .copy-to-other-days {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--space-2);
      margin-bottom: var(--space-4);
      label { font-weight: 500; font-size: 0.875rem; }
      select { padding: var(--space-2) var(--space-3); border-radius: var(--radius-md); border: 1px solid var(--color-border); min-width: 120px; }
      .btn-sm { padding: var(--space-2) var(--space-3); font-size: 0.875rem; }
    }
    .hours-grid {
      display: flex;
      flex-direction: column;
      gap: var(--space-3);
    }

    .day-row {
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      padding: var(--space-3);

      &.closed {
        opacity: 0.7;
      }
    }
    
    @media (min-width: 640px) {
      .day-row {
        padding: var(--space-4);
      }
    }

    .day-header {
      display: flex;
      align-items: center;
      gap: var(--space-3);
      margin-bottom: var(--space-2);
    }

    .day-name {
      font-weight: 500;
      font-size: 0.9375rem;
    }

    /* Mobile: Stack hours below header */
    .hours-inputs {
      padding-left: 0;
      margin-top: var(--space-3);
    }
    
    @media (min-width: 480px) {
      .hours-inputs {
        padding-left: 52px; /* Switch width + gap */
        margin-top: 0;
      }
    }

    /* Mobile: Full-width time inputs / selects (0, 15, 30, 45 min options) */
    .time-range {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      flex-wrap: wrap;

      input, select {
        flex: 1;
        min-width: 90px;
        max-width: 120px;
        padding: var(--space-2) var(--space-3);
        border: 1px solid var(--color-border);
        border-radius: var(--radius-sm);
        font-size: 1rem;
        min-height: 40px;
        text-align: center;
        background: var(--color-bg);
        color: var(--color-text);
      }
      
      span {
        color: var(--color-text-muted);
        font-weight: 500;
      }
    }
    
    @media (min-width: 480px) {
      .time-range input, .time-range select {
        flex: 0 0 auto;
        width: 110px;
        min-width: unset;
      }
    }

    .service-label-field {
      display: flex;
      flex-direction: column;
      gap: var(--space-1);
      margin-top: var(--space-2);
      max-width: 280px;

      label {
        font-size: 0.75rem;
        font-weight: 600;
        color: var(--color-text-muted);
      }

      input {
        padding: var(--space-2) var(--space-3);
        border: 1px solid var(--color-border);
        border-radius: var(--radius-sm);
        font-size: 0.95rem;
        min-height: 40px;
        background: var(--color-bg);
        color: var(--color-text);
        text-align: left;
      }
    }

    .shift-service-label {
      max-width: 180px !important;
      text-align: left !important;
    }

    /* Split Shifts - Mobile First (Stacked) */
    .split-shifts {
      display: flex;
      flex-direction: column;
      gap: var(--space-4);

      .shift {
        display: flex;
        flex-direction: column;
        gap: var(--space-2);
        padding: var(--space-3);
        background: var(--color-bg);
        border-radius: var(--radius-sm);

        .shift-label {
          font-size: 0.75rem;
          font-weight: 600;
          color: var(--color-text-muted);
          text-transform: uppercase;
          letter-spacing: 0.5px;
        }
        
        .shift-times {
          display: flex;
          align-items: center;
          gap: var(--space-2);
          flex-wrap: wrap;
        }

        input, select {
          flex: 1;
          min-width: 80px;
          max-width: 110px;
          padding: var(--space-2) var(--space-3);
          border: 1px solid var(--color-border);
          border-radius: var(--radius-sm);
          font-size: 1rem;
          min-height: 40px;
          text-align: center;
          background: var(--color-bg);
          color: var(--color-text);
        }
      }
    }
    
    @media (min-width: 480px) {
      .split-shifts .shift {
        flex-direction: row;
        align-items: center;
        gap: var(--space-3);
        padding: var(--space-2);
        background: transparent;
        
        .shift-label {
          width: 60px;
          text-transform: none;
          font-weight: 500;
        }
        
        .shift-times {
          flex-wrap: nowrap;
        }
        
        input {
          flex: 0 0 auto;
          width: 100px;
          min-width: unset;
        }
      }
    }

    .break-option {
      margin-top: var(--space-3);
      padding-top: var(--space-3);
      border-top: 1px dashed var(--color-border);
    }
    
    .checkbox-small {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      font-size: 0.875rem;
      cursor: pointer;
      min-height: 44px; /* Touch target */
      
      input[type="checkbox"] {
        width: 18px;
        height: 18px;
        cursor: pointer;
      }
    }

    .personnel-per-shift {
      margin-top: var(--space-3);
      padding-top: var(--space-3);
      border-top: 1px dashed var(--color-border);
    }
    .personnel-label {
      display: block;
      font-size: 0.8125rem;
      font-weight: 500;
      color: var(--color-text-muted);
      margin-bottom: var(--space-2);
    }
    .personnel-inputs {
      display: flex;
      flex-wrap: wrap;
      gap: var(--space-4);
    }
    .personnel-field {
      display: flex;
      align-items: center;
      gap: var(--space-2);
      label { font-size: 0.8125rem; color: var(--color-text-muted); white-space: nowrap; }
    }
    .personnel-field .input-number {
      width: 3rem;
      padding: var(--space-1) var(--space-2);
      font-size: 0.875rem;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-sm);
      text-align: center;
    }

    .closed-badge {
      display: inline-block;
      padding: var(--space-2) var(--space-3);
      background: var(--color-bg);
      border-radius: var(--radius-sm);
      font-size: 0.8125rem;
      color: var(--color-text-muted);
      margin-left: auto;
    }

    /* ==========================================
       SWITCHES - Touch-Friendly
       ========================================== */
    .switch {
      position: relative;
      display: inline-block;
      width: 48px;
      height: 28px;
      flex-shrink: 0;
      touch-action: manipulation;

      input {
        opacity: 0;
        width: 0;
        height: 0;
      }

      .slider {
        position: absolute;
        cursor: pointer;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background-color: #cbd5e1;
        transition: .3s;

        &:before {
          position: absolute;
          content: "";
          height: 22px;
          width: 22px;
          left: 3px;
          bottom: 3px;
          background-color: white;
          transition: .3s;
          box-shadow: 0 1px 3px rgba(0,0,0,0.2);
        }
      }

      input:checked + .slider {
        background-color: var(--color-primary);
      }

      input:checked + .slider:before {
        transform: translateX(20px);
      }

      .slider.round {
        border-radius: 34px;
      }

      .slider.round:before {
        border-radius: 50%;
      }
    }
    
    @media (min-width: 640px) {
      .switch {
        width: 40px;
        height: 24px;
      }
      
      .switch .slider:before {
        height: 18px;
        width: 18px;
      }
      
      .switch input:checked + .slider:before {
        transform: translateX(16px);
      }
    }

    .checkbox-row {
      flex-direction: column;
      gap: var(--space-3);
    }
    
    @media (min-width: 480px) {
      .checkbox-row {
        flex-direction: row;
        align-items: flex-start;
      }
    }

    .check-label {
      font-weight: 500;
    }

    /* ==========================================
       DIVIDERS & HEADINGS
       ========================================== */
    .divider {
      height: 1px;
      background: var(--color-border);
      margin: var(--space-4) 0;
    }
    
    @media (min-width: 640px) {
      .divider {
        margin: var(--space-5) 0;
      }
    }
    
    .section-desc {
      color: var(--color-text-muted);
      font-size: 0.875rem;
      margin-bottom: var(--space-4);
    }
    
    .location-settings {
      display: flex;
      flex-direction: column;
      gap: var(--space-4);
      padding: var(--space-4);
      background: var(--color-bg);
      border-radius: var(--radius-md);
      margin-top: var(--space-3);
    }

    h3 {
      font-size: 0.9375rem;
      font-weight: 600;
      margin: 0 0 var(--space-3) 0;
    }
    .subsection-title {
      margin-top: var(--space-4);
      padding-top: var(--space-4);
      border-top: 1px solid var(--color-border);
    }
    .subsection-desc {
      color: var(--color-text-muted);
      font-size: 0.8125rem;
      margin: 0 0 var(--space-3) 0;
    }
    @media (min-width: 640px) {
      h3 {
        font-size: 1rem;
        margin: 0 0 var(--space-4) 0;
      }
    }

    /* ==========================================
       BUTTONS - Touch-Friendly
       ========================================== */
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: var(--space-2);
      padding: var(--space-3) var(--space-5);
      border: none;
      border-radius: var(--radius-md);
      font-size: 0.9375rem;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.15s ease;
      min-height: 48px; /* Touch-friendly */
      touch-action: manipulation;
      width: 100%;

      &:disabled {
        opacity: 0.6;
        cursor: not-allowed;
      }
    }
    
    @media (min-width: 640px) {
      .btn {
        min-height: 44px;
        padding: var(--space-3) var(--space-4);
        font-size: 0.875rem;
        width: auto;
      }
    }

    .btn-primary {
      background: var(--color-primary);
      color: white;

      &:hover:not(:disabled) {
        background: var(--color-primary-hover);
      }
      
      &:active:not(:disabled) {
        transform: scale(0.98);
      }
    }

    .btn-secondary {
      background: var(--color-surface);
      color: var(--color-text);
      border: 1px solid var(--color-border);

      &:hover:not(:disabled) {
        background: var(--color-bg);
      }
      
      &:active:not(:disabled) {
        transform: scale(0.98);
      }
    }

    .data-export-card {
      margin-bottom: var(--space-8);
    }

    .danger-zone {
      margin-top: var(--space-8);
      padding: var(--space-5);
      border: 2px solid #dc2626;
      border-radius: var(--radius-md);
      background: #fef2f2;
    }

    .danger-zone h2 {
      color: #991b1b;
      font-size: 1.125rem;
      margin: 0 0 var(--space-2);
    }

    .danger-lede {
      color: #7f1d1d;
      margin: 0 0 var(--space-4);
      line-height: 1.5;
    }

    .btn-danger-outline {
      margin-top: var(--space-3);
      background: #dc2626;
      color: #fff;
      border: 1px solid #b91c1c;

      &:hover:not(:disabled) {
        background: #b91c1c;
      }
    }

    /* ==========================================
       FORM ACTIONS - Mobile First
       ========================================== */
    .form-actions {
      display: flex;
      flex-direction: column;
      gap: var(--space-3);
      padding-top: var(--space-4);
      border-top: 1px solid var(--color-border);
      margin-top: var(--space-4);
    }

    @media (min-width: 640px) {
      .form-actions {
        flex-direction: row;
        justify-content: flex-end;
        padding-top: var(--space-5);
        margin-top: var(--space-5);
      }
    }

    /* ==========================================
       LOADING STATE
       ========================================== */
    .loading-state {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      padding: var(--space-6);
      color: var(--color-text-muted);
    }
    
    @media (min-width: 640px) {
      .loading-state {
        padding: var(--space-8);
      }
    }

    .spinner {
      width: 32px;
      height: 32px;
      border: 3px solid var(--color-border);
      border-top-color: var(--color-primary);
      border-radius: 50%;
      animation: spin 1s linear infinite;
      margin-bottom: var(--space-4);
    }

    @keyframes spin {
      to { transform: rotate(360deg); }
    }

    /* ==========================================
       TOASTS - Mobile First
       ========================================== */
    .toast {
      position: fixed;
      top: calc(env(safe-area-inset-top, 0px) + var(--space-4));
      left: 50%;
      right: auto;
      bottom: auto;
      width: min(400px, calc(100% - 2 * var(--space-4)));
      max-width: 400px;
      padding: var(--space-4);
      border-radius: var(--radius-md);
      color: white;
      font-weight: 500;
      transform: translateX(-50%);
      animation: settingsToastEnter 0.3s ease;
      z-index: 100;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--space-3);
      box-shadow: 0 4px 24px rgba(0, 0, 0, 0.15);

      &.success {
        background: var(--color-success);
      }

      &.error {
        background: var(--color-error);
      }
    }

    .toast-close {
      background: none;
      border: none;
      color: rgba(255, 255, 255, 0.9);
      cursor: pointer;
      padding: var(--space-1);
      font-size: 1.25rem;
      line-height: 1;
    }

    .toast-close:hover {
      color: white;
    }

    .timezone-select-wrapper {
      position: relative;
    }

    .timezone-dropdown {
      position: absolute;
      top: 100%;
      left: 0;
      right: 0;
      max-height: 200px;
      overflow-y: auto;
      background: var(--color-bg, #fff);
      border: 1px solid var(--color-border, #ddd);
      border-radius: 0 0 8px 8px;
      z-index: 10;
    }

    .timezone-option {
      padding: 8px 12px;
      cursor: pointer;
      font-size: 0.9rem;
    }

    .timezone-option:hover,
    .timezone-option.selected {
      background: var(--color-primary-light, #f0e6e0);
    }

    .field-hint {
      display: block;
      margin-top: 4px;
      font-size: 0.8rem;
      color: var(--color-text-secondary, #666);
    }

    .field-warning {
      color: var(--color-warning, #e67e22);
    }

    .modal-overlay {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.4);
      display: flex;
      align-items: center;
      justify-content: center;
      z-index: 1000;
    }
    .modal-content {
      background: var(--color-surface, #fff);
      border-radius: var(--radius-lg, 12px);
      max-width: 420px;
      width: 90%;
      max-height: 90vh;
      overflow: auto;
      box-shadow: var(--shadow-xl, 0 20px 25px -5px rgba(0,0,0,0.1));
    }
    .modal-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: var(--space-4);
      border-bottom: 1px solid var(--color-border);
    }
    .modal-header h3 { margin: 0; font-size: 1.125rem; }
    .modal-body { padding: var(--space-4); }
    .modal-actions {
      display: flex;
      gap: var(--space-3);
      justify-content: flex-end;
      padding: var(--space-4);
      border-top: 1px solid var(--color-border);
    }
    .btn-icon {
      background: none;
      border: none;
      font-size: 1.5rem;
      cursor: pointer;
      color: var(--color-text-muted);
      padding: 0 var(--space-2);
      line-height: 1;
    }
    .provider-products-list {
      list-style: none;
      padding: 0;
      margin: 0;
    }
    .provider-products-list li {
      padding: var(--space-1) 0;
      font-size: 0.875rem;
    }

    .otp-secret-row {
      display: flex;
      align-items: center;
      gap: var(--space-3);
      flex-wrap: wrap;
    }
    .otp-secret {
      font-family: monospace;
      font-size: 0.875rem;
      padding: var(--space-2) var(--space-3);
      background: var(--color-bg);
      border-radius: var(--radius-sm);
      word-break: break-all;
    }
    .otp-enabled-msg {
      margin-bottom: var(--space-4);
      color: var(--color-text);
    }
    .otp-recovery-list {
      list-style: none;
      padding: 0;
      margin: 0.75rem 0 0;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(9rem, 1fr));
      gap: 0.5rem;
    }
    .otp-recovery-list code {
      display: block;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.9375rem;
      letter-spacing: 0.04em;
    }
    .activity-audit-filters {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      align-items: flex-end;
      margin: 0.75rem 0 1rem;
    }
    .activity-audit-filters .form-group {
      margin: 0;
      min-width: 8rem;
    }
    .activity-audit-table-wrap {
      overflow-x: auto;
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
    }
    .activity-audit-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.875rem;
    }
    .activity-audit-table th,
    .activity-audit-table td {
      padding: 0.5rem 0.75rem;
      text-align: left;
      border-bottom: 1px solid var(--color-border);
      vertical-align: top;
    }
    .activity-audit-table th {
      background: var(--color-bg);
      color: var(--color-text-muted);
      font-weight: 600;
    }
    .activity-audit-table tr:last-child td {
      border-bottom: none;
    }

    /* Security / OTP: separate explanatory copy from actions (GitHub #83) */
    [data-testid='settings-security-section'] .form-card > p.hint {
      margin-bottom: var(--space-4);
    }

    .oh-schedule-card {
      margin-top: var(--space-4);
      padding: var(--space-4);
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
    }
    .oh-schedule-card h4 {
      margin-top: var(--space-3);
      margin-bottom: var(--space-2);
      font-size: 1rem;
      font-weight: 600;
    }
    .oh-schedule-form {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      gap: var(--space-3);
      margin-bottom: var(--space-4);
    }
    .flex-grow {
      flex: 1;
      min-width: 140px;
    }
    .oh-schedule-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.875rem;
    }
    .oh-schedule-table th,
    .oh-schedule-table td {
      text-align: left;
      padding: var(--space-2) var(--space-3);
      border-bottom: 1px solid var(--color-border);
    }
    .btn-link.danger {
      color: var(--color-danger, #c62828);
      padding: 0;
      font-size: 0.875rem;
    }

    @keyframes settingsToastEnter {
      from {
        transform: translate(-50%, calc(-100% - 12px));
        opacity: 0;
      }
      to {
        transform: translate(-50%, 0);
        opacity: 1;
      }
    }
  `]
})
export class SettingsComponent implements OnInit, OnDestroy {
  private api = inject(ApiService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  private translate = inject(TranslateService);
  private sanitizer = inject(DomSanitizer);
  private permissions = inject(PermissionService);

  /** ISO 4217 codes for per-tenant prices (GitHub #41). */
  readonly tenantCurrencyCodes: string[] = [
    'EUR',
    'USD',
    'GBP',
    'JPY',
    'MXN',
    'CHF',
    'CAD',
    'AUD',
    'NZD',
    'CNY',
    'INR',
    'BRL',
    'PLN',
    'SEK',
    'NOK',
    'DKK',
    'KRW',
    'TWD',
  ];

  /** Includes current tenant code if it is not in the standard list (e.g. after API changes). */
  currencySelectOptions(): string[] {
    const code = this.settings()?.currency_code;
    const base = [...this.tenantCurrencyCodes];
    if (code && !base.includes(code)) {
      return [code, ...base];
    }
    return base;
  }

  /** Split UI for `reservation_prepayment_cents` (major + minor units per ISO 4217 / Intl). */
  prepaymentMajorUnits = 0;
  prepaymentMinorUnits = 0;

  getPrepaymentMinorDigits(): number {
    const raw = (this.formData.currency_code || 'EUR').trim().toUpperCase();
    if (!raw || raw.length !== 3) {
      return 2;
    }
    try {
      const opts = new Intl.NumberFormat(undefined, {
        style: 'currency',
        currency: raw,
      }).resolvedOptions();
      const n = opts.maximumFractionDigits ?? 2;
      return Math.min(6, Math.max(0, n));
    } catch {
      return 2;
    }
  }

  prepaymentMinorMax(): number {
    const d = this.getPrepaymentMinorDigits();
    if (d <= 0) {
      return 0;
    }
    return 10 ** d - 1;
  }

  getPrepaymentCurrencySymbol(): string {
    const raw = (this.formData.currency_code || 'EUR').trim().toUpperCase();
    const code = raw.length === 3 ? raw : 'EUR';
    try {
      const parts = new Intl.NumberFormat(undefined, {
        style: 'currency',
        currency: code,
      }).formatToParts(0);
      return parts.find((p) => p.type === 'currency')?.value || code;
    } catch {
      return code;
    }
  }

  getPrepaymentCurrencyLabel(): string {
    const raw = (this.formData.currency_code || 'EUR').trim().toUpperCase();
    const code = raw.length === 3 ? raw : 'EUR';
    const sym = this.getPrepaymentCurrencySymbol();
    return sym && sym !== code ? `${code} (${sym})` : code;
  }

  /**
   * ISO used for Payments fiscal prep visibility.
   * Primary: Country (ISO) on Business profile. Fallback: fiscal_country hint (docs/0072).
   * Currency alone is not used (EUR is multi-country; fiscal modes are ES vs DE per docs/0074).
   */
  private fiscalVisibilityCountryIso(): string {
    const primary = (this.formData.country_code || '').toString().trim().toUpperCase();
    if (primary.length === 2) {
      return primary;
    }
    const hint = (this.formData.fiscal_country || '').toString().trim().toUpperCase();
    return hint.length === 2 ? hint : '';
  }

  /** Spain VeriFactu prep (Settings → Payments). Still shown if fiscal_mode is already on. */
  showVeriFactuFiscalPrep(): boolean {
    if (this.formData.fiscal_mode === 'test' || this.formData.fiscal_mode === 'live') {
      return true;
    }
    return this.fiscalVisibilityCountryIso() === 'ES';
  }

  /** Germany TSE / KassenSichV prep. Still shown if tse_mode is already on. */
  showGermanyTsePrep(): boolean {
    if (this.formData.tse_mode === 'test' || this.formData.tse_mode === 'live') {
      return true;
    }
    return this.fiscalVisibilityCountryIso() === 'DE';
  }

  onTenantCurrencyCodeChange(): void {
    this.syncPrepaymentFieldsFromCents();
  }

  syncPrepaymentFieldsFromCents(): void {
    const rawTotal = this.formData.reservation_prepayment_cents;
    const total =
      rawTotal == null || rawTotal === 0 || Number.isNaN(Number(rawTotal))
        ? 0
        : Math.max(0, Math.floor(Number(rawTotal)));
    const d = this.getPrepaymentMinorDigits();
    const mod = 10 ** d;
    this.prepaymentMajorUnits = Math.floor(total / mod);
    this.prepaymentMinorUnits = d > 0 ? total % mod : 0;
  }

  applyPrepaymentPartsToCents(): void {
    const d = this.getPrepaymentMinorDigits();
    const mod = 10 ** d;
    let maj = Math.max(0, Math.floor(Number(this.prepaymentMajorUnits) || 0));
    let min = d === 0 ? 0 : Math.max(0, Math.floor(Number(this.prepaymentMinorUnits) || 0));
    if (d > 0 && min >= mod) {
      maj += Math.floor(min / mod);
      min = min % mod;
    }
    this.prepaymentMajorUnits = maj;
    this.prepaymentMinorUnits = min;
    this.formData.reservation_prepayment_cents = maj * mod + min;
  }

  settings = signal<TenantSettings | null>(null);
  taxes = signal<Tax[]>([]);
  taxError = signal('');
  newTaxName = '';
  newTaxRate = 10;
  newTaxValidFrom = new Date().toISOString().slice(0, 10);
  newTaxValidTo = '';
  activeSection = signal<SettingsSectionId>('general');

  /** Raw search box value (updates immediately). */
  settingsSearchInput = signal('');
  /** Debounced query used for filtering. */
  settingsSearchQuery = signal('');
  settingsSearchResults = signal<SettingsSearchHit[]>([]);
  private settingsSearchDebounce: ReturnType<typeof setTimeout> | undefined;
  private settingsFieldHighlightClear: ReturnType<typeof setTimeout> | undefined;

  onboardingChecklist = signal<OnboardingChecklist | null>(null);

  /** Roles that can have order:mark_paid and appear in Access rights (#471). */
  readonly unmarkPaidRoleOptions: string[] = ['owner', 'admin', 'waiter'];

  normalizeUnmarkPaidRoles(
    raw: string[] | null | undefined,
    managersOnlyFallback: boolean,
  ): string[] {
    const allowed = new Set(this.unmarkPaidRoleOptions);
    let roles = (raw || [])
      .map((r) => String(r || '').trim().toLowerCase())
      .filter((r) => allowed.has(r));
    if (!roles.length) {
      roles = managersOnlyFallback ? ['owner', 'admin'] : [...this.unmarkPaidRoleOptions];
    }
    if (!roles.includes('owner')) roles = ['owner', ...roles];
    return [...new Set(roles)];
  }

  isUnmarkPaidRoleEnabled(role: string): boolean {
    const roles = this.formData.unmark_paid_roles || [];
    return roles.map((r) => String(r).toLowerCase()).includes(role);
  }

  toggleUnmarkPaidRole(role: string, event: Event): void {
    if (role === 'owner') return;
    const checked = (event.target as HTMLInputElement | null)?.checked === true;
    const set = new Set(
      (this.formData.unmark_paid_roles || []).map((r) => String(r).toLowerCase()),
    );
    set.add('owner');
    if (checked) set.add(role);
    else set.delete(role);
    this.formData.unmark_paid_roles = this.normalizeUnmarkPaidRoles([...set], true);
  }

  /** Waiter floor recent history rows (#547): clamp 0-20; default 5. */
  clampWaiterFloorRecentOrdersLimit(raw: number | null | undefined): number {
    const n = typeof raw === 'number' && Number.isFinite(raw) ? Math.trunc(raw) : 5;
    return Math.max(0, Math.min(20, n));
  }

  readonly uiModuleRows: { key: TenantUiModuleKey; labelKey: string; descKey: string }[] = [
    { key: 'tables', labelKey: 'SETTINGS.UI_MODULE_TABLES', descKey: 'SETTINGS.UI_MODULE_TABLES_DESC' },
    {
      key: 'working_plan',
      labelKey: 'SETTINGS.UI_MODULE_WORKING_PLAN',
      descKey: 'SETTINGS.UI_MODULE_WORKING_PLAN_DESC',
    },
    { key: 'providers', labelKey: 'SETTINGS.UI_MODULE_PROVIDERS', descKey: 'SETTINGS.UI_MODULE_PROVIDERS_DESC' },
    {
      key: 'reservations',
      labelKey: 'SETTINGS.UI_MODULE_RESERVATIONS',
      descKey: 'SETTINGS.UI_MODULE_RESERVATIONS_DESC',
    },
    {
      key: 'kitchen_bar',
      labelKey: 'SETTINGS.UI_MODULE_KITCHEN_BAR',
      descKey: 'SETTINGS.UI_MODULE_KITCHEN_BAR_DESC',
    },
    { key: 'inventory', labelKey: 'SETTINGS.UI_MODULE_INVENTORY', descKey: 'SETTINGS.UI_MODULE_INVENTORY_DESC' },
    {
      key: 'contracts',
      labelKey: 'SETTINGS.UI_MODULE_CONTRACTS',
      descKey: 'SETTINGS.UI_MODULE_CONTRACTS_DESC',
    },
    { key: 'users', labelKey: 'SETTINGS.UI_MODULE_USERS', descKey: 'SETTINGS.UI_MODULE_USERS_DESC' },
  ];
  loading = signal<boolean>(false);
  saving = signal<boolean>(false);
  smtpTestSending = signal<boolean>(false);
  reservationConfirmationTestSending = signal<boolean>(false);
  customDomainVerifying = signal(false);
  customDomainVerifyError = signal<string | null>(null);
  error = signal<string | null>(null);
  success = signal<string | null>(null);
  /** Auto-hide save success toast; manual dismiss still works. */
  private static readonly SETTINGS_SUCCESS_TOAST_MS = 4_000;
  private successDismissTimer?: ReturnType<typeof setTimeout>;
  private errorDismissTimer?: ReturnType<typeof setTimeout>;
  logoPreview = signal<string | null>(null);
  logoFile: File | null = null;
  headerBackgroundPreview = signal<string | null>(null);
  headerBackgroundFile: File | null = null;

  /** Google Review auto-hint signals (GitHub #176) */
  publicGoogleReviewAutoHint = signal(false);
  publicGoogleReviewHint = signal<string>('');
  publicGoogleReviewUrlHint = signal<string>('');
  publicGoogleReviewUrlEmpty = signal(true);

  providers = signal<Provider[]>([]);
  providersLoading = signal(false);
  providersError = signal('');
  providerProductsMap = signal<Record<number, ProviderProduct[]>>({});
  providerProductsExpanded = signal<Set<number>>(new Set());
  showAddProviderModal = signal(false);
  showEditProviderModal = signal(false);
  editingProvider = signal<Provider | null>(null);
  editProviderName = '';
  editProviderUrl = '';
  editProviderPhone = '';
  editProviderEmail = '';
  editProviderActive = true;
  editProviderError = signal('');
  showAddProductModal = signal(false);
  selectedProviderForProduct = signal<Provider | null>(null);
  newProviderName = '';
  newProviderPhone = '';
  newProviderEmail = '';
  providerError = signal('');
  newProductName = '';
  newProductPrice: number | null = null;
  newProductCategory = '';
  newProductOnSale = true;
  providerProductError = signal('');

  otpStatus = signal<{
    otp_enabled: boolean;
    recovery_codes_remaining: number;
    require_staff_otp?: boolean;
    otp_enrollment_required?: boolean;
    can_disable_otp?: boolean;
  } | null>(null);
  otpStatusLoading = signal(false);
  requireStaffOtpSaving = signal(false);
  otpSetupResult = signal<{ secret: string; provisioning_uri: string } | null>(null);
  otpConfirmCode = '';
  otpError = signal<string | null>(null);
  otpConfirming = signal(false);
  /** Account password for disable (replaces OTP code re-entry while logged in; #401). */
  otpDisablePassword = '';
  otpDisabling = signal(false);
  otpSettingUp = signal(false);
  /** One-time plaintext recovery codes after enable/regenerate (#400). */
  otpRecoveryCodes = signal<string[] | null>(null);
  otpRecoverySavedConfirm = false;
  otpRecoveryCopied = signal(false);
  private otpRecoveryCopiedClearTimer: ReturnType<typeof setTimeout> | null = null;
  otpRegenPassword = '';
  otpRegenerating = signal(false);
  /** Brief “Copied” feedback after a successful TOTP secret copy (#377). */
  otpSecretCopied = signal(false);
  private otpSecretCopiedClearTimer: ReturnType<typeof setTimeout> | null = null;

  /** Owner/admin security & login activity (#543). */
  activityEvents = signal<TenantActivityEvent[]>([]);
  activityEventsLoading = signal(false);
  activityEventsError = signal<string | null>(null);
  activityFilterCategory = signal('');
  activityFromDate = signal('');
  activityToDate = signal('');

  clockQrBusy = signal(false);
  clockQrDownloadBusy = signal(false);
  clockQrTokenLoading = signal(false);
  /** Plain token: from regenerate response or loaded via GET /tenant/settings/clock-qr/token when encrypted backup exists. */
  clockQrLastToken = signal<string | null>(null);

  purgeConfirmTenantName = '';
  dataExporting = signal(false);
  purging = signal(false);
  purgeError = signal<string | null>(null);

  openingHoursScheduleBaselines = signal<OpeningHoursBaselineRow[]>([]);
  openingHoursScheduleOverrides = signal<OpeningHoursOverrideRow[]>([]);
  loadingOpeningHoursSchedule = signal(false);

  baselineScheduleEffectiveDate = '';
  baselineScheduleNote = '';

  overrideDateFrom = '';
  overrideDateTo = '';
  overrideClosedOnly = false;
  overrideScheduleNote = '';

  daysOfWeek = [
    { key: 'monday', label: 'SETTINGS.DAY_MONDAY' },
    { key: 'tuesday', label: 'SETTINGS.DAY_TUESDAY' },
    { key: 'wednesday', label: 'SETTINGS.DAY_WEDNESDAY' },
    { key: 'thursday', label: 'SETTINGS.DAY_THURSDAY' },
    { key: 'friday', label: 'SETTINGS.DAY_FRIDAY' },
    { key: 'saturday', label: 'SETTINGS.DAY_SATURDAY' },
    { key: 'sunday', label: 'SETTINGS.DAY_SUNDAY' }
  ];

  /** Time options for opening hours: 00:00, 00:15, 00:30, 00:45, ... 23:45 (European 24h). */
  timeOptions: string[] = (() => {
    const opts: string[] = [];
    for (let h = 0; h < 24; h++) {
      for (const m of [0, 15, 30, 45]) {
        opts.push(`${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`);
      }
    }
    return opts;
  })();

  copyFromDayKey = 'monday';

  /** Role keys for personnel-per-shift (stored in opening_hours JSON per day). */
  readonly staffRoleKeys: { key: string; labelKey: string }[] = [
    { key: 'bar', labelKey: 'SETTINGS.STAFF_BAR' },
    { key: 'waiter', labelKey: 'SETTINGS.STAFF_WAITER' },
    { key: 'kitchen', labelKey: 'SETTINGS.STAFF_KITCHEN' },
    { key: 'receptionist', labelKey: 'SETTINGS.STAFF_RECEPTIONIST' },
  ];

  /** Four inputs → saved as unique non-zero percentages (max 4); all zero = tips disabled in POS */
  tipPresetEdit: number[] = [5, 10, 15, 20];

  openingHours: Record<string, {
    open: string;
    close: string;
    closed: boolean;
    hasBreak?: boolean;
    morningOpen?: string;
    morningClose?: string;
    eveningOpen?: string;
    eveningClose?: string;
    /** Custom booking label when the day has no break (or combined “all”). */
    serviceLabel?: string;
    /** Custom booking label for the first window (API: lunch). */
    morningLabel?: string;
    /** Custom booking label for the second window (API: dinner). */
    eveningLabel?: string;
    bar?: number;
    waiter?: number;
    kitchen?: number;
    receptionist?: number;
  }> = {};

  formData: Partial<TenantSettings> = {
    name: '',
    business_type: null,
    description: null,
    phone: null,
    whatsapp: null,
    email: null,
    address: null,
    city: null,
    public_slug: null,
    custom_domain: null,
    public_layout_template: 'menu_first' as 'menu_first' | 'storefront',
    storefront_nav_about: true,
    storefront_nav_book: true,
    storefront_nav_waitlist: true,
    website: null,
    tax_id: null,
    cif: null,
    ccc: null,
    default_tax_id: null,
    price_display_mode: 'inclusive' as 'inclusive' | 'exclusive',
    staff_home_mode: 'dashboard' as 'dashboard' | 'tables_canvas' | 'waiter_floor',
    waiter_floor_recent_orders_limit: 5,
    billing_customer_import_match: 'email_then_tax_id' as 'email_then_tax_id' | 'tax_id_then_email',
    opening_hours: null,
    currency_code: 'EUR',
    stripe_secret_key: null,
    stripe_publishable_key: null,
    stripe_webhook_secret: null,
    stripe_crypto_enabled: false,
    revolut_merchant_secret: null,
    revolut_webhook_secret: null,
    cash_only_payments_ack: false,
    immediate_payment_required: false,
    strict_must_pay_to_close: false,
    strict_must_pay_dine_in: true,
    strict_must_pay_takeaway: true,
    strict_must_pay_delivery: false,
    strict_must_pay_allow_override: true,
    unmark_paid_managers_only: true,
    unmark_paid_roles: ['owner', 'admin'] as string[],
    delete_paid_orders_owner_only: true,
    timezone: null,
    country_code: null,
    smtp_host: null,
    smtp_port: null,
    smtp_use_tls: true,
    smtp_user: null,
    smtp_password: null,
    whatsapp_content_sid: null,
    whatsapp_twilio_account_sid: null,
    whatsapp_twilio_from: null,
    whatsapp_twilio_auth_token: null,
    email_from: null,
    email_from_name: null,
    reservation_confirmation_email_subject: null,
    reservation_confirmation_email_body: null,
    public_background_color: null,
    public_primary_color: null,
    reservation_prepayment_cents: null,
    reservation_prepayment_text: null,
    reservation_cancellation_policy: null,
    reservation_arrival_tolerance_minutes: null,
    reservation_average_table_turn_minutes: null,
    reservation_slot_minutes: null,
    reservation_max_guests_per_slot: null,
    reservation_walk_in_tables_reserved: 0,
    reservation_dress_code: null,
    reservation_reminder_24h_enabled: false,
    reservation_reminder_2h_enabled: false,
    reservation_agent_enabled: false,
    reservation_agent_chat_enabled: true,
    reservation_agent_voice_enabled: true,
    reservation_agent_platform_configured: false,
    reservation_agent_platform_allowlisted: true,
    fiscal_live_unlock: false,
    fiscal_middleware_credentials_ready: false,
    fiscal_live_platform_ready: false,
    tse_live_unlock: false,
    tse_provider_credentials_ready: false,
    tse_live_platform_ready: false,
    post_visit_thank_you_email_enabled: false,
    daily_owner_digest_enabled: false,
    daily_owner_digest_send_time: '07:00',
    daily_owner_digest_include_unpaid: true,
    daily_owner_digest_include_low_stock: true,
    daily_owner_digest_extra_emails: null as string | null,
    guest_birthday_capture_enabled: true,
    guest_birthday_marketing_enabled: false,
    guest_birthday_consent_text: null,
    sms_marketing_enabled: false,
    sms_win_back_enabled: false,
    sms_win_back_days: 60,
    sms_consent_text: null as string | null,
    sms_twilio_from: null as string | null,
    careers_enabled: false,
    careers_why_text: null as string | null,
    careers_retention_days: 180,
    delivery_fee_cents: 0,
    delivery_radius_meters: null,
    delivery_postal_codes: null,
    delivery_auto_assign_enabled: false,
    latitude: null,
    longitude: null,
    location_radius_meters: 100,
    location_check_enabled: false,
    public_google_review_url: null,
    public_google_maps_url: null,
    public_openstreetmap_url: null,
    public_terms_of_service_url: null,
    public_privacy_policy_url: null,
    tip_tax_rate_percent: 0,
    tip_entry_mode: 'preset' as 'preset' | 'overpayment',
    ui_modules: { ...DEFAULT_TENANT_UI_MODULES },
    clock_qr_location_verify: false,
    fiscal_mode: 'off' as 'off' | 'test' | 'live',
    fiscal_invoice_series: 'VF',
    fiscal_aeat_api_secret: null as string | null,
    fiscal_country: null as string | null,
    tse_mode: 'off' as 'off' | 'test' | 'live',
    tse_client_id: null as string | null,
    tse_api_secret: null as string | null,
  };

  allTimezones: string[] = [];
  filteredTimezones: string[] = [];
  timezoneSearch = '';
  timezoneDropdownOpen = false;

  ngOnInit() {
    try {
      this.allTimezones = (Intl as any).supportedValuesOf('timeZone');
    } catch {
      this.allTimezones = [];
    }
    this.filteredTimezones = this.allTimezones;
    // Prefer `#hash` (#365); fall back to legacy `?section=` (#395).
    const initial =
      this.resolveSectionId(this.route.snapshot.fragment) ??
      this.resolveSectionId(this.route.snapshot.queryParams['section']);
    if (initial) {
      this.selectSection(initial, true);
      this.scrollActiveSectionIntoView();
    }
    this.route.fragment.subscribe((fragment) => {
      const resolved = this.resolveSectionId(fragment);
      if (resolved) {
        this.applySectionFromUrl(fragment, true);
        return;
      }
      // Unknown non-empty hash: ignore safely → default section (#365).
      if (fragment && fragment.trim() && this.activeSection() !== 'general') {
        this.selectSection('general', false);
      }
    });
    this.route.queryParams.subscribe((params) => {
      // Only apply query when there is no known hash (hash wins).
      if (this.resolveSectionId(this.route.snapshot.fragment)) {
        return;
      }
      this.applySectionFromUrl(params['section'], false);
    });
    this.loadSettings();
    this.loadOnboardingChecklist();
  }

  /** Open a settings section; sync `?section=` and `#hash` for deep links / refresh. */
  selectSection(section: SettingsSectionId, updateUrl = true): void {
    this.activeSection.set(section);
    if (section === 'taxes') {
      this.loadTaxesAll();
    } else if (section === 'providers') {
      this.loadProviders();
    } else if (section === 'security') {
      this.loadOtpStatus();
      this.ensureActivityDateDefaults();
      this.loadActivityEvents();
    } else if (section === 'setup') {
      this.loadOnboardingChecklist();
    }
    if (updateUrl) {
      const hash = SETTINGS_SECTION_HASH[section];
      const currentQ = this.route.snapshot.queryParams['section'];
      const currentF = this.route.snapshot.fragment;
      if (currentQ !== section || currentF !== hash) {
        this.router.navigate([], {
          relativeTo: this.route,
          queryParams: { section },
          queryParamsHandling: 'merge',
          fragment: hash,
          replaceUrl: true,
        });
      }
    }
  }

  private resolveSectionId(raw: string | null | undefined): SettingsSectionId | null {
    if (!raw || typeof raw !== 'string') {
      return null;
    }
    const key = raw.trim().toLowerCase().replace(/^#/, '');
    if (!key) {
      return null;
    }
    return (
      SETTINGS_SECTION_ALIASES[key] ??
      ((SETTINGS_SECTION_IDS as readonly string[]).includes(key) ? (key as SettingsSectionId) : null)
    );
  }

  settingsSearchActive(): boolean {
    return this.settingsSearchQuery().trim().length > 0;
  }

  onSettingsSearchInput(value: string): void {
    this.settingsSearchInput.set(value ?? '');
    if (this.settingsSearchDebounce !== undefined) {
      clearTimeout(this.settingsSearchDebounce);
    }
    this.settingsSearchDebounce = setTimeout(() => {
      this.settingsSearchDebounce = undefined;
      this.applySettingsSearchQuery(this.settingsSearchInput());
    }, 180);
  }

  onSettingsSearchKeydown(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      event.preventDefault();
      this.clearSettingsSearch();
      return;
    }
    if (event.key === 'Enter') {
      const hits = this.settingsSearchResults();
      if (!this.settingsSearchActive() || hits.length === 0) {
        return;
      }
      event.preventDefault();
      this.selectSearchHit(hits[0]);
    }
  }

  clearSettingsSearch(): void {
    if (this.settingsSearchDebounce !== undefined) {
      clearTimeout(this.settingsSearchDebounce);
      this.settingsSearchDebounce = undefined;
    }
    this.settingsSearchInput.set('');
    this.settingsSearchQuery.set('');
    this.settingsSearchResults.set([]);
  }

  selectSearchHit(hit: SettingsSearchHit): void {
    this.selectSection(hit.sectionId, true);
    this.clearSettingsSearch();
    if (hit.fieldSelector) {
      this.scrollToSettingsField(hit.fieldSelector);
    }
  }

  private applySettingsSearchQuery(raw: string): void {
    const q = (raw || '').trim();
    this.settingsSearchQuery.set(q);
    if (!q) {
      this.settingsSearchResults.set([]);
      return;
    }
    const hits = searchSettingsRegistry(q, {
      isVisible: (entry) => this.isSettingsSearchEntryVisible(entry),
      resolveTitle: (titleKey) => this.translate.instant(titleKey) || titleKey,
    });
    this.settingsSearchResults.set(hits);
  }

  private isSettingsSearchEntryVisible(entry: SettingsSearchRegistryEntry): boolean {
    switch (entry.visibility) {
      case 'kitchen_bar_module':
        return this.settingsModuleTabVisible('kitchen_bar');
      case 'providers_module':
        return this.settingsModuleTabVisible('providers');
      case 'contract_templates':
        return this.contractTemplatesTabVisible();
      case 'owner_or_admin':
        return this.isTenantOwnerOrAdmin();
      case 'owner_only':
        return this.isTenantOwner();
      default:
        return true;
    }
  }

  private scrollToSettingsField(selector: string): void {
    queueMicrotask(() => {
      setTimeout(() => {
        const el = document.querySelector<HTMLElement>(selector);
        if (!el) return;
        el.scrollIntoView({ block: 'center', behavior: 'smooth' });
        el.classList.add('settings-field-highlight');
        if (this.settingsFieldHighlightClear !== undefined) {
          clearTimeout(this.settingsFieldHighlightClear);
        }
        this.settingsFieldHighlightClear = setTimeout(() => {
          el.classList.remove('settings-field-highlight');
          this.settingsFieldHighlightClear = undefined;
        }, 2200);
      }, 80);
    });
  }

  private applySectionFromUrl(raw: string | null | undefined, scroll: boolean): void {
    const resolved = this.resolveSectionId(raw);
    if (!resolved) {
      return;
    }
    const changed = this.activeSection() !== resolved;
    if (changed) {
      this.selectSection(resolved, false);
    }
    if (scroll && changed) {
      this.scrollActiveSectionIntoView();
    }
  }

  private scrollActiveSectionIntoView(): void {
    queueMicrotask(() => {
      const el =
        document.querySelector<HTMLElement>('.content .section') ??
        document.querySelector<HTMLElement>('.content');
      el?.scrollIntoView({ block: 'start', behavior: 'smooth' });
    });
  }

  settingsModuleTabVisible(key: TenantUiModuleKey): boolean {
    const s = this.settings();
    if (!s?.ui_modules) return true;
    return s.ui_modules[key] !== false;
  }

  contractTemplatesTabVisible(): boolean {
    const u = this.api.getCurrentUser();
    if (!u) return false;
    return this.permissions.hasPermission(u, 'staff_contract:manage');
  }

  /**
   * Placeholder for From name: show Business Name when set.
   * Empty saved value stays empty; send path falls back to Business Name.
   */
  emailFromNamePlaceholder(): string {
    const business = (this.formData.name || '').trim();
    if (business) {
      return business;
    }
    return this.translate.instant('SETTINGS.EMAIL_FROM_PLACEHOLDER');
  }

  /** Optional one-click fill for public page background (RAL5002 Azul). */
  readonly publicBackgroundRal5002 = '#1E22AA';

  /** Colour input only accepts #RRGGBB; keep last valid value while the hex field is mid-edit. */
  private publicBackgroundColorPickerFallback = '#f5f5f5';

  private normalizeHex6(value: string | null | undefined): string | null {
    const raw = (value || '').trim();
    if (!raw) return null;
    const body = raw.startsWith('#') ? raw.slice(1) : raw;
    if (!/^[0-9A-Fa-f]{6}$/.test(body)) return null;
    return `#${body.toUpperCase()}`;
  }

  publicBackgroundColorPickerValue(): string {
    return this.normalizeHex6(this.formData.public_background_color) ?? this.publicBackgroundColorPickerFallback;
  }

  onPublicBackgroundColorPicked(value: string): void {
    this.formData.public_background_color = value;
    this.publicBackgroundColorPickerFallback = value;
  }

  onPublicBackgroundHexModelChange(value: string | null): void {
    const normalized = this.normalizeHex6(value);
    if (normalized) {
      this.publicBackgroundColorPickerFallback = normalized;
    }
  }

  normalizePublicBackgroundHex(): void {
    const normalized = this.normalizeHex6(this.formData.public_background_color);
    if (normalized) {
      this.formData.public_background_color = normalized;
      this.publicBackgroundColorPickerFallback = normalized;
    }
  }

  applyPublicBackgroundRal5002Preset(): void {
    this.formData.public_background_color = this.publicBackgroundRal5002;
    this.publicBackgroundColorPickerFallback = this.publicBackgroundRal5002;
  }

  loadSettings() {
    this.loading.set(true);
    this.api.getTenantSettings().subscribe({
      next: (settings) => {
        this.settings.set(settings);
        this.formData = {
          name: settings.name || '',
          business_type: settings.business_type || null,
          description: settings.description || null,
          phone: settings.phone || null,
          whatsapp: settings.whatsapp || null,
          email: settings.email || null,
          address: settings.address || null,
          city: settings.city || null,
          public_slug: settings.public_slug || null,
          custom_domain: settings.custom_domain || null,
          public_layout_template:
            settings.public_layout_template === 'storefront' ? 'storefront' : 'menu_first',
          storefront_nav_about: settings.storefront_nav_about !== false,
          storefront_nav_book: settings.storefront_nav_book !== false,
          storefront_nav_waitlist: settings.storefront_nav_waitlist !== false,
          website: settings.website || null,
          tax_id: settings.tax_id || null,
          cif: settings.cif || null,
          ccc: settings.ccc || null,
          default_tax_id: settings.default_tax_id ?? null,
          price_display_mode:
            settings.price_display_mode === 'exclusive' ? 'exclusive' : 'inclusive',
          billing_customer_import_match:
            settings.billing_customer_import_match === 'tax_id_then_email'
              ? 'tax_id_then_email'
              : 'email_then_tax_id',
          opening_hours: settings.opening_hours || null,
          currency_code: settings.currency_code || 'EUR',
          stripe_secret_key: null,
          stripe_publishable_key: settings.stripe_publishable_key || null,
          stripe_webhook_secret: null,
          stripe_crypto_enabled: !!settings.stripe_crypto_enabled,
          revolut_merchant_secret: null,
          revolut_webhook_secret: null,
          cash_only_payments_ack: !!settings.cash_only_payments_ack,
          immediate_payment_required: settings.immediate_payment_required || false,
          strict_must_pay_to_close: settings.strict_must_pay_to_close || false,
          strict_must_pay_dine_in: settings.strict_must_pay_dine_in ?? true,
          strict_must_pay_takeaway: settings.strict_must_pay_takeaway ?? true,
          strict_must_pay_delivery: settings.strict_must_pay_delivery || false,
          strict_must_pay_allow_override: settings.strict_must_pay_allow_override ?? true,
          unmark_paid_managers_only: settings.unmark_paid_managers_only ?? true,
          unmark_paid_roles: this.normalizeUnmarkPaidRoles(
            settings.unmark_paid_roles,
            settings.unmark_paid_managers_only ?? true,
          ),
          delete_paid_orders_owner_only: settings.delete_paid_orders_owner_only ?? true,
          timezone: settings.timezone || null,
          country_code: settings.country_code ?? null,
          smtp_host: settings.smtp_host ?? null,
          smtp_port: settings.smtp_port ?? null,
          smtp_use_tls: settings.smtp_use_tls ?? true,
          smtp_user: settings.smtp_user ?? null,
          smtp_password: null,
          whatsapp_content_sid: settings.whatsapp_content_sid ?? null,
          whatsapp_twilio_account_sid: settings.whatsapp_twilio_account_sid ?? null,
          whatsapp_twilio_from: settings.whatsapp_twilio_from ?? null,
          whatsapp_twilio_auth_token: null,
          email_from: settings.email_from ?? null,
          email_from_name: settings.email_from_name ?? null,
          reservation_confirmation_email_subject: settings.reservation_confirmation_email_subject ?? null,
          reservation_confirmation_email_body: settings.reservation_confirmation_email_body ?? null,
          public_background_color: settings.public_background_color ?? null,
          public_primary_color: settings.public_primary_color ?? null,
          reservation_prepayment_cents: settings.reservation_prepayment_cents ?? null,
          reservation_prepayment_text: settings.reservation_prepayment_text ?? null,
          reservation_cancellation_policy: settings.reservation_cancellation_policy ?? null,
          reservation_arrival_tolerance_minutes: settings.reservation_arrival_tolerance_minutes ?? null,
          reservation_average_table_turn_minutes: settings.reservation_average_table_turn_minutes ?? null,
          reservation_slot_minutes: settings.reservation_slot_minutes ?? null,
          reservation_max_guests_per_slot: settings.reservation_max_guests_per_slot ?? null,
          reservation_walk_in_tables_reserved: settings.reservation_walk_in_tables_reserved ?? 0,
          reservation_dress_code: settings.reservation_dress_code ?? null,
          reservation_reminder_24h_enabled: settings.reservation_reminder_24h_enabled ?? false,
          reservation_reminder_2h_enabled: settings.reservation_reminder_2h_enabled ?? false,
          reservation_agent_enabled: settings.reservation_agent_enabled ?? false,
          reservation_agent_chat_enabled: settings.reservation_agent_chat_enabled ?? true,
          reservation_agent_voice_enabled: settings.reservation_agent_voice_enabled ?? true,
          reservation_agent_platform_configured: settings.reservation_agent_platform_configured ?? false,
          reservation_agent_platform_allowlisted: settings.reservation_agent_platform_allowlisted ?? true,
          post_visit_thank_you_email_enabled: settings.post_visit_thank_you_email_enabled ?? false,
          daily_owner_digest_enabled: settings.daily_owner_digest_enabled ?? false,
          daily_owner_digest_send_time: settings.daily_owner_digest_send_time || '07:00',
          daily_owner_digest_include_unpaid: settings.daily_owner_digest_include_unpaid ?? true,
          daily_owner_digest_include_low_stock: settings.daily_owner_digest_include_low_stock ?? true,
          daily_owner_digest_extra_emails: settings.daily_owner_digest_extra_emails ?? null,
          guest_birthday_capture_enabled: settings.guest_birthday_capture_enabled ?? true,
          guest_birthday_marketing_enabled: settings.guest_birthday_marketing_enabled ?? false,
          guest_birthday_consent_text: settings.guest_birthday_consent_text ?? null,
          sms_marketing_enabled: settings.sms_marketing_enabled ?? false,
          sms_win_back_enabled: settings.sms_win_back_enabled ?? false,
          sms_win_back_days: settings.sms_win_back_days ?? 60,
          sms_consent_text: settings.sms_consent_text ?? null,
          sms_twilio_from: settings.sms_twilio_from ?? null,
          careers_enabled: settings.careers_enabled ?? false,
          careers_why_text: settings.careers_why_text ?? null,
          careers_retention_days: settings.careers_retention_days ?? 180,
          delivery_fee_cents: settings.delivery_fee_cents ?? 0,
          delivery_radius_meters: settings.delivery_radius_meters ?? null,
          delivery_postal_codes: this.formatDeliveryPostalCodesForForm(settings.delivery_postal_codes),
          delivery_auto_assign_enabled: !!settings.delivery_auto_assign_enabled,
          latitude: settings.latitude ?? null,
          longitude: settings.longitude ?? null,
          location_radius_meters: settings.location_radius_meters ?? 100,
          location_check_enabled: settings.location_check_enabled ?? false,
          public_google_review_url: settings.public_google_review_url ?? null,
          public_google_maps_url: settings.public_google_maps_url ?? null,
          public_openstreetmap_url: settings.public_openstreetmap_url ?? null,
          public_terms_of_service_url: settings.public_terms_of_service_url ?? null,
          public_privacy_policy_url: settings.public_privacy_policy_url ?? null,
          tip_tax_rate_percent: settings.tip_tax_rate_percent ?? 0,
          tip_entry_mode:
            settings.tip_entry_mode === 'overpayment' ? 'overpayment' : 'preset',
          ui_modules: {
            ...DEFAULT_TENANT_UI_MODULES,
            ...(settings.ui_modules || {}),
          },
          staff_home_mode:
            settings.staff_home_mode === 'waiter_floor'
              ? 'waiter_floor'
              : settings.staff_home_mode === 'tables_canvas'
                ? 'tables_canvas'
                : 'dashboard',
          waiter_floor_recent_orders_limit: this.clampWaiterFloorRecentOrdersLimit(
            settings.waiter_floor_recent_orders_limit,
          ),
          clock_qr_active: settings.clock_qr_active ?? false,
          clock_qr_location_verify: settings.clock_qr_location_verify ?? false,
          fiscal_mode:
            settings.fiscal_mode === 'test' || settings.fiscal_mode === 'live'
              ? settings.fiscal_mode
              : 'off',
          fiscal_invoice_series: settings.fiscal_invoice_series?.trim() || 'VF',
          fiscal_aeat_api_secret: null,
          fiscal_country: settings.fiscal_country?.trim()?.toUpperCase() || null,
          fiscal_live_unlock: settings.fiscal_live_unlock ?? false,
          fiscal_middleware_credentials_ready: settings.fiscal_middleware_credentials_ready ?? false,
          fiscal_live_platform_ready: settings.fiscal_live_platform_ready ?? false,
          tse_mode:
            settings.tse_mode === 'test' || settings.tse_mode === 'live' ? settings.tse_mode : 'off',
          tse_client_id: settings.tse_client_id?.trim() || null,
          tse_api_secret: null,
          tse_live_unlock: settings.tse_live_unlock ?? false,
          tse_provider_credentials_ready: settings.tse_provider_credentials_ready ?? false,
          tse_live_platform_ready: settings.tse_live_platform_ready ?? false,
        };
        this.publicBackgroundColorPickerFallback =
          this.normalizeHex6(settings.public_background_color) ?? '#f5f5f5';
        this.clockQrLastToken.set(null);
        this.clockQrTokenLoading.set(false);
        if (settings.clock_qr_active && settings.clock_qr_downloadable) {
          this.loadPersistedClockQrToken();
        }
        const tip = settings.tip_preset_percents;
        if (Array.isArray(tip) && tip.length > 0) {
          this.tipPresetEdit = [...tip.map((x) => Math.min(100, Math.max(0, Math.floor(Number(x) || 0))))];
          while (this.tipPresetEdit.length < 4) {
            this.tipPresetEdit.push(0);
          }
          this.tipPresetEdit = this.tipPresetEdit.slice(0, 4);
        } else if (Array.isArray(tip) && tip.length === 0) {
          this.tipPresetEdit = [0, 0, 0, 0];
        } else {
          this.tipPresetEdit = [5, 10, 15, 20];
        }
        this.timezoneSearch = settings.timezone || '';
        this.parseOpeningHours(settings.opening_hours);
        this.loadOpeningHoursSchedule();
        this.syncPrepaymentFieldsFromCents();
        this.loadTaxes();
        this.autoGenerateReviewUrlFromPlaceId();
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set('Failed to load settings. Please try again.');
        this.loading.set(false);
        console.error('Error loading settings:', err);
      }
    });
  }

  loadTaxes() {
    // Load all taxes (not only "valid today") so the dropdown never ends up empty
    // because of validity-period edge cases (timezones, future valid_from).
    this.api.getTaxes(false).subscribe({
      next: (list) => this.taxes.set(list),
      error: () => this.taxes.set([]),
    });
  }

  /** Show postal codes as one-per-line in settings textarea. */
  private formatDeliveryPostalCodesForForm(raw: string | null | undefined): string | null {
    if (!raw || !String(raw).trim()) return null;
    try {
      const parsed = JSON.parse(String(raw));
      if (Array.isArray(parsed)) {
        return parsed.map((x) => String(x).trim()).filter(Boolean).join('\n');
      }
    } catch {
      /* plain text */
    }
    return String(raw);
  }

  loadOpeningHoursSchedule(): void {
    this.loadingOpeningHoursSchedule.set(true);
    this.api.getOpeningHoursSchedule().subscribe({
      next: (res) => {
        this.openingHoursScheduleBaselines.set(res.baselines || []);
        this.openingHoursScheduleOverrides.set(res.overrides || []);
        this.loadingOpeningHoursSchedule.set(false);
      },
      error: () => {
        this.openingHoursScheduleBaselines.set([]);
        this.openingHoursScheduleOverrides.set([]);
        this.loadingOpeningHoursSchedule.set(false);
      },
    });
  }

  /** Snapshot of the weekly grid as stored JSON (same shape as tenant.opening_hours). */
  private weeklyOpeningHoursJsonFromGrid(): string {
    this.serializeOpeningHours();
    const s = this.formData.opening_hours;
    return (s && String(s).trim()) ? String(s).trim() : '{}';
  }

  addBaselineSchedule(): void {
    const eff = (this.baselineScheduleEffectiveDate || '').trim();
    if (!eff) {
      this.error.set(this.translate.instant('SETTINGS.OPENING_HOURS_EFFECTIVE_FROM_REQUIRED'));
      return;
    }
    const oh = this.weeklyOpeningHoursJsonFromGrid();
    this.saving.set(true);
    this.error.set(null);
    this.api
      .createOpeningHoursBaseline({
        effective_from: eff,
        opening_hours: oh,
        note: this.baselineScheduleNote.trim() || null,
      })
      .subscribe({
        next: () => {
          this.baselineScheduleEffectiveDate = '';
          this.baselineScheduleNote = '';
          this.loadOpeningHoursSchedule();
          this.saving.set(false);
        },
        error: (err) => {
          this.saving.set(false);
          const d = err?.error?.detail;
          this.error.set(typeof d === 'string' ? d : this.translate.instant('COMMON.ERROR'));
        },
      });
  }

  deleteBaselineSchedule(id: number): void {
    if (!confirm(this.translate.instant('SETTINGS.OPENING_HOURS_CONFIRM_DELETE'))) return;
    this.api.deleteOpeningHoursBaseline(id).subscribe({
      next: () => this.loadOpeningHoursSchedule(),
      error: () => {},
    });
  }

  addOverrideSchedule(): void {
    const df = (this.overrideDateFrom || '').trim();
    const dt = (this.overrideDateTo || '').trim();
    if (!df || !dt) {
      this.error.set(this.translate.instant('SETTINGS.OPENING_HOURS_DATES_REQUIRED'));
      return;
    }
    const closed = this.overrideClosedOnly;
    const oh = closed ? null : this.weeklyOpeningHoursJsonFromGrid();
    this.saving.set(true);
    this.error.set(null);
    this.api
      .createOpeningHoursOverride({
        date_from: df,
        date_to: dt,
        closed,
        opening_hours: oh,
        note: this.overrideScheduleNote.trim() || null,
      })
      .subscribe({
        next: () => {
          this.overrideDateFrom = '';
          this.overrideDateTo = '';
          this.overrideScheduleNote = '';
          this.overrideClosedOnly = false;
          this.loadOpeningHoursSchedule();
          this.saving.set(false);
        },
        error: (err) => {
          this.saving.set(false);
          const d = err?.error?.detail;
          this.error.set(typeof d === 'string' ? d : this.translate.instant('COMMON.ERROR'));
        },
      });
  }

  deleteOverrideSchedule(id: number): void {
    if (!confirm(this.translate.instant('SETTINGS.OPENING_HOURS_CONFIRM_DELETE'))) return;
    this.api.deleteOpeningHoursOverride(id).subscribe({
      next: () => this.loadOpeningHoursSchedule(),
      error: () => {},
    });
  }

  loadTaxesAll() {
    this.api.getTaxes(false).subscribe({
      next: (list) => this.taxes.set(list),
      error: () => this.taxes.set([]),
    });
  }

  addTax() {
    this.taxError.set('');
    const validFrom = this.newTaxValidFrom || new Date().toISOString().slice(0, 10);
    const validTo = this.newTaxValidTo?.trim() || null;
    this.api.createTax({
      name: this.newTaxName.trim(),
      rate_percent: this.newTaxRate,
      valid_from: validFrom,
      valid_to: validTo ?? undefined,
    }).subscribe({
      next: () => {
        this.newTaxName = '';
        this.newTaxRate = 10;
        this.newTaxValidFrom = new Date().toISOString().slice(0, 10);
        this.newTaxValidTo = '';
        this.loadTaxesAll();
        this.loadTaxes();
      },
      error: (err) => this.taxError.set(err?.error?.detail || 'Failed to add tax'),
    });
  }

  deleteTax(id: number) {
    if (!confirm(this.translate.instant('SETTINGS.CONFIRM_DELETE_TAX'))) return;
    this.taxError.set('');
    this.api.deleteTax(id).subscribe({
      next: () => {
        this.loadTaxesAll();
        this.loadTaxes();
      },
      error: (err) => this.taxError.set(err?.error?.detail || 'Failed to delete tax'),
    });
  }

  loadProviders() {
    this.providersLoading.set(true);
    this.providersError.set('');
    this.api.getProviders(true).subscribe({
      next: (list) => {
        this.providers.set(list);
        this.providersLoading.set(false);
      },
      error: (err) => {
        this.providersError.set(err?.error?.detail || 'Failed to load providers');
        this.providersLoading.set(false);
      },
    });
  }

  isOwnProvider(p: Provider): boolean {
    const tenantId = this.api.getCurrentUser()?.tenant_id;
    return p.tenant_id != null && tenantId != null && p.tenant_id === tenantId;
  }

  toggleProviderProducts(p: Provider) {
    const id = p.id!;
    const expanded = new Set(this.providerProductsExpanded());
    if (expanded.has(id)) {
      expanded.delete(id);
    } else {
      expanded.add(id);
      this.api.listProviderProducts(id).subscribe({
        next: (products) => {
          this.providerProductsMap.update((m) => ({ ...m, [id]: products }));
        },
      });
    }
    this.providerProductsExpanded.set(expanded);
  }

  formatProviderPrice(cents: number | null | undefined): string {
    if (cents == null) return '—';
    return (cents / 100).toFixed(2) + ' €';
  }

  openAddProviderModal() {
    this.newProviderName = '';
    this.newProviderPhone = '';
    this.newProviderEmail = '';
    this.providerError.set('');
    this.showAddProviderModal.set(true);
  }

  closeAddProviderModal() {
    this.showAddProviderModal.set(false);
  }

  saveProvider() {
    this.providerError.set('');
    const name = this.newProviderName?.trim();
    if (!name) {
      this.providerError.set(this.translate.instant('SETTINGS.PROVIDER_NAME_REQUIRED'));
      return;
    }
    const body: ProviderCreate = {
      name,
      phone: this.newProviderPhone?.trim() || undefined,
      email: this.newProviderEmail?.trim() || undefined,
    };
    this.api.createProvider(body).subscribe({
      next: () => {
        this.closeAddProviderModal();
        this.loadProviders();
      },
      error: (err) => this.providerError.set(err?.error?.detail || 'Failed to add provider'),
    });
  }

  openEditProviderModal(p: Provider) {
    this.editingProvider.set(p);
    this.editProviderName = p.name || '';
    this.editProviderUrl = p.url || '';
    this.editProviderPhone = p.phone || '';
    this.editProviderEmail = p.email || '';
    this.editProviderActive = p.is_active !== false;
    this.editProviderError.set('');
    this.showEditProviderModal.set(true);
  }

  closeEditProviderModal() {
    this.showEditProviderModal.set(false);
    this.editingProvider.set(null);
  }

  saveEditedProvider() {
    const p = this.editingProvider();
    const id = p?.id;
    if (id == null) return;
    this.editProviderError.set('');
    const name = this.editProviderName?.trim();
    if (!name) {
      this.editProviderError.set(this.translate.instant('SETTINGS.PROVIDER_NAME_REQUIRED'));
      return;
    }
    const body: PersonalProviderPatch = {
      name,
      url: this.editProviderUrl?.trim() || null,
      phone: this.editProviderPhone?.trim() || null,
      email: this.editProviderEmail?.trim() || null,
      is_active: this.editProviderActive,
    };
    this.api.patchPersonalProvider(id, body).subscribe({
      next: () => {
        this.closeEditProviderModal();
        this.loadProviders();
      },
      error: (err) =>
        this.editProviderError.set(
          typeof err?.error?.detail === 'string'
            ? err.error.detail
            : 'Failed to update provider',
        ),
    });
  }

  openAddProductModal(p: Provider) {
    this.selectedProviderForProduct.set(p);
    this.newProductName = '';
    this.newProductPrice = null;
    this.newProductCategory = '';
    this.newProductOnSale = true;
    this.providerProductError.set('');
    this.showAddProductModal.set(true);
  }

  closeAddProductModal() {
    this.showAddProductModal.set(false);
    this.selectedProviderForProduct.set(null);
  }

  saveProviderProduct() {
    const provider = this.selectedProviderForProduct();
    const providerId = provider?.id;
    if (providerId == null) return;
    this.providerProductError.set('');
    const name = this.newProductName?.trim();
    if (!name) {
      this.providerProductError.set(this.translate.instant('SETTINGS.PRODUCT_NAME_REQUIRED'));
      return;
    }
    const body: ProviderProductCreate = {
      name,
      price_cents: this.newProductPrice ?? undefined,
      category: this.newProductCategory?.trim() || undefined,
      availability: this.newProductOnSale,
    };
    this.api.createProductForProvider(providerId, body).subscribe({
      next: () => {
        this.closeAddProductModal();
        this.api.listProviderProducts(providerId).subscribe({
          next: (products) => {
            this.providerProductsMap.update((m) => ({ ...m, [providerId]: products }));
          },
        });
      },
      error: (err) => this.providerProductError.set(err?.error?.detail || 'Failed to add product'),
    });
  }

  loadOtpStatus() {
    this.otpStatusLoading.set(true);
    this.otpError.set(null);
    this.api.getOtpStatus().subscribe({
      next: (status) => {
        this.otpStatus.set(status);
        this.otpStatusLoading.set(false);
      },
      error: () => {
        this.otpStatus.set(null);
        this.otpStatusLoading.set(false);
      },
    });
  }

  goToAccountSecurity(): void {
    void this.router.navigateByUrl('/account/security');
  }

  startOtpSetup() {
    this.otpError.set(null);
    this.otpSettingUp.set(true);
    this.api.setupOtp().subscribe({
      next: (result) => {
        this.otpSetupResult.set(result);
        this.otpSettingUp.set(false);
      },
      error: (err) => {
        this.otpError.set(err?.error?.detail || 'Failed to setup OTP');
        this.otpSettingUp.set(false);
      },
    });
  }

  copyOtpSecret() {
    const secret = this.otpSetupResult()?.secret;
    if (!secret) return;
    this.otpError.set(null);

    const onOk = () => this.flashOtpSecretCopied();
    const onFail = () =>
      this.otpError.set(this.translate.instant('SETTINGS.OTP_SECRET_COPY_FAILED'));

    // Clipboard API often fails in strict browsers (e.g. LibreWolf). Fall back to execCommand.
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(secret).then(onOk).catch(() => {
        if (!this.copyTextViaExecCommand(secret)) onFail();
        else onOk();
      });
      return;
    }
    if (!this.copyTextViaExecCommand(secret)) onFail();
    else onOk();
  }

  private flashOtpSecretCopied(): void {
    if (this.otpSecretCopiedClearTimer) {
      clearTimeout(this.otpSecretCopiedClearTimer);
      this.otpSecretCopiedClearTimer = null;
    }
    this.otpSecretCopied.set(true);
    this.otpSecretCopiedClearTimer = setTimeout(() => {
      this.otpSecretCopied.set(false);
      this.otpSecretCopiedClearTimer = null;
    }, 2000);
  }

  /** Sync copy fallback for browsers that block Clipboard API (Firefox/LibreWolf). */
  private copyTextViaExecCommand(text: string): boolean {
    if (typeof document === 'undefined') return false;
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.setAttribute('readonly', '');
    textarea.style.position = 'fixed';
    textarea.style.left = '-9999px';
    textarea.style.top = '0';
    document.body.appendChild(textarea);
    textarea.focus();
    textarea.select();
    textarea.setSelectionRange(0, text.length);
    let ok = false;
    try {
      ok = document.execCommand('copy');
    } catch {
      ok = false;
    } finally {
      document.body.removeChild(textarea);
    }
    return ok;
  }

  confirmOtpEnable() {
    if (!this.otpConfirmCode || this.otpConfirmCode.length !== 6) return;
    this.otpError.set(null);
    this.otpConfirming.set(true);
    this.api.confirmOtp(this.otpConfirmCode).subscribe({
      next: (res) => {
        const codes = Array.isArray(res?.recovery_codes) ? res.recovery_codes : [];
        this.otpStatus.set({
          otp_enabled: true,
          recovery_codes_remaining: codes.length,
        });
        this.otpSetupResult.set(null);
        this.otpConfirmCode = '';
        this.otpConfirming.set(false);
        this.otpRecoverySavedConfirm = false;
        this.otpRecoveryCodes.set(codes);
      },
      error: (err) => {
        this.otpError.set(err?.error?.detail || 'Invalid code');
        this.otpConfirming.set(false);
      },
    });
  }

  cancelOtpSetup() {
    this.otpSetupResult.set(null);
    this.otpConfirmCode = '';
    this.otpError.set(null);
    this.otpSecretCopied.set(false);
    if (this.otpSecretCopiedClearTimer) {
      clearTimeout(this.otpSecretCopiedClearTimer);
      this.otpSecretCopiedClearTimer = null;
    }
    this.loadOtpStatus();
  }

  dismissOtpRecoveryCodes() {
    if (!this.otpRecoverySavedConfirm) return;
    this.otpRecoveryCodes.set(null);
    this.otpRecoverySavedConfirm = false;
    this.otpRecoveryCopied.set(false);
    if (this.otpRecoveryCopiedClearTimer) {
      clearTimeout(this.otpRecoveryCopiedClearTimer);
      this.otpRecoveryCopiedClearTimer = null;
    }
    this.otpRegenPassword = '';
    this.loadOtpStatus();
  }

  copyOtpRecoveryCodes() {
    const codes = this.otpRecoveryCodes();
    if (!codes?.length) return;
    this.otpError.set(null);
    const text = codes.join('\n');
    const onOk = () => {
      if (this.otpRecoveryCopiedClearTimer) {
        clearTimeout(this.otpRecoveryCopiedClearTimer);
        this.otpRecoveryCopiedClearTimer = null;
      }
      this.otpRecoveryCopied.set(true);
      this.otpRecoveryCopiedClearTimer = setTimeout(() => {
        this.otpRecoveryCopied.set(false);
        this.otpRecoveryCopiedClearTimer = null;
      }, 2000);
    };
    const onFail = () =>
      this.otpError.set(this.translate.instant('SETTINGS.OTP_SECRET_COPY_FAILED'));
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(text).then(onOk).catch(() => {
        if (!this.copyTextViaExecCommand(text)) onFail();
        else onOk();
      });
      return;
    }
    if (!this.copyTextViaExecCommand(text)) onFail();
    else onOk();
  }

  downloadOtpRecoveryCodes() {
    const codes = this.otpRecoveryCodes();
    if (!codes?.length) return;
    const blob = new Blob([codes.join('\n') + '\n'], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'pos-otp-recovery-codes.txt';
    a.click();
    URL.revokeObjectURL(url);
  }

  regenerateOtpRecoveryCodes() {
    const password = (this.otpRegenPassword || '').trim();
    if (!password) return;
    this.otpError.set(null);
    this.otpRegenerating.set(true);
    this.api.regenerateOtpRecoveryCodes(password).subscribe({
      next: (res) => {
        const codes = Array.isArray(res?.recovery_codes) ? res.recovery_codes : [];
        this.otpRegenPassword = '';
        this.otpRegenerating.set(false);
        this.otpRecoverySavedConfirm = false;
        this.otpRecoveryCodes.set(codes);
        this.otpStatus.set({
          otp_enabled: true,
          recovery_codes_remaining: codes.length,
        });
      },
      error: (err) => {
        const detail = err?.error?.detail;
        this.otpError.set(
          typeof detail === 'string'
            ? detail
            : detail?.message || this.translate.instant('SETTINGS.OTP_RECOVERY_REGENERATE_FAILED'),
        );
        this.otpRegenerating.set(false);
      },
    });
  }

  disableOtp() {
    const password = (this.otpDisablePassword || '').trim();
    if (!password) return;
    this.otpError.set(null);
    this.otpDisabling.set(true);
    this.api.disableOtp(password).subscribe({
      next: () => {
        this.otpStatus.set({ otp_enabled: false, recovery_codes_remaining: 0 });
        this.otpDisablePassword = '';
        this.otpDisabling.set(false);
        this.otpRecoveryCodes.set(null);
        this.otpRegenPassword = '';
      },
      error: (err) => {
        const detail = err?.error?.detail;
        this.otpError.set(
          typeof detail === 'string'
            ? detail
            : detail?.message || this.translate.instant('SETTINGS.OTP_DISABLE_FAILED'),
        );
        this.otpDisabling.set(false);
      },
    });
  }

  resetOtp() {
    const password = (this.otpDisablePassword || '').trim();
    if (!password) return;
    this.otpError.set(null);
    this.otpDisabling.set(true);
    this.api.resetOtp(password).subscribe({
      next: (result) => {
        this.otpSetupResult.set({
          secret: result.secret,
          provisioning_uri: result.provisioning_uri,
        });
        this.otpDisablePassword = '';
        this.otpDisabling.set(false);
        this.otpStatus.set({
          otp_enabled: false,
          recovery_codes_remaining: 0,
          require_staff_otp: true,
          can_disable_otp: false,
        });
      },
      error: (err) => {
        const detail = err?.error?.detail;
        this.otpError.set(
          typeof detail === 'string'
            ? detail
            : detail?.message || this.translate.instant('SETTINGS.OTP_RESET_FAILED'),
        );
        this.otpDisabling.set(false);
      },
    });
  }

  onRequireStaffOtpChange(checked: boolean) {
    this.requireStaffOtpSaving.set(true);
    this.otpError.set(null);
    this.api.updateTenantSettings({ require_staff_otp: !!checked }).subscribe({
      next: (s) => {
        this.settings.set(s);
        this.requireStaffOtpSaving.set(false);
        this.loadOtpStatus();
      },
      error: (err) => {
        this.requireStaffOtpSaving.set(false);
        const detail = err?.error?.detail;
        this.otpError.set(
          typeof detail === 'string'
            ? detail
            : detail?.message || this.translate.instant('SETTINGS.OTP_ENFORCE_SAVE_FAILED'),
        );
        this.loadSettings();
      },
    });
  }

  isTenantOwner(): boolean {
    return this.api.getCurrentUser()?.role === 'owner';
  }

  isTenantOwnerOrAdmin(): boolean {
    const role = this.api.getCurrentUser()?.role;
    return role === 'owner' || role === 'admin';
  }

  private fmtLocalDate(d: Date): string {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  ensureActivityDateDefaults(): void {
    if (this.activityFromDate() && this.activityToDate()) return;
    const to = new Date();
    const from = new Date();
    from.setDate(from.getDate() - 30);
    this.activityFromDate.set(this.fmtLocalDate(from));
    this.activityToDate.set(this.fmtLocalDate(to));
  }

  loadActivityEvents(): void {
    if (!this.isTenantOwnerOrAdmin()) {
      this.activityEvents.set([]);
      this.activityEventsError.set(null);
      return;
    }
    this.ensureActivityDateDefaults();
    const from = this.activityFromDate();
    const to = this.activityToDate();
    if (!from || !to) return;
    this.activityEventsLoading.set(true);
    this.activityEventsError.set(null);
    const category = (this.activityFilterCategory() || '').trim();
    this.api
      .listTenantActivityEvents({
        fromDate: from,
        toDate: to,
        category: category || undefined,
        limit: 200,
      })
      .subscribe({
        next: (body) => {
          this.activityEvents.set(body.events || []);
          this.activityEventsLoading.set(false);
        },
        error: () => {
          this.activityEvents.set([]);
          this.activityEventsLoading.set(false);
          this.activityEventsError.set(this.translate.instant('SETTINGS.ACTIVITY_AUDIT_LOAD_ERROR'));
        },
      });
  }

  formatActivityAction(action: string): string {
    const key = `SETTINGS.ACTIVITY_ACTION_${(action || '').toUpperCase()}`;
    const translated = this.translate.instant(key);
    if (translated !== key) return translated;
    const legacy = `REPORTS.ACTIVITY_ACTION_${(action || '').toUpperCase()}`;
    const legacyTranslated = this.translate.instant(legacy);
    return legacyTranslated !== legacy ? legacyTranslated : action;
  }

  formatActivityTime(iso: string | null): string {
    if (!iso) return '—';
    const d = new Date(iso);
    return isNaN(d.getTime()) ? iso : d.toLocaleString();
  }

  downloadTenantDataExport(): void {
    this.purgeError.set(null);
    this.dataExporting.set(true);
    this.api.downloadTenantDataExport().subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'tenant-data-export.zip';
        a.click();
        URL.revokeObjectURL(url);
        this.dataExporting.set(false);
      },
      error: () => {
        this.purgeError.set(this.translate.instant('SETTINGS.DATA_EXPORT_FAILED'));
        this.dataExporting.set(false);
      },
    });
  }

  purgeTenantForever(): void {
    this.purgeError.set(null);
    const name = this.purgeConfirmTenantName.trim();
    this.purging.set(true);
    this.api.purgeTenant(name).subscribe({
      next: () => {
        this.api.logout().subscribe(() => this.router.navigateByUrl('/login'));
      },
      error: (err) => {
        const detail = err?.error?.detail;
        this.purgeError.set(
          typeof detail === 'string' ? detail : this.translate.instant('SETTINGS.PURGE_FAILED'),
        );
        this.purging.set(false);
      },
    });
  }

  filterTimezones() {
    const q = this.timezoneSearch.toLowerCase();
    this.filteredTimezones = q
      ? this.allTimezones.filter(tz => tz.toLowerCase().includes(q))
      : this.allTimezones;
  }

  selectTimezone(tz: string) {
    this.formData.timezone = tz;
    this.timezoneSearch = tz;
    this.timezoneDropdownOpen = false;
  }

  parseOpeningHours(jsonString: string | null | undefined) {
    // Initialize all days with default values
    this.daysOfWeek.forEach(day => {
      this.openingHours[day.key] = {
        open: '09:00',
        close: '22:00',
        closed: false,
        hasBreak: false,
        morningOpen: '09:00',
        morningClose: '14:00',
        eveningOpen: '17:00',
        eveningClose: '22:00',
        serviceLabel: '',
        morningLabel: '',
        eveningLabel: '',
        bar: 0,
        waiter: 0,
        kitchen: 0,
        receptionist: 0,
      };
    });

    // Parse JSON if provided; round all times to :00, :15, :30, :45
    if (jsonString) {
      try {
        const parsed = JSON.parse(jsonString);
        this.daysOfWeek.forEach(day => {
          if (parsed[day.key]) {
            const dayData = parsed[day.key];
            const num = (v: unknown) => (typeof v === 'number' && v >= 0 && Number.isInteger(v) ? v : 0);
            const label = (v: unknown) => (typeof v === 'string' ? v.trim().slice(0, 64) : '');
            this.openingHours[day.key] = {
              open: this.roundTimeToQuarter(dayData.open || '09:00'),
              close: this.roundTimeToQuarter(dayData.close || '22:00'),
              closed: dayData.closed === true,
              hasBreak: dayData.hasBreak === true,
              morningOpen: this.roundTimeToQuarter(dayData.morningOpen || dayData.open || '09:00'),
              morningClose: this.roundTimeToQuarter(dayData.morningClose || '14:00'),
              eveningOpen: this.roundTimeToQuarter(dayData.eveningOpen || '17:00'),
              eveningClose: this.roundTimeToQuarter(dayData.eveningClose || dayData.close || '22:00'),
              serviceLabel: label(dayData.serviceLabel),
              morningLabel: label(dayData.morningLabel),
              eveningLabel: label(dayData.eveningLabel),
              bar: num(dayData.bar),
              waiter: num(dayData.waiter),
              kitchen: num(dayData.kitchen),
              receptionist: num(dayData.receptionist),
            };
          }
        });
      } catch (e) {
        console.error('Error parsing opening hours JSON:', e);
      }
    }
  }

  toggleDayClosed(dayKey: string, event: Event) {
    const checked = (event.target as HTMLInputElement).checked;
    this.openingHours[dayKey].closed = !checked;
    this.serializeOpeningHours();
  }

  toggleBreak(dayKey: string, event: Event) {
    const checked = (event.target as HTMLInputElement).checked;
    this.openingHours[dayKey].hasBreak = checked;
    // If enabling break, initialize with default values if not set
    if (checked) {
      if (!this.openingHours[dayKey].morningOpen) {
        this.openingHours[dayKey].morningOpen = this.openingHours[dayKey].open || '09:00';
      }
      if (!this.openingHours[dayKey].morningClose) {
        this.openingHours[dayKey].morningClose = '14:00';
      }
      if (!this.openingHours[dayKey].eveningOpen) {
        this.openingHours[dayKey].eveningOpen = '17:00';
      }
      if (!this.openingHours[dayKey].eveningClose) {
        this.openingHours[dayKey].eveningClose = this.openingHours[dayKey].close || '22:00';
      }
    }
    this.serializeOpeningHours();
  }

  /** Round time string to nearest 15 minutes (00, 15, 30, 45). European 24h. */
  roundTimeToQuarter(t: string | undefined): string {
    if (!t) return '09:00';
    const [h, m] = t.split(':').map(Number);
    const quarter = Math.round((h * 60 + (m || 0)) / 15) * 15;
    const nh = Math.floor(quarter / 60) % 24;
    const nm = quarter % 60;
    return `${String(nh).padStart(2, '0')}:${String(nm).padStart(2, '0')}`;
  }

  updateOpeningHours(dayKey: string, field: 'open' | 'close' | 'morningOpen' | 'morningClose' | 'eveningOpen' | 'eveningClose', event: Event) {
    const value = (event.target as HTMLInputElement | HTMLSelectElement).value;
    this.setOpeningHourValue(dayKey, field, value);
  }

  setOpeningHourValue(dayKey: string, field: 'open' | 'close' | 'morningOpen' | 'morningClose' | 'eveningOpen' | 'eveningClose', value: string) {
    (this.openingHours[dayKey] as any)[field] = this.roundTimeToQuarter(value);
    this.serializeOpeningHours();
  }

  setServiceLabelValue(
    dayKey: string,
    field: 'serviceLabel' | 'morningLabel' | 'eveningLabel',
    value: string,
  ): void {
    (this.openingHours[dayKey] as any)[field] = (value || '').trim().slice(0, 64);
    this.serializeOpeningHours();
  }

  copyDayToOtherDays(sourceKey: string) {
    const source = this.openingHours[sourceKey];
    if (!source) return;
    this.daysOfWeek.forEach(day => {
      if (day.key === sourceKey) return;
      this.openingHours[day.key] = {
        ...source,
        open: source.open,
        close: source.close,
        closed: source.closed,
        hasBreak: source.hasBreak,
        morningOpen: source.morningOpen,
        morningClose: source.morningClose,
        eveningOpen: source.eveningOpen,
        eveningClose: source.eveningClose,
        serviceLabel: source.serviceLabel || '',
        morningLabel: source.morningLabel || '',
        eveningLabel: source.eveningLabel || '',
        bar: source.bar ?? 0,
        waiter: source.waiter ?? 0,
        kitchen: source.kitchen ?? 0,
        receptionist: source.receptionist ?? 0,
      };
    });
    this.serializeOpeningHours();
  }

  /** Formatted opening hours summary in current locale, e.g. "Mon–Fri 09:00–22:00, Sat 10:00–20:00, Sun closed". */
  getOpeningHoursSummary(): string {
    const locale = (this.translate.currentLang() || this.translate.fallbackLang() || 'en');
    const formatter = new Intl.DateTimeFormat(locale, { weekday: 'short' });
    const dayShort = (key: string) => {
      const i = this.daysOfWeek.findIndex(d => d.key === key);
      if (i < 0) return key;
      return formatter.format(new Date(2024, 0, 1 + i));
    };
    const closedLabel = this.translate.instant('SETTINGS.CLOSED');
    const parts: string[] = [];
    let i = 0;
    while (i < this.daysOfWeek.length) {
      const day = this.daysOfWeek[i];
      const d = this.openingHours[day.key];
      if (!d) {
        i++;
        continue;
      }
      if (d.closed) {
        parts.push(`${dayShort(day.key)} ${closedLabel}`);
        i++;
        continue;
      }
      const range = d.hasBreak
        ? `${d.morningOpen}–${d.morningClose}, ${d.eveningOpen}–${d.eveningClose}`
        : `${d.open}–${d.close}`;
      let j = i + 1;
      while (j < this.daysOfWeek.length) {
        const next = this.openingHours[this.daysOfWeek[j].key];
        if (!next || next.closed !== d.closed || next.hasBreak !== d.hasBreak) break;
        if (d.hasBreak) {
          if (next.morningOpen !== d.morningOpen || next.morningClose !== d.morningClose ||
              next.eveningOpen !== d.eveningOpen || next.eveningClose !== d.eveningClose) break;
        } else {
          if (next.open !== d.open || next.close !== d.close) break;
        }
        j++;
      }
      if (j > i + 1) {
        parts.push(`${dayShort(day.key)}–${dayShort(this.daysOfWeek[j - 1].key)} ${range}`);
      } else {
        parts.push(`${dayShort(day.key)} ${range}`);
      }
      i = j;
    }
    return parts.join(', ');
  }

  serializeOpeningHours() {
    const serialized: Record<string, any> = {};
    this.daysOfWeek.forEach(day => {
      const dayData = this.openingHours[day.key];
      const staff = {
        bar: dayData.bar ?? 0,
        waiter: dayData.waiter ?? 0,
        kitchen: dayData.kitchen ?? 0,
        receptionist: dayData.receptionist ?? 0,
      };
      const morningLabel = (dayData.morningLabel || '').trim().slice(0, 64);
      const eveningLabel = (dayData.eveningLabel || '').trim().slice(0, 64);
      const serviceLabel = (dayData.serviceLabel || '').trim().slice(0, 64);
      if (dayData.hasBreak) {
        serialized[day.key] = {
          closed: dayData.closed,
          hasBreak: true,
          morningOpen: dayData.morningOpen,
          morningClose: dayData.morningClose,
          eveningOpen: dayData.eveningOpen,
          eveningClose: dayData.eveningClose,
          open: dayData.morningOpen,
          close: dayData.eveningClose,
          ...(morningLabel ? { morningLabel } : {}),
          ...(eveningLabel ? { eveningLabel } : {}),
          ...(serviceLabel ? { serviceLabel } : {}),
          ...staff,
        };
      } else {
        serialized[day.key] = {
          closed: dayData.closed,
          open: dayData.open,
          close: dayData.close,
          ...(serviceLabel ? { serviceLabel } : {}),
          ...staff,
        };
      }
    });
    this.formData.opening_hours = JSON.stringify(serialized);
  }

  getStaffRequired(dayKey: string, roleKey: string): number {
    const day = this.openingHours[dayKey];
    return day && typeof (day as any)[roleKey] === 'number' ? (day as any)[roleKey] : 0;
  }

  setStaffRequired(dayKey: string, roleKey: string, value: number): void {
    const role = roleKey as 'bar' | 'waiter' | 'kitchen' | 'receptionist';
    const n = Math.max(0, Math.min(99, Math.floor(Number(value)) || 0));
    (this.openingHours[dayKey] as any)[role] = n;
    this.serializeOpeningHours();
  }

  onLogoSelected(event: Event) {
    const input = event.target as HTMLInputElement;
    if (input.files && input.files[0]) {
      const file = input.files[0];
      if (file.size > MAX_IMAGE_UPLOAD_BYTES) {
        this.error.set(
          this.translate.instant('COMMON.IMAGE_FILE_TOO_LARGE', { maxMb: MAX_IMAGE_UPLOAD_MB }),
        );
        return;
      }
      this.logoFile = file;
      const reader = new FileReader();
      reader.onload = (e) => {
        this.logoPreview.set(e.target?.result as string);
      };
      reader.readAsDataURL(file);
      this.error.set(null);
    }
  }

  removeLogo() {
    this.logoFile = null;
    this.logoPreview.set(null);
    this.api.deleteTenantLogo().subscribe({
      next: (updated) => {
        this.settings.set(updated);
      },
      error: () => {},
    });
  }

  onHeaderBackgroundSelected(event: Event) {
    const input = event.target as HTMLInputElement;
    const file = input?.files?.[0];
    input.value = '';
    if (!file) return;
    if (!file.type.startsWith('image/') || !['image/jpeg', 'image/png', 'image/webp', 'image/avif'].includes(file.type)) {
      this.error.set('Please select a JPG, PNG, WebP or AVIF image.');
      return;
    }
    this.headerBackgroundFile = file;
    const reader = new FileReader();
    reader.onload = (e) => {
      this.headerBackgroundPreview.set(e.target?.result as string);
    };
    reader.readAsDataURL(file);
    this.error.set(null);
  }

  removeHeaderBackground() {
    this.headerBackgroundFile = null;
    this.headerBackgroundPreview.set(null);
    this.api.deleteTenantHeaderBackground().subscribe({
      next: (updated) => {
        this.settings.set(updated);
      },
      error: () => {},
    });
  }

  getHeaderBackgroundUrl(): string | null {
    const s = this.settings();
    if (!s?.header_background_filename || !s.id) return null;
    return this.api.getTenantHeaderBackgroundUrl(s.header_background_filename, s.id);
  }

  getHeaderBackgroundDisplaySrc(): SafeResourceUrl | null {
    const preview = this.headerBackgroundPreview();
    if (preview) return preview;
    const url = this.getHeaderBackgroundUrl();
    return url ? this.sanitizer.bypassSecurityTrustResourceUrl(url) : null;
  }

  getLogoUrl(): string | null {
    const settings = this.settings();
    if (!settings?.logo_filename || !settings.id) return null;
    return this.api.getTenantLogoUrl(settings.logo_filename, settings.id);
  }

  /** Safe URL for logo img (avoids Angular stripping API URL). Use for server logo; data URL from preview is used as-is. */
  getDisplayLogoSrc(): string | SafeResourceUrl | null {
    const preview = this.logoPreview();
    if (preview) return preview;
    const url = this.getLogoUrl();
    return url ? this.sanitizer.bypassSecurityTrustResourceUrl(url) : null;
  }

  formatFileSize(bytes: number): string {
    if (bytes < 1024) {
      return `${bytes} B`;
    } else if (bytes < 1024 * 1024) {
      return `${(bytes / 1024).toFixed(1)} KB`;
    } else {
      return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
    }
  }

  ngOnDestroy(): void {
    this.clearSuccessDismissTimer();
    this.clearErrorDismissTimer();
    if (this.settingsSearchDebounce !== undefined) {
      clearTimeout(this.settingsSearchDebounce);
      this.settingsSearchDebounce = undefined;
    }
    if (this.settingsFieldHighlightClear !== undefined) {
      clearTimeout(this.settingsFieldHighlightClear);
      this.settingsFieldHighlightClear = undefined;
    }
  }

  private clearSuccessDismissTimer(): void {
    if (this.successDismissTimer !== undefined) {
      clearTimeout(this.successDismissTimer);
      this.successDismissTimer = undefined;
    }
  }

  private clearErrorDismissTimer(): void {
    if (this.errorDismissTimer !== undefined) {
      clearTimeout(this.errorDismissTimer);
      this.errorDismissTimer = undefined;
    }
  }

  private scheduleSuccessDismiss(): void {
    this.clearSuccessDismissTimer();
    this.successDismissTimer = setTimeout(() => {
      this.successDismissTimer = undefined;
      this.success.set(null);
    }, SettingsComponent.SETTINGS_SUCCESS_TOAST_MS);
  }

  private scheduleErrorDismiss(): void {
    this.clearErrorDismissTimer();
    this.errorDismissTimer = setTimeout(() => {
      this.errorDismissTimer = undefined;
      this.error.set(null);
    }, SettingsComponent.SETTINGS_SUCCESS_TOAST_MS);
  }

  dismissSuccessToast(): void {
    this.clearSuccessDismissTimer();
    this.success.set(null);
  }

  dismissErrorToast(): void {
    this.clearErrorDismissTimer();
    this.error.set(null);
  }

  sendSmtpTestEmail(): void {
    if (this.smtpTestSending() || this.saving()) return;
    this.smtpTestSending.set(true);
    this.clearErrorDismissTimer();
    this.error.set(null);
    this.clearSuccessDismissTimer();
    this.success.set(null);
    this.api.sendTenantSmtpTestEmail().subscribe({
      next: (r) => {
        this.smtpTestSending.set(false);
        this.success.set(
          this.translate.instant('SETTINGS.SMTP_TEST_OK', { email: r.to_email })
        );
        this.scheduleSuccessDismiss();
      },
      error: (err) => {
        this.smtpTestSending.set(false);
        const detail = err?.error?.detail;
        this.error.set(
          typeof detail === 'string' && detail.trim()
            ? detail
            : this.translate.instant('SETTINGS.SMTP_TEST_FAIL')
        );
        this.scheduleErrorDismiss();
      },
    });
  }

  sendReservationConfirmationTestEmail(): void {
    if (this.reservationConfirmationTestSending() || this.saving()) return;
    this.reservationConfirmationTestSending.set(true);
    this.clearErrorDismissTimer();
    this.error.set(null);
    this.clearSuccessDismissTimer();
    this.success.set(null);
    this.api
      .sendTenantReservationConfirmationTestEmail({
        subject: this.formData.reservation_confirmation_email_subject,
        body: this.formData.reservation_confirmation_email_body,
      })
      .subscribe({
        next: (r) => {
          this.reservationConfirmationTestSending.set(false);
          this.success.set(
            this.translate.instant('SETTINGS.RESERVATION_CONFIRMATION_TEST_OK', {
              email: r.to_email,
            })
          );
          this.scheduleSuccessDismiss();
        },
        error: (err) => {
          this.reservationConfirmationTestSending.set(false);
          const detail = err?.error?.detail;
          this.error.set(
            typeof detail === 'string' && detail.trim()
              ? detail
              : this.translate.instant('SETTINGS.RESERVATION_CONFIRMATION_TEST_FAIL')
          );
          this.scheduleErrorDismiss();
        },
      });
  }

  saveSettings() {
    this.saving.set(true);
    this.clearErrorDismissTimer();
    this.error.set(null);
    this.clearSuccessDismissTimer();
    this.success.set(null);

    const doLogoUpload = () => {
      if (this.logoFile) {
        this.api.uploadTenantLogo(this.logoFile).subscribe({
          next: (updatedSettings) => {
            this.settings.set(updatedSettings);
            this.logoFile = null;
            this.logoPreview.set(null);
            this.updateSettings();
          },
          error: (err) => {
            this.error.set('Failed to upload logo. Please try again.');
            this.scheduleErrorDismiss();
            this.saving.set(false);
            console.error('Error uploading logo:', err);
          }
        });
      } else {
        this.updateSettings();
      }
    };

    if (this.headerBackgroundFile) {
      this.api.uploadTenantHeaderBackground(this.headerBackgroundFile).subscribe({
        next: (updatedSettings) => {
          this.settings.set(updatedSettings);
          this.headerBackgroundFile = null;
          this.headerBackgroundPreview.set(null);
          doLogoUpload();
        },
        error: (err) => {
          this.error.set('Failed to upload header background. Please try again.');
          this.scheduleErrorDismiss();
          this.saving.set(false);
          console.error('Error uploading header background:', err);
        }
      });
    } else {
      doLogoUpload();
    }
  }

  /** Auto-generate Google review URL from Place ID only.
   * Input: "0x1234..." (Google's internal Place ID format).
   * Output: "https://search.google.com/local/writereview?placeid=0x1234..."
   * See Google Place ID Finder: https://developers.google.com/maps/documentation/javascript/examples/places-placeid-finder
   */
  autoGenerateReviewUrlFromPlaceId(): void {
    const input = this.formData.public_google_review_url?.toString().trim();
    if (!input) return;

    // Check if it looks like a Pure Place ID (starts with 0x)
    // Pure Place IDs are used by Google Place API, not the display Place IDs with /
    const purePlaceIdRegex = /^[0-9a-f]{32,}(?:-[0-9a-f]{24})?$/i;
    if (purePlaceIdRegex.test(input)) {
      this.formData.public_google_review_url = `https://search.google.com/local/writereview?placeid=${input}`;
      this.publicGoogleReviewAutoHint.set(true);
      this.publicGoogleReviewHint.set('');
      this.publicGoogleReviewUrlEmpty.set(false); // Place ID was pasted, now generating URL
    } else {
      // Not a Pure Place ID, keep user input as-is
      this.publicGoogleReviewAutoHint.set(false);
      this.publicGoogleReviewHint.set('');
      // Host check via URL parse (not substring) so evil.com/?q=search.google.com is rejected.
      try {
        const parsed = new URL(input.includes('://') ? input : `https://${input}`);
        const host = parsed.hostname.toLowerCase();
        if (host === 'search.google.com' || host === 'g.page' || host.endsWith('.g.page')) {
          this.publicGoogleReviewUrlEmpty.set(false); // Full / legacy Google review URL pasted
        }
      } catch {
        // Not a parseable URL - leave empty flag as-is
      }
    }
  }

  private updateSettings() {
    // Ensure opening hours are serialized before saving
    this.serializeOpeningHours();

    // Prepare update data - only include stripe_secret_key if it was actually changed
    const updateData = { ...this.formData };
    delete (updateData as Record<string, unknown>)['clock_qr_active'];

    // Always send reminder options so they are persisted (default false if unset)
    updateData.reservation_reminder_24h_enabled = this.formData.reservation_reminder_24h_enabled ?? false;
    updateData.reservation_reminder_2h_enabled = this.formData.reservation_reminder_2h_enabled ?? false;
    updateData.reservation_agent_enabled = this.formData.reservation_agent_enabled ?? false;
    updateData.reservation_agent_chat_enabled = this.formData.reservation_agent_chat_enabled ?? true;
    updateData.reservation_agent_voice_enabled = this.formData.reservation_agent_voice_enabled ?? true;
    delete (updateData as Record<string, unknown>)['reservation_agent_platform_configured'];
    delete (updateData as Record<string, unknown>)['reservation_agent_platform_allowlisted'];
    delete (updateData as Record<string, unknown>)['fiscal_live_unlock'];
    delete (updateData as Record<string, unknown>)['fiscal_middleware_credentials_ready'];
    delete (updateData as Record<string, unknown>)['fiscal_live_platform_ready'];
    delete (updateData as Record<string, unknown>)['tse_live_unlock'];
    delete (updateData as Record<string, unknown>)['tse_provider_credentials_ready'];
    delete (updateData as Record<string, unknown>)['tse_live_platform_ready'];
    updateData.smtp_use_tls = this.formData.smtp_use_tls ?? true;
    updateData.post_visit_thank_you_email_enabled =
      this.formData.post_visit_thank_you_email_enabled ?? false;
    updateData.daily_owner_digest_enabled = this.formData.daily_owner_digest_enabled ?? false;
    updateData.delivery_auto_assign_enabled =
      this.formData.delivery_auto_assign_enabled ?? false;
    updateData.daily_owner_digest_send_time =
      (this.formData.daily_owner_digest_send_time || '07:00').trim() || '07:00';
    updateData.daily_owner_digest_include_unpaid =
      this.formData.daily_owner_digest_include_unpaid ?? true;
    updateData.daily_owner_digest_include_low_stock =
      this.formData.daily_owner_digest_include_low_stock ?? true;
    updateData.daily_owner_digest_extra_emails =
      (this.formData.daily_owner_digest_extra_emails || '').trim() || null;
    delete (updateData as Record<string, unknown>)['daily_owner_digest_last_sent_on'];
    updateData.guest_birthday_capture_enabled = this.formData.guest_birthday_capture_enabled ?? true;
    updateData.guest_birthday_marketing_enabled = this.formData.guest_birthday_marketing_enabled ?? false;
    updateData.guest_birthday_consent_text = (this.formData.guest_birthday_consent_text || '').trim() || null;
    updateData.sms_marketing_enabled = this.formData.sms_marketing_enabled ?? false;
    updateData.sms_win_back_enabled = this.formData.sms_win_back_enabled ?? false;
    updateData.sms_win_back_days = Number(this.formData.sms_win_back_days) || 60;
    updateData.sms_consent_text = (this.formData.sms_consent_text || '').trim() || null;
    updateData.sms_twilio_from = (this.formData.sms_twilio_from || '').trim() || null;
    updateData.public_layout_template =
      this.formData.public_layout_template === 'storefront' ? 'storefront' : 'menu_first';
    updateData.storefront_nav_about = this.formData.storefront_nav_about !== false;
    updateData.storefront_nav_book = this.formData.storefront_nav_book !== false;
    updateData.storefront_nav_waitlist = this.formData.storefront_nav_waitlist !== false;
    updateData.careers_enabled = !!this.formData.careers_enabled;
    updateData.careers_why_text = (this.formData.careers_why_text || '').trim() || null;
    updateData.careers_retention_days = Number(this.formData.careers_retention_days) || 180;

    const seen = new Set<number>();
    const tipPresets: number[] = [];
    for (const x of this.tipPresetEdit) {
      const v = Math.min(100, Math.max(0, Math.floor(Number(x) || 0)));
      if (v > 0 && !seen.has(v)) {
        seen.add(v);
        tipPresets.push(v);
      }
      if (tipPresets.length >= 4) {
        break;
      }
    }
    updateData.tip_preset_percents = tipPresets;
    updateData.tip_tax_rate_percent = Math.min(
      100,
      Math.max(0, Math.floor(Number(this.formData.tip_tax_rate_percent) || 0))
    );
    updateData.tip_entry_mode =
      this.formData.tip_entry_mode === 'overpayment' ? 'overpayment' : 'preset';
    const unmarkRoles = this.normalizeUnmarkPaidRoles(
      this.formData.unmark_paid_roles,
      this.formData.unmark_paid_managers_only ?? true,
    );
    updateData.unmark_paid_roles = unmarkRoles;
    updateData.unmark_paid_managers_only =
      unmarkRoles.includes('admin') && !unmarkRoles.includes('waiter');
    updateData.delete_paid_orders_owner_only =
      this.formData.delete_paid_orders_owner_only ?? true;

    updateData.ui_modules = {
      ...DEFAULT_TENANT_UI_MODULES,
      ...(this.formData.ui_modules || {}),
    };
    updateData.staff_home_mode =
      this.formData.staff_home_mode === 'waiter_floor'
        ? 'waiter_floor'
        : this.formData.staff_home_mode === 'tables_canvas'
          ? 'tables_canvas'
          : 'dashboard';
    updateData.waiter_floor_recent_orders_limit = this.clampWaiterFloorRecentOrdersLimit(
      this.formData.waiter_floor_recent_orders_limit,
    );

    if (updateData.stripe_secret_key === '') {
      delete updateData.stripe_secret_key;
    }
    if (updateData.stripe_webhook_secret === '') {
      delete updateData.stripe_webhook_secret;
    }
    if (updateData.revolut_merchant_secret === '') {
      delete updateData.revolut_merchant_secret;
    }
    if (updateData.revolut_webhook_secret === '') {
      delete updateData.revolut_webhook_secret;
    }
    if (updateData.smtp_password === '') {
      delete updateData.smtp_password;
    }
    if (updateData.whatsapp_twilio_auth_token === '') {
      delete updateData.whatsapp_twilio_auth_token;
    }
    delete (updateData as Record<string, unknown>)['whatsapp_twilio_auth_token_set'];
    if (updateData.fiscal_aeat_api_secret === '' || updateData.fiscal_aeat_api_secret == null) {
      delete updateData.fiscal_aeat_api_secret;
    }
    if (updateData.tse_api_secret === '' || updateData.tse_api_secret == null) {
      delete updateData.tse_api_secret;
    }
    const fc = (updateData.fiscal_country || '').toString().trim().toUpperCase();
    updateData.fiscal_country = fc.length === 2 ? fc : null;
    if (!updateData.tse_client_id) {
      updateData.tse_client_id = null;
    }

    this.api.updateTenantSettings(updateData).subscribe({
      next: (updatedSettings) => {
        this.settings.set(updatedSettings);
        this.formData.default_tax_id = updatedSettings.default_tax_id ?? null;
        this.formData.latitude = updatedSettings.latitude ?? null;
        this.formData.longitude = updatedSettings.longitude ?? null;
        this.formData.location_radius_meters = updatedSettings.location_radius_meters ?? 100;
        this.formData.location_check_enabled = updatedSettings.location_check_enabled ?? false;
        this.formData.fiscal_live_unlock = updatedSettings.fiscal_live_unlock ?? false;
        this.formData.fiscal_middleware_credentials_ready =
          updatedSettings.fiscal_middleware_credentials_ready ?? false;
        this.formData.fiscal_live_platform_ready =
          updatedSettings.fiscal_live_platform_ready ?? false;
        this.formData.tse_live_unlock = updatedSettings.tse_live_unlock ?? false;
        this.formData.tse_provider_credentials_ready =
          updatedSettings.tse_provider_credentials_ready ?? false;
        this.formData.tse_live_platform_ready = updatedSettings.tse_live_platform_ready ?? false;
        this.formData.reservation_agent_platform_configured =
          updatedSettings.reservation_agent_platform_configured ?? false;
        this.formData.reservation_agent_platform_allowlisted =
          updatedSettings.reservation_agent_platform_allowlisted ?? true;
        this.api.applyTenantUiModulesFromSettings(updatedSettings);
        this.api.applyStaffHomeModeFromSettings(updatedSettings);
        this.formData.staff_home_mode =
          updatedSettings.staff_home_mode === 'waiter_floor'
            ? 'waiter_floor'
            : updatedSettings.staff_home_mode === 'tables_canvas'
              ? 'tables_canvas'
              : 'dashboard';
        this.formData.waiter_floor_recent_orders_limit = this.clampWaiterFloorRecentOrdersLimit(
          updatedSettings.waiter_floor_recent_orders_limit,
        );
        this.formData.custom_domain = updatedSettings.custom_domain || null;
        this.formData.public_layout_template =
          updatedSettings.public_layout_template === 'storefront' ? 'storefront' : 'menu_first';
        this.formData.storefront_nav_about = updatedSettings.storefront_nav_about !== false;
        this.formData.storefront_nav_book = updatedSettings.storefront_nav_book !== false;
        this.formData.storefront_nav_waitlist = updatedSettings.storefront_nav_waitlist !== false;
        this.customDomainVerifyError.set(null);
        this.loadOnboardingChecklist();
        this.success.set('Settings saved successfully!');
        this.scheduleSuccessDismiss();
        this.saving.set(false);
      },
      error: (err) => {
        this.error.set('Failed to save settings. Please try again.');
        this.scheduleErrorDismiss();
        this.saving.set(false);
        console.error('Error updating settings:', err);
      }
    });
  }

  customDomainStatus(): string {
    const s = this.settings()?.custom_domain_status;
    if (s === 'pending' || s === 'verified') return s;
    return (this.settings()?.custom_domain || '').trim() ? 'pending' : 'none';
  }

  customDomainChallenge(): string | null {
    return (this.settings()?.custom_domain_challenge || '').trim() || null;
  }

  customDomainTxtName(): string | null {
    return (this.settings()?.custom_domain_txt_name || '').trim() || null;
  }

  customDomainHttpPath(): string | null {
    return (this.settings()?.custom_domain_http_path || '').trim() || null;
  }

  verifyCustomDomain(): void {
    this.customDomainVerifying.set(true);
    this.customDomainVerifyError.set(null);
    this.api.verifyTenantCustomDomain().subscribe({
      next: (res) => {
        const cur = this.settings();
        if (cur) {
          this.settings.set({
            ...cur,
            custom_domain: res.custom_domain ?? cur.custom_domain,
            custom_domain_status: res.custom_domain_status,
            custom_domain_verified_at: res.custom_domain_verified_at,
            custom_domain_txt_name: res.custom_domain_txt_name,
            custom_domain_http_path: res.custom_domain_http_path,
          });
        }
        this.customDomainVerifying.set(false);
        this.success.set('Custom domain verified.');
        this.scheduleSuccessDismiss();
      },
      error: (err) => {
        const detail =
          err?.error?.detail ||
          err?.message ||
          'Ownership not verified. Check DNS TXT or HTTP challenge and try again.';
        this.customDomainVerifyError.set(typeof detail === 'string' ? detail : String(detail));
        this.customDomainVerifying.set(false);
      },
    });
  }

  /** Persist default tax (IVA), price display, and customer CSV match from Taxes. */
  saveDefaultTax(): void {
    this.saving.set(true);
    this.clearErrorDismissTimer();
    this.error.set(null);
    this.clearSuccessDismissTimer();
    this.success.set(null);
    const mode =
      this.formData.price_display_mode === 'exclusive' ? 'exclusive' : 'inclusive';
    const match =
      this.formData.billing_customer_import_match === 'tax_id_then_email'
        ? 'tax_id_then_email'
        : 'email_then_tax_id';
    this.api
      .updateTenantSettings({
        default_tax_id: this.formData.default_tax_id ?? null,
        price_display_mode: mode,
        billing_customer_import_match: match,
      })
      .subscribe({
      next: (updatedSettings) => {
        this.settings.set(updatedSettings);
        this.formData.default_tax_id = updatedSettings.default_tax_id ?? null;
        this.formData.price_display_mode =
          updatedSettings.price_display_mode === 'exclusive' ? 'exclusive' : 'inclusive';
        this.formData.billing_customer_import_match =
          updatedSettings.billing_customer_import_match === 'tax_id_then_email'
            ? 'tax_id_then_email'
            : 'email_then_tax_id';
        this.success.set(this.translate.instant('SETTINGS.SAVE_CHANGES'));
        this.scheduleSuccessDismiss();
        this.saving.set(false);
      },
      error: (err) => {
        this.error.set('Failed to save settings. Please try again.');
        this.scheduleErrorDismiss();
        this.saving.set(false);
        console.error('Error updating default tax:', err);
      },
    });
  }

  cancel() {
    this.router.navigate(['/dashboard']);
  }

  useCurrentLocation() {
    if ('geolocation' in navigator) {
      navigator.geolocation.getCurrentPosition(
        (position) => {
          this.formData.latitude = position.coords.latitude;
          this.formData.longitude = position.coords.longitude;
        },
        (error) => {
          console.error('Error getting location:', error);
          this.error.set('Could not get your location. Please enter coordinates manually.');
        },
        { timeout: 10000, maximumAge: 60000 }
      );
    } else {
      this.error.set('Geolocation is not supported by your browser.');
    }
  }

  /** Load plain token after page load when server has an encrypted backup (persistent download). */
  private loadPersistedClockQrToken(): void {
    this.clockQrTokenLoading.set(true);
    this.api.getTenantClockQrToken().subscribe({
      next: (r) => {
        this.clockQrLastToken.set(r.token);
        this.settings.update((s) =>
          s
            ? {
                ...s,
                clock_qr_active: r.clock_qr_active,
                clock_qr_downloadable: r.clock_qr_downloadable ?? true,
              }
            : s,
        );
        this.clockQrTokenLoading.set(false);
      },
      error: () => {
        this.clockQrLastToken.set(null);
        this.clockQrTokenLoading.set(false);
      },
    });
  }

  regenerateClockQr(): void {
    this.clockQrBusy.set(true);
    this.error.set(null);
    this.api.regenerateTenantClockQr().subscribe({
      next: (r) => {
        this.formData.clock_qr_active = r.clock_qr_active;
        this.clockQrLastToken.set(r.token);
        this.settings.update((s) =>
          s
            ? {
                ...s,
                clock_qr_active: r.clock_qr_active,
                clock_qr_downloadable: r.clock_qr_downloadable ?? true,
              }
            : s,
        );
        this.success.set(this.translate.instant('SETTINGS.CLOCK_QR_SAVED'));
        this.scheduleSuccessDismiss();
        this.clockQrBusy.set(false);
      },
      error: (err) => {
        this.error.set(err?.error?.detail || 'Could not generate clock QR token.');
        this.clockQrBusy.set(false);
      },
    });
  }

  disableClockQr(): void {
    this.clockQrBusy.set(true);
    this.error.set(null);
    this.api.disableTenantClockQr().subscribe({
      next: (r) => {
        this.formData.clock_qr_active = r.clock_qr_active;
        this.clockQrLastToken.set(null);
        this.settings.update((s) =>
          s
            ? {
                ...s,
                clock_qr_active: r.clock_qr_active,
                clock_qr_downloadable: r.clock_qr_downloadable ?? false,
              }
            : s,
        );
        this.success.set(this.translate.instant('SETTINGS.CLOCK_QR_DISABLED'));
        this.scheduleSuccessDismiss();
        this.clockQrBusy.set(false);
      },
      error: (err) => {
        this.error.set(err?.error?.detail || 'Could not disable clock QR.');
        this.clockQrBusy.set(false);
      },
    });
  }

  saveClockQrLocationVerify(): void {
    this.api
      .updateTenantSettings({ clock_qr_location_verify: !!this.formData.clock_qr_location_verify })
      .subscribe({
        next: (updated) => {
          this.settings.set(updated);
          this.success.set(this.translate.instant('SETTINGS.SAVE_CHANGES'));
          this.scheduleSuccessDismiss();
        },
        error: () => this.error.set('Could not save clock location option.'),
      });
  }

  copyClockQrToken(): void {
    const t = this.clockQrLastToken();
    if (!t || !navigator.clipboard?.writeText) return;
    navigator.clipboard.writeText(t).catch(() => {});
  }

  /** Guest join URL for reservation agent testing (#466). */
  reservationAgentJoinUrl(): string {
    const tid = this.settings()?.id ?? this.formData.id;
    const q = tid != null ? `?tenantId=${tid}` : '';
    return `/reservation-agent-pilot.html${q}`;
  }

  /** Full app URL encoded in the printable QR (same pattern as SETTINGS.CLOCK_QR_URL_HINT). */
  private clockInQrPrintPayloadUrl(): string | null {
    const token = this.clockQrLastToken();
    if (!token || typeof window === 'undefined') return null;
    const origin = window.location.origin.replace(/\/$/, '');
    return `${origin}/my-shift?clock_qr=${encodeURIComponent(token)}`;
  }

  async downloadClockQrForPrinting(): Promise<void> {
    const payload = this.clockInQrPrintPayloadUrl();
    if (!payload || !this.settings()?.clock_qr_active) return;
    this.clockQrDownloadBusy.set(true);
    this.error.set(null);
    try {
      const QR = await import('qrcode');
      const dataUrl = await QR.toDataURL(payload, {
        width: 1200,
        margin: 2,
        errorCorrectionLevel: 'M',
        color: { dark: '#000000', light: '#ffffff' },
      });
      const blob = await (await fetch(dataUrl)).blob();
      const tid = this.settings()?.id;
      const suffix = tid != null && tid > 0 ? String(tid) : 'tenant';
      const a = document.createElement('a');
      const objectUrl = URL.createObjectURL(blob);
      a.href = objectUrl;
      a.download = `staff-clock-in-qr-${suffix}.png`;
      a.rel = 'noopener';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(objectUrl);
    } catch {
      this.error.set(this.translate.instant('SETTINGS.CLOCK_QR_DOWNLOAD_FAILED'));
    } finally {
      this.clockQrDownloadBusy.set(false);
    }
  }

  loadOnboardingChecklist(): void {
    this.api.getOnboardingChecklist().subscribe({
      next: (c) => this.onboardingChecklist.set(c),
      error: () => this.onboardingChecklist.set(null),
    });
  }

  setupItemLabel(id: string): string {
    return `ONBOARDING_CHECKLIST.ITEM_${id.replace(/-/g, '_').toUpperCase()}`;
  }

  onSetupItemClick(event: Event, link: string): void {
    event.preventDefault();
    const [path, hash] = (link || '').split('#');
    if (path === '/settings' || path === '' || !path) {
      const section = this.resolveSectionId(hash) ?? 'general';
      this.selectSection(section, true);
      return;
    }
    void this.router.navigateByUrl(link.startsWith('/') ? link : `/${link}`);
  }

  dismissChecklistFromSetup(): void {
    this.api.dismissOnboardingChecklist().subscribe({
      next: () => this.loadOnboardingChecklist(),
    });
  }

  undismissChecklist(): void {
    this.api.undismissOnboardingChecklist().subscribe({
      next: () => this.loadOnboardingChecklist(),
    });
  }
}
