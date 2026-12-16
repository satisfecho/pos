import { Component, inject, input, output, signal, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import {
  ApiService,
  MigrationCsvConfirmResult,
  MigrationCsvPreviewResponse,
  MigrationCsvPreviewRow,
} from '../services/api.service';

export type MigrationCsvKind = 'tables' | 'billing-customers' | 'orders';

@Component({
  selector: 'app-migration-csv-import',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, TranslateDirective],
  template: `
    <div class="modal-overlay" (click)="onBackdropClick()">
      <div class="modal csv-import-modal" (click)="$event.stopPropagation()" data-testid="migration-csv-import">
        <div class="csv-import-header">
          <h3>{{ titleKey() | translate }}</h3>
          <button type="button" class="icon-btn" (click)="closed.emit()" [attr.aria-label]="'COMMON.CLOSE' | translate">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 6L6 18M6 6l12 12"/>
            </svg>
          </button>
        </div>

        <p class="csv-import-lede">{{ ledeKey() | translate }}</p>

        @if (error()) {
          <div class="error-banner">{{ error() }}</div>
        }

        @if (step() === 'source') {
          <div class="form-group">
            <label for="migration-csv-file">{{ 'MIGRATION_CSV.FILE' | translate }}</label>
            <input
              id="migration-csv-file"
              type="file"
              accept=".csv,.tsv,text/csv,text/tab-separated-values,text/plain"
              (change)="onFileSelected($event)"
            />
          </div>
          <div class="form-group">
            <label for="migration-csv-paste">{{ 'MIGRATION_CSV.PASTE' | translate }}</label>
            <textarea
              id="migration-csv-paste"
              rows="8"
              [(ngModel)]="csvText"
              [placeholder]="placeholderKey() | translate"
            ></textarea>
            <small class="field-hint">{{ hintKey() | translate }}</small>
          </div>
          <div class="modal-actions">
            <button type="button" class="btn btn-secondary" (click)="closed.emit()">{{ 'COMMON.CANCEL' | translate }}</button>
            <button type="button" class="btn btn-primary" (click)="loadPreview()" [disabled]="loading()" data-testid="migration-csv-preview">
              {{ loading() ? ('COMMON.LOADING' | translate) : ('MIGRATION_CSV.PREVIEW' | translate) }}
            </button>
          </div>
        } @else {
          @if (preview(); as p) {
            <p class="summary">
              @if (kind() === 'orders') {
                {{
                  'MIGRATION_CSV.SUMMARY_ORDERS'
                    | translate
                      : {
                          valid: p.summary.valid,
                          total: p.summary.total,
                          create: p.summary.create,
                          skip: p.summary.skip || 0,
                          invalid: p.summary.invalid,
                        }
                }}
              } @else {
                {{
                  'MIGRATION_CSV.SUMMARY'
                    | translate
                      : {
                          valid: p.summary.valid,
                          total: p.summary.total,
                          create: p.summary.create,
                          update: p.summary.update,
                          invalid: p.summary.invalid,
                        }
                }}
              }
            </p>
            <div class="preview-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>{{ 'MIGRATION_CSV.NAME' | translate }}</th>
                    <th>{{ 'MIGRATION_CSV.ACTION' | translate }}</th>
                    <th>{{ 'MIGRATION_CSV.STATUS' | translate }}</th>
                  </tr>
                </thead>
                <tbody>
                  @for (row of p.items; track row.row_index) {
                    <tr [class.invalid]="!row.valid">
                      <td>{{ row.row_index + 1 }}</td>
                      <td>
                        {{ row.name || '—' }}
                        @if (row.floor_name) {
                          <small class="meta"> · {{ row.floor_name }}@if (row.floor_will_create) { *}@if (row.seat_count) { · {{ row.seat_count }} }</small>
                        }
                        @if (row.email || row.tax_id) {
                          <small class="meta"> · {{ row.email || row.tax_id }}</small>
                        }
                        @if (kind() === 'orders') {
                          <small class="meta">
                            @if (row.ordered_at) { · {{ row.ordered_at }} }
                            @if (row.line_count) { · {{ row.line_count }} lines }
                            @if (row.table_name) { · {{ row.table_name }} }
                          </small>
                        }
                      </td>
                      <td>{{ row.valid ? row.action : 'skip' }}</td>
                      <td>
                        @if (row.valid) {
                          OK
                        } @else {
                          {{ row.errors.join(', ') }}
                        }
                      </td>
                    </tr>
                  }
                </tbody>
              </table>
            </div>
            <div class="modal-actions">
              <button type="button" class="btn btn-secondary" (click)="step.set('source')" [disabled]="loading()">
                {{ 'COMMON.BACK' | translate }}
              </button>
              <button
                type="button"
                class="btn btn-primary"
                (click)="confirm()"
                [disabled]="loading() || p.summary.valid === 0"
                data-testid="migration-csv-confirm"
              >
                {{
                  loading()
                    ? ('MIGRATION_CSV.CONFIRMING' | translate)
                    : ('MIGRATION_CSV.CONFIRM' | translate: { count: p.summary.valid })
                }}
              </button>
            </div>
          }
        }
      </div>
    </div>
  `,
  styles: [
    `
      .csv-import-modal {
        max-width: 720px;
        width: 100%;
        max-height: 90vh;
        overflow: auto;
      }
      .csv-import-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 1rem;
      }
      .csv-import-lede {
        color: var(--color-text-muted);
        margin: 0 0 1rem;
      }
      .field-hint {
        display: block;
        margin-top: 0.35rem;
        color: var(--color-text-muted);
        font-size: 0.85rem;
      }
      .error-banner {
        background: #fef2f2;
        color: #b91c1c;
        padding: 0.75rem 1rem;
        border-radius: 6px;
        margin-bottom: 1rem;
      }
      .preview-table-wrap {
        overflow: auto;
        max-height: 40vh;
        margin-bottom: 1rem;
        border: 1px solid var(--color-border);
        border-radius: 6px;
      }
      table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.9rem;
      }
      th,
      td {
        padding: 0.5rem 0.75rem;
        border-bottom: 1px solid var(--color-border);
        text-align: left;
      }
      tr.invalid td {
        color: #b91c1c;
      }
      .meta {
        color: var(--color-text-muted);
      }
      .summary {
        margin-bottom: 0.75rem;
      }
      .modal-actions {
        display: flex;
        justify-content: flex-end;
        gap: 0.5rem;
      }
    `,
  ],
  changeDetection: ChangeDetectionStrategy.Eager,
})
export class MigrationCsvImportComponent {
  private api = inject(ApiService);
  private translate = inject(TranslateService);

