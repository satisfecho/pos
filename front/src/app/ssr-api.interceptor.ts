import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { PLATFORM_ID, inject } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { throwError } from 'rxjs';

/**
 * During prerender/SSR there is no backend. Fail `/api` calls immediately so
 * marketing pages finish rendering instead of hanging until timeout (#502).
 * Static assets (`/i18n/`, `/news/`, …) still go through.
 */
export const ssrSkipApiInterceptor: HttpInterceptorFn = (req, next) => {
  const platformId = inject(PLATFORM_ID);
  if (isPlatformBrowser(platformId)) {
    return next(req);
  }
  const url = req.url;
  const isApi =
    url.startsWith('/api') ||
    url.includes('://') && /\/api(\/|$|\?)/.test(url) ||
    /(^|\/)api\//.test(url);
  if (!isApi) {
    return next(req);
  }
  return throwError(
    () =>
      new HttpErrorResponse({
        status: 503,
        statusText: 'SSR: API unavailable during prerender',
        url,
      }),
  );
};
