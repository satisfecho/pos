import { Component, signal, OnInit, OnDestroy, inject, ChangeDetectionStrategy, PLATFORM_ID } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import { RouterOutlet } from '@angular/router';
import { LanguageService } from './services/language.service';
import { SeoService } from './services/seo.service';
import { OfflineServiceWorkerService } from './services/offline-service-worker.service';
import { DishReadyAlertService } from './services/dish-ready-alert.service';
import { BrandService } from './brand/brand.service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet],
  templateUrl: './app.html',
  changeDetection: ChangeDetectionStrategy.Eager,
  styleUrl: './app.scss'
})
export class App implements OnInit, OnDestroy {
  protected readonly title = signal('front');
  private readonly platformId = inject(PLATFORM_ID);

  /** Inject so LanguageService initializes at bootstrap and applies browser default language everywhere from first load. */
  private languageService = inject(LanguageService);
  private seo = inject(SeoService);
  private offlineSw = inject(OfflineServiceWorkerService);
  private dishReadyAlerts = inject(DishReadyAlertService);
  private brand = inject(BrandService);

  ngOnInit() {
    this.seo.start();
    if (!isPlatformBrowser(this.platformId)) {
      return;
    }
    // Product identity (title, meta, favicon, theme tokens) from the brand config.
    this.brand.applyToDocument();
    // Staff offline shell (#461): network-first SW; IndexedDB menu cache lives in OfflineOrderQueueService.
    this.offlineSw.register();
    // Floor dish-ready sound/vibrate on any staff route (#496).
    this.dishReadyAlerts.start();
  }

  ngOnDestroy() {
    this.seo.stop();
  }
}
