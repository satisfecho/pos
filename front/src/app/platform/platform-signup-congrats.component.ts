import { Component, OnInit, inject, signal, ChangeDetectionStrategy } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import {
  ApiService,
  PlatformSignupCongratsLog,
  PlatformSignupCongratsSettings,
  PlatformSignupCongratsTemplate,
} from '../services/api.service';
import { SUPPORTED_LANGUAGES } from '../services/language.service';

@Component({
  selector: 'app-platform-signup-congrats',
  standalone: true,
  imports: [FormsModule, RouterLink, TranslatePipe],
  template: `
    <div class="platform-page">
      <header class="platform-header">
        <div>
          <p class="platform-back">
            <a routerLink="/platform">{{ 'PLATFORM_CONGRATS.BACK' | translate }}</a>
          </p>
          <h1>{{ 'PLATFORM_CONGRATS.TITLE' | translate }}</h1>
          <p class="platform-subtitle">{{ 'PLATFORM_CONGRATS.SUBTITLE' | translate }}</p>
        </div>
      </header>

      @if (loadError(); as errKey) {
        <p class="platform-error">{{ errKey | translate }}</p>
      }

      <section class="congrats-section" data-testid="signup-congrats-settings">
        <h2>{{ 'PLATFORM_CONGRATS.SETTINGS_TITLE' | translate }}</h2>
        <p class="hint">{{ 'PLATFORM_CONGRATS.SETTINGS_HINT' | translate }}</p>
        <label class="check">
          <input type="checkbox" [(ngModel)]="enabled" name="enabled" />
          <span>{{ 'PLATFORM_CONGRATS.ENABLED' | translate }}</span>
        </label>
        <div class="form-grid">
          <label>
            <span>{{ 'PLATFORM_CONGRATS.DELAY_DAYS' | translate }}</span>
            <input type="number" [(ngModel)]="delayDays" name="delay_days" min="0" max="30" />
          </label>
          <label>
            <span>{{ 'PLATFORM_CONGRATS.CC_EMAIL' | translate }}</span>
            <input
              type="email"
              [(ngModel)]="ccEmail"
              name="cc_email"
              data-testid="signup-congrats-cc"
            />
          </label>
        </div>
        <p class="hint">{{ 'PLATFORM_CONGRATS.PLACEHOLDERS' | translate }}</p>
        <button type="button" class="btn-primary" [disabled]="savingSettings()" (click)="saveSettings()">
          {{ 'COMMON.SAVE' | translate }}
        </button>
        @if (settingsMsg(); as sMsg) {
          <p class="flash">{{ sMsg | translate }}</p>
        }
      </section>

      <section class="congrats-section" data-testid="signup-congrats-templates">
        <h2>{{ 'PLATFORM_CONGRATS.TEMPLATES_TITLE' | translate }}</h2>
        <p class="hint">{{ 'PLATFORM_CONGRATS.TEMPLATES_HINT' | translate }}</p>
        <label class="full">
          <span>{{ 'PLATFORM_CONGRATS.LOCALE' | translate }}</span>
          <select
            [(ngModel)]="selectedLocale"
            name="locale"
            data-testid="signup-congrats-locale"
            (ngModelChange)="onLocaleChange()"
          >
            @for (lang of languages; track lang.code) {
              <option [value]="lang.code">{{ lang.label }}</option>
            }
          </select>
        </label>
        <label class="full">
          <span>{{ 'PLATFORM_CONGRATS.SUBJECT' | translate }}</span>
          <input
            type="text"
            [(ngModel)]="subject"
            name="subject"
            maxlength="200"
            data-testid="signup-congrats-subject"
          />
        </label>
        <label class="full">
          <span>{{ 'PLATFORM_CONGRATS.BODY_HTML' | translate }}</span>
          <textarea
            [(ngModel)]="bodyHtml"
            name="body_html"
            rows="12"
            data-testid="signup-congrats-body"
          ></textarea>
        </label>
        <div class="btn-row">
          <button type="button" class="btn-primary" [disabled]="savingTemplate()" (click)="saveTemplate()">
            {{ 'PLATFORM_CONGRATS.SAVE_TEMPLATE' | translate }}
          </button>
          <button type="button" class="btn-secondary" [disabled]="savingTemplate()" (click)="resetTemplate()">
            {{ 'PLATFORM_CONGRATS.RESET_TEMPLATE' | translate }}
          </button>
        </div>
        @if (templateMsg(); as tMsg) {
          <p class="flash" [class.flash-error]="templateMsgError()">{{ tMsg | translate }}</p>
        }
      </section>

      <section class="congrats-section" data-testid="signup-congrats-log">
        <h2>{{ 'PLATFORM_CONGRATS.LOG_TITLE' | translate }}</h2>
        @if (!log().length) {
          <p class="hint">{{ 'PLATFORM_CONGRATS.LOG_EMPTY' | translate }}</p>
        } @else {
          <table class="log-table">
            <thead>
              <tr>
                <th>{{ 'PLATFORM_CONGRATS.COL_TENANT' | translate }}</th>
                <th>{{ 'PLATFORM_CONGRATS.COL_LOCALE' | translate }}</th>
                <th>{{ 'PLATFORM_CONGRATS.COL_STATUS' | translate }}</th>
                <th>{{ 'PLATFORM_CONGRATS.COL_SENT' | translate }}</th>
              </tr>
            </thead>
            <tbody>
              @for (row of log(); track row.tenant_id) {
                <tr>
                  <td>{{ row.tenant_id }}</td>
                  <td>{{ row.locale }}</td>
                  <td>{{ row.status }}</td>
                  <td>{{ row.sent_at || '-' }}</td>
                </tr>
              }
            </tbody>
          </table>
        }
      </section>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Default,
  styles: [
    `
      .platform-page {
        max-width: 960px;
        margin: 0 auto;
        padding: 1.5rem 1.25rem 3rem;
        color: #1a1a1a;
      }
      .platform-header h1 {
        font-size: 1.5rem;
        font-weight: 600;
        margin: 0.25rem 0;
      }
      .platform-subtitle,
      .hint {
        color: #555;
        margin: 0.35rem 0 0;
        font-size: 0.95rem;
      }
      .platform-back a {
        color: #0b5fff;
        text-decoration: none;
        font-size: 0.9rem;
      }
      .platform-error {
        color: #b00020;
      }
      .congrats-section {
        margin-top: 1.75rem;
        padding-top: 1rem;
        border-top: 1px solid #e5e5e5;
      }
      .congrats-section h2 {
        font-size: 1.1rem;
        margin: 0 0 0.5rem;
      }
      .form-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
        gap: 0.75rem 1rem;
        margin: 0.75rem 0 1rem;
      }
      label {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        font-size: 0.85rem;
      }
      label.full {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        margin: 0.5rem 0;
      }
      label.check {
        flex-direction: row;
        align-items: center;
        gap: 0.5rem;
        margin: 0.75rem 0;
      }
      input,
      select,
      textarea {
        padding: 0.45rem 0.55rem;
        border: 1px solid #ccc;
        border-radius: 4px;
        font: inherit;
      }
      .btn-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin-top: 0.5rem;
      }
      .btn-primary,
      .btn-secondary {
        margin-top: 0.5rem;
        border: none;
        border-radius: 4px;
        padding: 0.5rem 1rem;
        cursor: pointer;
        font: inherit;
      }
      .btn-primary {
        background: #0b5fff;
        color: #fff;
      }
      .btn-secondary {
        background: #fff;
        color: #0b5fff;
        border: 1px solid #0b5fff;
      }
      .btn-primary:disabled,
      .btn-secondary:disabled {
        opacity: 0.6;
        cursor: default;
      }
      .flash {
        margin-top: 0.5rem;
        color: #0a7a32;
      }
      .flash-error {
        color: #b00020;
      }
      .log-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.9rem;
      }
      .log-table th,
      .log-table td {
        text-align: left;
        padding: 0.4rem 0.5rem;
        border-bottom: 1px solid #eee;
      }
    `,
  ],
})
export class PlatformSignupCongratsComponent implements OnInit {
  private api = inject(ApiService);
  languages = SUPPORTED_LANGUAGES;
  loadError = signal<string | null>(null);
  savingSettings = signal(false);
  savingTemplate = signal(false);
  settingsMsg = signal<string | null>(null);
  templateMsg = signal<string | null>(null);
  templateMsgError = signal(false);
  log = signal<PlatformSignupCongratsLog[]>([]);
  templates = signal<PlatformSignupCongratsTemplate[]>([]);

  enabled = true;
  delayDays = 2;
  ccEmail = '';
  selectedLocale = 'en';
  subject = '';
  bodyHtml = '';

  ngOnInit(): void {
    this.reload();
  }

  reload(): void {
    this.loadError.set(null);
    this.api.getPlatformSignupCongratsSettings().subscribe({
      next: (s) => this.applySettings(s),
      error: () => this.loadError.set('PLATFORM_CONGRATS.LOAD_FAILED'),
    });
    this.api.getPlatformSignupCongratsTemplates().subscribe({
      next: (rows) => {
        this.templates.set(rows);
        this.applyTemplate(this.selectedLocale);
      },
      error: () => this.loadError.set('PLATFORM_CONGRATS.LOAD_FAILED'),
    });
    this.api.getPlatformSignupCongratsLog().subscribe({
      next: (rows) => this.log.set(rows),
      error: () => this.loadError.set('PLATFORM_CONGRATS.LOAD_FAILED'),
    });
  }

  onLocaleChange(): void {
    this.applyTemplate(this.selectedLocale);
    this.templateMsg.set(null);
  }

  saveSettings(): void {
    this.savingSettings.set(true);
    this.settingsMsg.set(null);
    this.api
      .putPlatformSignupCongratsSettings({
        enabled: this.enabled,
        delay_days: Number(this.delayDays),
        cc_email: this.ccEmail,
      })
      .subscribe({
        next: (s) => {
          this.applySettings(s);
          this.settingsMsg.set('PLATFORM_CONGRATS.SAVED');
          this.savingSettings.set(false);
        },
        error: () => {
          this.settingsMsg.set('PLATFORM_CONGRATS.SAVE_FAILED');
          this.savingSettings.set(false);
        },
      });
  }

  saveTemplate(): void {
    this.savingTemplate.set(true);
    this.templateMsg.set(null);
    this.templateMsgError.set(false);
    this.api
      .putPlatformSignupCongratsTemplate(this.selectedLocale, {
        subject: this.subject,
        body_html: this.bodyHtml,
      })
      .subscribe({
        next: (row) => {
          this.upsertTemplate(row);
          this.applyTemplate(row.locale);
          this.templateMsg.set('PLATFORM_CONGRATS.TEMPLATE_SAVED');
          this.savingTemplate.set(false);
        },
        error: () => {
          this.templateMsg.set('PLATFORM_CONGRATS.TEMPLATE_SAVE_FAILED');
          this.templateMsgError.set(true);
          this.savingTemplate.set(false);
        },
      });
  }

  resetTemplate(): void {
    this.savingTemplate.set(true);
    this.templateMsg.set(null);
    this.templateMsgError.set(false);
    this.api.resetPlatformSignupCongratsTemplate(this.selectedLocale).subscribe({
      next: (row) => {
        this.upsertTemplate(row);
        this.applyTemplate(row.locale);
        this.templateMsg.set('PLATFORM_CONGRATS.TEMPLATE_RESET');
        this.savingTemplate.set(false);
      },
      error: () => {
        this.templateMsg.set('PLATFORM_CONGRATS.TEMPLATE_SAVE_FAILED');
        this.templateMsgError.set(true);
        this.savingTemplate.set(false);
      },
    });
  }

  private applySettings(s: PlatformSignupCongratsSettings): void {
    this.enabled = !!s.enabled;
    this.delayDays = s.delay_days ?? 2;
    this.ccEmail = s.cc_email || '';
  }

  private applyTemplate(locale: string): void {
    const row = this.templates().find((t) => t.locale === locale);
    this.subject = row?.subject || '';
    this.bodyHtml = row?.body_html || '';
  }

  private upsertTemplate(row: PlatformSignupCongratsTemplate): void {
    const next = this.templates().filter((t) => t.locale !== row.locale);
    next.push(row);
    this.templates.set(next);
  }
}
