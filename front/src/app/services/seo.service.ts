import { Injectable, inject, PLATFORM_ID } from '@angular/core';
import { isPlatformBrowser, DOCUMENT } from '@angular/common';
import { Meta, Title } from '@angular/platform-browser';
import { NavigationEnd, Router } from '@angular/router';
import { filter, Subscription } from 'rxjs';
import {
  SEO_BRAND,
  SEO_CANONICAL_ORIGIN,
  SEO_DEFAULT_DESCRIPTION,
  getSeoEntryByPath,
  normalizeSeoPath,
  type SeoRegistryEntry,
} from '../seo/seo-registry';
import {
  hreflangAlternates,
  localizedMarketingPath,
  splitMarketingLocalePath,
  type MarketingSeoLocale,
} from '../seo/marketing-locale';

export interface SeoPageConfig {
  title: string;
  description: string;
  /** Path without origin, e.g. `/features`. Empty string = home. */
  path: string;
  /** When true, set robots noindex,nofollow. */
  noindex?: boolean;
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
];

/** Guest flows that set their own document title; only robots + light defaults here. */
const DYNAMIC_PUBLIC_PREFIXES = [
  '/book/',
  '/public-menu/',
  '/delivery/',
  '/waitlist/',
  '/feedback/',
  '/menu/',
  '/reservation',
  '/loyalty/',
  '/careers/',
  '/display/',
];

/** /{public_slug}/book (#415) — not a fixed prefix. */
const SLUG_BOOK_PATH = /^\/[^/]+\/book$/;

@Injectable({ providedIn: 'root' })
export class SeoService {
  private readonly title = inject(Title);
  private readonly meta = inject(Meta);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);
  private readonly platformId = inject(PLATFORM_ID);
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

  /** Public /features/:slug or /news/:slug detail pages (fixed English meta for crawlers). */
  applyFeatureDetail(path: string, title: string, description: string): void {
    const origin = this.origin();
    const canonicalPath = this.canonicalMarketingPath(path);
    this.applyTags({ title, description, path: canonicalPath }, origin);
    this.setHreflang(origin, splitMarketingLocalePath(canonicalPath).rest);
  }

  applyForUrl(rawUrl: string): void {
    const path = normalizeSeoPath(rawUrl);
    const origin = this.origin();
    const { locale, rest } = splitMarketingLocalePath(path);

    if (this.isNoindexPath(path) || this.isNoindexPath(rest)) {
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
      const cfg = this.fromRegistry(marketing, locale, path);
      this.applyTags(cfg, origin);
      this.setHreflang(origin, rest);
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

    if (this.isDynamicPublicPath(path)) {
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
    return {
      title: entry.title,
      description: entry.description,
      path,
      noindex: !entry.indexable,
    };
  }

  /** Prefer locale-prefixed path; leave unprefixed only when not a marketing locale URL. */
  private canonicalMarketingPath(path: string): string {
    const { locale, rest } = splitMarketingLocalePath(path);
    if (locale) return localizedMarketingPath(locale, rest);
    return path;
  }

  private origin(): string {
    if (isPlatformBrowser(this.platformId) && typeof window !== 'undefined') {
      return window.location.origin;
    }
    return SEO_CANONICAL_ORIGIN;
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
    this.setOgBasics({ title: cfg.title, description: cfg.description, url });
  }

  private setOgBasics(opts: { title: string; description: string; url: string }): void {
    const image = this.absoluteUrl(this.origin(), OG_IMAGE_PATH);
    this.meta.updateTag({ property: 'og:type', content: 'website' });
    this.meta.updateTag({ property: 'og:site_name', content: SEO_BRAND });
    this.meta.updateTag({ property: 'og:title', content: opts.title });
    this.meta.updateTag({ property: 'og:description', content: opts.description });
    this.meta.updateTag({ property: 'og:url', content: opts.url });
    this.meta.updateTag({ property: 'og:image', content: image });
    this.meta.updateTag({ name: 'twitter:card', content: 'summary_large_image' });
    this.meta.updateTag({ name: 'twitter:title', content: opts.title });
    this.meta.updateTag({ name: 'twitter:description', content: opts.description });
    this.meta.updateTag({ name: 'twitter:image', content: image });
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

  private isDynamicPublicPath(path: string): boolean {
    if (SLUG_BOOK_PATH.test(path)) return true;
    return DYNAMIC_PUBLIC_PREFIXES.some(
      (prefix) => path === prefix || path.startsWith(prefix),
    );
  }
}
