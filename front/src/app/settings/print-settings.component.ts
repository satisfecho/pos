import { Component, inject, OnInit, signal, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import {
  ApiService,
  PrintAgent,
  PrintAgentPrinterReport,
  PrintBridgeStatus,
} from '../services/api.service';

@Component({
  selector: 'app-print-settings',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, TranslateDirective],
  template: `
    <div class="section" data-testid="settings-printing-section">
      <div class="section-header">
        <h2>{{ 'SETTINGS.PRINTING_TITLE' | translate }}</h2>
        <p>{{ 'SETTINGS.PRINTING_SUBTITLE' | translate }}</p>
      </div>

      @if (status()) {
        <p
          class="bridge-status"
          [class.online]="status()!.agent_online"
          [class.offline]="!status()!.agent_online"
          data-testid="print-bridge-status"
        >
          {{
            status()!.agent_online
              ? ('SETTINGS.PRINTING_BRIDGE_ONLINE' | translate)
              : ('SETTINGS.PRINTING_BRIDGE_OFFLINE' | translate)
          }}
          @if (status()!.last_seen_at) {
            <span class="hint"> · {{ status()!.last_seen_at | date: 'medium' }}</span>
          }
          @if (status()!.reported_agent_version) {
            <span class="hint"> · v{{ status()!.reported_agent_version }}</span>
          }
        </p>
      }

      @if (status()?.update_available) {
        <div class="update-banner" data-testid="print-agent-update-banner">
          <p>{{ 'SETTINGS.PRINTING_AGENT_UPDATE' | translate }}</p>
          <p class="hint">
            {{ 'SETTINGS.PRINTING_AGENT_UPDATE_VERSIONS' | translate }}
            {{ status()!.reported_agent_version || '?' }}
            → {{ status()!.expected_agent_version }}
          </p>
          <a
            class="docs-link"
            [href]="status()!.update_url || defaultUpdateUrl"
            target="_blank"
            rel="noopener noreferrer"
            data-testid="print-agent-update-link"
            >{{ status()!.update_url || defaultUpdateUrl }}</a
          >
        </div>
      }

      <div class="form-group disclaimer-mode" data-testid="thermal-protocol-settings">
        <label for="thermal_print_protocol">
          {{ 'SETTINGS.PRINTING_PROTOCOL' | translate }}
        </label>
        <select
          id="thermal_print_protocol"
          name="thermal_print_protocol"
          [(ngModel)]="printProtocol"
          (ngModelChange)="savePrintProtocol()"
          [disabled]="savingProtocol()"
          data-testid="thermal-print-protocol"
        >
          <option value="escpos">{{ 'SETTINGS.PRINTING_PROTOCOL_ESCPOS' | translate }}</option>
          <option value="plain">{{ 'SETTINGS.PRINTING_PROTOCOL_PLAIN' | translate }}</option>
        </select>
        <small class="hint">{{ 'SETTINGS.PRINTING_PROTOCOL_HINT' | translate }}</small>
        @if (printProtocol === 'plain') {
          <p class="hint warn" data-testid="printing-protocol-plain-warn">
            {{ 'SETTINGS.PRINTING_PROTOCOL_PLAIN_WARN' | translate }}
          </p>
        }
        @if (protocolSaved()) {
          <p class="hint saved">{{ 'COMMON.SUCCESS' | translate }}</p>
        }
      </div>

      <div class="form-group disclaimer-mode" data-testid="thermal-paper-settings">
        <label for="thermal_paper_mm">
          {{ 'SETTINGS.PRINTING_PAPER_SIZE' | translate }}
        </label>
        <select
          id="thermal_paper_mm"
          name="thermal_paper_mm"
          [(ngModel)]="paperMm"
          (ngModelChange)="savePaperMm()"
          [disabled]="savingPaper()"
          data-testid="thermal-paper-mm"
        >
          <option [ngValue]="58">{{ 'SETTINGS.PRINTING_PAPER_58' | translate }}</option>
          <option [ngValue]="80">{{ 'SETTINGS.PRINTING_PAPER_80' | translate }}</option>
        </select>
        <small class="hint">{{ 'SETTINGS.PRINTING_PAPER_HINT' | translate }}</small>
        @if (paperSaved()) {
          <p class="hint saved">{{ 'COMMON.SUCCESS' | translate }}</p>
        }
      </div>

      <div class="form-group disclaimer-mode" data-testid="precuenta-disclaimer-settings">
        <label for="precuenta_print_disclaimer_mode">
          {{ 'SETTINGS.PRECUENTA_DISCLAIMER_MODE' | translate }}
        </label>
        <select
          id="precuenta_print_disclaimer_mode"
          name="precuenta_print_disclaimer_mode"
          [(ngModel)]="disclaimerMode"
          (ngModelChange)="saveDisclaimerMode()"
          [disabled]="savingDisclaimer()"
          data-testid="precuenta-disclaimer-mode"
        >
          <option value="auto">{{ 'SETTINGS.PRECUENTA_DISCLAIMER_AUTO' | translate }}</option>
          <option value="on">{{ 'SETTINGS.PRECUENTA_DISCLAIMER_ON' | translate }}</option>
          <option value="off">{{ 'SETTINGS.PRECUENTA_DISCLAIMER_OFF' | translate }}</option>
        </select>
        <small class="hint">{{ 'SETTINGS.PRECUENTA_DISCLAIMER_HINT' | translate }}</small>
        @if (disclaimerSaved()) {
          <p class="hint saved">{{ 'COMMON.SUCCESS' | translate }}</p>
        }
      </div>

      <div class="form-group disclaimer-mode" data-testid="kitchen-ticket-layout-settings">
        <label for="kitchen_ticket_layout">
          {{ 'SETTINGS.KITCHEN_TICKET_LAYOUT' | translate }}
        </label>
        <select
          id="kitchen_ticket_layout"
          name="kitchen_ticket_layout"
          [(ngModel)]="kitchenTicketLayout"
          (ngModelChange)="saveKitchenTicketLayout()"
          [disabled]="savingKitchenLayout()"
          data-testid="kitchen-ticket-layout"
        >
          <option value="classic">{{ 'SETTINGS.KITCHEN_TICKET_LAYOUT_CLASSIC' | translate }}</option>
          <option value="compact">{{ 'SETTINGS.KITCHEN_TICKET_LAYOUT_COMPACT' | translate }}</option>
        </select>
        <small class="hint">{{ 'SETTINGS.KITCHEN_TICKET_LAYOUT_HINT' | translate }}</small>
        @if (kitchenLayoutSaved()) {
          <p class="hint saved">{{ 'COMMON.SUCCESS' | translate }}</p>
        }
      </div>

      <div class="form-group disclaimer-mode" data-testid="receipt-merge-identical-settings">
        <label for="receipt_merge_identical_items">
          <input
            id="receipt_merge_identical_items"
            name="receipt_merge_identical_items"
            type="checkbox"
            [(ngModel)]="mergeIdenticalItems"
            (ngModelChange)="saveMergeIdenticalItems()"
            [disabled]="savingMergeIdentical()"
            data-testid="receipt-merge-identical-items"
          />
          {{ 'SETTINGS.RECEIPT_MERGE_IDENTICAL' | translate }}
        </label>
        <small class="hint">{{ 'SETTINGS.RECEIPT_MERGE_IDENTICAL_HINT' | translate }}</small>
        @if (mergeIdenticalSaved()) {
          <p class="hint saved">{{ 'COMMON.SUCCESS' | translate }}</p>
        }
      </div>

      <div class="form-grid">
        <label>
          <span>{{ 'SETTINGS.PRINTING_DEVICE_ID' | translate }}</span>
          <input
            type="text"
            [(ngModel)]="deviceId"
            data-testid="print-agent-device-id"
            placeholder="kitchen-pi-1"
          />
        </label>
        <label>
          <span>{{ 'SETTINGS.PRINTING_DISPLAY_NAME' | translate }}</span>
          <input type="text" [(ngModel)]="displayName" data-testid="print-agent-display-name" />
        </label>
      </div>

      <div class="actions">
        <button
          type="button"
          class="btn btn-primary"
          [disabled]="!deviceId.trim() || creating()"
          (click)="createAgent()"
          data-testid="print-agent-create"
        >
          {{ 'SETTINGS.PRINTING_CREATE_AGENT' | translate }}
        </button>
        <button type="button" class="btn btn-secondary" (click)="reload()" [disabled]="loading()">
          {{ 'SETTINGS.PRINTING_REFRESH' | translate }}
        </button>
      </div>

      @if (newToken()) {
        <div class="token-box" data-testid="print-agent-token-once">
          <p>{{ 'SETTINGS.PRINTING_TOKEN_ONCE' | translate }}</p>
          <code>{{ newToken() }}</code>
        </div>
      }

      @if (error()) {
        <p class="error">{{ error() }}</p>
      }

      <h3>{{ 'SETTINGS.PRINTING_AGENTS' | translate }}</h3>
      @if (loading()) {
        <p class="hint">{{ 'COMMON.LOADING' | translate }}</p>
      } @else if (!agents().length) {
        <p class="hint">{{ 'SETTINGS.PRINTING_AGENTS_EMPTY' | translate }}</p>
      } @else {
        <ul class="agent-list">
          @for (a of agents(); track a.id) {
            <li [attr.data-testid]="'print-agent-' + a.id">
              <div class="agent-row">
                <strong>{{ a.display_name }}</strong>
                <span class="hint"> ({{ a.device_id }})</span>
                @if (a.agent_version) {
                  <span class="hint">v{{ a.agent_version }}</span>
                }
                <span
                  [class.online]="a.online && !a.revoked_at"
                  [class.offline]="!a.online || !!a.revoked_at"
                >
                  {{
                    a.revoked_at
                      ? ('SETTINGS.PRINTING_REVOKED' | translate)
                      : a.online
                        ? ('SETTINGS.PRINTING_ONLINE' | translate)
                        : ('SETTINGS.PRINTING_OFFLINE' | translate)
                  }}
                </span>
                @if (a.last_seen_at) {
                  <span class="hint">{{ a.last_seen_at | date: 'medium' }}</span>
                }
                @if (!a.revoked_at) {
                  <button type="button" class="btn btn-secondary btn-sm" (click)="revoke(a)">
                    {{ 'SETTINGS.PRINTING_REVOKE' | translate }}
                  </button>
                }
              </div>
              @if (a.update_available && a.update_url) {
                <p class="hint warn" [attr.data-testid]="'print-agent-outdated-' + a.id">
                  {{ 'SETTINGS.PRINTING_AGENT_UPDATE' | translate }}
                  <a class="docs-link" [href]="a.update_url" target="_blank" rel="noopener noreferrer">{{
                    a.update_url
                  }}</a>
                </p>
              }
              @if (printerRows(a).length) {
                <ul class="printer-report" [attr.data-testid]="'print-agent-report-' + a.id">
                  @for (p of printerRows(a); track p.role) {
                    <li class="printer-row">
                      <div class="printer-meta">
                        <span class="role">{{ p.role }}</span>
                        <span class="hint"
                          >{{ p.host }}:{{ p.port }}
                          @if (modelLabel(p)) {
                            · {{ modelLabel(p) }}
                          }
                          @if (p.source) {
                            · {{ p.source }}
                          }
                        </span>
                      </div>
                      @if (!a.revoked_at && isTestableRole(p.role)) {
                        <button
                          type="button"
                          class="btn btn-secondary btn-sm"
                          [disabled]="testing() !== null || !canTestPrint()"
                          (click)="testPrint(asTestRole(p.role || 'kitchen'))"
                          [attr.data-testid]="'print-test-' + p.role"
                        >
                          {{ 'SETTINGS.PRINTING_TEST_BUTTON' | translate }}
                        </button>
                      }
                    </li>
                  }
                </ul>
                @if (a.last_report?.dry_run) {
                  <p class="hint">{{ 'SETTINGS.PRINTING_AGENT_DRY_RUN' | translate }}</p>
                }
                @if (testMessage()) {
                  <p class="hint saved" data-testid="print-test-message">{{ testMessage() }}</p>
                }
              } @else if (a.online && !a.revoked_at) {
                <p class="hint">{{ 'SETTINGS.PRINTING_NO_REPORT_YET' | translate }}</p>
                <div class="actions test-row-actions" data-testid="print-test-actions">
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    [disabled]="testing() !== null || !canTestPrint()"
                    (click)="testPrint('kitchen')"
                    data-testid="print-test-kitchen"
                  >
                    {{ 'SETTINGS.PRINTING_TEST_KITCHEN' | translate }}
                  </button>
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    [disabled]="testing() !== null || !canTestPrint()"
                    (click)="testPrint('bar')"
                    data-testid="print-test-bar"
                  >
                    {{ 'SETTINGS.PRINTING_TEST_BAR' | translate }}
                  </button>
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    [disabled]="testing() !== null || !canTestPrint()"
                    (click)="testPrint('receipt')"
                    data-testid="print-test-receipt"
                  >
                    {{ 'SETTINGS.PRINTING_TEST_RECEIPT' | translate }}
                  </button>
                </div>
              }
            </li>
          }
        </ul>
      }

      <p class="hint docs">
        <a
          class="docs-link"
          href="https://github.com/satisfecho/pos/blob/master/docs/0070-hardware-printing.md"
          target="_blank"
          rel="noopener noreferrer"
          data-testid="settings-printing-docs-link"
          >{{ 'SETTINGS.PRINTING_DOCS_LINK' | translate }}</a
        >
        <span> — {{ 'SETTINGS.PRINTING_AGENT_CMD_HINT' | translate }}</span>
      </p>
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
        color: #64748b;
        font-size: 0.9rem;
      }
      .docs-link {
        color: #0369a1;
        font-weight: 600;
        text-decoration: underline;
      }
      .docs-link:hover {
        color: #0c4a6e;
      }
      .form-grid {
        display: grid;
        gap: 0.75rem;
        max-width: 28rem;
        margin: 1rem 0;
      }
      label {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        font-size: 0.85rem;
      }
      input {
        padding: 0.5rem 0.65rem;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
      }
      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin-bottom: 1rem;
      }
      .bridge-status.online,
      .online {
        color: #15803d;
      }
      .bridge-status.offline,
      .offline {
        color: #b45309;
      }
      .token-box {
        background: #fef3c7;
        border: 1px solid #f59e0b;
        border-radius: 8px;
        padding: 0.75rem 1rem;
        margin-bottom: 1rem;
        word-break: break-all;
      }
      .agent-list {
        list-style: none;
        padding: 0;
        margin: 0 0 1rem;
      }
      .agent-list > li {
        padding: 0.65rem 0;
        border-bottom: 1px solid #e2e8f0;
      }
      .agent-row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.5rem;
      }
      .printer-report {
        list-style: none;
        margin: 0.4rem 0 0;
        padding: 0 0 0 0.25rem;
        font-size: 0.85rem;
      }
      .printer-row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.5rem;
        padding: 0.35rem 0;
      }
      .printer-meta {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 0.35rem 0.5rem;
        min-width: 0;
        flex: 1 1 14rem;
      }
      .printer-report .role {
        display: inline-block;
        min-width: 4.5rem;
        font-weight: 600;
        text-transform: capitalize;
      }
      .test-row-actions {
        margin-top: 0.5rem;
      }
      .btn-sm {
        padding: 0.25rem 0.5rem;
        font-size: 0.8rem;
      }
      .error {
        color: #b91c1c;
      }
      .docs {
        margin-top: 1.5rem;
      }
      .disclaimer-mode,
      .test-print {
        max-width: 36rem;
        margin: 1rem 0 1.25rem;
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
      }
      .disclaimer-mode select {
        padding: 0.5rem 0.65rem;
        border: 1px solid #cbd5e1;
        border-radius: 6px;
        max-width: 22rem;
      }
      .disclaimer-mode label:has(input[type='checkbox']) {
        flex-direction: row;
        align-items: flex-start;
        gap: 0.5rem;
        font-size: 0.95rem;
      }
      .disclaimer-mode input[type='checkbox'] {
        margin-top: 0.2rem;
      }
      .disclaimer-mode .saved,
      .test-print .saved {
        color: #15803d;
        margin: 0;
      }
      .disclaimer-mode .warn,
      .hint.warn {
        color: #b45309;
        margin: 0;
      }
      .update-banner {
        max-width: 40rem;
        margin: 0.75rem 0 1.25rem;
        padding: 0.75rem 1rem;
        border: 1px solid #f59e0b;
        background: #fffbeb;
        border-radius: 8px;
      }
      .update-banner p {
        margin: 0 0 0.35rem;
      }
    `,
  ],
})
export class PrintSettingsComponent implements OnInit {
  private readonly api = inject(ApiService);

