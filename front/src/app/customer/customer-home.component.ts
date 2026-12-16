import { Component, inject, OnInit, signal, ChangeDetectionStrategy } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import {
  ApiService,
  CustomerInfo,
  CustomerMfaStatus,
  CustomerOrderSummary,
} from '../services/api.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';

@Component({
  selector: 'app-customer-home',
  standalone: true,
  imports: [RouterLink, TranslatePipe, TranslateDirective, FormsModule],
  template: `
    <div class="page" data-testid="customer-home">
      <header class="page-header">
        <div>
          <h1>{{ 'CUSTOMER_HOME.TITLE' | translate }}</h1>
          @if (me()) {
            <p class="muted">
              {{ 'CUSTOMER_HOME.SIGNED_IN_AS' | translate }}
              <strong>{{ me()!.email }}</strong>
              ·
              @if (me()!.email_verified) {
                <span class="ok">{{ 'CUSTOMER_HOME.EMAIL_VERIFIED' | translate }}</span>
              } @else {
                <span class="warn">{{ 'CUSTOMER_HOME.EMAIL_UNVERIFIED' | translate }}</span>
              }
            </p>
          }
        </div>
        <button type="button" class="btn-logout" (click)="logout()" data-testid="customer-logout">
          {{ 'CUSTOMER_HOME.LOGOUT' | translate }}
        </button>
      </header>

      @if (me() && !me()!.email_verified) {
        <div class="banner-warn" data-testid="customer-unverified-banner">
          <p>{{ 'CUSTOMER_AUTH.EMAIL_NOT_VERIFIED' | translate }}</p>
          <button type="button" class="btn-link" [disabled]="resendLoading()" (click)="resend()" data-testid="customer-resend-verification">
            {{ 'CUSTOMER_AUTH.RESEND_VERIFICATION' | translate }}
          </button>
          @if (resendMsg()) {
            <p class="muted">{{ resendMsg() }}</p>
          }
        </div>
      }

      <section class="mfa" data-testid="customer-mfa">
        <h2>{{ 'CUSTOMER_MFA.TITLE' | translate }}</h2>
        <p class="muted">{{ 'CUSTOMER_MFA.HINT' | translate }}</p>
        @if (mfaError()) {
          <div class="error-banner">{{ mfaError() }}</div>
        }
        @if (me() && !me()!.email_verified) {
          <p class="warn" data-testid="customer-mfa-verify-email-first">{{ 'CUSTOMER_MFA.VERIFY_EMAIL_FIRST' | translate }}</p>
        } @else if (mfaRecoveryCodes().length) {
          <div class="mfa-card" data-testid="customer-mfa-recovery">
            <p>{{ 'SETTINGS.OTP_RECOVERY_HINT' | translate }}</p>
            <ul class="codes">
              @for (c of mfaRecoveryCodes(); track c) {
                <li><code>{{ c }}</code></li>
              }
            </ul>
            <label class="check">
              <input type="checkbox" [(ngModel)]="mfaRecoverySaved" name="mfaRecoverySaved" data-testid="customer-mfa-recovery-saved" />
              {{ 'SETTINGS.OTP_RECOVERY_SAVED_CONFIRM' | translate }}
            </label>
            <button type="button" class="btn-primary" [disabled]="!mfaRecoverySaved" (click)="dismissMfaRecovery()" data-testid="customer-mfa-recovery-continue">
              {{ 'SETTINGS.OTP_RECOVERY_CONTINUE' | translate }}
            </button>
          </div>
        } @else if (mfaSetup()) {
          <div class="mfa-card" data-testid="customer-mfa-setup">
            @if (mfaQrDataUrl()) {
              <img class="qr" [src]="mfaQrDataUrl()!" alt="" data-testid="customer-mfa-qr" />
            }
            <p class="muted">{{ 'SETTINGS.OTP_ADD_TO_APP' | translate }}</p>
            <code class="secret" data-testid="customer-mfa-secret">{{ mfaSetup()!.secret }}</code>
            <div class="form-group">
              <label for="customer-mfa-confirm">{{ 'SETTINGS.OTP_ENTER_CODE' | translate }}</label>
              <input
                id="customer-mfa-confirm"
                type="text"
                inputmode="numeric"
                maxlength="6"
                [(ngModel)]="mfaConfirmCode"
                name="mfaConfirmCode"
                data-testid="customer-mfa-confirm-code"
                [placeholder]="'SETTINGS.OTP_CODE_PLACEHOLDER' | translate"
              />
            </div>
            <button type="button" class="btn-primary" [disabled]="mfaConfirmCode.length !== 6 || mfaBusy()" (click)="confirmMfa()" data-testid="customer-mfa-confirm">
              {{ mfaBusy() ? ('SETTINGS.OTP_CONFIRMING' | translate) : ('SETTINGS.OTP_ENABLE' | translate) }}
            </button>
            <button type="button" class="btn-logout" (click)="cancelMfaSetup()">{{ 'COMMON.CANCEL' | translate }}</button>
          </div>
        } @else if (mfaStatus()?.mfa_enabled) {
          <p class="ok" data-testid="customer-mfa-enabled">{{ 'SETTINGS.OTP_ENABLED' | translate }}</p>
          <p class="muted">{{ 'SETTINGS.OTP_RECOVERY_REMAINING' | translate: { count: mfaStatus()?.recovery_codes_remaining ?? 0 } }}</p>
          <div class="form-group">
            <label for="customer-mfa-disable-pw">{{ 'CUSTOMER_MFA.DISABLE_PASSWORD' | translate }}</label>
            <input
              id="customer-mfa-disable-pw"
              type="password"
              autocomplete="current-password"
              [(ngModel)]="mfaPassword"
              name="mfaPassword"
              data-testid="customer-mfa-disable-password"
            />
          </div>
          <button type="button" class="btn-logout" [disabled]="!mfaPassword.trim() || mfaBusy()" (click)="disableMfa()" data-testid="customer-mfa-disable">
            {{ mfaBusy() ? ('SETTINGS.OTP_DISABLING' | translate) : ('SETTINGS.OTP_DISABLE' | translate) }}
          </button>
          <button type="button" class="btn-link" [disabled]="!mfaPassword.trim() || mfaBusy()" (click)="regenBackupCodes()" data-testid="customer-mfa-regen">
            {{ 'SETTINGS.OTP_RECOVERY_REGENERATE' | translate }}
          </button>
        } @else {
          <button type="button" class="btn-primary" [disabled]="mfaBusy()" (click)="startMfaSetup()" data-testid="customer-mfa-enable">
            {{ mfaBusy() ? ('SETTINGS.OTP_SETTING_UP' | translate) : ('CUSTOMER_MFA.SETUP_BUTTON' | translate) }}
          </button>
        }
      </section>

      <section class="orders">
        <h2>{{ 'CUSTOMER_HOME.ORDERS_TITLE' | translate }}</h2>
        <p class="muted">{{ 'CUSTOMER_HOME.ORDERS_HINT' | translate }}</p>
        <p class="muted" data-testid="customer-invoice-hint">{{ 'CUSTOMER_HOME.INVOICE_HINT' | translate }}</p>
        @if (invoiceError()) {
          <div class="error-banner" data-testid="customer-invoice-error">{{ invoiceError() }}</div>
        }
        @if (ordersError()) {
          <div class="error-banner">{{ ordersError() }}</div>
        } @else if (!orders().length) {
          <p data-testid="customer-orders-empty">{{ 'CUSTOMER_HOME.ORDERS_EMPTY' | translate }}</p>
        } @else {
          <table data-testid="customer-orders-table">
            <thead>
              <tr>
                <th>{{ 'CUSTOMER_HOME.COL_ID' | translate }}</th>
                <th>{{ 'CUSTOMER_HOME.COL_STATUS' | translate }}</th>
                <th>{{ 'CUSTOMER_HOME.COL_CHANNEL' | translate }}</th>
                <th>{{ 'CUSTOMER_HOME.COL_DATE' | translate }}</th>
                <th>{{ 'CUSTOMER_HOME.COL_INVOICE' | translate }}</th>
              </tr>
            </thead>
            <tbody>
              @for (o of orders(); track o.id) {
                <tr>
                  <td>#{{ o.id }}</td>
                  <td>{{ o.status }}</td>
                  <td>{{ o.order_channel }}</td>
                  <td>{{ o.created_at || '—' }}</td>
                  <td class="invoice-cell">
                    @if (!o.fiscal_invoicing_available) {
                      <span class="muted small" data-testid="customer-invoice-fiscal-off">{{ 'CUSTOMER_HOME.INVOICE_FISCAL_OFF' | translate }}</span>
                    } @else if (!me()?.email_verified) {
                      <span class="warn small" data-testid="customer-invoice-verify-email">{{ 'CUSTOMER_HOME.INVOICE_VERIFY_EMAIL' | translate }}</span>
                    } @else if (!o.invoice_eligible && !o.has_fiscal_invoice) {
                      <span class="muted small" data-testid="customer-invoice-not-ready">{{ 'CUSTOMER_HOME.INVOICE_NOT_READY' | translate }}</span>
                    } @else {
                      <button
                        type="button"
                        class="btn-link"
                        [disabled]="invoiceBusyId() === o.id"
                        (click)="downloadInvoice(o)"
                        [attr.data-testid]="'customer-invoice-download-' + o.id"
                      >
                        {{
                          invoiceBusyId() === o.id
                            ? ('CUSTOMER_HOME.INVOICE_BUSY' | translate)
                            : (o.has_fiscal_invoice
                                ? ('CUSTOMER_HOME.INVOICE_DOWNLOAD' | translate)
                                : ('CUSTOMER_HOME.INVOICE_REQUEST' | translate))
                        }}
                      </button>
                    }
                  </td>
                </tr>
              }
            </tbody>
          </table>
        }
      </section>

      <p class="foot">
        <a routerLink="/">Satisfecho</a>
      </p>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [`
    .page { max-width: 720px; margin: 0 auto; padding: var(--space-6) var(--space-5); }
    .page-header {
      display: flex; justify-content: space-between; align-items: flex-start; gap: var(--space-4);
      margin-bottom: var(--space-6);
    }
    h1 { font-size: 1.75rem; font-weight: 600; margin: 0 0 var(--space-2); }
    h2 { font-size: 1.25rem; font-weight: 600; margin: 0 0 var(--space-2); }
    .muted { color: var(--color-text-muted); font-size: 0.9375rem; }
    .ok { color: var(--color-success, #15803d); }
    .warn { color: var(--color-warning, #b45309); }
    .btn-logout {
      padding: var(--space-2) var(--space-4);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      background: var(--color-surface);
      cursor: pointer;
    }
    .banner-warn, .mfa {
      background: rgba(245, 158, 11, 0.12);
      border-radius: var(--radius-md);
      padding: var(--space-4);
      margin-bottom: var(--space-5);
    }
    .mfa { background: var(--color-surface); border: 1px solid var(--color-border); }
    .mfa-card { margin-top: var(--space-3); }
    .codes { list-style: none; padding: 0; columns: 2; gap: var(--space-3); }
    .secret { display: block; word-break: break-all; margin: var(--space-2) 0; }
    .qr { width: 160px; height: 160px; margin: var(--space-2) 0; }
    .check { display: flex; gap: var(--space-2); align-items: center; margin: var(--space-3) 0; }
    .form-group { margin: var(--space-3) 0; }
    .form-group label { display: block; margin-bottom: var(--space-2); font-weight: 500; }
    .form-group input {
      width: 100%; padding: var(--space-3);
      border: 1px solid var(--color-border); border-radius: var(--radius-md);
    }
    .btn-primary {
      padding: var(--space-2) var(--space-4);
      background: var(--color-primary); color: white; border: none;
      border-radius: var(--radius-md); cursor: pointer; margin-right: var(--space-2);
    }
    .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }
    .btn-link {
      background: none; border: none; color: var(--color-primary);
      font-weight: 500; cursor: pointer; padding: 0; margin-top: var(--space-2);
    }
    .btn-link:disabled { opacity: 0.6; }
    table { width: 100%; border-collapse: collapse; margin-top: var(--space-3); }
    th, td { text-align: left; padding: var(--space-2) var(--space-3); border-bottom: 1px solid var(--color-border); }
    .invoice-cell { min-width: 10rem; }
    .small { font-size: 0.8125rem; }
    .error-banner {
      background: rgba(220, 38, 38, 0.1);
      color: var(--color-error);
      padding: var(--space-3);
      border-radius: var(--radius-md);
      margin-bottom: var(--space-3);
    }
    .foot { margin-top: var(--space-8); text-align: center; }
    .foot a { color: var(--color-primary); }
  `],
})
export class CustomerHomeComponent implements OnInit {
  private api = inject(ApiService);
  private router = inject(Router);
  private apiErr = inject(ApiErrorMessageService);
  private translate = inject(TranslateService);

  me = signal<CustomerInfo | null>(null);
  orders = signal<CustomerOrderSummary[]>([]);
  ordersError = signal('');
  invoiceError = signal('');
  invoiceBusyId = signal<number | null>(null);
  resendLoading = signal(false);
  resendMsg = signal('');
  mfaStatus = signal<CustomerMfaStatus | null>(null);
  mfaSetup = signal<{ secret: string; provisioning_uri: string } | null>(null);
  mfaQrDataUrl = signal<string | null>(null);
  mfaRecoveryCodes = signal<string[]>([]);
  mfaError = signal('');
  mfaBusy = signal(false);
  mfaConfirmCode = '';
  mfaPassword = '';
  mfaRecoverySaved = false;

  ngOnInit(): void {
    this.api.getCustomerMe().subscribe({
      next: (me) => {
        this.me.set(me);
        this.loadOrders();
        this.loadMfaStatus();
      },
      error: () => void this.router.navigate(['/customer/login']),
    });
  }

  private loadOrders(): void {
    this.api.getCustomerOrders().subscribe({
      next: (res) => this.orders.set(res.orders || []),
      error: (err) =>
        this.ordersError.set(this.apiErr.fromHttpError(err, 'CUSTOMER_HOME.ORDERS_EMPTY')),
    });
  }

  downloadInvoice(order: CustomerOrderSummary): void {
    if (!order?.id || this.invoiceBusyId() === order.id) return;
    this.invoiceError.set('');
    this.invoiceBusyId.set(order.id);
    this.api.getCustomerOrderInvoiceHtml(order.id).subscribe({
      next: (blob) => {
        this.invoiceBusyId.set(null);
        const url = URL.createObjectURL(blob);
        window.open(url, '_blank', 'noopener,noreferrer');
        // Revoke after the new tab has a chance to load.
        setTimeout(() => URL.revokeObjectURL(url), 60_000);
        this.loadOrders();
      },
      error: async (err: { error?: unknown; status?: number }) => {
        this.invoiceBusyId.set(null);
        let message = this.apiErr.fromHttpError(err, 'CUSTOMER_HOME.INVOICE_FAILED');
        const body = err?.error;
        if (body instanceof Blob) {
          try {
            const text = await body.text();
            const parsed = JSON.parse(text) as { detail?: { code?: string; message?: string } | string };
            const detail = parsed?.detail;
            if (detail && typeof detail === 'object' && detail.code) {
              message = this.apiErr.fromHttpError(
                { error: { detail }, status: err.status },
                'CUSTOMER_HOME.INVOICE_FAILED',
              );
            } else if (typeof detail === 'string' && detail.trim()) {
              message = detail;
            }
          } catch {
            /* keep fallback */
          }
        }
        this.invoiceError.set(message);
      },
    });
  }

  resend(): void {
    const email = this.me()?.email;
    if (!email) return;
    this.resendLoading.set(true);
    this.resendMsg.set('');
    this.api.customerResendVerification(email).subscribe({
      next: () => {
        this.resendLoading.set(false);
        this.resendMsg.set(this.translate.instant('CUSTOMER_AUTH.RESEND_SENT'));
      },
      error: () => {
        this.resendLoading.set(false);
        this.resendMsg.set(this.translate.instant('CUSTOMER_AUTH.RESEND_SENT'));
      },
    });
  }

  private loadMfaStatus(): void {
    this.api.getCustomerMfaStatus().subscribe({
      next: (st) => this.mfaStatus.set(st),
      error: () => this.mfaStatus.set(null),
    });
  }

  startMfaSetup(): void {
    this.mfaError.set('');
    this.mfaBusy.set(true);
    this.api.setupCustomerMfa().subscribe({
      next: async (res) => {
        this.mfaBusy.set(false);
        this.mfaSetup.set(res);
        try {
          const QR = await import('qrcode');
          this.mfaQrDataUrl.set(await QR.toDataURL(res.provisioning_uri, { margin: 1, width: 160 }));
        } catch {
          this.mfaQrDataUrl.set(null);
        }
      },
      error: (err: { error?: unknown; status?: number }) => {
        this.mfaBusy.set(false);
        this.mfaError.set(this.apiErr.fromHttpError(err, 'SETTINGS.OTP_SETUP_FAILED'));
      },
    });
  }

  confirmMfa(): void {
    if (this.mfaConfirmCode.length !== 6) return;
    this.mfaBusy.set(true);
    this.mfaError.set('');
    this.api.confirmCustomerMfa(this.mfaConfirmCode).subscribe({
      next: (res) => {
        this.mfaBusy.set(false);
        this.mfaSetup.set(null);
        this.mfaQrDataUrl.set(null);
        this.mfaConfirmCode = '';
        this.mfaRecoveryCodes.set(res.recovery_codes || []);
        this.loadMfaStatus();
        const me = this.me();
        if (me) this.me.set({ ...me, mfa_enabled: true });
      },
      error: (err: { error?: unknown; status?: number }) => {
        this.mfaBusy.set(false);
        this.mfaError.set(this.apiErr.fromHttpError(err, 'SETTINGS.OTP_CONFIRM_FAILED'));
      },
    });
  }

  cancelMfaSetup(): void {
    this.mfaSetup.set(null);
    this.mfaQrDataUrl.set(null);
    this.mfaConfirmCode = '';
    this.mfaError.set('');
  }

  dismissMfaRecovery(): void {
    this.mfaRecoveryCodes.set([]);
    this.mfaRecoverySaved = false;
  }

  disableMfa(): void {
    const password = this.mfaPassword.trim();
    if (!password) return;
    this.mfaBusy.set(true);
    this.mfaError.set('');
    this.api.disableCustomerMfa(password).subscribe({
      next: () => {
        this.mfaBusy.set(false);
        this.mfaPassword = '';
        this.loadMfaStatus();
        const me = this.me();
        if (me) this.me.set({ ...me, mfa_enabled: false });
      },
      error: (err: { error?: unknown; status?: number }) => {
        this.mfaBusy.set(false);
        this.mfaError.set(this.apiErr.fromHttpError(err, 'SETTINGS.OTP_DISABLE_FAILED'));
      },
    });
  }

  regenBackupCodes(): void {
    const password = this.mfaPassword.trim();
    if (!password) return;
    this.mfaBusy.set(true);
    this.mfaError.set('');
    this.api.regenerateCustomerMfaBackupCodes(password).subscribe({
      next: (res) => {
        this.mfaBusy.set(false);
        this.mfaPassword = '';
        this.mfaRecoveryCodes.set(res.recovery_codes || []);
        this.loadMfaStatus();
      },
      error: (err: { error?: unknown; status?: number }) => {
        this.mfaBusy.set(false);
        this.mfaError.set(this.apiErr.fromHttpError(err, 'SETTINGS.OTP_RECOVERY_REGENERATE_FAILED'));
      },
    });
  }

  logout(): void {
    this.api.customerLogout().subscribe({
      next: () => void this.router.navigate(['/customer/login']),
      error: () => void this.router.navigate(['/customer/login']),
    });
  }
}
