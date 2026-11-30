import { Injectable, PLATFORM_ID, inject } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

/**
 * Registers the minimal offline shell service worker (#461).
 * See front/public/sw-offline-cache.js and docs/0063-offline-capable-client.md.
 */
@Injectable({ providedIn: 'root' })
export class OfflineServiceWorkerService {
  private readonly platformId = inject(PLATFORM_ID);
  private registered = false;

  /** Idempotent; safe to call from App bootstrap. */
  register(): void {
    if (!isPlatformBrowser(this.platformId) || this.registered) return;
    if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return;
    this.registered = true;
    void navigator.serviceWorker.register('/sw-offline-cache.js', { scope: '/' }).catch((err) => {
      console.warn('Offline service worker registration failed', err);
    });
  }
}
