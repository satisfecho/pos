import { ChangeDetectionStrategy, Component, OnInit, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { SeoService } from '../services/seo.service';
import { SEO_BRAND, SEO_DEFAULT_DESCRIPTION } from '../seo/seo-registry';

@Component({
  selector: 'app-not-found',
  standalone: true,
  imports: [RouterLink, TranslatePipe, TranslateDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main class="nf" data-testid="not-found-page">
      <p class="nf__badge">404</p>
      <h1 class="nf__title">Page not found</h1>
      <p class="nf__body">
        This address is not a Satisfecho marketing or app page. Check the URL or return home.
      </p>
      <p class="nf__actions">
        <a routerLink="/" data-testid="not-found-home">Back to home</a>
        <a routerLink="/features">Features</a>
      </p>
    </main>
  `,
  styles: `
    .nf {
      max-width: 36rem;
      margin: 4rem auto;
      padding: 1.5rem;
      font-family: system-ui, sans-serif;
      color: #1a1a1a;
    }
    .nf__badge {
      font-size: 0.85rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: #666;
      margin: 0 0 0.5rem;
    }
    .nf__title {
      font-size: 1.75rem;
      margin: 0 0 0.75rem;
    }
    .nf__body {
      margin: 0 0 1.5rem;
      line-height: 1.5;
      color: #333;
    }
    .nf__actions {
      display: flex;
      gap: 1.25rem;
      margin: 0;
    }
    .nf__actions a {
      color: #0b5fff;
    }
  `,
})
export class NotFoundComponent implements OnInit {
  private readonly seo = inject(SeoService);

  ngOnInit(): void {
    this.seo.applyFeatureDetail(
      '/404',
      `Page not found — ${SEO_BRAND}`,
      SEO_DEFAULT_DESCRIPTION,
    );
  }
}
