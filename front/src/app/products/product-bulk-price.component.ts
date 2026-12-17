import { Component, inject, input, output, signal, computed, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import {
  ApiService,
  ProductBulkPriceAdjustPreview,
  ProductBulkPriceAdjustResult,
  ProductBulkPriceRounding,
} from '../services/api.service';
import { currencySymbolFromIsoCode } from '../shared/currency-symbol';

@Component({
  selector: 'app-product-bulk-price',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, TranslateDirective],
  template: `
    <div class="modal-overlay" (click)="onBackdropClick()">
      <div class="modal bulk-price-modal" (click)="$event.stopPropagation()">
        <div class="bulk-price-header">
          <h3>{{ 'PRODUCTS.BULK_PRICE_TITLE' | translate }}</h3>
          <button type="button" class="icon-btn" (click)="closed.emit()" [attr.aria-label]="'COMMON.CLOSE' | translate">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 6L6 18M6 6l12 12"/>
            </svg>
          </button>
        </div>

        <p class="bulk-price-lede">{{ 'PRODUCTS.BULK_PRICE_LEDE' | translate }}</p>

        @if (error()) {
          <div class="error-banner bulk-price-error">{{ error() }}</div>
        }

        <div class="bulk-price-form">
          <div class="form-group">
            <label for="bulk-price-percent">{{ 'PRODUCTS.BULK_PRICE_PERCENT' | translate }}</label>
            <input
              id="bulk-price-percent"
              type="number"
              step="0.1"
              [(ngModel)]="percent"
              (ngModelChange)="clearPreview()"
            />
            <small class="field-hint">{{ 'PRODUCTS.BULK_PRICE_PERCENT_HINT' | translate }}</small>
          </div>

          <div class="form-group">
            <label for="bulk-price-rounding">{{ 'PRODUCTS.BULK_PRICE_ROUNDING' | translate }}</label>
            <select
              id="bulk-price-rounding"
              [(ngModel)]="rounding"
              (ngModelChange)="clearPreview()"
            >
              <option value="step_10">{{ 'PRODUCTS.BULK_PRICE_ROUNDING_10' | translate }}</option>
              <option value="ending_95">{{ 'PRODUCTS.BULK_PRICE_ROUNDING_95' | translate }}</option>
              <option value="ending_99">{{ 'PRODUCTS.BULK_PRICE_ROUNDING_99' | translate }}</option>
              <option value="ending_00">{{ 'PRODUCTS.BULK_PRICE_ROUNDING_00' | translate }}</option>
              <option value="step_50">{{ 'PRODUCTS.BULK_PRICE_ROUNDING_50' | translate }}</option>
              <option value="none">{{ 'PRODUCTS.BULK_PRICE_ROUNDING_NONE' | translate }}</option>
            </select>
            <small class="field-hint">{{ 'PRODUCTS.BULK_PRICE_ROUNDING_HINT' | translate }}</small>
          </div>

          <label class="checkbox-row">
            <input type="checkbox" [(ngModel)]="onlyFiltered" (ngModelChange)="clearPreview()" />
            <span>{{ 'PRODUCTS.BULK_PRICE_ONLY_FILTERED' | translate: { count: filteredProductIds().length } }}</span>
          </label>
        </div>

        <div class="bulk-price-actions">
          <button
            type="button"
            class="btn btn-secondary"
            (click)="runPreview()"
            [disabled]="loading()"
          >
            {{ loading() ? ('COMMON.LOADING' | translate) : ('PRODUCTS.BULK_PRICE_PREVIEW' | translate) }}
          </button>
        </div>

        @if (preview()) {
          <p class="field-hint">
            {{
              'PRODUCTS.BULK_PRICE_SUMMARY'
                | translate
                  : {
                      total: preview()!.summary.total,
                      changed: preview()!.summary.changed,
                      skipped: preview()!.summary.skipped,
                    }
            }}
          </p>
          <div class="bulk-price-table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>{{ 'PRODUCTS.PRODUCT_NAME' | translate }}</th>
                  <th>{{ 'PRODUCTS.BULK_PRICE_OLD' | translate }}</th>
                  <th>{{ 'PRODUCTS.BULK_PRICE_NEW' | translate }}</th>
                </tr>
              </thead>
              <tbody>
                @for (row of preview()!.items; track row.product_id) {
                  <tr [class.row-unchanged]="!row.changed">
                    <td>{{ row.name }}</td>
                    <td class="price">{{ formatCents(row.old_price_cents) }}</td>
                    <td class="price" [class.price-changed]="row.changed">
                      {{ formatCents(row.new_price_cents) }}
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>

          <div class="bulk-price-footer">
            <button type="button" class="btn btn-secondary" (click)="closed.emit()" [disabled]="confirming()">
              {{ 'COMMON.CANCEL' | translate }}
            </button>
            <button
              type="button"
              class="btn btn-primary"
              (click)="confirmAdjust()"
              [disabled]="confirming() || changedCount() === 0"
            >
              {{
                confirming()
                  ? ('PRODUCTS.BULK_PRICE_CONFIRMING' | translate)
                  : ('PRODUCTS.BULK_PRICE_CONFIRM' | translate: { count: changedCount() })
              }}
            </button>
          </div>
        }
      </div>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrl: './product-bulk-price.component.scss',
})
export class ProductBulkPriceComponent {
  private api = inject(ApiService);
  private translate = inject(TranslateService);

  /** Product ids currently visible in the list filter (optional scope). */
  filteredProductIds = input<number[]>([]);
  currencyCode = input<string>('EUR');

  closed = output<void>();
  applied = output<ProductBulkPriceAdjustResult>();

  percent = 10;
  rounding: ProductBulkPriceRounding = 'step_10';
  onlyFiltered = false;

  loading = signal(false);
  confirming = signal(false);
  error = signal('');
  preview = signal<ProductBulkPriceAdjustPreview | null>(null);

  changedCount = computed(() => this.preview()?.summary.changed ?? 0);

  clearPreview() {
    this.preview.set(null);
    this.error.set('');
  }

  runPreview() {
    this.loading.set(true);
    this.error.set('');
    this.api.previewProductBulkPriceAdjust(this.buildBody()).subscribe({
      next: (res) => {
        this.preview.set(res);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(this.mapError(err));
        this.loading.set(false);
      },
    });
  }

  confirmAdjust() {
    if (this.changedCount() === 0) return;
    this.confirming.set(true);
    this.error.set('');
    this.api.confirmProductBulkPriceAdjust(this.buildBody()).subscribe({
      next: (result) => {
        this.confirming.set(false);
        this.applied.emit(result);
      },
      error: (err) => {
        this.error.set(this.mapError(err));
        this.confirming.set(false);
      },
    });
  }

  formatCents(cents: number): string {
    const major = (cents || 0) / 100;
    const sym = currencySymbolFromIsoCode(this.translate, this.currencyCode());
    return `${sym}${major.toFixed(2)}`;
  }

  onBackdropClick() {
    if (!this.confirming()) this.closed.emit();
  }

  private buildBody() {
    const ids = this.onlyFiltered ? this.filteredProductIds().filter((id) => Number.isFinite(id)) : null;
    return {
      percent: Number(this.percent),
      rounding: this.rounding,
      product_ids: ids && ids.length > 0 ? ids : null,
    };
  }

  private mapError(err: { error?: { detail?: string } }): string {
    const detail = err?.error?.detail;
    if (!detail) return this.translate.instant('COMMON.API_REQUEST_FAILED');
    const code = String(detail);
    const key = `API_ERRORS.${code.toUpperCase()}`;
    const translated = this.translate.instant(key);
    return translated !== key ? translated : code;
  }
}
