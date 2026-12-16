/**
 * Warehouse transfer detail: ship / receive / pick list (#588)
 */

import { Component, OnInit, inject, signal, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, RouterModule } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { SidebarComponent } from '../../shared/sidebar.component';
import { InventoryService } from '../inventory.service';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { WarehouseTransfer, PickList, inventoryUnitKey } from '../inventory.types';

@Component({
  selector: 'app-transfer-detail',
  standalone: true,
  imports: [CommonModule, RouterModule, FormsModule, SidebarComponent, TranslatePipe, TranslateDirective],
  template: `
    <app-sidebar>
      @if (loading()) {
        <div class="empty-state"><p>{{ 'INVENTORY.TRANSFERS.LOADING' | translate }}</p></div>
      } @else if (transfer()) {
        <div class="page-header">
          <div>
            <a routerLink="/inventory/transfers" class="back-link">
              {{ 'INVENTORY.TRANSFERS.BACK' | translate }}
            </a>
            <h1>{{ transfer()!.transfer_number }}</h1>
          </div>
          <div class="header-actions">
            @if (transfer()!.status === 'draft') {
              <button class="btn btn-secondary" type="button" [disabled]="busy()" (click)="cancel()">
                {{ 'INVENTORY.COMMON.CANCEL' | translate }}
              </button>
              <button class="btn btn-primary" type="button" [disabled]="busy()" (click)="ship()">
                {{ 'INVENTORY.TRANSFERS.SHIP' | translate }}
              </button>
            }
            @if (transfer()!.status === 'shipped') {
              <button class="btn btn-primary" type="button" [disabled]="busy()" (click)="receive()">
                {{ 'INVENTORY.TRANSFERS.RECEIVE' | translate }}
              </button>
            }
          </div>
        </div>

        @if (error()) {
          <div class="error-banner">
            <span>{{ error() }}</span>
            <button class="icon-btn" type="button" (click)="error.set('')">×</button>
          </div>
        }

        <div class="content">
          <div class="meta-grid">
            <div>
              <span class="label">{{ 'INVENTORY.TRANSFERS.STATUS' | translate }}</span>
              <span class="status-badge" [class]="transfer()!.status">
                {{ 'INVENTORY.TRANSFERS.STATUS_' + transfer()!.status.toUpperCase() | translate }}
              </span>
            </div>
            <div>
              <span class="label">{{ 'INVENTORY.TRANSFERS.FROM' | translate }}</span>
              <strong>{{ transfer()!.from_warehouse_name }}</strong>
            </div>
            <div>
              <span class="label">{{ 'INVENTORY.TRANSFERS.TO' | translate }}</span>
              <strong>{{ transfer()!.to_warehouse_name }}</strong>
            </div>
            @if (transfer()!.notes) {
              <div>
                <span class="label">{{ 'INVENTORY.ITEMS.NOTES' | translate }}</span>
                <span>{{ transfer()!.notes }}</span>
              </div>
            }
          </div>

          <div class="table-card">
            <h3>{{ 'INVENTORY.TRANSFERS.LINES' | translate }}</h3>
            <table>
              <thead>
                <tr>
                  <th>{{ 'INVENTORY.ITEMS.SKU' | translate }}</th>
                  <th>{{ 'INVENTORY.ITEMS.NAME' | translate }}</th>
                  <th>{{ 'INVENTORY.ITEMS.QUANTITY' | translate }}</th>
                  <th>{{ 'INVENTORY.TRANSFERS.PICKED' | translate }}</th>
                </tr>
              </thead>
              <tbody>
                @for (line of transfer()!.items || []; track line.id) {
                  <tr>
                    <td class="code-cell">{{ line.inventory_item_sku }}</td>
                    <td>{{ line.inventory_item_name }}</td>
                    <td>{{ line.quantity }} {{ inventoryUnitKey('' + line.unit) | translate }}</td>
                    <td>{{ line.quantity_picked }}</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>

          @if (transfer()!.status === 'draft' || transfer()!.status === 'shipped') {
            <div class="table-card pick-card">
              <div class="pick-header">
                <h3>{{ 'INVENTORY.TRANSFERS.PICK_LIST' | translate }}</h3>
                <button class="btn btn-secondary btn-sm" type="button" [disabled]="busy()" (click)="savePickList()">
                  {{ 'INVENTORY.TRANSFERS.SAVE_PICKED' | translate }}
                </button>
              </div>
              @if (pickList(); as pick) {
                <table>
                  <thead>
                    <tr>
                      <th>{{ 'INVENTORY.ITEMS.SKU' | translate }}</th>
                      <th>{{ 'INVENTORY.ITEMS.NAME' | translate }}</th>
                      <th>{{ 'INVENTORY.TRANSFERS.TO_PICK' | translate }}</th>
                      <th>{{ 'INVENTORY.TRANSFERS.AVAILABLE' | translate }}</th>
                      <th>{{ 'INVENTORY.TRANSFERS.PICKED' | translate }}</th>
                    </tr>
                  </thead>
                  <tbody>
                    @for (line of pick.lines; track line.transfer_item_id; let i = $index) {
                      <tr>
                        <td class="code-cell">{{ line.sku }}</td>
                        <td>{{ line.name }}</td>
                        <td>{{ line.quantity }} {{ inventoryUnitKey(line.unit) | translate }}</td>
                        <td>{{ line.available_at_source ?? '-' }}</td>
                        <td>
                          <input
                            type="number"
                            min="0"
                            step="any"
                            [ngModel]="pickedQty()[i]"
                            (ngModelChange)="setPicked(i, $event)"
                          />
                        </td>
                      </tr>
                    }
                  </tbody>
                </table>
              }
            </div>
          }
        </div>
      }
    </app-sidebar>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styleUrl: './transfers.component.scss',
})
export class TransferDetailComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private inventoryService = inject(InventoryService);

  transfer = signal<WarehouseTransfer | null>(null);
  pickList = signal<PickList | null>(null);
  pickedQty = signal<number[]>([]);
  loading = signal(true);
  busy = signal(false);
  error = signal('');
  inventoryUnitKey = inventoryUnitKey;

  ngOnInit() {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    this.reload(id);
  }

  reload(id: number) {
    this.loading.set(true);
    this.inventoryService.getTransfer(id).subscribe({
      next: (t) => {
        this.transfer.set(t);
        this.loading.set(false);
        if (t.status === 'draft' || t.status === 'shipped') {
          this.loadPickList(id);
        }
      },
      error: (err) => {
        this.error.set(err.error?.detail || 'Failed to load transfer');
        this.loading.set(false);
      },
    });
  }

  loadPickList(id: number) {
    this.inventoryService.getTransferPickList(id).subscribe({
      next: (pick) => {
        this.pickList.set(pick);
        this.pickedQty.set(pick.lines.map((l) => l.quantity_picked ?? 0));
      },
    });
  }

  setPicked(index: number, value: number | string) {
    const next = [...this.pickedQty()];
    next[index] = Number(value);
    this.pickedQty.set(next);
  }

  savePickList() {
    const t = this.transfer();
    const pick = this.pickList();
    if (!t || !pick) return;
    this.busy.set(true);
    const items = pick.lines.map((line, i) => ({
      transfer_item_id: line.transfer_item_id!,
      quantity_picked: this.pickedQty()[i] ?? 0,
    }));
    this.inventoryService.updateTransferPickList(t.id, items).subscribe({
      next: (updated) => {
        this.pickList.set(updated);
        this.pickedQty.set(updated.lines.map((l) => l.quantity_picked ?? 0));
        this.reload(t.id);
        this.busy.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail || 'Failed to save pick list');
        this.busy.set(false);
      },
    });
  }

  ship() {
    const t = this.transfer();
    if (!t) return;
    this.busy.set(true);
    this.inventoryService.shipTransfer(t.id).subscribe({
      next: (updated) => {
        this.transfer.set(updated);
        this.busy.set(false);
        this.loadPickList(updated.id);
      },
      error: (err) => {
        this.error.set(err.error?.detail || 'Ship failed');
        this.busy.set(false);
      },
    });
  }

  receive() {
    const t = this.transfer();
    if (!t) return;
    this.busy.set(true);
    this.inventoryService.receiveTransfer(t.id).subscribe({
      next: (updated) => {
        this.transfer.set(updated);
        this.busy.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail || 'Receive failed');
        this.busy.set(false);
      },
    });
  }

  cancel() {
    const t = this.transfer();
    if (!t) return;
    this.busy.set(true);
    this.inventoryService.cancelTransfer(t.id).subscribe({
      next: (updated) => {
        this.transfer.set(updated);
        this.busy.set(false);
      },
      error: (err) => {
        this.error.set(err.error?.detail || 'Cancel failed');
        this.busy.set(false);
      },
    });
  }
}
