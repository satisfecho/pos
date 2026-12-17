import { Component, ChangeDetectionStrategy, inject, OnInit, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { catchError, of, switchMap } from 'rxjs';
import { LanguagePickerComponent } from '../shared/language-picker.component';
import { LandingSiteFooterComponent } from '../shared/landing-site-footer.component';
import { SatisfechoBrandMarkComponent } from '../shared/satisfecho-brand-mark.component';
import { markdownToHtml } from '../shared/markdown-to-html';
import { SeoService } from '../services/seo.service';
import { NEWS_INDEX_URL, NewsPostMeta, newsBodyUrl } from './news-index';
import { MarketingLinkPipe } from '../seo/marketing-link.pipe';

type DetailState =
  | { status: 'loading' }
  | { status: 'missing' }
  | { status: 'ok'; meta: NewsPostMeta; html: SafeHtml };

@Component({
  selector: 'app-news-detail',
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
    <div class="news-detail" data-testid="news-detail-page">
      <div class="news-detail__bg" aria-hidden="true"></div>

      <nav class="news-nav" aria-label="Main">
        <a [routerLink]="'/' | mktLink" class="news-nav__brand">
          <app-satisfecho-brand-mark />
          <span>{{ 'LANDING.BRAND_NAME' | translate }}</span>
        </a>
        <div class="news-nav__links">
          <a [routerLink]="'/features' | mktLink" class="news-nav__link">{{ 'LANDING.NAV_FEATURES' | translate }}</a>
          <a [routerLink]="'/pricing' | mktLink" class="news-nav__link">{{ 'LANDING.NAV_PRICING' | translate }}</a>
          <a [routerLink]="'/news' | mktLink" class="news-nav__link news-nav__link--active">{{ 'LANDING.NAV_NEWS' | translate }}</a>
          <a [routerLink]="'/about' | mktLink" class="news-nav__link">{{ 'LANDING.NAV_ABOUT' | translate }}</a>
        </div>
        <div class="news-nav__actions">
          <app-language-picker></app-language-picker>
          <a routerLink="/login" class="news-nav__login">{{ 'LANDING.LOGIN' | translate }}</a>
          <a [routerLink]="'/register' | mktLink" class="news-nav__cta">{{ 'LANDING.CTA_CREATE_QR_MENU' | translate }}</a>
        </div>
      </nav>

      <main class="news-detail-main">
        <p class="news-detail-back">
          <a [routerLink]="'/news' | mktLink" data-testid="news-detail-back">{{ 'NEWS_PAGE.BACK_TO_LIST' | translate }}</a>
        </p>

        @if (state(); as s) {
          @if (s.status === 'loading') {
            <p class="news-detail-muted">{{ 'NEWS_PAGE.LOADING' | translate }}</p>
          } @else if (s.status === 'missing') {
            <h1 class="news-detail-title" data-testid="news-detail-title">{{ 'NEWS_PAGE.NOT_FOUND_TITLE' | translate }}</h1>
            <p class="news-detail-muted">{{ 'NEWS_PAGE.NOT_FOUND_BODY' | translate }}</p>
          } @else {
            <time class="news-detail-date" [attr.datetime]="s.meta.date" data-testid="news-detail-date">{{
              s.meta.date
            }}</time>
            <h1 class="news-detail-title" data-testid="news-detail-title">{{ s.meta.title }}</h1>
            <article class="news-detail-body" data-testid="news-detail-body" [innerHTML]="s.html"></article>
          }
        }
      </main>

      <app-landing-site-footer></app-landing-site-footer>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [
    `
      .news-detail {
        --np-bg: #050506;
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

      .news-detail__bg {
        position: absolute;
        inset: 0 0 auto;
        height: 420px;
        pointer-events: none;
        background: radial-gradient(ellipse 70% 50% at 50% 0%, rgba(255, 107, 71, 0.18) 0%, transparent 70%);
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
      }

      .news-nav__links {
        display: none;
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
        text-decoration: none;
      }

      .news-nav__link--active,
      .news-nav__link:hover {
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

      .news-detail-main {
        position: relative;
        z-index: 1;
        max-width: 42rem;
        margin: 0 auto;
        padding: 2.5rem 1.25rem 4rem;
      }

      .news-detail-back {
        margin: 0 0 1.5rem;
      }

      .news-detail-back a {
        color: var(--np-muted);
        font-size: 0.875rem;
        text-decoration: none;
      }

      .news-detail-back a:hover {
        color: var(--np-text);
      }

      .news-detail-date {
        display: block;
        margin-bottom: 0.75rem;
        font-size: 0.8125rem;
        font-weight: 600;
        letter-spacing: 0.04em;
        color: var(--np-accent);
      }

      .news-detail-title {
        margin: 0 0 1.5rem;
        font-size: clamp(1.75rem, 4vw, 2.35rem);
        font-weight: 700;
        letter-spacing: -0.03em;
        line-height: 1.2;
      }

      .news-detail-muted {
        color: var(--np-muted);
        line-height: 1.55;
      }

      .news-detail-body {
        font-size: 1.0625rem;
        line-height: 1.65;
        color: rgba(250, 250, 250, 0.9);
        overflow-x: auto;
        -webkit-overflow-scrolling: touch;
      }

      .news-detail-body :is(h1, h2, h3) {
        margin: 2rem 0 0.75rem;
        letter-spacing: -0.02em;
        color: var(--np-text);
      }

      .news-detail-body h1 {
        display: none;
      }

      .news-detail-body h2 {
        font-size: 1.35rem;
        margin-top: 2.75rem;
      }

      .news-detail-body h3 {
        font-size: 1.125rem;
        margin-top: 2.25rem;
      }

      .news-detail-body p {
        margin: 0 0 1rem;
      }

      .news-detail-body ul,
      .news-detail-body ol {
        margin: 0 0 1.25rem;
        padding-left: 1.35rem;
      }

      .news-detail-body ol {
        list-style: decimal;
      }

      .news-detail-body li {
        margin-bottom: 0.55rem;
      }

      .news-detail-body table {
        width: 100%;
        min-width: 36rem;
        border-collapse: collapse;
        margin: 0 0 1.5rem;
        font-size: 0.95rem;
      }

      .news-detail-body th,
      .news-detail-body td {
        border: 1px solid var(--np-border);
        padding: 0.65rem 0.75rem;
        text-align: left;
        vertical-align: top;
      }

      .news-detail-body th {
        background: rgba(255, 255, 255, 0.06);
        color: var(--np-text);
        font-weight: 600;
      }

      .news-detail-body td {
        color: rgba(250, 250, 250, 0.88);
      }

      .news-detail-body a {
        color: #ffb199;
      }

      .news-detail-body strong {
        color: var(--np-text);
      }
    `,
  ],
})
export class NewsDetailComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);
  private readonly sanitizer = inject(DomSanitizer);
  private readonly seo = inject(SeoService);

  readonly state = signal<DetailState>({ status: 'loading' });

  ngOnInit(): void {
    this.route.paramMap
      .pipe(
        switchMap((params) => {
          const slug = params.get('slug') || '';
          this.state.set({ status: 'loading' });
          if (!slug) {
            this.seo.applyFeatureDetail('/news', 'News — Satisfecho', 'Post not found.');
            return of({ kind: 'missing' as const });
          }
          return this.http.get<NewsPostMeta[]>(NEWS_INDEX_URL).pipe(
            catchError(() => of([] as NewsPostMeta[])),
            switchMap((rows) => {
              const meta = rows.find((r) => r.slug === slug);
              if (!meta) {
                this.seo.applyFeatureDetail('/news', 'News — Satisfecho', 'Post not found.');
                return of({ kind: 'missing' as const });
              }
              return this.http.get(newsBodyUrl(slug), { responseType: 'text' }).pipe(
                switchMap((md) =>
                  of({
                    kind: 'ok' as const,
                    meta,
                    html: this.sanitizer.bypassSecurityTrustHtml(markdownToHtml(md)),
                  }),
                ),
                catchError(() => {
                  this.seo.applyFeatureDetail('/news', 'News — Satisfecho', 'Post not found.');
                  return of({ kind: 'missing' as const });
                }),
              );
            }),
          );
        }),
      )
      .subscribe((result) => {
        if (result.kind === 'missing') {
          this.state.set({ status: 'missing' });
          return;
        }
        this.seo.applyFeatureDetail(
          `/news/${result.meta.slug}`,
          `${result.meta.title} — Satisfecho`,
          result.meta.seoDescription,
        );
        this.state.set({ status: 'ok', meta: result.meta, html: result.html });
      });
  }
}
