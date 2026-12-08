import { inject } from '@angular/core';
import { CanActivateFn, CanMatchFn, Router } from '@angular/router';
import { BrandService } from '../brand/brand.service';
import { LanguageService } from '../services/language.service';
import {
  isMarketingSeoLocale,
  localizedMarketingPath,
  preferredMarketingLocale,
  splitMarketingLocalePath,
} from './marketing-locale';

/** Only match `en` | `de` | `es` when the marketing site is enabled. */
export const marketingLocaleCanMatch: CanMatchFn = (_route, segments) => {
  if (!inject(BrandService).features().marketingSite) {
    return false;
  }
  const code = (segments[0]?.path || '').toLowerCase();
  return isMarketingSeoLocale(code);
};

/** Sync ngx-translate + html[lang] from `/:lang` without persisting over localStorage. */
export const marketingLocaleActivate: CanActivateFn = (route) => {
  if (!inject(BrandService).features().marketingSite) {
    return false;
  }
  const lang = (route.paramMap.get('lang') || '').toLowerCase();
  if (!isMarketingSeoLocale(lang)) {
    return false;
  }
  inject(LanguageService).applyMarketingLocale(lang);
  return true;
};

/**
 * Unprefixed marketing URL → `/{preferredLocale}/…`.
 * When the marketing site is disabled, send the visitor to the staff login.
 */
export const legacyMarketingRedirect: CanActivateFn = (_route, state) => {
  const router = inject(Router);
  if (!inject(BrandService).features().marketingSite) {
    return router.parseUrl('/login');
  }
  const language = inject(LanguageService);
  let { rest } = splitMarketingLocalePath(state.url);
  if (rest === '/blog' || rest.startsWith('/blog/')) {
    rest = rest.replace(/^\/blog/, '/news');
  }
  const locale = preferredMarketingLocale(language.browserLanguages());
  return router.parseUrl(localizedMarketingPath(locale, rest));
};

/** Bare `/` → preferred marketing locale home, or staff login when marketing is off. */
export const rootMarketingRedirect: CanActivateFn = () => {
  const router = inject(Router);
  if (!inject(BrandService).features().marketingSite) {
    return router.parseUrl('/login');
  }
  const language = inject(LanguageService);
  const locale = preferredMarketingLocale(language.browserLanguages());
  return router.parseUrl(`/${locale}`);
};
