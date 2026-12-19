import { Component, OnInit, computed, inject, input, signal, ChangeDetectionStrategy } from '@angular/core';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { ApiService } from '../services/api.service';
import { CustomDomainContext } from '../services/custom-domain-context.service';
import { LanguagePickerComponent } from './language-picker.component';
import {
  normalizeHex6,
  pickContrastingForeground,
} from './public-brand-colors';

export type PublicGuestNavKey =
  | 'home'
  | 'about'
  | 'menu'
  | 'book'
  | 'waitlist'
  | 'delivery'
  | 'loyalty'
  | 'feedback'
  | 'careers';

/**
 * Sticky tenant chrome for public guest pages (#376 / #364).
 * Compact branding plus links; language picker stays visible while the guest scrolls.
 * Ink colour follows wash luminance so light tenant backgrounds stay readable (#411).
 */
@Component({
  selector: 'app-public-guest-header',
  standalone: true,
  imports: [RouterLink, TranslatePipe, TranslateDirective, LanguagePickerComponent],
  template: `
    @if (tenantId() > 0) {
      <header
        class="public-guest-header"
        data-testid="public-guest-header"
        [style.--hero-header-fg]="headerFg()"
        [attr.data-header-ink]="headerInkMode()"
      >
        <a
          class="public-guest-header__brand"
          [routerLink]="simpleNav() ? ['/site', menuLinkRef()] : ['/public-menu', menuLinkRef()]"
          [attr.title]="name()"
        >
          @if (logoSafe()) {
            <img class="public-guest-header__logo" [src]="logoSafe()" [alt]="name()" />
          }
          @if (name()) {
            <span class="public-guest-header__name">{{ name() }}</span>
          }
        </a>
        <nav class="public-guest-header__nav" [attr.aria-label]="'PUBLIC_GUEST_NAV.ARIA' | translate">
          @if (simpleNav()) {
            <a
              [routerLink]="['/site', menuLinkRef()]"
              class="public-guest-header__link"
              [class.is-active]="activePage() === 'home'"
              data-testid="public-guest-nav-home"
            >
              {{ 'PUBLIC_GUEST_NAV.HOME' | translate }}
            </a>
            <a
              [routerLink]="['/public-menu', menuLinkRef()]"
              class="public-guest-header__link"
              [class.is-active]="activePage() === 'menu'"
              data-testid="public-guest-nav-menu"
            >
              {{ 'PUBLIC_GUEST_NAV.MENU' | translate }}
            </a>
            @if (showAboutNav()) {
              <a
                [routerLink]="['/site', menuLinkRef(), 'about']"
                class="public-guest-header__link"
                [class.is-active]="activePage() === 'about'"
                data-testid="public-guest-nav-about"
              >
                {{ 'PUBLIC_GUEST_NAV.ABOUT' | translate }}
              </a>
            }
            @if (showBookNav()) {
              <a
                [routerLink]="bookRouterLink()"
                class="public-guest-header__link"
                [class.is-active]="activePage() === 'book'"
                data-testid="public-guest-nav-book"
              >
                {{ 'PUBLIC_GUEST_NAV.BOOK' | translate }}
              </a>
            }
            @if (showWaitlistNav()) {
              <a
                [routerLink]="['/waitlist', tenantId()]"
                class="public-guest-header__link"
                [class.is-active]="activePage() === 'waitlist'"
                data-testid="public-guest-nav-waitlist"
              >
                {{ 'PUBLIC_GUEST_NAV.WAITLIST' | translate }}
              </a>
            }
          } @else {
            <a
              [routerLink]="['/public-menu', menuLinkRef()]"
              class="public-guest-header__link"
              [class.is-active]="activePage() === 'menu'"
              data-testid="public-guest-nav-menu"
            >
              {{ 'PUBLIC_GUEST_NAV.MENU' | translate }}
            </a>
            <a
              [routerLink]="bookRouterLink()"
              class="public-guest-header__link"
              [class.is-active]="activePage() === 'book'"
              data-testid="public-guest-nav-book"
            >
              {{ 'PUBLIC_GUEST_NAV.BOOK' | translate }}
            </a>
            <a
              [routerLink]="['/waitlist', tenantId()]"
              class="public-guest-header__link"
              [class.is-active]="activePage() === 'waitlist'"
              data-testid="public-guest-nav-waitlist"
            >
              {{ 'PUBLIC_GUEST_NAV.WAITLIST' | translate }}
            </a>
            <a
              [routerLink]="['/delivery', tenantId()]"
              class="public-guest-header__link"
              [class.is-active]="activePage() === 'delivery'"
              data-testid="public-guest-nav-delivery"
            >
              {{ 'PUBLIC_GUEST_NAV.DELIVERY' | translate }}
            </a>
            <a
              [routerLink]="['/loyalty', tenantId()]"
              class="public-guest-header__link"
              [class.is-active]="activePage() === 'loyalty'"
              data-testid="public-guest-nav-loyalty"
            >
              {{ 'PUBLIC_GUEST_NAV.LOYALTY' | translate }}
            </a>
            <a
              [routerLink]="['/feedback', tenantId()]"
              class="public-guest-header__link"
              [class.is-active]="activePage() === 'feedback'"
              data-testid="public-guest-nav-feedback"
            >
              {{ 'PUBLIC_GUEST_NAV.FEEDBACK' | translate }}
            </a>
            @if (showCareersNav()) {
              <a
                [routerLink]="['/careers', tenantId()]"
                class="public-guest-header__link"
                [class.is-active]="activePage() === 'careers'"
                data-testid="public-guest-nav-careers"
              >
                {{ 'PUBLIC_GUEST_NAV.CAREERS' | translate }}
              </a>
            }
          }
        </nav>
        <app-language-picker class="public-guest-header__lang"></app-language-picker>
      </header>
    }
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: `
    :host {
      display: block;
      position: sticky;
      top: 0;
      z-index: 40;
    }

    .public-guest-header {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      min-height: 3.25rem;
      padding: calc(0.35rem + env(safe-area-inset-top, 0px)) 0.75rem 0.35rem;
      background: var(--hero-header-bg, var(--color-primary, #d35233));
      color: var(--hero-header-fg, #ffffff);
      box-shadow: 0 2px 10px rgba(0, 0, 0, 0.18);
    }

    .public-guest-header__brand {
      display: flex;
      align-items: center;
      gap: 0.45rem;
      min-width: 0;
      flex: 0 1 auto;
      color: inherit;
      text-decoration: none;
    }

    .public-guest-header__logo {
      width: 2rem;
      height: 2rem;
      object-fit: contain;
      border-radius: 0.4rem;
      background: #fff;
      flex-shrink: 0;
    }

    .public-guest-header__name {
      font-weight: 600;
      font-size: 0.875rem;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 9rem;
    }

    .public-guest-header__nav {
      display: flex;
      align-items: center;
      gap: 0.15rem;
      flex: 1 1 auto;
      min-width: 0;
      /* Wide: single row may scroll as last resort; narrow wraps (see #649). */
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
      scrollbar-width: thin;
    }

    .public-guest-header__link {
      flex-shrink: 0;
      padding: 0.3rem 0.55rem;
      border-radius: 999px;
      color: color-mix(in srgb, var(--hero-header-fg, #ffffff) 92%, transparent);
      text-decoration: none;
      font-size: 0.75rem;
      font-weight: 500;
      white-space: nowrap;
    }

    .public-guest-header__link.is-active {
      background: color-mix(in srgb, var(--hero-header-fg, #ffffff) 22%, transparent);
      color: var(--hero-header-fg, #ffffff);
      font-weight: 650;
    }

    .public-guest-header__lang {
      flex-shrink: 0;
      margin-left: auto;
    }

    :host ::ng-deep .public-guest-header__lang .language-select {
      background: rgba(255, 255, 255, 0.95);
      border-color: transparent;
      font-size: 0.75rem;
      padding: 0.25rem 0.5rem;
      min-width: 4.5rem;
      border-radius: 999px;
    }

    .public-guest-header[data-header-ink='dark'] ::ng-deep .public-guest-header__lang .language-select {
      background: rgba(255, 255, 255, 0.88);
      box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.12);
    }

    /* #649: on mobile, put nav on its own full-width row and wrap so labels
       (Delivery / Loyalty / …) are never mid-word clipped by hidden overflow. */
    @media (max-width: 720px) {
      .public-guest-header {
        flex-wrap: wrap;
        row-gap: 0.2rem;
      }

      .public-guest-header__brand {
        flex: 1 1 auto;
      }

      .public-guest-header__nav {
        flex: 1 1 100%;
        order: 3;
        overflow-x: visible;
        overflow-y: visible;
        flex-wrap: wrap;
        gap: 0.15rem 0.1rem;
        padding-bottom: 0.1rem;
      }

      .public-guest-header__link {
        padding: 0.25rem 0.45rem;
      }

      .public-guest-header__lang {
        margin-left: auto;
      }
    }

    @media (max-width: 480px) {
      .public-guest-header__name {
        max-width: 5.5rem;
      }
    }
  `,
})
export class PublicGuestHeaderComponent implements OnInit {
  private api = inject(ApiService);
  private sanitizer = inject(DomSanitizer);
  private customDomain = inject(CustomDomainContext);

  tenantId = input(0);
  /** Optional /public-menu path segment (slug preferred). Defaults to tenantId. */
  publicMenuRef = input<string | number | null>(null);
  /** Optional public_slug for /{slug}/book (#415). */
  publicBookSlug = input<string | null>(null);
  tenantName = input<string | null>(null);
  logoUrl = input<string | null>(null);
  /** Tenant public wash hex; when set, drives nav ink contrast (#411). */
  headerBackgroundColor = input<string | null>(null);
  /** Show Trabaja con nosotros nav when owner enabled careers (#447). */
  careersEnabled = input(false);
  /** Storefront pages force the simple BYOD nav even on platform host paths. */
  forceSimpleNav = input(false);
  activePage = input<PublicGuestNavKey>('book');

  private fetchedName = signal<string | null>(null);
  private fetchedCareersEnabled = signal(false);
  private fetchedLogo = signal<string | null>(null);
  private fetchedBg = signal<string | null>(null);
  private fetchedMenuRef = signal<string | number | null>(null);
  private fetchedBookSlug = signal<string | null>(null);
  private fetchedNavAbout = signal<boolean | null>(null);
  private fetchedNavBook = signal<boolean | null>(null);
  private fetchedNavWaitlist = signal<boolean | null>(null);

  name = computed(() => this.tenantName()?.trim() || this.fetchedName() || '');
  menuLinkRef = computed(
    () => this.publicMenuRef() ?? this.fetchedMenuRef() ?? this.tenantId(),
  );
  bookRouterLink = computed((): (string | number)[] => {
    const slug =
      this.publicBookSlug()?.trim() || this.fetchedBookSlug()?.trim() || '';
    if (slug) return ['/', slug, 'book'];
    return ['/book', this.tenantId()];
  });
  logoSafe = computed((): SafeResourceUrl | null => {
    const url = this.logoUrl() || this.fetchedLogo();
    if (!url) return null;
    return this.sanitizer.bypassSecurityTrustResourceUrl(url);
  });

  private resolvedBg = computed(
    () =>
      normalizeHex6(this.headerBackgroundColor()) ||
      normalizeHex6(this.fetchedBg()),
  );

  headerFg = computed(() => pickContrastingForeground(this.resolvedBg()));

  headerInkMode = computed(() =>
    this.headerFg() === '#ffffff' ? 'light' : 'dark',
  );

  /** Effective careers nav flag: explicit input or fetched from public tenant. */
  showCareersNav = computed(() => this.careersEnabled() || this.fetchedCareersEnabled());

  simpleNav = computed(
    () => this.forceSimpleNav() || this.customDomain.storefrontOnThisHost(),
  );

  showAboutNav = computed(() => {
    if (this.customDomain.resolution()?.storefront_nav_about === false) return false;
    if (this.fetchedNavAbout() === false) return false;
    return true;
  });

  showBookNav = computed(() => {
    if (this.customDomain.resolution()?.storefront_nav_book === false) return false;
    if (this.fetchedNavBook() === false) return false;
    return true;
  });

  showWaitlistNav = computed(() => {
    if (this.customDomain.resolution()?.storefront_nav_waitlist === false) return false;
    if (this.fetchedNavWaitlist() === false) return false;
    return true;
  });

  ngOnInit(): void {
    const id = this.tenantId();
    if (!id) return;
    const haveName = !!this.tenantName()?.trim();
    const haveLogo = !!this.logoUrl();
    const haveBg = !!normalizeHex6(this.headerBackgroundColor());
    const haveMenuRef =
      this.publicMenuRef() != null && String(this.publicMenuRef()).trim() !== '';
    const haveBookSlug = !!this.publicBookSlug()?.trim();
    // Always refresh public tenant when we need careers flag (unless parent already set true)
    if (haveName && haveLogo && haveBg && haveMenuRef && haveBookSlug && this.careersEnabled()) {
      return;
    }
    this.api.getPublicTenant(id).subscribe({
      next: (t) => {
        if (!haveName) this.fetchedName.set(t.name);
        if (!haveLogo) {
          this.fetchedLogo.set(this.api.getTenantLogoUrl(t.logo_filename ?? undefined, t.id));
        }
        if (!haveBg) {
          this.fetchedBg.set(t.public_background_color ?? null);
        }
        const slug = t.public_slug?.trim();
        this.fetchedMenuRef.set(slug || t.id);
        if (!haveBookSlug) this.fetchedBookSlug.set(slug || null);
        this.fetchedCareersEnabled.set(!!t.careers_enabled);
        this.fetchedNavAbout.set(t.storefront_nav_about !== false);
        this.fetchedNavBook.set(t.storefront_nav_book !== false);
        this.fetchedNavWaitlist.set(t.storefront_nav_waitlist !== false);
      },
      error: () => {
        /* Parent pages already show load errors. */
      },
    });
  }
}