  kind = input.required<MigrationCsvKind>();
  titleKey = input.required<string>();
  ledeKey = input.required<string>();
  hintKey = input.required<string>();
  placeholderKey = input.required<string>();

  closed = output<void>();
  imported = output<MigrationCsvConfirmResult>();

  step = signal<'source' | 'preview'>('source');
  loading = signal(false);
  error = signal('');
  preview = signal<MigrationCsvPreviewResponse | null>(null);
  csvText = '';

  onBackdropClick(): void {
    if (!this.loading()) {
      this.closed.emit();
    }
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      this.csvText = String(reader.result || '');
    };
    reader.readAsText(file);
  }

  loadPreview(): void {
    const csv = this.csvText.trim();
    if (!csv) {
      this.error.set(this.translate.instant('MIGRATION_CSV.EMPTY'));
      return;
    }
    this.loading.set(true);
    this.error.set('');
    const kind = this.kind();
    const req =
      kind === 'tables'
        ? this.api.previewTablesBulkImportCsv(csv)
        : kind === 'orders'
          ? this.api.previewOrdersBulkImportCsv(csv)
          : this.api.previewBillingCustomersBulkImportCsv(csv);
    req.subscribe({
      next: (res) => {
        this.preview.set(res);
        this.step.set('preview');
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.error.set(err?.error?.detail || this.translate.instant('MIGRATION_CSV.PREVIEW_FAILED'));
      },
    });
  }

  confirm(): void {
    const items = this.preview()?.items;
    if (!items?.length) return;
    this.loading.set(true);
    this.error.set('');
    const kind = this.kind();
    const req =
      kind === 'tables'
        ? this.api.confirmTablesBulkImport(items as MigrationCsvPreviewRow[])
        : kind === 'orders'
          ? this.api.confirmOrdersBulkImport(items as MigrationCsvPreviewRow[])
          : this.api.confirmBillingCustomersBulkImport(items as MigrationCsvPreviewRow[]);
    req.subscribe({
      next: (res) => {
        this.loading.set(false);
        this.imported.emit(res);
        this.closed.emit();
      },
      error: (err) => {
        this.loading.set(false);
        this.error.set(err?.error?.detail || this.translate.instant('MIGRATION_CSV.CONFIRM_FAILED'));
      },
    });
  }
}
