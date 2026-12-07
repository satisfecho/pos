import { Injectable, inject } from '@angular/core';
import { DOCUMENT } from '@angular/common';
import { Meta, Title } from '@angular/platform-browser';
import { NavigationEnd, Router } from '@angular/router';
import { filter, Subscription } from 'rxjs';
import {
  SEO_BRAND,
  SEO_CANONICAL_ORIGIN,
  SEO_DEFAULT_DESCRIPTION,
  SEO_OG_LOCALE,
  getSeoEntryByPath,
  normalizeSeoPath,
  resolveSeoCopy,
  type SeoRegistryEntry,
} from '../seo/seo-registry';
import {
  MARKETING_SEO_LOCALES,
  hreflangAlternates,
  isMarketingSeoLocale,
  localizedMarketingPath,
  splitMarketingLocalePath,
  type MarketingSeoLocale,
} from '../seo/marketing-locale';
import { environment } from '../../environments/environment';

export interface SeoPageConfig {
  title: string;
  description: string;
  /** Path without origin, e.g. `/features`. Empty string = home. */
  path: string;
  /** When true, set robots noindex,nofollow. */
  noindex?: boolean;
  /** Marketing locale for html[lang] + og:locale (#514). */
  locale?: MarketingSeoLocale | null;
}

const OG_IMAGE_PATH = '/og-image.png';

/** Path prefixes that should not be indexed (staff / auth shells). */
const NOINDEX_PREFIXES = [
  '/login',
  '/forgot-password',
  '/reset-password',
  '/paywall',
  '/dashboard',
  '/my-shift',
  '/talk',
  '/products',
  '/catalog',
  '/tables',
  '/staff/',
  '/customers',
  '/kitchen',
  '/bar',
  '/settings',
  '/users',
  '/contracts',
  '/inventory',
  '/reports',
  '/working-plan',
  '/reservations',
  '/guest-feedback',
  '/provider',
  '/courier',
  '/platform',
  '/customer',
  '/account',
];

/**
 * Guest transactional / token-bearing flows - always noindex (#515).
 * These stay Allow in robots.txt so crawlers can fetch them; robots/noindex are not ACL.
 */
const TRANSACTIONAL_NOINDEX_PREFIXES = [
  '/reservation',
  '/loyalty/card/',
  '/menu/',
  '/display/',
];

/** Exact transactional paths (not only prefixes). */
const TRANSACTIONAL_NOINDEX_EXACT = ['/reservation', '/loyalty'];

/** Suffixes under intentional storefront prefixes that are still transactional. */
const TRANSACTIONAL_STOREFRONT_SUFFIXES = ['/payment-success', '/track'];

/**
 * Intentionally published restaurant storefronts that may be indexed (#515).
 * Tenant id / public_slug URLs only - not token-bearing reservation/order links.
 */
const INDEXABLE_STOREFRONT_PREFIXES = [
  '/book/',
  '/public-menu/',
  '/delivery/',
  '/waitlist/',
  '/feedback/',
  '/careers/',
  '/loyalty/',
];

/** /{public_slug}/book (#415) — not a fixed prefix. */
const SLUG_BOOK_PATH = /^\/[^/]+\/book$/;

