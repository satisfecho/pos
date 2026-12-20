import { Component, OnInit, inject, signal, ChangeDetectionStrategy } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import {
  ApiService,
  PlatformActivationSettings,
  PlatformSupportContact,
} from '../services/api.service';

type DraftContact = {
  display_name: string;
  whatsapp: string;
  enabled: boolean;
};

type ActivationDraft = {
  enabled: boolean;
  notify_emails: string;
  event_first_menu_item: boolean;
  event_first_table: boolean;
  event_first_qr_menu: boolean;
  event_first_order: boolean;
  event_first_staff: boolean;
  event_three_login_days: boolean;
  daily_summary_enabled: boolean;
  daily_summary_send_time: string;
  primary_recipient: string | null;
};

@Component({
  selector: 'app-platform-settings',
  standalone: true,
  imports: [FormsModule, RouterLink, TranslatePipe, TranslateDirective],
  template: `
    <div class="platform-page">
      <header class="platform-header">
        <div>
          <p class="platform-back">
            <a routerLink="/platform">{{ 'PLATFORM_SETTINGS.BACK' | translate }}</a>
          </p>
          <h1>{{ 'PLATFORM_SETTINGS.TITLE' | translate }}</h1>
          <p class="platform-subtitle">{{ 'PLATFORM_SETTINGS.SUBTITLE' | translate }}</p>
        </div>
      </header>

      @if (loadError(); as errKey) {
        <p class="platform-error">{{ errKey | translate }}</p>
      }

      <section class="settings-section" data-testid="activation-notifications">
        <h2>{{ 'PLATFORM_SETTINGS.ACTIVATION_TITLE' | translate }}</h2>
        <p class="hint">{{ 'PLATFORM_SETTINGS.ACTIVATION_HINT' | translate }}</p>

        @if (activation(); as act) {
          <label class="check master">
            <input type="checkbox" [(ngModel)]="act.enabled" name="activation_enabled" />
            <span>{{ 'PLATFORM_SETTINGS.ACTIVATION_ENABLED' | translate }}</span>
          </label>

          <p class="hint primary-recip">
            {{ 'PLATFORM_SETTINGS.ACTIVATION_PRIMARY' | translate }}
            <strong>{{ act.primary_recipient || ('PLATFORM_SETTINGS.ACTIVATION_PRIMARY_UNSET' | translate) }}</strong>
          </p>

          <label>
            <span>{{ 'PLATFORM_SETTINGS.ACTIVATION_EXTRA_EMAILS' | translate }}</span>
            <input
              type="text"
              [(ngModel)]="act.notify_emails"
              name="activation_notify_emails"
              [placeholder]="'PLATFORM_SETTINGS.ACTIVATION_EXTRA_EMAILS_PLACEHOLDER' | translate"
            />
          </label>

          <div class="event-toggles">
            <label class="check">
              <input type="checkbox" [(ngModel)]="act.event_first_menu_item" name="ev_menu" />
              <span>{{ 'PLATFORM_SETTINGS.EVENT_FIRST_MENU' | translate }}</span>
            </label>
            <label class="check">
              <input type="checkbox" [(ngModel)]="act.event_first_table" name="ev_table" />
              <span>{{ 'PLATFORM_SETTINGS.EVENT_FIRST_TABLE' | translate }}</span>
            </label>
            <label class="check">
              <input type="checkbox" [(ngModel)]="act.event_first_qr_menu" name="ev_qr" />
              <span>{{ 'PLATFORM_SETTINGS.EVENT_FIRST_QR' | translate }}</span>
            </label>
            <label class="check">
              <input type="checkbox" [(ngModel)]="act.event_first_order" name="ev_order" />
              <span>{{ 'PLATFORM_SETTINGS.EVENT_FIRST_ORDER' | translate }}</span>
            </label>
            <label class="check">
              <input type="checkbox" [(ngModel)]="act.event_first_staff" name="ev_staff" />
              <span>{{ 'PLATFORM_SETTINGS.EVENT_FIRST_STAFF' | translate }}</span>
            </label>
            <label class="check">
              <input
                type="checkbox"
                [(ngModel)]="act.event_three_login_days"
                name="ev_three_login_days"
              />
              <span>{{ 'PLATFORM_SETTINGS.EVENT_THREE_LOGIN_DAYS' | translate }}</span>
            </label>
          </div>

          <label class="check master">
            <input
              type="checkbox"
              [(ngModel)]="act.daily_summary_enabled"
              name="daily_summary_enabled"
            />
            <span>{{ 'PLATFORM_SETTINGS.DAILY_SUMMARY_ENABLED' | translate }}</span>
          </label>
          <label class="send-time">
            <span>{{ 'PLATFORM_SETTINGS.DAILY_SUMMARY_TIME' | translate }}</span>
            <input
              type="text"
              [(ngModel)]="act.daily_summary_send_time"
              name="daily_summary_send_time"
              maxlength="5"
              placeholder="08:00"
            />
          </label>

          <div class="actions">
            <button
              type="button"
              class="btn-primary"
              [disabled]="savingActivation()"
              (click)="saveActivation()"
            >
              {{ 'PLATFORM_SETTINGS.ACTIVATION_SAVE' | translate }}
            </button>
          </div>
          @if (activationMsg(); as msg) {
            <p class="flash">{{ msg | translate }}</p>
          }
        }
      </section>

      <section class="settings-section">
        <h2>{{ 'PLATFORM_SETTINGS.WHATSAPP_TITLE' | translate }}</h2>
        <p class="hint">{{ 'PLATFORM_SETTINGS.WHATSAPP_HINT' | translate }}</p>

        <div class="contact-list">
          @for (row of drafts(); track $index; let i = $index) {
            <div class="contact-row" [attr.data-testid]="'support-contact-' + i">
              <label>
                <span>{{ 'PLATFORM_SETTINGS.DISPLAY_NAME' | translate }}</span>
                <input
                  type="text"
                  [(ngModel)]="row.display_name"
                  [name]="'display_name_' + i"
                  maxlength="80"
                  [placeholder]="'PLATFORM_SETTINGS.DISPLAY_NAME_PLACEHOLDER' | translate"
                />
              </label>
              <label>
                <span>{{ 'PLATFORM_SETTINGS.WHATSAPP' | translate }}</span>
                <input
                  type="tel"
                  [(ngModel)]="row.whatsapp"
                  [name]="'whatsapp_' + i"
                  maxlength="32"
                  [placeholder]="'PLATFORM_SETTINGS.WHATSAPP_PLACEHOLDER' | translate"
                />
              </label>
              <label class="check">
                <input type="checkbox" [(ngModel)]="row.enabled" [name]="'enabled_' + i" />
                <span>{{ 'PLATFORM_SETTINGS.ENABLED' | translate }}</span>
              </label>
              <button type="button" class="btn-link danger" (click)="removeRow(i)">
                {{ 'COMMON.DELETE' | translate }}
              </button>
            </div>
          }
        </div>

        <div class="actions">
          <button
            type="button"
            class="btn-secondary"
            [disabled]="drafts().length >= maxContacts"
            (click)="addRow()"
          >
            {{ 'PLATFORM_SETTINGS.ADD_CONTACT' | translate }}
          </button>
          <button type="button" class="btn-primary" [disabled]="saving()" (click)="save()">
            {{ 'COMMON.SAVE' | translate }}
          </button>
        </div>
        @if (saveMsg(); as msg) {
          <p class="flash">{{ msg | translate }}</p>
        }
      </section>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [
    `
      .platform-page {
        max-width: 860px;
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
        color: #b45309;
        text-decoration: none;
        font-size: 0.9rem;
      }
      .platform-error {
        color: #b91c1c;
      }
      .settings-section {
        margin-top: 1.5rem;
        padding: 1.25rem;
        border: 1px solid #e5e7eb;
        border-radius: 12px;
        background: #fff;
      }
      .settings-section h2 {
        margin: 0 0 0.5rem;
        font-size: 1.1rem;
      }
      .contact-list {
        display: flex;
        flex-direction: column;
        gap: 1rem;
        margin: 1rem 0;
      }
      .contact-row {
        display: grid;
        grid-template-columns: 1fr 1fr auto auto;
        gap: 0.75rem;
        align-items: end;
      }
      label {
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
        font-size: 0.85rem;
        color: #374151;
        margin-top: 0.75rem;
      }
      input[type='text'],
      input[type='tel'] {
        padding: 0.55rem 0.7rem;
        border: 1px solid #d1d5db;
        border-radius: 8px;
        font-size: 0.95rem;
      }
      .check {
        flex-direction: row;
        align-items: center;
        gap: 0.4rem;
        padding-bottom: 0.25rem;
      }
      .check.master {
        margin-top: 1rem;
        font-weight: 500;
      }
      .event-toggles {
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
        margin: 0.75rem 0;
      }
      .primary-recip {
        margin-top: 0.75rem;
      }
      .send-time {
        max-width: 8rem;
      }
      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
        margin-top: 1rem;
      }
      .btn-primary,
      .btn-secondary,
      .btn-link {
        border-radius: 8px;
        padding: 0.55rem 0.9rem;
        font-weight: 500;
        cursor: pointer;
      }
      .btn-primary {
        background: #b45309;
        color: #fff;
        border: none;
      }
      .btn-secondary {
        background: #fff;
        border: 1px solid #d1d5db;
        color: #1f2937;
      }
      .btn-link {
        background: transparent;
        border: none;
        color: #b45309;
      }
      .btn-link.danger {
        color: #b91c1c;
      }
      .flash {
        margin-top: 0.75rem;
        color: #166534;
      }
      @media (max-width: 720px) {
        .contact-row {
          grid-template-columns: 1fr;
        }
      }
    `,
  ],
})
export class PlatformSettingsComponent implements OnInit {
  private api = inject(ApiService);

  readonly maxContacts = 10;
  drafts = signal<DraftContact[]>([]);
  activation = signal<ActivationDraft | null>(null);
  loadError = signal<string | null>(null);
  saveMsg = signal<string | null>(null);
  activationMsg = signal<string | null>(null);
  saving = signal(false);
  savingActivation = signal(false);

  ngOnInit(): void {
    this.api.getPlatformSupportContacts().subscribe({
      next: (rows) => {
        this.drafts.set(rows.map((r) => this.toDraft(r)));
        if (!rows.length) {
          this.drafts.set([this.emptyDraft('Yoel'), this.emptyDraft('Ralf')]);
        }
      },
      error: () => this.loadError.set('PLATFORM_SETTINGS.LOAD_FAILED'),
    });
    this.api.getPlatformActivationSettings().subscribe({
      next: (row) => this.activation.set(this.toActivationDraft(row)),
      error: () => {
        /* keep WhatsApp usable if activation endpoint fails */
      },
    });
  }

  addRow(): void {
    if (this.drafts().length >= this.maxContacts) return;
    this.drafts.update((rows) => [...rows, this.emptyDraft()]);
  }

  removeRow(index: number): void {
    this.drafts.update((rows) => rows.filter((_, i) => i !== index));
  }

  saveActivation(): void {
    const act = this.activation();
    if (!act) return;
    this.activationMsg.set(null);
    this.savingActivation.set(true);
    this.api
      .putPlatformActivationSettings({
        enabled: act.enabled,
        notify_emails: act.notify_emails.trim() || null,
        event_first_menu_item: act.event_first_menu_item,
        event_first_table: act.event_first_table,
        event_first_qr_menu: act.event_first_qr_menu,
        event_first_order: act.event_first_order,
        event_first_staff: act.event_first_staff,
        event_three_login_days: act.event_three_login_days,
        daily_summary_enabled: act.daily_summary_enabled,
        daily_summary_send_time: act.daily_summary_send_time.trim() || '08:00',
      })
      .subscribe({
        next: (row) => {
          this.activation.set(this.toActivationDraft(row));
          this.savingActivation.set(false);
          this.activationMsg.set('PLATFORM_SETTINGS.ACTIVATION_SAVED');
        },
        error: () => {
          this.savingActivation.set(false);
          this.activationMsg.set('PLATFORM_SETTINGS.ACTIVATION_SAVE_FAILED');
        },
      });
  }

  save(): void {
    this.saveMsg.set(null);
    const contacts = this.drafts()
      .map((row, index) => ({
        display_name: row.display_name.trim(),
        whatsapp: row.whatsapp.trim(),
        sort_order: index,
        enabled: row.enabled,
      }))
      .filter((row) => row.display_name || row.whatsapp);

    for (const row of contacts) {
      if (!row.display_name || !row.whatsapp) {
        this.saveMsg.set('PLATFORM_SETTINGS.VALIDATION');
        return;
      }
    }

    this.saving.set(true);
    this.api.replacePlatformSupportContacts(contacts).subscribe({
      next: (rows) => {
        this.drafts.set(rows.map((r) => this.toDraft(r)));
        this.saving.set(false);
        this.saveMsg.set('PLATFORM_SETTINGS.SAVED');
      },
      error: () => {
        this.saving.set(false);
        this.saveMsg.set('PLATFORM_SETTINGS.SAVE_FAILED');
      },
    });
  }

  private toDraft(row: PlatformSupportContact): DraftContact {
    return {
      display_name: row.display_name,
      whatsapp: row.whatsapp,
      enabled: row.enabled !== false,
    };
  }

  private emptyDraft(name = ''): DraftContact {
    return { display_name: name, whatsapp: '', enabled: true };
  }

  private toActivationDraft(row: PlatformActivationSettings): ActivationDraft {
    return {
      enabled: !!row.enabled,
      notify_emails: row.notify_emails || '',
      event_first_menu_item: row.event_first_menu_item !== false,
      event_first_table: row.event_first_table !== false,
      event_first_qr_menu: row.event_first_qr_menu !== false,
      event_first_order: row.event_first_order !== false,
      event_first_staff: row.event_first_staff !== false,
      event_three_login_days: row.event_three_login_days !== false,
      daily_summary_enabled: !!row.daily_summary_enabled,
      daily_summary_send_time: row.daily_summary_send_time || '08:00',
      primary_recipient: row.primary_recipient || null,
    };
  }
}
