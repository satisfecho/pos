import { Component, inject, OnInit, signal, ChangeDetectionStrategy } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { ApiService, PlatformTenantDetail } from '../services/api.service';
import { sanitizeLandingPath } from '../shared/signup-attribution';

@Component({
  selector: 'app-platform-tenant-detail',
  standalone: true,
  imports: [RouterLink, TranslatePipe, TranslateDirective],
  template: `
    <div class="platform-page">
      <header class="platform-header">
        <div>
          <a routerLink="/platform" class="platform-back">{{ 'PLATFORM_DASHBOARD.BACK_TO_OVERVIEW' | translate }}</a>
          @if (tenant()) {
            <h1>{{ tenant()!.name }}</h1>
            <p class="platform-subtitle">{{ 'PLATFORM_DASHBOARD.TENANT_ID' | translate }} {{ tenant()!.id }}</p>
          }
        </div>
        <button type="button" class="btn-logout" (click)="logout()">
          {{ 'PLATFORM_DASHBOARD.LOGOUT' | translate }}
        </button>
      </header>

      @if (loading()) {
        <p class="platform-muted">{{ 'COMMON.LOADING' | translate }}</p>
      } @else if (error()) {
        <p class="platform-error">{{ error() | translate }}</p>
      } @else if (tenant()) {
        <section class="platform-section">
          <h2>{{ 'PLATFORM_DASHBOARD.CONTACT' | translate }}</h2>
          <dl class="detail-grid">
            <dt>{{ 'PLATFORM_DASHBOARD.OWNER_CONTACT' | translate }}</dt>
            <dd>
              @if (tenant()!.owner_email) {
                <a [href]="'mailto:' + tenant()!.owner_email">{{ tenant()!.owner_name || tenant()!.owner_email }}</a>
                @if (tenant()!.owner_name && tenant()!.owner_email) {
                  <span class="platform-muted"> ({{ tenant()!.owner_email }})</span>
                }
              } @else {
                <span class="platform-muted">{{ 'PLATFORM_DASHBOARD.NO_CONTACT' | translate }}</span>
              }
            </dd>
            <dt>{{ 'PLATFORM_DASHBOARD.BUSINESS_EMAIL' | translate }}</dt>
            <dd>
              @if (tenant()!.tenant_email) {
                <a [href]="'mailto:' + tenant()!.tenant_email">{{ tenant()!.tenant_email }}</a>
              } @else {
                <span class="platform-muted">—</span>
              }
              <div class="platform-muted field-hint">{{ 'PLATFORM_DASHBOARD.BUSINESS_EMAIL_HINT' | translate }}</div>
            </dd>
            <dt>{{ 'PLATFORM_DASHBOARD.COL_PHONE' | translate }}</dt>
            <dd>{{ tenant()!.tenant_phone || '—' }}</dd>
            <dt>{{ 'PLATFORM_DASHBOARD.COL_CREATED' | translate }}</dt>
            <dd>{{ formatDate(tenant()!.created_at) }}</dd>
            <dt>{{ 'PLATFORM_DASHBOARD.COL_SIGNUP_SOURCE' | translate }}</dt>
            <dd>
              @if (tenant()!.signup_source_category) {
                {{ ('PLATFORM_DASHBOARD.ATTR_CAT_' + tenant()!.signup_source_category!.toUpperCase()) | translate }}
              } @else {
                —
              }
            </dd>
            <dt>{{ 'PLATFORM_DASHBOARD.COL_REFERRER' | translate }}</dt>
            <dd>{{ tenant()!.signup_referrer_host || '—' }}</dd>
            <dt>{{ 'PLATFORM_DASHBOARD.ATTR_LANDING' | translate }}</dt>
            <dd class="cell-ellipsis" [title]="landingPath() || ''">
              {{ landingPath() || '—' }}
            </dd>
            <dt>utm_source</dt>
            <dd>{{ tenant()!.signup_utm_source || '—' }}</dd>
            <dt>utm_medium</dt>
            <dd>{{ tenant()!.signup_utm_medium || '—' }}</dd>
            <dt>utm_campaign</dt>
            <dd>{{ tenant()!.signup_utm_campaign || '—' }}</dd>
            @if (tenant()!.address) {
              <dt>{{ 'PLATFORM_DASHBOARD.ADDRESS' | translate }}</dt>
              <dd>{{ tenant()!.address }}</dd>
            }
            @if (tenant()!.website) {
              <dt>{{ 'PLATFORM_DASHBOARD.WEBSITE' | translate }}</dt>
              <dd>
                <a [href]="externalHref(tenant()!.website!)" target="_blank" rel="noopener noreferrer">
                  {{ tenant()!.website }}
                </a>
              </dd>
            }
          </dl>
        </section>

        <section class="platform-section">
          <h2>{{ 'PLATFORM_DASHBOARD.STATS' | translate }}</h2>
          <div class="metrics-grid">
            <article class="metric-card">
              <h3>{{ 'PLATFORM_DASHBOARD.COL_PRODUCTS' | translate }}</h3>
              <p class="metric-value">{{ tenant()!.product_count }}</p>
            </article>
            <article class="metric-card">
              <h3>{{ 'PLATFORM_DASHBOARD.COL_TABLES' | translate }}</h3>
              <p class="metric-value">{{ tenant()!.table_count }}</p>
            </article>
            <article class="metric-card">
              <h3>{{ 'PLATFORM_DASHBOARD.COL_USERS' | translate }}</h3>
              <p class="metric-value">{{ tenant()!.user_count }}</p>
            </article>
            <article class="metric-card">
              <h3>{{ 'PLATFORM_DASHBOARD.COL_ORDERS' | translate }}</h3>
              <p class="metric-value">{{ tenant()!.order_count }}</p>
            </article>
            <article class="metric-card">
              <h3>{{ 'PLATFORM_DASHBOARD.COL_RESERVATIONS' | translate }}</h3>
              <p class="metric-value">{{ tenant()!.reservation_count }}</p>
            </article>
          </div>
        </section>

        <section class="platform-section">
          <h2>{{ 'PLATFORM_DASHBOARD.PUBLIC_PAGES' | translate }}</h2>
          <p class="platform-muted section-hint">{{ 'PLATFORM_DASHBOARD.PUBLIC_PAGES_HINT' | translate }}</p>
          <div class="link-row">
            <a [href]="publicUrl('public-menu')" target="_blank" rel="noopener noreferrer" class="link-btn">
              {{ 'PLATFORM_DASHBOARD.LINK_PUBLIC_MENU' | translate }}
            </a>
            <a [href]="publicUrl('book')" target="_blank" rel="noopener noreferrer" class="link-btn">
              {{ 'PLATFORM_DASHBOARD.LINK_BOOK' | translate }}
            </a>
            <a [href]="publicUrl('waitlist')" target="_blank" rel="noopener noreferrer" class="link-btn">
              {{ 'PLATFORM_DASHBOARD.LINK_WAITLIST' | translate }}
            </a>
            <a [href]="publicUrl('delivery')" target="_blank" rel="noopener noreferrer" class="link-btn">
              {{ 'PLATFORM_DASHBOARD.LINK_DELIVERY' | translate }}
            </a>
          </div>
        </section>

        <section class="platform-section">
          <h2>{{ 'PLATFORM_DASHBOARD.STAFF_CONTACTS' | translate }}</h2>
          @if (tenant()!.staff_users.length === 0) {
            <p class="platform-muted">{{ 'PLATFORM_DASHBOARD.NO_STAFF' | translate }}</p>
          } @else {
            <table class="platform-table">
              <thead>
                <tr>
                  <th>{{ 'PLATFORM_DASHBOARD.COL_NAME' | translate }}</th>
                  <th>{{ 'PLATFORM_DASHBOARD.COL_EMAIL' | translate }}</th>
                  <th>{{ 'PLATFORM_DASHBOARD.COL_ROLE' | translate }}</th>
                  <th>{{ 'PLATFORM_DASHBOARD.COL_LOGIN_COUNT' | translate }}</th>
                  <th>{{ 'PLATFORM_DASHBOARD.COL_LAST_LOGIN' | translate }}</th>
                </tr>
              </thead>
              <tbody>
                @for (u of tenant()!.staff_users; track u.email) {
                  <tr>
                    <td>{{ u.full_name || '—' }}</td>
                    <td><a [href]="'mailto:' + u.email">{{ u.email }}</a></td>
                    <td>{{ u.role }}</td>
                    <td data-testid="staff-login-count">{{ u.login_count ?? 0 }}</td>
                    <td data-testid="staff-last-login">
                      @if (u.last_login_at) {
                        {{ formatDate(u.last_login_at) }}
                      } @else {
                        <span class="platform-muted">—</span>
                      }
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          }
        </section>
      }
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [`
    .platform-page {
      min-height: 100vh;
      padding: var(--space-6);
      background: var(--color-bg);
      color: var(--color-text);
      max-width: 1100px;
      margin: 0 auto;
    }
    .platform-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: var(--space-4);
      margin-bottom: var(--space-6);
    }
    .platform-back {
      display: inline-block;
      margin-bottom: var(--space-2);
      font-size: 0.875rem;
      color: var(--color-primary);
      text-decoration: none;
    }
    .platform-header h1 { font-size: 1.5rem; font-weight: 600; margin: 0; }
    .platform-subtitle { color: var(--color-text-muted); font-size: 0.9375rem; margin: var(--space-1) 0 0; }
    .btn-logout {
      padding: var(--space-2) var(--space-4);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      background: var(--color-surface);
      cursor: pointer;
    }
    .platform-section { margin-bottom: var(--space-8); }
    .platform-section h2 { font-size: 1.125rem; margin-bottom: var(--space-3); }
    .section-hint { margin: 0 0 var(--space-3); font-size: 0.875rem; }
    .detail-grid {
      display: grid;
      grid-template-columns: minmax(140px, 200px) 1fr;
      gap: var(--space-2) var(--space-4);
      background: var(--color-surface);
      border-radius: var(--radius-md);
      padding: var(--space-4);
    }
    .detail-grid dt { font-weight: 500; color: var(--color-text-muted); margin: 0; }
    .detail-grid dd { margin: 0; }
    .field-hint { margin-top: var(--space-1); font-size: 0.8125rem; }
    .metrics-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: var(--space-4);
    }
    .metric-card {
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      padding: var(--space-4);
      box-shadow: var(--shadow-sm);
    }
    .metric-card h3 {
      font-size: 0.8125rem;
      font-weight: 500;
      color: var(--color-text-muted);
      margin: 0 0 var(--space-2);
    }
    .metric-value { font-size: 1.5rem; font-weight: 600; margin: 0; }
    .link-row { display: flex; flex-wrap: wrap; gap: var(--space-3); }
    .link-btn {
      display: inline-block;
      padding: var(--space-2) var(--space-4);
      border-radius: var(--radius-md);
      background: var(--color-primary);
      color: #fff;
      text-decoration: none;
      font-size: 0.875rem;
    }
    .platform-table {
      width: 100%;
      border-collapse: collapse;
      background: var(--color-surface);
      border-radius: var(--radius-md);
      overflow: hidden;
    }
    .platform-table th,
    .platform-table td {
      padding: var(--space-3) var(--space-4);
      text-align: left;
      border-bottom: 1px solid var(--color-border);
      font-size: 0.875rem;
    }
    .platform-table th { background: var(--color-bg); font-weight: 500; }
    .platform-muted { color: var(--color-text-muted); }
    .platform-error { color: var(--color-error); }
  `]
})
export class PlatformTenantDetailComponent implements OnInit {
  private api = inject(ApiService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);

  tenant = signal<PlatformTenantDetail | null>(null);
  loading = signal(true);
  error = signal('');

  ngOnInit(): void {
    const id = Number(this.route.snapshot.paramMap.get('tenantId'));
    if (!Number.isFinite(id) || id <= 0) {
      this.error.set('PLATFORM_DASHBOARD.TENANT_NOT_FOUND');
      this.loading.set(false);
      return;
    }
    this.api.getPlatformTenant(id).subscribe({
      next: (t) => {
        this.tenant.set(t);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('PLATFORM_DASHBOARD.TENANT_NOT_FOUND');
        this.loading.set(false);
      },
    });
  }

  landingPath(): string {
    return sanitizeLandingPath(this.tenant()?.signup_landing_path) || '';
  }

  formatDate(iso: string): string {
    try {
      return new Date(iso).toLocaleString();
    } catch {
      return iso;
    }
  }

  /** Absolute http(s) href; bare domains like SATISFECHO.DE/... become https://... */
  externalHref(raw: string): string {
    const value = (raw || '').trim();
    if (!value) return value;
    if (/^[a-z][a-z0-9+.-]*:/i.test(value)) return value;
    if (value.startsWith('//')) return `https:${value}`;
    return `https://${value}`;
  }

  publicUrl(segment: string): string {
    const t = this.tenant();
    const id = t?.id;
    if (!id || typeof window === 'undefined') return `/${segment}/${id ?? ''}`;
    // Prefer slug booking path; keep public-menu / waitlist / delivery on numeric id
    // so operators get stable links like /public-menu/141.
    if (segment === 'book' && t?.public_slug?.trim()) {
      return `${window.location.origin}/${t.public_slug.trim()}/book`;
    }
    return `${window.location.origin}/${segment}/${id}`;
  }

  logout(): void {
    this.api.logout().subscribe(() => this.router.navigate(['/platform/login']));
  }
}
