import { Pipe, PipeTransform, inject } from '@angular/core';
import { Router } from '@angular/router';
import { LanguageService } from '../services/language.service';
import {
  localizedMarketingPath,
  preferredMarketingLocale,
  splitMarketingLocalePath,
  type MarketingSeoLocale,
} from './marketing-locale';

/**
 * Prefix a marketing path with the active SEO locale (`/en/features`).
 * Uses the locale from the current URL when present; otherwise browser preference.
 */
@Pipe({ name: 'mktLink', standalone: true, pure: false })
export class MarketingLinkPipe implements PipeTransform {
  private readonly router = inject(Router);
  private readonly language = inject(LanguageService);

  transform(restPath: string | null | undefined): string {
    const rest = !restPath || restPath === '/' ? '/' : restPath.startsWith('/') ? restPath : `/${restPath}`;
    const fromUrl = splitMarketingLocalePath(this.router.url).locale;
    const locale: MarketingSeoLocale =
      fromUrl ?? preferredMarketingLocale(this.language.browserLanguages());
    return localizedMarketingPath(locale, rest);
  }
}
