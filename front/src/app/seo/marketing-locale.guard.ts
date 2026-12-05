import { inject } from '@angular/core';
import { CanActivateFn, CanMatchFn, Router } from '@angular/router';
import { LanguageService } from '../services/language.service';
import {
  isMarketingSeoLocale,
  localizedMarketingPath,
  preferredMarketingLocale,
  splitMarketingLocalePath,
} from './marketing-locale';

/** Only match `en` | `de` | `es` so `:lang` does not steal `/login`, tenant slugs, etc. */
export const marketingLocaleCanMatch: CanMatchFn = (_route, segments) => {
  const code = (segments[0]?.path || '').toLowerCase();
  return isMarketingSeoLocale(code);
};

/** Sync ngx-translate + html[lang] from `/:lang` without persisting over localStorage. */
export const marketingLocaleActivate: CanActivateFn = (route) => {
  const lang = (route.paramMap.get('lang') || '').toLowerCase();
  if (!isMarketingSeoLocale(lang)) {
    return false;
  }
  inject(LanguageService).applyMarketingLocale(lang);
  return true;
};

/**
 * Unprefixed marketing URL → `/{preferredLocale}/…`.
 * Preferred = browser languages among en|de|es, else `en` (crawler-friendly).
 */
export const legacyMarketingRedirect: CanActivateFn = (_route, state) => {
  const router = inject(Router);
  const language = inject(LanguageService);
  let { rest } = splitMarketingLocalePath(state.url);
  if (rest === '/blog' || rest.startsWith('/blog/')) {
    rest = rest.replace(/^\/blog/, '/news');
  }
  const locale = preferredMarketingLocale(language.browserLanguages());
  return router.parseUrl(localizedMarketingPath(locale, rest));
};

/** Bare `/` → preferred marketing locale home. */
export const rootMarketingRedirect: CanActivateFn = () => {
  const router = inject(Router);
  const language = inject(LanguageService);
  const locale = preferredMarketingLocale(language.browserLanguages());
  return router.parseUrl(`/${locale}`);
};