  readonly loading = signal(false);
  readonly creating = signal(false);
  readonly agents = signal<PrintAgent[]>([]);
  readonly status = signal<PrintBridgeStatus | null>(null);
  readonly newToken = signal<string | null>(null);
  readonly error = signal<string | null>(null);
  readonly savingDisclaimer = signal(false);
  readonly disclaimerSaved = signal(false);
  readonly savingPaper = signal(false);
  readonly paperSaved = signal(false);
  readonly savingProtocol = signal(false);
  readonly protocolSaved = signal(false);
  readonly savingMergeIdentical = signal(false);
  readonly mergeIdenticalSaved = signal(false);
  readonly savingKitchenLayout = signal(false);
  readonly kitchenLayoutSaved = signal(false);
  readonly testing = signal<'kitchen' | 'bar' | 'receipt' | null>(null);
  readonly testMessage = signal<string | null>(null);

  deviceId = '';
  displayName = 'Print agent';
  disclaimerMode: 'auto' | 'on' | 'off' = 'auto';
  paperMm: 58 | 80 = 58;
  printProtocol: 'escpos' | 'plain' = 'escpos';
  mergeIdenticalItems = true;
  kitchenTicketLayout: 'classic' | 'compact' = 'classic';
  readonly defaultUpdateUrl =
    'https://github.com/satisfecho/pos/blob/development/scripts/print-agent/print_agent.py';

