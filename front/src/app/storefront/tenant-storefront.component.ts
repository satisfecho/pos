import {
  Component,
  DestroyRef,
  OnInit,
  afterNextRender,
  computed,
  inject,
  signal,
  ChangeDetectionStrategy,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { DomSanitizer, SafeResourceUrl, SafeStyle, Title } from '@angular/platform-browser';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import { merge } from 'rxjs';
import { ApiService, TenantSummary } from '../services/api.service';
import { PublicGuestHeaderComponent } from '../shared/public-guest-header.component';
import { LegalLinksComponent } from '../shared/legal-links.component';
import { resolvePublicPrimaryColor } from '../shared/public-brand-colors';
import { publicBookRouterLink } from '../shared/public-book-path';
import { publicMenuTenantRef } from '../shared/public-menu-path';
import { LanguageService } from '../services/language.service';

@Component({
  selector: 'app-tenant-storefront',
  standalone: true,
  imports: [RouterLink, TranslatePipe, TranslateDirective, PublicGuestHeaderComponent, LegalLinksComponent],
  templateUrl: './tenant-storefront.component.html',
  changeDetection: ChangeDetectionStrategy.Eager,
  styleUrls: ['../book/book.component.scss', './tenant-storefront.component.scss'],
})
export class TenantStorefrontComponent implements OnInit {
  readonly resolvePublicPrimaryColor = resolvePublicPrimaryColor;
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private api = inject(ApiService);
  private translate = inject(TranslateService);
  private language = inject(LanguageService);
  private sanitizer = inject(DomSanitizer);
  private title = inject(Title);
  private destroyRef = inject(DestroyRef);

  tenantId = signal(0);
  tenant = signal<TenantSummary | null>(null);
  logoUrl = signal<string | null>(null);
  loading = signal(true);
  errorKind = signal<'invalid_tenant' | 'tenant_not_found' | null>(null);
  page = signal<'home' | 'about'>('home');

  displayName = computed(() => this.tenant()?.name?.trim() || '');
  description = computed(() => this.tenant()?.description?.trim() || '');
  showAbout = computed(() => this.tenant()?.storefront_nav_about !== false);
  showBook = computed(() => this.tenant()?.storefront_nav_book !== false);
  showWaitlist = computed(() => this.tenant()?.storefront_nav_waitlist !== false);

  constructor() {
    afterNextRender(() => this.updateDocumentTitle());
  }

  ngOnInit(): void {
    const langParam = this.route.snapshot.queryParamMap.get('lang');
    if (langParam?.trim()) {
      this.language.setLanguage(langParam.trim());
    }

    merge(
      this.translate.onLangChange,
      this.translate.onTranslationChange,
      this.translate.onFallbackLangChange,
      this.route.paramMap,
      this.route.url,
    )
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => {
        this.syncPage();
        this.updateDocumentTitle();
      });

    this.syncPage();
    const refParam = (this.route.snapshot.paramMap.get('tenantRef') || '').trim();
    if (!refParam) {
      this.errorKind.set('invalid_tenant');
      this.loading.set(false);
      this.updateDocumentTitle();
      return;
    }
    const numericId = /^\d+$/.test(refParam) ? parseInt(refParam, 10) : NaN;
    if (Number.isFinite(numericId) && numericId >= 1) {
      this.tenantId.set(numericId);
    }

    this.api.getPublicTenant(refParam).subscribe({
      next: (t) => {
        this.tenant.set(t);
        this.tenantId.set(t.id);
        this.logoUrl.set(this.api.getTenantLogoUrl(t.logo_filename ?? undefined, t.id));
        const canonical = String(publicMenuTenantRef(t));
        if (canonical && canonical !== refParam) {
          const about = this.page() === 'about';
          void this.router.navigate(about ? ['/site', canonical, 'about'] : ['/site', canonical], {
            replaceUrl: true,
            queryParamsHandling: 'preserve',
          });
        }
        this.loading.set(false);
        this.updateDocumentTitle();
      },
      error: () => {
        this.errorKind.set('tenant_not_found');
        this.loading.set(false);
        this.updateDocumentTitle();
      },
    });
  }

  private syncPage(): void {
    const url = (this.router.url || '').split('?')[0];
    this.page.set(/\/about\/?$/.test(url) ? 'about' : 'home');
  }

  headerBackgroundStyle(): SafeStyle | null {
    const fn = this.tenant()?.header_background_filename;
    const tid = this.tenantId();
    if (!fn || !tid) return null;
    const url = this.api.getTenantHeaderBackgroundUrl(fn, tid);
    if (!url) return null;
    return this.sanitizer.bypassSecurityTrustStyle(`url("${url}")`);
  }

  getLogoSafeUrl(url: string | null): SafeResourceUrl | string {
    if (!url) return '';
    return this.sanitizer.bypassSecurityTrustResourceUrl(url);
  }

  menuRef(): string | number {
    const t = this.tenant();
    if (!t) return this.tenantId();
    return publicMenuTenantRef(t);
  }

  bookLink(): (string | number)[] {
    const t = this.tenant();
    if (!t) return ['/book', this.tenantId()];
    return publicBookRouterLink(t);
  }

  private updateDocumentTitle(): void {
    const name = this.displayName();
    const about = this.page() === 'about';
    if (about) {
      this.title.setTitle(name ? `${name}` : 'About');
    } else {
      this.title.setTitle(name || 'Menu');
    }
  }
}
