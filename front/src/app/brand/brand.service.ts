import { computed, inject, Injectable, PLATFORM_ID, signal } from '@angular/core';
import { DOCUMENT, isPlatformBrowser } from '@angular/common';
import {
  BRAND_CONFIG_URL,
  BRAND_DEFAULTS,
  mergeBrandConfig,
  type BrandConfig,
  type BrandFeatures,
} from './brand.config';

/**
 * Owns the active brand identity.
 *
 * The build-time default is `BRAND_DEFAULTS`. At startup the service tries
 * `/brand.json`; a missing or invalid file keeps the defaults. Values are
 * treated as data: they are written with textContent / setAttribute / CSS
 * custom properties, never as HTML or executable content.
 */
@Injectable({ providedIn: 'root' })
export class BrandService {
  private readonly platformId = inject(PLATFORM_ID);
  private readonly doc = inject(DOCUMENT);
  private readonly state = signal<BrandConfig>(BRAND_DEFAULTS);

  readonly config = this.state.asReadonly();
  readonly features = computed<BrandFeatures>(() => this.state().features);
  readonly productName = computed(() => this.state().productName);
  readonly shortName = computed(() => this.state().shortName);
  readonly supportEmail = computed(() => this.state().supportEmail);
  readonly sourceCodeUrl = computed(() => this.state().sourceCodeUrl);

  /** Load the runtime override, then apply identity to the document. Never throws. */
  async load(): Promise<void> {
    if (!isPlatformBrowser(this.platformId)) return;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3000);
    try {
      const response = await fetch(BRAND_CONFIG_URL, {
        cache: 'no-store',
        headers: { Accept: 'application/json' },
        signal: controller.signal,
      });
      if (response.ok) {
        const merged = mergeBrandConfig(await response.json());
        if (merged) this.state.set(merged);
      }
    } catch {
      // Missing, offline, or invalid runtime config: keep the build defaults.
    } finally {
      clearTimeout(timer);
    }
    this.applyToDocument();
  }

  /** Apply the active identity to the document head and theme tokens. */
  applyToDocument(): void {
    if (!isPlatformBrowser(this.platformId)) return;
    const config = this.state();
    this.doc.title = config.productName;
    this.setMeta('name', 'description', config.tagline);
    this.setMeta('property', 'og:site_name', config.productName);
    this.setMeta('property', 'og:title', config.productName);
    this.setMeta('property', 'og:description', config.tagline);
    this.setMeta('name', 'theme-color', config.palette.primary);
    this.setFavicon(config.favicon);

    const root = this.doc.documentElement;
    root.style.setProperty('--color-primary', config.palette.primary);
    root.style.setProperty('--color-on-primary', config.palette.onPrimary);
    if (config.palette.primaryHover) {
      root.style.setProperty('--color-primary-hover', config.palette.primaryHover);
    }
    root.style.setProperty('--font-sans', config.typography.latin);
    root.style.setProperty('--font-devanagari', config.typography.devanagari);
    root.dataset['brandStatus'] = config.status;
  }

  private setMeta(attribute: 'name' | 'property', key: string, content: string): void {
    let element = this.doc.head.querySelector<HTMLMetaElement>(`meta[${attribute}="${key}"]`);
    if (!element) {
      element = this.doc.createElement('meta');
      element.setAttribute(attribute, key);
      this.doc.head.appendChild(element);
    }
    element.setAttribute('content', content);
  }

  private setFavicon(href: string): void {
    this.doc.head.querySelectorAll('link[rel*="icon"]').forEach((link) => link.remove());
    const icon = this.doc.createElement('link');
    icon.rel = 'icon';
    icon.type = 'image/svg+xml';
    icon.href = href;
    this.doc.head.appendChild(icon);
    const apple = this.doc.createElement('link');
    apple.rel = 'apple-touch-icon';
    apple.href = href;
    this.doc.head.appendChild(apple);
  }
}