  ngOnInit(): void {
    this.reload();
  }

  printerRows(a: PrintAgent): PrintAgentPrinterReport[] {
    const rows = a.last_report?.printers;
    return Array.isArray(rows) ? rows : [];
  }

  canTestPrint(): boolean {
    if (this.status()?.agent_online) return true;
    return this.agents().some((a) => a.online && !a.revoked_at);
  }

  isTestableRole(role: string | undefined): boolean {
    const r = (role || '').trim().toLowerCase();
    return r === 'kitchen' || r === 'bar' || r === 'receipt';
  }

  asTestRole(role: string): 'kitchen' | 'bar' | 'receipt' {
    const r = role.trim().toLowerCase();
    if (r === 'bar') return 'bar';
    if (r === 'receipt') return 'receipt';
    return 'kitchen';
  }

  /** Hide raw probe-off env text in the UI; keep real model strings. */
  modelLabel(p: PrintAgentPrinterReport): string | null {
    const raw = (p.model || '').trim();
    if (!raw) return null;
    if (raw.toLowerCase().includes('probe off')) {
      return null;
    }
    if (raw.toLowerCase().startsWith('dry-run')) {
      return raw;
    }
    return raw;
  }

  reload(): void {
    this.loading.set(true);
    this.error.set(null);
    this.api.listPrintAgents().subscribe({
      next: (rows) => {
        this.agents.set(rows);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(err?.error?.detail ?? 'Failed to load agents');
        this.loading.set(false);
      },
    });
    this.api.getPrintBridgeStatus().subscribe({
      next: (s) => this.status.set(s),
      error: () => this.status.set(null),
    });
    this.api.getTenantSettings().subscribe({
      next: (s) => {
        const m = (s.precuenta_print_disclaimer_mode || 'auto').toString().trim().toLowerCase();
        this.disclaimerMode = m === 'on' || m === 'off' ? m : 'auto';
        const mm = Number(s.thermal_paper_mm ?? 58);
        this.paperMm = mm === 80 ? 80 : 58;
        const proto = (s.thermal_print_protocol || 'escpos').toString().trim().toLowerCase();
        this.printProtocol = proto === 'plain' ? 'plain' : 'escpos';
        this.mergeIdenticalItems = s.receipt_merge_identical_items !== false;
        this.kitchenTicketLayout =
          (s.kitchen_ticket_layout || 'classic').toString().trim().toLowerCase() === 'compact'
            ? 'compact'
            : 'classic';
      },
      error: () => {
        this.disclaimerMode = 'auto';
        this.paperMm = 58;
        this.printProtocol = 'escpos';
        this.mergeIdenticalItems = true;
        this.kitchenTicketLayout = 'classic';
      },
    });
  }

