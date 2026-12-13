import { Injectable, computed, signal } from '@angular/core';
import {
  isPlatformHost,
  stripHostPort,
  type PublicHostResolution,
} from '../shared/custom-domain-host';

/** Browser Host resolution for BYOD storefront chrome (#595). */
@Injectable({ providedIn: 'root' })
export class CustomDomainContext {
  readonly resolution = signal<PublicHostResolution | null>(null);
  readonly verifiedCustomHost = signal(false);

  readonly storefrontOnThisHost = computed(() => {
    if (!this.verifiedCustomHost()) return false;
    const t = (this.resolution()?.public_layout_template || '').trim().toLowerCase();
    return t === 'storefront';
  });

  applyResolution(res: PublicHostResolution | null, host: string): void {
    if (!res || isPlatformHost(host)) {
      this.resolution.set(null);
      this.verifiedCustomHost.set(false);
      return;
    }
    this.resolution.set(res);
    this.verifiedCustomHost.set(true);
  }

  clear(): void {
    this.resolution.set(null);
    this.verifiedCustomHost.set(false);
  }

  currentHost(): string {
    if (typeof window === 'undefined') return '';
    return stripHostPort(window.location.host || '');
  }
}
