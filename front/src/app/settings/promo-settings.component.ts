import { Component, inject, OnInit, signal, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { ApiService, PricePromotion } from '../services/api.service';

@Component({
  selector: 'app-promo-settings',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, TranslateDirective],
  template: `
    <div class="section" data-testid="settings-promos-section">
      <div class="section-header">
        <h2>{{ 'SETTINGS.PROMOS_TITLE' | translate }}</h2>
        <p>{{ 'SETTINGS.PROMOS_SUBTITLE' | translate }}</p>
      </div>

      @if (loading()) {
        <p class="hint">{{ 'COMMON.LOADING' | translate }}</p>
      } @else {
        <div
          class="form-grid create-form"
          [attr.data-testid]="editingId() ? 'promo-edit-form' : 'promo-create-form'"
        >
          <label>
            <span>{{ 'SETTINGS.PROMOS_NAME' | translate }}</span>
            <input type="text" [(ngModel)]="draftName" data-testid="promo-name" />
          </label>
          <label>
            <span>{{ 'SETTINGS.PROMOS_PERCENT' | translate }}</span>
            <input
              type="number"
              min="1"
              max="100"
              [(ngModel)]="draftPercent"
              data-testid="promo-percent"
            />
          </label>
          <label>
            <span>{{ 'SETTINGS.PROMOS_CATEGORY' | translate }}</span>
            <input
              type="text"
              [(ngModel)]="draftCategory"
              [placeholder]="'SETTINGS.PROMOS_CATEGORY_HINT' | translate"
              data-testid="promo-category"
            />
          </label>
          <label>
            <span>{{ 'SETTINGS.PROMOS_CHANNELS' | translate }}</span>
            <select [(ngModel)]="draftChannels" data-testid="promo-channels">
              <option value="">{{ 'SETTINGS.PROMOS_CHANNELS_ALL' | translate }}</option>
              <option value="table">table</option>
              <option value="satisfecho_delivery">satisfecho_delivery</option>
              <option value="marketplace">marketplace</option>
            </select>
          </label>
          <label>
            <span>{{ 'SETTINGS.PROMOS_START_TIME' | translate }}</span>
            <input
              type="text"
              [(ngModel)]="draftStartTime"
              placeholder="HH:MM"
              data-testid="promo-start-time"
            />
          </label>
          <label>
            <span>{{ 'SETTINGS.PROMOS_END_TIME' | translate }}</span>
            <input
              type="text"
              [(ngModel)]="draftEndTime"
              placeholder="HH:MM"
              data-testid="promo-end-time"
            />
          </label>
        </div>
        <div class="actions">
          <button
            type="button"
            class="btn btn-primary"
            [disabled]="saving() || !canSave()"
            (click)="save()"
            data-testid="promo-save"
          >
            @if (saving()) {
              {{ 'COMMON.SAVING' | translate }}
            } @else if (editingId()) {
              {{ 'SETTINGS.PROMOS_SAVE' | translate }}
            } @else {
              {{ 'SETTINGS.PROMOS_CREATE' | translate }}
            }
          </button>
          @if (editingId()) {
            <button
              type="button"
              class="btn btn-secondary"
              [disabled]="saving()"
              (click)="cancelEdit()"
              data-testid="promo-cancel-edit"
            >
              {{ 'COMMON.CANCEL' | translate }}
            </button>
          }
          @if (error()) {
            <span class="error">{{ error() }}</span>
          }
          @if (ok()) {
            <span class="ok">{{ 'COMMON.SUCCESS' | translate }}</span>
          }
        </div>

        <h3>{{ 'SETTINGS.PROMOS_LIST' | translate }}</h3>
        @if (promos().length === 0) {
          <p class="hint">{{ 'SETTINGS.PROMOS_EMPTY' | translate }}</p>
        } @else {
          <div class="table-wrap">
            <table class="data-table" data-testid="promo-list">
              <thead>
                <tr>
                  <th>{{ 'SETTINGS.PROMOS_NAME' | translate }}</th>
                  <th>{{ 'SETTINGS.PROMOS_PERCENT' | translate }}</th>
                  <th>{{ 'SETTINGS.PROMOS_CATEGORY' | translate }}</th>
                  <th>{{ 'SETTINGS.PROMOS_START_TIME' | translate }}</th>
                  <th>{{ 'SETTINGS.PROMOS_END_TIME' | translate }}</th>
                  <th>{{ 'SETTINGS.PROMOS_ENABLED' | translate }}</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                @for (p of promos(); track p.id) {
                  <tr [class.disabled-row]="!p.enabled" [class.editing-row]="editingId() === p.id">
                    <td>{{ p.name }}</td>
                    <td>{{ p.percent_off }}%</td>
                    <td>{{ p.category }}</td>
                    <td data-testid="promo-list-start">{{ formatTime(p.start_time_local) }}</td>
                    <td data-testid="promo-list-end">{{ formatTime(p.end_time_local) }}</td>
                    <td>
                      <input
                        type="checkbox"
                        [checked]="p.enabled"
                        (change)="toggleEnabled(p, $event)"
                        [attr.data-testid]="'promo-enabled-' + p.id"
                      />
                    </td>
                    <td class="row-actions">
                      <button
                        type="button"
                        class="btn btn-secondary btn-sm"
                        (click)="startEdit(p)"
                        [attr.data-testid]="'promo-edit-' + p.id"
                      >
                        {{ 'COMMON.EDIT' | translate }}
                      </button>
                      <button
                        type="button"
                        class="btn btn-secondary btn-sm"
                        (click)="disable(p)"
                        [attr.data-testid]="'promo-disable-' + p.id"
                      >
                        {{ 'SETTINGS.PROMOS_DISABLE' | translate }}
                      </button>
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }
      }
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Default,
  styles: [
    `
      .section-header h2 {
        margin: 0 0 0.25rem;
      }
      .section-header p,
      .hint {
        color: var(--text-muted, #666);
        margin: 0 0 1rem;
      }
      .form-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
        gap: 0.75rem 1rem;
        margin-bottom: 1rem;
      }
      label {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        font-size: 0.9rem;
      }
      input,
      select {
        padding: 0.4rem 0.5rem;
        border: 1px solid var(--border, #ccc);
        border-radius: 4px;
      }
      .actions {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.75rem;
        margin-bottom: 1.5rem;
      }
      .error {
        color: #b00020;
      }
      .ok {
        color: #1b7a3d;
      }
      .table-wrap {
        overflow-x: auto;
      }
      .data-table {
        width: 100%;
        border-collapse: collapse;
        min-width: 40rem;
      }
      .data-table th,
      .data-table td {
        text-align: left;
        padding: 0.5rem;
        border-bottom: 1px solid var(--border, #e0e0e0);
        vertical-align: middle;
      }
      .disabled-row {
        opacity: 0.55;
      }
      .editing-row {
        background: rgba(59, 130, 246, 0.08);
      }
      .row-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.35rem;
      }
      .btn-sm {
        padding: 0.25rem 0.5rem;
        font-size: 0.85rem;
      }
    `,
  ],
})
export class PromoSettingsComponent implements OnInit {
  private readonly api = inject(ApiService);

  loading = signal(true);
  saving = signal(false);
  error = signal<string | null>(null);
  ok = signal(false);
  promos = signal<PricePromotion[]>([]);
  editingId = signal<number | null>(null);

  draftName = '';
  draftPercent = 20;
  draftCategory = 'Beverages';
  draftChannels = '';
  draftStartTime = '';
  draftEndTime = '';

  ngOnInit(): void {
    this.reload();
  }

  formatTime(value: string | null | undefined): string {
    const v = (value || '').trim();
    return v || '—';
  }

  canSave(): boolean {
    return !!this.draftName.trim() && !!this.draftCategory.trim() && this.draftPercent >= 1;
  }

  reload(): void {
    this.loading.set(true);
    this.api.listPromos().subscribe({
      next: (rows) => {
        this.promos.set(rows);
        this.loading.set(false);
      },
      error: (err: { error?: { detail?: string } }) => {
        this.error.set(err?.error?.detail || 'Failed to load promos');
        this.loading.set(false);
      },
    });
  }

  private buildBody(): Partial<PricePromotion> & {
    name: string;
    percent_off: number;
    category: string;
  } {
    const body: Partial<PricePromotion> & {
      name: string;
      percent_off: number;
      category: string;
    } = {
      name: this.draftName.trim(),
      percent_off: Math.max(1, Math.min(100, Number(this.draftPercent) || 1)),
      category: this.draftCategory.trim(),
      promo_type: 'percent_off_category',
      channels: this.draftChannels ? [this.draftChannels] : null,
      start_time_local: this.draftStartTime.trim() || null,
      end_time_local: this.draftEndTime.trim() || null,
    };
    return body;
  }

  resetDraft(): void {
    this.editingId.set(null);
    this.draftName = '';
    this.draftPercent = 20;
    this.draftCategory = 'Beverages';
    this.draftChannels = '';
    this.draftStartTime = '';
    this.draftEndTime = '';
  }

  startEdit(p: PricePromotion): void {
    this.editingId.set(p.id);
    this.error.set(null);
    this.ok.set(false);
    this.draftName = p.name || '';
    this.draftPercent = p.percent_off || 1;
    this.draftCategory = p.category || '';
    const ch = Array.isArray(p.channels) && p.channels.length ? String(p.channels[0]) : '';
    this.draftChannels = ch;
    this.draftStartTime = (p.start_time_local || '').trim();
    this.draftEndTime = (p.end_time_local || '').trim();
    // Scroll form into view for long lists.
    document.querySelector('[data-testid="settings-promos-section"]')?.scrollIntoView({
      behavior: 'smooth',
      block: 'start',
    });
  }

  cancelEdit(): void {
    this.resetDraft();
    this.error.set(null);
    this.ok.set(false);
  }

  save(): void {
    if (!this.canSave()) return;
    this.saving.set(true);
    this.error.set(null);
    this.ok.set(false);
    const body = this.buildBody();
    const id = this.editingId();
    const req$ =
      id != null
        ? this.api.updatePromo(id, body)
        : this.api.createPromo({ ...body, enabled: true, stackable: false });
    req$.subscribe({
      next: () => {
        this.saving.set(false);
        this.ok.set(true);
        this.resetDraft();
        this.reload();
        setTimeout(() => this.ok.set(false), 2500);
      },
      error: (err: { error?: { detail?: string } }) => {
        this.saving.set(false);
        this.error.set(err?.error?.detail || (id != null ? 'Update failed' : 'Create failed'));
      },
    });
  }

  toggleEnabled(p: PricePromotion, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.api.updatePromo(p.id, { enabled: checked }).subscribe({
      next: () => this.reload(),
      error: () => this.error.set('Update failed'),
    });
  }

  disable(p: PricePromotion): void {
    this.api.deletePromo(p.id).subscribe({
      next: () => {
        if (this.editingId() === p.id) {
          this.cancelEdit();
        }
        this.reload();
      },
      error: () => this.error.set('Disable failed'),
    });
  }
}