  savePrintProtocol(): void {
    const protocol = this.printProtocol === 'plain' ? 'plain' : 'escpos';
    this.savingProtocol.set(true);
    this.protocolSaved.set(false);
    this.api.updateTenantSettings({ thermal_print_protocol: protocol }).subscribe({
      next: (s) => {
        const proto = (s.thermal_print_protocol || 'escpos').toString().trim().toLowerCase();
        this.printProtocol = proto === 'plain' ? 'plain' : 'escpos';
        this.savingProtocol.set(false);
        this.protocolSaved.set(true);
        setTimeout(() => this.protocolSaved.set(false), 2000);
      },
      error: (err) => {
        this.error.set(err?.error?.detail ?? 'Failed to save print protocol');
        this.savingProtocol.set(false);
      },
    });
  }

  savePaperMm(): void {
    const mm = this.paperMm === 80 ? 80 : 58;
    this.savingPaper.set(true);
    this.paperSaved.set(false);
    this.api.updateTenantSettings({ thermal_paper_mm: mm }).subscribe({
      next: (s) => {
        const next = Number(s.thermal_paper_mm ?? 58);
        this.paperMm = next === 80 ? 80 : 58;
        this.savingPaper.set(false);
        this.paperSaved.set(true);
        setTimeout(() => this.paperSaved.set(false), 2000);
      },
      error: (err) => {
        this.error.set(err?.error?.detail ?? 'Failed to save paper size');
        this.savingPaper.set(false);
      },
    });
  }

