import { Component, ChangeDetectionStrategy, inject, OnInit, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { LanguagePickerComponent } from '../shared/language-picker.component';
import { LandingSiteFooterComponent } from '../shared/landing-site-footer.component';
import { SatisfechoBrandMarkComponent } from '../shared/satisfecho-brand-mark.component';
import { NEWS_INDEX_URL, NewsPostMeta } from './news-index';
import { MarketingLinkPipe } from '../seo/marketing-link.pipe';

@Component({
  selector: 'app-news-page',
  standalone: true,
  imports: [
    RouterLink,
    TranslatePipe, TranslateDirective,
    LanguagePickerComponent,
    LandingSiteFooterComponent,
    SatisfechoBrandMarkComponent,
    MarketingLinkPipe,
  ],
  template: `
    <div class="news-page" data-testid="news-page">
      <div class="news-page__bg" aria-hidden="true"></div>

      <nav class="news-nav" aria-label="Main">
        <a [routerLink]="'/' | mktLink" class="news-nav__brand">
          <app-satisfecho-brand-mark />
          <span>{{ 'LANDING.BRAND_NAME' | translate }}</span>
        </a>
        <div class="news-nav__links">
          <a [routerLink]="'/features' | mktLink" class="news-nav__link">{{ 'LANDING.NAV_FEATURES' | translate }}</a>
          <a [routerLink]="'/pricing' | mktLink" class="news-nav__link">{{ 'LANDING.NAV_PRICING' | translate }}</a>
          <a [routerLink]="'/news' | mktLink" class="news-nav__link news-nav__link--active" data-testid="news-nav-news">{{
            'LANDING.NAV_NEWS' | translate
          }}</a>
          <a [routerLink]="'/about' | mktLink" class="news-nav__link">{{ 'LANDING.NAV_ABOUT' | translate }}</a>
          <a [routerLink]="'/' | mktLink" fragment="guests" class="news-nav__link">{{ 'LANDING.NAV_GUESTS' | translate }}</a>
          <a [routerLink]="'/' | mktLink" fragment="demo" class="news-nav__link">{{ 'LANDING.NAV_DEMO' | translate }}</a>
        </div>
        <div class="news-nav__actions">
          <app-language-picker></app-language-picker>
          <a routerLink="/login" class="news-nav__login">{{ 'LANDING.LOGIN' | translate }}</a>
          <a [routerLink]="'/register' | mktLink" class="news-nav__cta">{{ 'LANDING.CTA_CREATE_QR_MENU' | translate }}</a>
        </div>
      </nav>

      <header class="news-hero">
        <p class="news-hero__badge">{{ 'NEWS_PAGE.BADGE' | translate }}</p>
        <h1 class="news-hero__title" data-testid="news-title">{{ 'NEWS_PAGE.TITLE' | translate }}</h1>
        <p class="news-hero__subtitle">{{ 'NEWS_PAGE.SUBTITLE' | translate }}</p>
      </header>

      <main class="news-main">
        @if (loadError()) {
          <p class="news-empty" data-testid="news-error">{{ 'NEWS_PAGE.LOAD_ERROR' | translate }}</p>
        } @else if (!posts().length && !loading()) {
          <p class="news-empty" data-testid="news-empty">{{ 'NEWS_PAGE.EMPTY' | translate }}</p>
        } @else {
          <ul class="news-list" data-testid="news-list">
            @for (post of posts(); track post.slug) {
              <li class="news-item">
                <a [routerLink]="('/news/' + post.slug) | mktLink" class="news-item__link" [attr.data-testid]="'news-item-' + post.slug">
                  <time class="news-item__date" [attr.datetime]="post.date">{{ post.date }}</time>
                  <h2 class="news-item__title">{{ post.title }}</h2>
                  <p class="news-item__summary">{{ post.summary }}</p>
                </a>
              </li>
            }
          </ul>
        }
      </main>

      <app-landing-site-footer></app-landing-site-footer>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [
    `
      .news-page {
        --np-bg: #050506;
        --np-surface: rgba(255, 255, 255, 0.04);
        --np-border: rgba(255, 255, 255, 0.1);
        --np-text: #fafafa;
        --np-muted: rgba(250, 250, 250, 0.62);
        --np-accent: #ff6b47;

        min-height: 100vh;
        background: var(--np-bg);
        color: var(--np-text);
        position: relative;
        overflow-x: clip;
      }

      .news-page__bg {
        position: absolute;
        inset: 0 0 auto;
        height: 480px;
        pointer-events: none;
        background: radial-gradient(ellipse 70% 50% at 50% 0%, rgba(255, 107, 71, 0.2) 0%, transparent 70%);
      }

      .news-nav {
        position: relative;
        z-index: 2;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 1rem;
        max-width: 72rem;
        margin: 0 auto;
        padding: 1.25rem 1.25rem 0;
      }

      .news-nav__brand {
        display: inline-flex;
        align-items: center;
        gap: 0.625rem;
        color: var(--np-text);
        font-weight: 700;
        text-decoration: none;
        letter-spacing: -0.02em;
      }

      .news-nav__links {
        display: none;
        align-items: center;
        gap: 1.25rem;
      }

      @media (min-width: 900px) {
        .news-nav__links {
          display: flex;
        }
      }

      .news-nav__link {
        color: var(--np-muted);
        font-size: 0.875rem;
        font-weight: 500;
        text-decoration: none;
      }

      .news-nav__link:hover,
      .news-nav__link--active {
        color: var(--np-text);
      }

      .news-nav__actions {
        display: flex;
        align-items: center;
        gap: 0.75rem;
      }

      .news-nav__login {
        color: var(--np-muted);
        font-size: 0.875rem;
        text-decoration: none;
      }

      .news-nav__cta {
        display: inline-flex;
        padding: 0.5rem 0.9rem;
        border-radius: 999px;
        background: #fff;
        color: #0a0a0b;
        font-size: 0.8125rem;
        font-weight: 600;
        text-decoration: none;
      }

      .news-hero {
        position: relative;
        z-index: 1;
        max-width: 44rem;
        margin: 0 auto;
        padding: 3.5rem 1.25rem 2rem;
        text-align: center;
      }

      .news-hero__badge {
        margin: 0 0 0.75rem;
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: var(--np-accent);
      }

      .news-hero__title {
        margin: 0 0 0.75rem;
        font-size: clamp(2rem, 5vw, 2.75rem);
        font-weight: 700;
        letter-spacing: -0.03em;
        line-height: 1.15;
      }

      .news-hero__subtitle {
        margin: 0;
        color: var(--np-muted);
        font-size: 1.0625rem;
        line-height: 1.55;
      }

      .news-main {
        position: relative;
        z-index: 1;
        max-width: 44rem;
        margin: 0 auto;
        padding: 0 1.25rem 4rem;
      }

      .news-list {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 1rem;
      }

      .news-item__link {
        display: block;
        padding: 1.25rem 1.35rem;
        border: 1px solid var(--np-border);
        border-radius: 1rem;
        background: var(--np-surface);
        text-decoration: none;
        color: inherit;
        transition: border-color 0.15s ease, background 0.15s ease;
      }

      .news-item__link:hover {
        border-color: rgba(255, 107, 71, 0.45);
        background: rgba(255, 255, 255, 0.06);
      }

      .news-item__date {
        display: block;
        margin-bottom: 0.5rem;
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.04em;
        color: var(--np-muted);
      }

      .news-item__title {
        margin: 0 0 0.5rem;
        font-size: 1.25rem;
        font-weight: 650;
        letter-spacing: -0.02em;
        line-height: 1.3;
      }

      .news-item__summary {
        margin: 0;
        color: var(--np-muted);
        font-size: 0.9375rem;
        line-height: 1.5;
      }

      .news-empty {
        margin: 0;
        padding: 1.5rem;
        text-align: center;
        color: var(--np-muted);
        border: 1px dashed var(--np-border);
        border-radius: 1rem;
      }
    `,
  ],
})
export class NewsPageComponent implements OnInit {
  private readonly http = inject(HttpClient);

  readonly posts = signal<NewsPostMeta[]>([]);
  readonly loading = signal(true);
  readonly loadError = signal(false);

  ngOnInit(): void {
    this.http.get<NewsPostMeta[]>(NEWS_INDEX_URL).subscribe({
      next: (rows) => {
        const sorted = [...(rows || [])].sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
        this.posts.set(sorted);
        this.loading.set(false);
      },
      error: () => {
        this.loadError.set(true);
        this.loading.set(false);
      },
    });
  }
}