@Injectable({ providedIn: 'root' })
export class SeoService {
  private readonly title = inject(Title);
  private readonly meta = inject(Meta);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);
  private sub?: Subscription;

  /** Call once from App bootstrap. */
  start(): void {
    this.applyForUrl(this.router.url);
    this.sub = this.router.events
      .pipe(filter((e): e is NavigationEnd => e instanceof NavigationEnd))
      .subscribe((e) => this.applyForUrl(e.urlAfterRedirects));
  }

  stop(): void {
    this.sub?.unsubscribe();
    this.sub = undefined;
  }

  /** Public /features/:slug or /news/:slug detail pages (locale-aware meta #514). */
  applyFeatureDetail(path: string, title: string, description: string): void {
    const origin = this.canonicalOrigin();
    const routerLocale = splitMarketingLocalePath(normalizeSeoPath(this.router.url)).locale;
    const rest = splitMarketingLocalePath(normalizeSeoPath(path)).locale
      ? splitMarketingLocalePath(normalizeSeoPath(path)).rest
      : normalizeSeoPath(path);
    const locale = routerLocale ?? splitMarketingLocalePath(normalizeSeoPath(path)).locale;
    const canonicalPath = locale ? localizedMarketingPath(locale, rest) : rest;
    this.applyTags({ title, description, path: canonicalPath, locale }, origin);
    this.setHreflang(origin, rest);
  }

  applyForUrl(rawUrl: string): void {
    const path = normalizeSeoPath(rawUrl);
    const origin = this.canonicalOrigin();
    const { locale, rest } = splitMarketingLocalePath(path);

    if (this.forceEnvironmentNoindex()) {
      // Dev/staging stay noindex, but still emit locale-aware marketing meta (#514)
      // so local checks match prerender expectations aside from robots.
      this.clearHreflang();
      const marketingDev = getSeoEntryByPath(path);
      if (marketingDev) {
        if (this.shouldDeferFeatureDetailMeta(marketingDev, locale)) {
          this.applyStructuralMarketing(marketingDev, locale, path, origin, true);
          return;
        }
        const cfg = this.fromRegistry(marketingDev, locale, path);
        this.applyTags({ ...cfg, noindex: true }, origin);
        return;
      }
      this.applyTags(
        {
          title: SEO_BRAND,
          description: SEO_DEFAULT_DESCRIPTION,
          path,
          noindex: true,
          locale,
        },
        origin,
      );
      return;
    }

    if (
      this.isNoindexPath(path) ||
      this.isNoindexPath(rest) ||
      this.isTransactionalNoindexPath(path) ||
      this.isTransactionalNoindexPath(rest)
    ) {
      this.clearHreflang();
      this.applyTags(
        {
          title: SEO_BRAND,
          description: SEO_DEFAULT_DESCRIPTION,
          path,
          noindex: true,
        },
        origin,
      );
      return;
    }

    const marketing = getSeoEntryByPath(path);
    if (marketing) {
      if (this.shouldDeferFeatureDetailMeta(marketing, locale)) {
        this.applyStructuralMarketing(marketing, locale, path, origin, !marketing.indexable);
        return;
      }
      const cfg = this.fromRegistry(marketing, locale, path);
      this.applyTags(cfg, origin);
      if (!cfg.noindex) {
        this.setHreflang(origin, rest);
      } else {
        this.clearHreflang();
      }
      return;
    }

    if (rest.startsWith('/features/') && rest.length > '/features/'.length) {
      this.meta.updateTag({ name: 'robots', content: 'index,follow' });
      const canon = this.canonicalMarketingPath(path);
      this.setCanonical(origin, canon);
      this.meta.updateTag({ property: 'og:url', content: this.absoluteUrl(origin, canon) });
      this.setHreflang(origin, rest);
      return;
    }

    if (rest.startsWith('/news/') && rest.length > '/news/'.length) {
      this.meta.updateTag({ name: 'robots', content: 'index,follow' });
      const canon = this.canonicalMarketingPath(path);
      this.setCanonical(origin, canon);
      this.meta.updateTag({ property: 'og:url', content: this.absoluteUrl(origin, canon) });
      this.setHreflang(origin, rest);
      return;
    }

    if (this.isIndexableStorefrontPath(path)) {
      this.clearHreflang();
      this.meta.updateTag({ name: 'robots', content: 'index,follow' });
      this.setCanonical(origin, path);
      this.meta.updateTag({ property: 'og:url', content: this.absoluteUrl(origin, path) });
      return;
    }

    if (path === '/404' || path.endsWith('/not-found')) {
      this.clearHreflang();
      this.applyTags(
        {
          title: `Page not found — ${SEO_BRAND}`,
          description: SEO_DEFAULT_DESCRIPTION,
          path,
          noindex: true,
        },
        origin,
      );
      return;
    }

    this.clearHreflang();
    this.applyTags(
      {
        title: SEO_BRAND,
        description: SEO_DEFAULT_DESCRIPTION,
        path,
        noindex: true,
      },
      origin,
    );
  }

  private fromRegistry(
    entry: SeoRegistryEntry,
    locale: MarketingSeoLocale | null,
    requestPath: string,
  ): SeoPageConfig {
    const path = locale
      ? localizedMarketingPath(locale, entry.path)
      : this.canonicalMarketingPath(requestPath);
    const copy = resolveSeoCopy(entry, locale);
    return {
      title: copy.title,
      description: copy.description,
      path,
      noindex: !entry.indexable,
      locale,
    };
  }

  /**
   * Feature detail meta is localized via FEATURE_DETAIL i18n in the page component (#514).
   * Registry rows stay English-only, so SeoService must not clobber translated title/description.
   */
  private shouldDeferFeatureDetailMeta(
    entry: SeoRegistryEntry,
    locale: MarketingSeoLocale | null,
  ): boolean {
    if (!entry.path.startsWith('/features/') || entry.path === '/features') return false;
    if (!locale || locale === 'en') return false;
    return !entry.localized?.[locale];
  }

  private applyStructuralMarketing(
    entry: SeoRegistryEntry,
    locale: MarketingSeoLocale | null,
    requestPath: string,
    origin: string,
    noindex: boolean,
  ): void {
    const path = locale
      ? localizedMarketingPath(locale, entry.path)
      : this.canonicalMarketingPath(requestPath);
    this.meta.updateTag({
      name: 'robots',
      content: noindex ? 'noindex,nofollow' : 'index,follow',
    });
    this.setCanonical(origin, path);
    this.setDocumentLang(locale);
    this.meta.updateTag({ property: 'og:url', content: this.absoluteUrl(origin, path) });
    if (locale) {
      this.meta.updateTag({ property: 'og:locale', content: SEO_OG_LOCALE[locale] });
    }
    if (!noindex) {
      this.setHreflang(origin, entry.path);
    } else {
      this.clearHreflang();
    }
  }

  /** Prefer locale-prefixed path; leave unprefixed only when not a marketing locale URL. */
  private canonicalMarketingPath(path: string): string {
    const { locale, rest } = splitMarketingLocalePath(path);
    if (locale) return localizedMarketingPath(locale, rest);
    return path;
  }

  /**
   * Canonical / OG / hreflang origin is always the configured production host (#515),
   * not the browser hostname (www vs apex, staging, LAN).
   */
  private canonicalOrigin(): string {
    return SEO_CANONICAL_ORIGIN;
  }

  /** Dev and staging builds must not be indexed. */
  private forceEnvironmentNoindex(): boolean {
    return !environment.production || environment.staging;
  }

  private applyTags(cfg: SeoPageConfig, origin: string): void {
    const url = this.absoluteUrl(origin, cfg.path);
    this.title.setTitle(cfg.title);
    this.meta.updateTag({ name: 'description', content: cfg.description });
    this.meta.updateTag({
      name: 'robots',
      content: cfg.noindex ? 'noindex,nofollow' : 'index,follow',
    });
    this.setCanonical(origin, cfg.path);
    this.setDocumentLang(cfg.locale ?? splitMarketingLocalePath(cfg.path).locale);
    this.setOgBasics({
      title: cfg.title,
      description: cfg.description,
      url,
      locale: cfg.locale ?? splitMarketingLocalePath(cfg.path).locale,
    });
  }

  private setDocumentLang(locale: MarketingSeoLocale | null): void {
    if (!locale || !isMarketingSeoLocale(locale)) return;
    this.document.documentElement.lang = locale;
  }

  private setOgBasics(opts: {
    title: string;
    description: string;
    url: string;
    locale?: MarketingSeoLocale | null;
  }): void {
    const image = this.absoluteUrl(this.canonicalOrigin(), OG_IMAGE_PATH);
    this.meta.updateTag({ property: 'og:type', content: 'website' });
    this.meta.updateTag({ property: 'og:site_name', content: SEO_BRAND });
    this.meta.updateTag({ property: 'og:title', content: opts.title });
    this.meta.updateTag({ property: 'og:description', content: opts.description });
    this.meta.updateTag({ property: 'og:url', content: opts.url });
    this.meta.updateTag({ property: 'og:image', content: image });
    if (opts.locale) {
      this.meta.updateTag({ property: 'og:locale', content: SEO_OG_LOCALE[opts.locale] });
      this.clearOgLocaleAlternates();
      for (const alt of MARKETING_SEO_LOCALES) {
        if (alt === opts.locale) continue;
        const el = this.document.createElement('meta');
        el.setAttribute('property', 'og:locale:alternate');
        el.setAttribute('content', SEO_OG_LOCALE[alt]);
        el.setAttribute('data-seo-og-locale-alt', '1');
        this.document.head.appendChild(el);
      }
    }
    this.meta.updateTag({ name: 'twitter:card', content: 'summary_large_image' });
    this.meta.updateTag({ name: 'twitter:title', content: opts.title });
    this.meta.updateTag({ name: 'twitter:description', content: opts.description });
    this.meta.updateTag({ name: 'twitter:image', content: image });
  }

  private clearOgLocaleAlternates(): void {
    this.document
      .querySelectorAll('meta[data-seo-og-locale-alt="1"]')
      .forEach((el) => el.parentNode?.removeChild(el));
  }

  private setCanonical(origin: string, path: string): void {
    const href = this.absoluteUrl(origin, path === '/' ? '/' : path);
    let link = this.document.querySelector('link[rel="canonical"]') as HTMLLinkElement | null;
    if (!link) {
      link = this.document.createElement('link');
      link.setAttribute('rel', 'canonical');
      this.document.head.appendChild(link);
    }
    link.setAttribute('href', href);
  }

  /** Reciprocal hreflang + x-default → `/en/…` (#506). */
  private setHreflang(origin: string, restPath: string): void {
    this.clearHreflang();
    for (const alt of hreflangAlternates(restPath, origin)) {
      const link = this.document.createElement('link');
      link.setAttribute('rel', 'alternate');
      link.setAttribute('hreflang', alt.hreflang);
      link.setAttribute('href', alt.href);
      link.setAttribute('data-seo-hreflang', '1');
      this.document.head.appendChild(link);
    }
  }

  private clearHreflang(): void {
    this.document
      .querySelectorAll('link[data-seo-hreflang="1"]')
      .forEach((el) => el.parentNode?.removeChild(el));
  }

  private absoluteUrl(origin: string, path: string): string {
    if (!path || path === '/') {
      return `${origin}/`;
    }
    return `${origin}${path.startsWith('/') ? path : `/${path}`}`;
  }

  private isNoindexPath(path: string): boolean {
    return NOINDEX_PREFIXES.some((prefix) => {
      if (prefix.endsWith('/')) {
        const base = prefix.slice(0, -1);
        return path === base || path.startsWith(prefix);
      }
      return path === prefix || path.startsWith(`${prefix}/`);
    });
  }

  private isTransactionalNoindexPath(path: string): boolean {
    if (TRANSACTIONAL_NOINDEX_EXACT.includes(path)) return true;
    if (
      TRANSACTIONAL_NOINDEX_PREFIXES.some(
        (prefix) => path === prefix.replace(/\/$/, '') || path.startsWith(prefix),
      )
    ) {
      return true;
    }
    // delivery/…/payment-success|track, menu already covered by /menu/
    for (const store of ['/delivery/', '/book/', '/public-menu/', '/waitlist/', '/feedback/', '/careers/']) {
      if (!path.startsWith(store)) continue;
      for (const suffix of TRANSACTIONAL_STOREFRONT_SUFFIXES) {
        if (path.endsWith(suffix) || path.includes(`${suffix}/`)) return true;
      }
    }
    return false;
  }

  private isIndexableStorefrontPath(path: string): boolean {
    if (SLUG_BOOK_PATH.test(path)) return true;
    if (this.isTransactionalNoindexPath(path)) return false;
    return INDEXABLE_STOREFRONT_PREFIXES.some(
      (prefix) => path === prefix.replace(/\/$/, '') || path.startsWith(prefix),
    );
  }
}