  saveKitchenTicketLayout(): void {
    const layout = this.kitchenTicketLayout === 'compact' ? 'compact' : 'classic';
    this.savingKitchenLayout.set(true);
    this.kitchenLayoutSaved.set(false);
    this.api.updateTenantSettings({ kitchen_ticket_layout: layout }).subscribe({
      next: (s) => {
        this.kitchenTicketLayout =
          (s.kitchen_ticket_layout || 'classic').toString().trim().toLowerCase() === 'compact'
            ? 'compact'
            : 'classic';
        this.savingKitchenLayout.set(false);
        this.kitchenLayoutSaved.set(true);
        setTimeout(() => this.kitchenLayoutSaved.set(false), 2000);
      },
      error: (err) => {
        this.error.set(err?.error?.detail ?? 'Failed to save kitchen ticket layout');
        this.savingKitchenLayout.set(false);
      },
    });
  }

  saveMergeIdenticalItems(): void {
    const enabled = this.mergeIdenticalItems !== false;
    this.savingMergeIdentical.set(true);
    this.mergeIdenticalSaved.set(false);
    this.api.updateTenantSettings({ receipt_merge_identical_items: enabled }).subscribe({
      next: (s) => {
        this.mergeIdenticalItems = s.receipt_merge_identical_items !== false;
        this.savingMergeIdentical.set(false);
        this.mergeIdenticalSaved.set(true);
        setTimeout(() => this.mergeIdenticalSaved.set(false), 2000);
      },
      error: (err) => {
        this.error.set(err?.error?.detail ?? 'Failed to save merge setting');
        this.savingMergeIdentical.set(false);
      },
    });
  }

