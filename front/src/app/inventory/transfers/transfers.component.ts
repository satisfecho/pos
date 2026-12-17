/**
 * Warehouse Transfers - list and create (#588)
 */

import { Component, OnInit, inject, signal, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterModule } from '@angular/router';
import { FormsModule, ReactiveFormsModule, FormBuilder, FormGroup, Validators, FormArray } from '@angular/forms';
import { SidebarComponent } from '../../shared/sidebar.component';
import { FocusFirstInputDirective } from '../../shared/focus-first-input.directive';
import { InventoryService } from '../inventory.service';
import { ApiService } from '../../services/api.service';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import {
  WarehouseTransfer,
  TransferStatus,
  Warehouse,
  InventoryItem,
  UnitOfMeasure,
  inventoryUnitKey,
} from '../inventory.types';

@Component({
  selector: 'app-transfers',
  standalone: true,
  imports: [
    CommonModule,
    RouterModule,
    FormsModule,
    ReactiveFormsModule,
    SidebarComponent,
    FocusFirstInputDirective,
    TranslatePipe, TranslateDirective,
  ],
  template: `
    <app-sidebar>
      <div class="page-header">
        <h1>{{ 'INVENTORY.TRANSFERS.TITLE' | translate }}</h1>
        <div class="header-actions">
          <button class="btn btn-primary" type="button" (click)="openCreateModal()">
            {{ 'INVENTORY.TRANSFERS.CREATE' | translate }}
          </button>
        </div>
      </div>

      <div class="content">
        <div class="settings-row">
          <label class="checkbox-label">
            <input
              type="checkbox"
              [checked]="allowNegative()"
              [disabled]="savingSetting()"
              (change)="toggleAllowNegative($event)"
            />
            <span>{{ 'INVENTORY.TRANSFERS.ALLOW_NEGATIVE' | translate }}</span>
          </label>
          <p class="hint">{{ 'INVENTORY.TRANSFERS.ALLOW_NEGATIVE_HINT' | translate }}</p>
        </div>

        <div class="filters-bar">
          <select [(ngModel)]="statusFilter" (change)="loadTransfers()">
            <option value="">{{ 'INVENTORY.TRANSFERS.ALL_STATUSES' | translate }}</option>
            @for (status of statuses; track status) {
              <option [value]="status">{{ 'INVENTORY.TRANSFERS.STATUS_' + status.toUpperCase() | translate }}</option>
            }
          </select>
        </div>

        @if (error()) {
          <div class="error-banner">
            <span>{{ error() }}</span>
            <button class="icon-btn" type="button" (click)="error.set('')">×</button>
          </div>
        }

        @if (loading()) {
          <div class="empty-state"><p>{{ 'INVENTORY.TRANSFERS.LOADING' | translate }}</p></div>
        } @else if (transfers().length === 0) {
          <div class="empty-state">
            <h3>{{ 'INVENTORY.TRANSFERS.NO_TRANSFERS' | translate }}</h3>
            <p>{{ 'INVENTORY.TRANSFERS.NO_TRANSFERS_DESC' | translate }}</p>
            <button class="btn btn-primary" type="button" (click)="openCreateModal()">
              {{ 'INVENTORY.TRANSFERS.CREATE' | translate }}
            </button>
          </div>
        } @else {
          <div class="table-card">
            <table>
              <thead>
                <tr>
                  <th>{{ 'INVENTORY.TRANSFERS.NUMBER' | translate }}</th>
                  <th>{{ 'INVENTORY.TRANSFERS.FROM' | translate }}</th>
                  <th>{{ 'INVENTORY.TRANSFERS.TO' | translate }}</th>
                  <th>{{ 'INVENTORY.TRANSFERS.STATUS' | translate }}</th>
                  <th>{{ 'INVENTORY.TRANSFERS.LINES' | translate }}</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                @for (row of transfers(); track row.id) {
                  <tr>
                    <td class="code-cell">{{ row.transfer_number }}</td>
                    <td>{{ row.from_warehouse_name }}</td>
                    <td>{{ row.to_warehouse_name }}</td>
                    <td>
                      <span class="status-badge" [class]="row.status">
                        {{ 'INVENTORY.TRANSFERS.STATUS_' + row.status.toUpperCase() | translate }}
                      </span>
                    </td>
                    <td>{{ row.items_count ?? row.items?.length ?? 0 }}</td>
                    <td class="actions">
                      <a class="btn btn-secondary btn-sm" [routerLink]="['/inventory/transfers', row.id]">
                        {{ 'INVENTORY.COMMON.VIEW' | translate }}
                      </a>
                    </td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        }
      </div>

      @if (showModal()) {
        <div class="modal-overlay">
          <div class="modal modal-lg" (click)="$event.stopPropagation()" appFocusFirstInput>
            <div class="form-header">
              <h3>{{ 'INVENTORY.TRANSFERS.NEW_TRANSFER' | translate }}</h3>
              <button class="icon-btn" type="button" (click)="closeModal()">×</button>
            </div>
            <form [formGroup]="form" (ngSubmit)="saveTransfer()">
              <div class="form-row">
                <div class="form-group">
                  <label for="from_wh">{{ 'INVENTORY.TRANSFERS.FROM' | translate }}</label>
                  <select id="from_wh" formControlName="from_warehouse_id" required>
                    @for (wh of warehouses(); track wh.id) {
                      <option [ngValue]="wh.id">{{ wh.name }}</option>
                    }
                  </select>
                </div>
                <div class="form-group">
                  <label for="to_wh">{{ 'INVENTORY.TRANSFERS.TO' | translate }}</label>
                  <select id="to_wh" formControlName="to_warehouse_id" required>
                    @for (wh of warehouses(); track wh.id) {
                      <option [ngValue]="wh.id">{{ wh.name }}</option>
                    }
                  </select>
                </div>
              </div>
              <div class="form-group">
                <label for="tr_notes">{{ 'INVENTORY.ITEMS.NOTES' | translate }}</label>
                <input id="tr_notes" type="text" formControlName="notes" />
              </div>

              <div formArrayName="items">
                <div class="lines-header">
                  <h4>{{ 'INVENTORY.TRANSFERS.LINES' | translate }}</h4>
                  <button type="button" class="btn btn-secondary btn-sm" (click)="addLine()">
                    {{ 'INVENTORY.TRANSFERS.ADD_LINE' | translate }}
                  </button>
                </div>
                @for (line of items.controls; track $index; let i = $index) {
                  <div class="form-row line-row" [formGroupName]="i">
                    <div class="form-group">
                      <label>{{ 'INVENTORY.ITEMS.NAME' | translate }}</label>
                      <select formControlName="inventory_item_id" required>
                        @for (item of inventoryItems(); track item.id) {
                          <option [ngValue]="item.id">{{ item.sku }} - {{ item.name }}</option>
                        }
                      </select>
                    </div>
                    <div class="form-group form-group-sm">
                      <label>{{ 'INVENTORY.ITEMS.QUANTITY' | translate }}</label>
                      <input type="number" min="0.0001" step="any" formControlName="quantity" required />
                    </div>
                    <div class="form-group form-group-sm">
                      <label>{{ 'INVENTORY.ITEMS.UNIT' | translate }}</label>
                      <select formControlName="unit" required>
                        @for (u of units; track u) {
                          <option [value]="u">{{ inventoryUnitKey(u) | translate }}</option>
                        }
                      </select>
                    </div>
                    <button type="button" class="icon-btn icon-btn-danger" (click)="removeLine(i)" [disabled]="items.length <= 1">×</button>
                  </div>
                }
              </div>

              <div class="form-actions">
                <button type="button" class="btn btn-secondary" (click)="closeModal()">
                  {{ 'INVENTORY.COMMON.CANCEL' | translate }}
                </button>
                <button type="submit" class="btn btn-primary" [disabled]="!form.valid || saving()">
                  {{ saving() ? ('INVENTORY.COMMON.SAVING' | translate) : ('INVENTORY.COMMON.CREATE' | translate) }}
                </button>
              </div>
            </form>
          </div>
        </div>
      }
    </app-sidebar>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styleUrl: './transfers.component.scss',
})
export class TransfersComponent implements OnInit {
  private inventoryService = inject(InventoryService);
  private api = inject(ApiService);
  private fb = inject(FormBuilder);

  transfers = signal<WarehouseTransfer[]>([]);
  warehouses = signal<Warehouse[]>([]);
  inventoryItems = signal<InventoryItem[]>([]);
  loading = signal(true);
  saving = signal(false);
  savingSetting = signal(false);
  allowNegative = signal(false);
  error = signal('');
  showModal = signal(false);
  statusFilter = '';
  statuses: TransferStatus[] = ['draft', 'shipped', 'received', 'cancelled'];
  units: UnitOfMeasure[] = [
    'piece',
    'gram',
    'kilogram',
    'liter',
    'milliliter',
    'centiliter',
  ];

  form: FormGroup = this.fb.group({
    from_warehouse_id: [null as number | null, Validators.required],
    to_warehouse_id: [null as number | null, Validators.required],
    notes: [''],
    items: this.fb.array([this.newLine()]),
  });

  get items(): FormArray {
    return this.form.get('items') as FormArray;
  }

  inventoryUnitKey = inventoryUnitKey;

  ngOnInit() {
    this.loadTransfers();
    this.inventoryService.getWarehouses(true).subscribe({
      next: (rows) => this.warehouses.set(rows),
    });
    this.inventoryService.getItems({ activeOnly: true }).subscribe({
      next: (rows) => this.inventoryItems.set(rows),
    });
    this.api.getTenantSettings().subscribe({
      next: (s) => this.allowNegative.set(!!s.inventory_allow_negative_stock),
    });
  }

  loadTransfers() {
    this.loading.set(true);
    const status = (this.statusFilter || undefined) as TransferStatus | undefined;
    this.inventoryService.getTransfers({ status }).subscribe({
      next: (rows) => {
        this.transfers.set(rows);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail || 'Failed to load transfers');
        this.loading.set(false);
      },
    });
  }

  toggleAllowNegative(event: Event) {
    const checked = (event.target as HTMLInputElement).checked;
    this.savingSetting.set(true);
    this.api.updateTenantSettings({ inventory_allow_negative_stock: checked }).subscribe({
      next: (s) => {
        this.allowNegative.set(!!s.inventory_allow_negative_stock);
        this.savingSetting.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail || 'Failed to update setting');
        this.savingSetting.set(false);
        (event.target as HTMLInputElement).checked = this.allowNegative();
      },
    });
  }

  newLine() {
    return this.fb.group({
      inventory_item_id: [null as number | null, Validators.required],
      quantity: [1, [Validators.required, Validators.min(0.0001)]],
      unit: ['liter' as UnitOfMeasure, Validators.required],
    });
  }

  addLine() {
    this.items.push(this.newLine());
  }

  removeLine(index: number) {
    if (this.items.length > 1) this.items.removeAt(index);
  }

  openCreateModal() {
    const wh = this.warehouses();
    this.form.reset({
      from_warehouse_id: wh[0]?.id ?? null,
      to_warehouse_id: wh.length > 1 ? wh[1].id : wh[0]?.id ?? null,
      notes: '',
    });
    while (this.items.length > 1) this.items.removeAt(0);
    this.items.at(0).reset({ inventory_item_id: null, quantity: 1, unit: 'liter' });
    this.showModal.set(true);
  }

  closeModal() {
    this.showModal.set(false);
  }

  saveTransfer() {
    if (!this.form.valid) return;
    this.saving.set(true);
    const raw = this.form.getRawValue();
    this.inventoryService
      .createTransfer({
        from_warehouse_id: raw.from_warehouse_id,
        to_warehouse_id: raw.to_warehouse_id,
        notes: raw.notes || null,
        items: raw.items,
      })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.closeModal();
          this.loadTransfers();
        },
        error: (err) => {
          this.error.set(err.error?.detail || 'Failed to create transfer');
          this.saving.set(false);
        },
      });
  }
}
