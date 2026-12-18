import { Component, signal, OnInit, OnDestroy, inject, ChangeDetectionStrategy, PLATFORM_ID } from '@angular/core';
import { isPlatformBrowser, DOCUMENT } from '@angular/common';
import { RouterOutlet, Router, NavigationEnd } from '@angular/router';
import { filter, Subscription } from 'rxjs';
import { LanguageService } from './services/language.service';
import { SeoService } from './services/seo.service';
import { OfflineServiceWorkerService } from './services/offline-service-worker.service';
import { DishReadyAlertService } from './services/dish-ready-alert.service';
import { ApiService } from './services/api.service';
import {
  customDomainGuestRedirect,
  isPlatformHost,
  stripHostPort,
} from './shared/custom-domain-host';
import { CustomDomainContext } from './services/custom-domain-context.service';
import { environment } from '../environments/environment';
import { captureSignupAttributionFirstTouch } from './shared/signup-attribution';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet],
  templateUrl: './app.html',
  changeDetection: ChangeDetectionStrategy.Eager,
  styleUrl: './app.scss'
})
export class App implements OnInit, OnDestroy {
  protected readonly title = signal('front');
  private router = inject(Router);
  private readonly platformId = inject(PLATFORM_ID);
  private readonly document = inject(DOCUMENT);
  private routerSub?: Subscription;

  /** Inject so LanguageService initializes at bootstrap and applies browser default language everywhere from first load. */
  private languageService = inject(LanguageService);
  private seo = inject(SeoService);
  private offlineSw = inject(OfflineServiceWorkerService);
  private dishReadyAlerts = inject(DishReadyAlertService);
  private api = inject(ApiService);
  private customDomain = inject(CustomDomainContext);

  ngOnInit() {
    this.seo.start();
    if (!isPlatformBrowser(this.platformId)) {
      return;
    }
    // First-touch UTM/referrer for owner signup attribution (/platform).
    captureSignupAttributionFirstTouch();
    // Staff offline shell (#461): network-first SW; IndexedDB menu cache lives in OfflineOrderQueueService.
    this.offlineSw.register();
    // Floor dish-ready sound/vibrate on any staff route (#496).
    this.dishReadyAlerts.start();
    // BYOD (#570/#595): verified custom Host → public menu or storefront.
    this.maybeRedirectCustomDomainRoot();

    // Set initial favicon based on current route
    this.updateFavicon(this.router.url);

    // Listen to route changes and update favicon
    this.routerSub = this.router.events
      .pipe(filter(event => event instanceof NavigationEnd))
      .subscribe((event) => {
        if (event instanceof NavigationEnd) {
          this.updateFavicon(event.urlAfterRedirects);
        }
      });
  }

  /** When guests open a verified custom domain, land on menu or storefront (#595). */
  private maybeRedirectCustomDomainRoot(): void {
    const host = stripHostPort(window.location.host || '');
    if (isPlatformHost(host)) {
      this.customDomain.clear();
      return;
    }
    const path = window.location.pathname || '/';
    this.api.resolvePublicHost(host).subscribe({
      next: (res) => {
        this.customDomain.applyResolution(res, host);
        const target = customDomainGuestRedirect(path, res);
        if (!target || !target.startsWith('/') || target === path) {
          return;
        }
        void this.router.navigateByUrl(target, { replaceUrl: true });
      },
      error: () => {
        this.customDomain.clear();
      },
    });
  }

  ngOnDestroy() {
    this.seo.stop();
    this.routerSub?.unsubscribe();
  }

  private updateFavicon(_url: string) {
    // Dev: white | Staging: blue | Production: orange (all routes)
    if (!environment.production) {
      this.setFavicon('/favicon-dev.svg');
      return;
    }
    if (environment.staging) {
      this.setFavicon('/favicon-admin.svg');
      return;
    }
    this.setFavicon('/favicon.svg');
  }

  private setFavicon(path: string) {
    if (!isPlatformBrowser(this.platformId)) return;
    // Remove existing favicon links
    const existingLinks = this.document.querySelectorAll('link[rel*="icon"]');
    existingLinks.forEach((link) => link.remove());

    // Create new favicon link
    const link = this.document.createElement('link');
    link.rel = 'icon';
    link.type = 'image/svg+xml';
    link.href = `${path}?v=2.0.0`;
    this.document.head.appendChild(link);

    // Also update apple-touch-icon
    const appleLink = this.document.createElement('link');
    appleLink.rel = 'apple-touch-icon';
    appleLink.href = path;
    this.document.head.appendChild(appleLink);
  }
}
