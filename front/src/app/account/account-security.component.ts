/**
 * Staff account security: 2FA enrollment/reset (#481) and passkey CRUD (#536).
 * Passkeys are per user (not tenant); this route is available to all authenticated staff.
 */
import { Component, OnInit, inject, signal, ChangeDetectionStrategy } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import { ApiService } from '../services/api.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';
import { createPasskey, webauthnSupported } from '../auth/webauthn.util';
import { HttpErrorResponse } from '@angular/common/http';

@Component({
  selector: 'app-account-security',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, TranslateDirective],
  changeDetection: ChangeDetectionStrategy.Eager,
  template: `
    <div class="account-security-page" data-testid="account-security-page">
      <h1>{{ 'SETTINGS.ACCOUNT_SECURITY_TITLE' | translate }}</h1>
      @if (enrollmentRequired()) {
        <p class="banner" data-testid="otp-enrollment-banner">
          {{ 'SETTINGS.OTP_ENROLLMENT_REQUIRED' | translate }}
        </p>
      }
      <section class="otp-section" aria-labelledby="otp-section-heading">
        <h2 id="otp-section-heading">{{ 'SETTINGS.OTP_TITLE' | translate }}</h2>
        @if (loading()) {
          <p>{{ 'COMMON.LOADING' | translate }}</p>
        } @else if (recoveryCodes()?.length) {
          <div class="card" data-testid="otp-recovery-codes-panel">
            <h3>{{ 'SETTINGS.OTP_RECOVERY_TITLE' | translate }}</h3>
            <p class="hint">{{ 'SETTINGS.OTP_RECOVERY_HINT' | translate }}</p>
            <ul>
              @for (code of recoveryCodes(); track code) {
                <li><code>{{ code }}</code></li>
              }
            </ul>
            <label>
              <input type="checkbox" [(ngModel)]="savedConfirm" name="savedConfirm" data-testid="otp-recovery-saved-confirm" />
              {{ 'SETTINGS.OTP_RECOVERY_SAVED_CONFIRM' | translate }}
            </label>
            <button
              type="button"
              class="btn btn-primary"
              data-testid="otp-recovery-continue"
              [disabled]="!savedConfirm"
              (click)="finishRecovery()"
            >
              {{ 'SETTINGS.OTP_RECOVERY_CONTINUE' | translate }}
            </button>
          </div>
        } @else if (setupSecret()) {
          <div class="card">
            <h3>{{ 'SETTINGS.OTP_SCAN_OR_ENTER' | translate }}</h3>
            <p class="hint">{{ 'SETTINGS.OTP_ADD_TO_APP' | translate }}</p>
            <code data-testid="otp-secret-value">{{ setupSecret() }}</code>
            <label for="otp-confirm-code">{{ 'SETTINGS.OTP_ENTER_CODE' | translate }}</label>
            <input
              id="otp-confirm-code"
              type="text"
              inputmode="numeric"
              maxlength="6"
              [(ngModel)]="confirmCode"
              name="confirmCode"
              data-testid="otp-confirm-code"
            />
            <button type="button" class="btn btn-primary" data-testid="otp-confirm-submit" (click)="confirm()" [disabled]="confirming()">
              {{ confirming() ? ('SETTINGS.OTP_CONFIRMING' | translate) : ('SETTINGS.OTP_ENABLE' | translate) }}
            </button>
          </div>
        } @else if (status()?.otp_enabled) {
          <div class="card">
            <p data-testid="otp-enabled-msg">{{ 'SETTINGS.OTP_ENABLED' | translate }}</p>
            @if (status()?.require_staff_otp) {
              <p class="hint">{{ 'SETTINGS.OTP_ENFORCE_ON_HINT' | translate }}</p>
              <label for="otp-reset-password">{{ 'SETTINGS.OTP_RESET_ENTER_PASSWORD' | translate }}</label>
              <input id="otp-reset-password" type="password" [(ngModel)]="resetPassword" name="resetPassword" data-testid="otp-reset-password" />
              <button type="button" class="btn btn-secondary" data-testid="otp-reset-submit" (click)="reset()" [disabled]="resetting()">
                {{ resetting() ? ('SETTINGS.OTP_RESETTING' | translate) : ('SETTINGS.OTP_RESET' | translate) }}
              </button>
            }
            <button type="button" class="btn btn-primary" (click)="goHome()">{{ 'COMMON.CONTINUE' | translate }}</button>
          </div>
        } @else {
          <div class="card">
            <p class="hint">{{ 'SETTINGS.OTP_DESCRIPTION' | translate }}</p>
            <button type="button" class="btn btn-primary" data-testid="otp-enable-button" (click)="startSetup()" [disabled]="settingUp()">
              {{ settingUp() ? ('SETTINGS.OTP_SETTING_UP' | translate) : ('SETTINGS.OTP_ENABLE_BUTTON' | translate) }}
            </button>
          </div>
        }
      </section>

      <section
        class="passkeys-section"
        aria-labelledby="passkeys-section-heading"
        data-testid="account-passkeys-card"
      >
        <h2 id="passkeys-section-heading">{{ 'SETTINGS.PASSKEYS_TITLE' | translate }}</h2>
        <p class="hint">{{ 'SETTINGS.PASSKEYS_HINT' | translate }}</p>
        @if (passkeysLoading()) {
          <p class="muted">{{ 'COMMON.LOADING' | translate }}</p>
        } @else if (!passkeysSupported()) {
          <p class="muted">{{ 'SETTINGS.PASSKEYS_UNSUPPORTED' | translate }}</p>
        } @else {
          @if (passkeys().length === 0) {
            <p class="muted">{{ 'SETTINGS.PASSKEYS_EMPTY' | translate }}</p>
          } @else {
            <ul class="passkey-list" data-testid="passkeys-list">
              @for (pk of passkeys(); track pk.id) {
                <li class="passkey-row">
                  <span>{{ pk.friendly_name || ('SETTINGS.PASSKEY_DEFAULT_NAME' | translate) }}</span>
                  <button
                    type="button"
                    class="btn btn-secondary"
                    data-testid="passkey-remove"
                    [disabled]="passkeyBusy()"
                    (click)="removePasskey(pk.id)"
                  >
                    {{ 'COMMON.DELETE' | translate }}
                  </button>
                </li>
              }
            </ul>
          }
          <button
            type="button"
            class="btn btn-primary"
            data-testid="passkey-add"
            [disabled]="passkeyBusy()"
            (click)="addPasskey()"
          >
            {{ passkeyBusy() ? ('COMMON.SAVING' | translate) : ('SETTINGS.PASSKEYS_ADD' | translate) }}
          </button>
          @if (passkeyError()) {
            <p class="error" data-testid="passkey-error">{{ passkeyError() }}</p>
          }
        }
      </section>

      @if (error()) {
        <p class="error" data-testid="otp-error">{{ error() }}</p>
      }
    </div>
  `,
  styles: [
    `
      .account-security-page {
        max-width: 32rem;
        margin: 2rem auto;
        padding: 1rem;
      }
      .banner {
        background: #fff3cd;
        border: 1px solid #ffc107;
        padding: 0.75rem 1rem;
        border-radius: 6px;
      }
      .otp-section,
      .passkeys-section {
        margin-top: 1.5rem;
      }
      .otp-section h2,
      .passkeys-section h2 {
        font-size: 1.125rem;
        margin: 0 0 0.5rem;
      }
      .card {
        margin-top: 0.75rem;
        padding: 1rem;
        border: 1px solid #ddd;
        border-radius: 8px;
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .hint {
        color: #666;
        font-size: 0.9rem;
      }
      .muted {
        color: #666;
        font-size: 0.9rem;
      }
      .error {
        color: #b00020;
        margin-top: 1rem;
      }
      .passkey-list {
        list-style: none;
        padding: 0;
        margin: 0.75rem 0 0;
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
      }
      .passkey-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
      }
      .btn {
        align-self: flex-start;
        padding: 0.5rem 1rem;
        cursor: pointer;
        margin-top: 0.75rem;
      }
      .btn-primary {
        background: #1e22aa;
        color: #fff;
        border: none;
        border-radius: 6px;
      }
      .btn-secondary {
        background: #f0f0f0;
        border: 1px solid #ccc;
        border-radius: 6px;
        margin-top: 0;
      }
    `,
  ],
})
export class AccountSecurityComponent implements OnInit {
  private api = inject(ApiService);
  private apiErrors = inject(ApiErrorMessageService);
  private router = inject(Router);
  private translate = inject(TranslateService);