  saveDisclaimerMode(): void {
    const mode = this.disclaimerMode;
    this.savingDisclaimer.set(true);
    this.disclaimerSaved.set(false);
    this.api.updateTenantSettings({ precuenta_print_disclaimer_mode: mode }).subscribe({
      next: (s) => {
        const m = (s.precuenta_print_disclaimer_mode || 'auto').toString().trim().toLowerCase();
        this.disclaimerMode = m === 'on' || m === 'off' ? m : 'auto';
        this.savingDisclaimer.set(false);
        this.disclaimerSaved.set(true);
        setTimeout(() => this.disclaimerSaved.set(false), 2000);
      },
      error: (err) => {
        this.error.set(err?.error?.detail ?? 'Failed to save disclaimer setting');
        this.savingDisclaimer.set(false);
      },
    });
  }

  testPrint(role: 'kitchen' | 'bar' | 'receipt'): void {
    this.testing.set(role);
    this.testMessage.set(null);
    this.error.set(null);
    this.api.createTestPrintJob(role).subscribe({
      next: (res) => {
        this.testing.set(null);
        this.status.set(res.bridge);
        this.testMessage.set(`Job #${res.job.id} → ${role} (${res.job.status})`);
        setTimeout(() => this.testMessage.set(null), 4000);
      },
      error: (err) => {
        this.testing.set(null);
        this.error.set(err?.error?.detail ?? 'Test print failed');
      },
    });
  }

  createAgent(): void {
    const device_id = this.deviceId.trim();
    if (!device_id) return;
    this.creating.set(true);
    this.error.set(null);
    this.api
      .createPrintAgent({
        device_id,
        display_name: this.displayName.trim() || 'Print agent',
      })
      .subscribe({
        next: (a) => {
          this.newToken.set(a.token ?? null);
          this.deviceId = '';
          this.creating.set(false);
          this.reload();
        },
        error: (err) => {
          this.error.set(err?.error?.detail ?? 'Failed to create agent');
          this.creating.set(false);
        },
      });
  }

  revoke(a: PrintAgent): void {
    this.api.revokePrintAgent(a.id).subscribe({
      next: () => this.reload(),
      error: (err) => this.error.set(err?.error?.detail ?? 'Failed to revoke'),
    });
  }
}