  loading = signal(true);
  settingUp = signal(false);
  confirming = signal(false);
  resetting = signal(false);
  error = signal<string | null>(null);
  status = signal<{
    otp_enabled: boolean;
    require_staff_otp?: boolean;
    otp_enrollment_required?: boolean;
  } | null>(null);
  setupSecret = signal<string | null>(null);
  recoveryCodes = signal<string[] | null>(null);
  enrollmentRequired = signal(false);
  confirmCode = '';
  resetPassword = '';
  savedConfirm = false;

  passkeysSupported = signal(false);
  passkeysLoading = signal(false);
  passkeyBusy = signal(false);
  passkeyError = signal<string | null>(null);
  passkeys = signal<
    {
      id: number;
      friendly_name: string | null;
      device_type: string | null;
      backed_up: boolean;
      created_at: string | null;
      last_used_at: string | null;
      transports: string[] | null;
    }[]
  >([]);

  ngOnInit(): void {
    this.reload();
    this.loadPasskeys();
  }

  reload(): void {
    this.loading.set(true);
    this.error.set(null);
    this.api.getOtpStatus().subscribe({
      next: (s) => {
        this.status.set(s);
        this.enrollmentRequired.set(!!s.otp_enrollment_required);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.error.set(this.translate.instant('SETTINGS.OTP_LOAD_FAILED'));
      },
    });
  }

  loadPasskeys(): void {
    this.passkeyError.set(null);
    const supported = webauthnSupported();
    this.passkeysSupported.set(supported);
    if (!supported) {
      this.passkeys.set([]);
      this.passkeysLoading.set(false);
      return;
    }
    this.passkeysLoading.set(true);
    this.api.getWebAuthnConfig().subscribe({
      next: (cfg) => {
        if (!cfg.enabled) {
          this.passkeysSupported.set(false);
          this.passkeysLoading.set(false);
          return;
        }
        this.api.listWebAuthnCredentials().subscribe({
          next: (rows) => {
            this.passkeys.set(rows || []);
            this.passkeysLoading.set(false);
          },
          error: () => {
            this.passkeys.set([]);
            this.passkeysLoading.set(false);
          },
        });
      },
      error: () => {
        this.passkeysSupported.set(false);
        this.passkeysLoading.set(false);
      },
    });
  }

  async addPasskey(): Promise<void> {
    this.passkeyError.set(null);
    this.passkeyBusy.set(true);
    try {
      const opts = await new Promise<{ challenge_id: string; publicKey: Record<string, unknown> }>(
        (resolve, reject) => {
          this.api.webAuthnRegisterOptions().subscribe({ next: resolve, error: reject });
        },
      );
      const credential = await createPasskey(opts.publicKey);
      await new Promise<void>((resolve, reject) => {
        this.api.webAuthnRegisterVerify(opts.challenge_id, credential).subscribe({
          next: () => resolve(),
          error: reject,
        });
      });
      this.loadPasskeys();
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'NotAllowedError') {
        this.passkeyError.set(this.translate.instant('AUTH.PASSKEY_CANCELLED'));
      } else if (err instanceof HttpErrorResponse) {
        this.passkeyError.set(
          this.apiErrors.fromHttpError(err, 'SETTINGS.PASSKEYS_ADD_FAILED'),
        );
      } else {
        this.passkeyError.set(this.translate.instant('SETTINGS.PASSKEYS_ADD_FAILED'));
      }
    } finally {
      this.passkeyBusy.set(false);
    }
  }

  removePasskey(id: number): void {
    this.passkeyError.set(null);
    this.passkeyBusy.set(true);
    this.api.deleteWebAuthnCredential(id).subscribe({
      next: () => {
        this.passkeyBusy.set(false);
        this.loadPasskeys();
      },
      error: (err) => {
        this.passkeyBusy.set(false);
        const code = err?.error?.detail?.code;
        this.passkeyError.set(
          code === 'webauthn_last_credential'
            ? this.translate.instant('SETTINGS.PASSKEYS_LAST_BLOCKED')
            : this.translate.instant('SETTINGS.PASSKEYS_REMOVE_FAILED'),
        );
      },
    });
  }

  startSetup(): void {
    this.settingUp.set(true);
    this.error.set(null);
    this.api.setupOtp().subscribe({
      next: (r) => {
        this.setupSecret.set(r.secret);
        this.settingUp.set(false);
      },
      error: () => {
        this.settingUp.set(false);
        this.error.set(this.translate.instant('SETTINGS.OTP_SETUP_FAILED'));
      },
    });
  }

  confirm(): void {
    const code = (this.confirmCode || '').trim();
    if (!code) return;
    this.confirming.set(true);
    this.error.set(null);
    this.api.confirmOtp(code).subscribe({
      next: (r) => {
        this.confirming.set(false);
        this.setupSecret.set(null);
        this.confirmCode = '';
        this.recoveryCodes.set(r.recovery_codes || []);
        this.reload();
      },
      error: () => {
        this.confirming.set(false);
        this.error.set(this.translate.instant('SETTINGS.OTP_CONFIRM_FAILED'));
      },
    });
  }

  reset(): void {
    const password = (this.resetPassword || '').trim();
    if (!password) return;
    this.resetting.set(true);
    this.error.set(null);
    this.api.resetOtp(password).subscribe({
      next: (r) => {
        this.resetting.set(false);
        this.resetPassword = '';
        this.setupSecret.set(r.secret);
      },
      error: () => {
        this.resetting.set(false);
        this.error.set(this.translate.instant('SETTINGS.OTP_RESET_FAILED'));
      },
    });
  }

  finishRecovery(): void {
    this.recoveryCodes.set(null);
    this.savedConfirm = false;
    this.goHome();
  }

  goHome(): void {
    const role = this.api.getCurrentUser()?.role;
    if (role === 'accountant') {
      void this.router.navigateByUrl('/reports');
      return;
    }
    void this.router.navigateByUrl('/dashboard');
  }
}
