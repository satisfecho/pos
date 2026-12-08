import { Component, inject, OnInit, signal, ChangeDetectionStrategy, computed } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslateModule, TranslateService } from '@ngx-translate/core';
import { FormsModule } from '@angular/forms';
import { ApiService, type TenantSummary, type User } from '../services/api.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';
import { PermissionService } from '../services/permission.service';
import { LanguagePickerComponent } from '../shared/language-picker.component';
import { LegalLinksComponent } from '../shared/legal-links.component';
import { resolveStaffHomePath } from '../shared/staff-home';
import { LoginCaptchaFieldsComponent } from './login-captcha-fields.component';
import { BrandService } from '../brand/brand.service';
import {
  createPasskey,
  getPasskey,
  PASSKEY_SETUP_OFFER_KEY,
  PASSKEY_SETUP_SKIP_KEY,
  webauthnSupported,
} from './webauthn.util';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [ReactiveFormsModule, FormsModule, RouterLink, TranslateModule, LanguagePickerComponent, LegalLinksComponent, LoginCaptchaFieldsComponent],
  template: `
    <div class="auth-page">
      <div class="auth-card">
        <div class="auth-header">
          <div class="auth-header-row">
            <div>
              <h1>{{ 'AUTH.WELCOME_BACK' | translate }}</h1>
              <p>{{ 'AUTH.SIGN_IN_ACCOUNT' | translate }}</p>
            </div>
            <app-language-picker></app-language-picker>
          </div>
        </div>

        @if (selectedTenant()) {
          <div class="tenant-context" data-testid="login-tenant-context">
            @if (selectedTenantLogoUrl()) {
              <img [src]="selectedTenantLogoUrl()!" [alt]="selectedTenant()!.name" class="tenant-context-logo" />
            }
            <div class="tenant-context-copy">
              <span>{{ 'AUTH.LOGGING_INTO' | translate }}</span>
              <strong>{{ selectedTenant()!.name }}</strong>
            </div>
            <a routerLink="/">{{ 'AUTH.CHANGE_RESTAURANT' | translate }}</a>
          </div>
        }

        @if (showPasskeySetupStep()) {
          <div data-testid="login-passkey-setup" class="passkey-setup">
            <p class="otp-prompt">{{ 'AUTH.PASSKEY_SETUP_TITLE' | translate }}</p>
            <p class="otp-recovery-hint">{{ 'AUTH.PASSKEY_SETUP_HINT' | translate }}</p>
            @if (error()) {
              <div class="error-banner">{{ error() }}</div>
            }
            @if (passkeySetupSuccess()) {
              <div class="success-banner" data-testid="login-passkey-setup-success">
                {{ 'AUTH.PASSKEY_SETUP_SUCCESS' | translate }}
              </div>
              <button type="button" class="btn-submit" (click)="finishPasskeySetupAndContinue()">
                {{ 'AUTH.PASSKEY_SETUP_CONTINUE' | translate }}
              </button>
            } @else {
              <button
                type="button"
                class="btn-submit"
                data-testid="login-passkey-setup-register"
                [disabled]="loading()"
                (click)="registerPasskeyFromLogin()"
              >
                {{ loading() ? ('AUTH.PASSKEY_SETUP_REGISTERING' | translate) : ('AUTH.PASSKEY_SETUP_REGISTER' | translate) }}
              </button>
              <button
                type="button"
                class="btn-back"
                data-testid="login-passkey-setup-skip"
                [disabled]="loading()"
                (click)="skipPasskeySetup()"
              >
                {{ 'AUTH.PASSKEY_SETUP_SKIP' | translate }}
              </button>
            }
          </div>
        } @else if (showOtpStep()) {
          <p class="otp-prompt">{{ 'AUTH.OTP_ENTER_CODE' | translate }}</p>
          <p class="otp-recovery-hint">{{ 'AUTH.OTP_RECOVERY_HINT' | translate }}</p>
          <form (ngSubmit)="onSubmitOtp()">
            <div class="form-group">
              <label for="otp-code">{{ 'AUTH.OTP_CODE' | translate }}</label>
              <input 
                id="otp-code" 
                type="text" 
                inputmode="text" 
                maxlength="19"
                [(ngModel)]="otpCode" 
                name="otpCode"
                data-testid="login-otp-code"
                [placeholder]="'AUTH.OTP_CODE_PLACEHOLDER' | translate"
                autocomplete="one-time-code"
              >
            </div>
            @if (error()) {
              <div class="error-banner">{{ error() }}</div>
            }
            <button type="submit" class="btn-submit" [disabled]="!canSubmitOtp() || loading()">
              {{ loading() ? ('AUTH.VERIFYING' | translate) : ('AUTH.VERIFY_OTP' | translate) }}
            </button>
            <button type="button" class="btn-back" (click)="backToPassword()">{{ 'AUTH.BACK' | translate }}</button>
          </form>
        } @else {
        <form [formGroup]="form" (ngSubmit)="onSubmit()">
          <div class="form-group">
            <label for="email">{{ 'AUTH.EMAIL' | translate }}</label>
            <input 
              id="email" 
              type="email" 
              name="username"
              formControlName="username" 
              [placeholder]="translate.instant('AUTH.EMAIL_PLACEHOLDER')"
              autocomplete="email"
            >
            @if (form.get('username')?.touched && form.get('username')?.invalid) {
              <div class="field-error">{{ 'AUTH.INVALID_EMAIL' | translate }}</div>
            }
          </div>

          <div class="form-group">
            <label for="password">{{ 'AUTH.PASSWORD' | translate }}</label>
            <div class="input-with-toggle">
              <input 
                id="password" 
                [type]="showPassword() ? 'text' : 'password'" 
                name="password"
                formControlName="password"
                [placeholder]="translate.instant('AUTH.PASSWORD_PLACEHOLDER')"
                autocomplete="current-password"
              >
              <button type="button" class="pw-toggle" (click)="showPassword.set(!showPassword())" [attr.aria-label]="showPassword() ? ('AUTH.HIDE_PASSWORD' | translate) : ('AUTH.SHOW_PASSWORD' | translate)" tabindex="-1">
                @if (showPassword()) {
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>
                } @else {
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                }
              </button>
            </div>
            <div class="forgot-row">
              <a routerLink="/forgot-password" [queryParams]="forgotPasswordQueryParams">{{ 'AUTH.FORGOT_PASSWORD' | translate }}</a>
            </div>
          </div>

          @if (showCaptcha()) {
            <app-login-captcha-fields
              [svgUrl]="captchaSvgUrl()"
              [disabled]="loading()"
              [(answer)]="captchaAnswer"
              (refresh)="refreshCaptcha()"
            />
          }

          @if (error()) {
            <div class="error-banner">{{ error() }}</div>
          }

          <button type="submit" class="btn-submit" [disabled]="loading()">
            {{ loading() ? ('AUTH.SIGNING_IN' | translate) : ('AUTH.SIGN_IN' | translate) }}
          </button>

          @if (passkeysAvailable()) {
            <div class="auth-divider" aria-hidden="true">
              <span>{{ 'AUTH.OR' | translate }}</span>
            </div>
            <button
              type="button"
              class="btn-passkey"
              data-testid="login-passkey"
              [disabled]="loading()"
              (click)="onPasskeyLogin()"
            >
              {{ loading() ? ('AUTH.SIGNING_IN' | translate) : ('AUTH.SIGN_IN_PASSKEY' | translate) }}
            </button>
          }
        </form>
        }

        <div class="auth-actions-foot">
          @if (features().publicSignup) {
            <span>{{ 'AUTH.DONT_HAVE_ACCOUNT' | translate }}</span>
            <a routerLink="/register">{{ 'AUTH.CREATE_ACCOUNT' | translate }}</a>
            <span class="auth-foot-sep" aria-hidden="true">·</span>
          }
          <a routerLink="/provider/login" data-testid="login-provider-login">{{ 'LANDING.PROVIDER_LOGIN' | translate }}</a>
          <span class="auth-foot-sep" aria-hidden="true">·</span>
          <a routerLink="/courier/login" data-testid="login-courier-login">{{ 'LANDING.COURIER_LOGIN' | translate }}</a>
          <span class="auth-foot-sep" aria-hidden="true">·</span>
          <a routerLink="/customer/login" data-testid="login-customer-login">{{ 'CUSTOMER_AUTH.TITLE' | translate }}</a>
          @if (supportEmail()) {
            <span class="auth-foot-sep" aria-hidden="true">·</span>
            <a [href]="'mailto:' + supportEmail()" data-testid="login-contact-us">{{ 'LANDING.CONTACT_US' | translate }}</a>
          }
          @if (legalTermsUrl() || legalPrivacyUrl()) {
            <span class="auth-foot-sep" aria-hidden="true">·</span>
            <app-legal-links [inline]="true" [termsUrl]="legalTermsUrl()" [privacyUrl]="legalPrivacyUrl()" />
          }
        </div>
      </div>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
  styles: [`
    .auth-page {
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: var(--space-5);
      background: var(--color-bg);
    }

    .auth-card {
      width: 100%;
      max-width: 400px;
      background: var(--color-surface);
      border-radius: var(--radius-lg);
      box-shadow: var(--shadow-lg);
      padding: var(--space-8);
    }

    .input-with-toggle {
      position: relative;
      display: flex;
    }
    .input-with-toggle input {
      flex: 1;
      padding-inline-end: 2.75rem;
    }
    .input-with-toggle .pw-toggle {
      position: absolute;
      inset-inline-end: var(--space-2);
      top: 50%;
      transform: translateY(-50%);
      background: none;
      border: none;
      padding: var(--space-1);
      cursor: pointer;
      color: var(--color-text-muted);
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .input-with-toggle .pw-toggle:hover {
      color: var(--color-text);
    }

    .auth-header {
      margin-bottom: var(--space-6);

      .auth-header-row {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: var(--space-4);
      }

      h1 {
        font-size: 1.75rem;
        font-weight: 600;
        color: var(--color-text);
        margin-bottom: var(--space-2);
      }

      p {
        color: var(--color-text-muted);
        font-size: 0.9375rem;
      }
    }

    .tenant-context {
      display: flex;
      align-items: center;
      gap: var(--space-3);
      padding: var(--space-3);
      margin-bottom: var(--space-5);
      background: var(--color-bg);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
    }

    .tenant-context-logo {
      width: 2.5rem;
      height: 2.5rem;
      border-radius: var(--radius-md);
      object-fit: contain;
      background: var(--color-surface);
      border: 1px solid var(--color-border);
      flex: 0 0 auto;
    }

    .tenant-context-copy {
      min-width: 0;
      flex: 1;
    }

    .tenant-context-copy span {
      display: block;
      color: var(--color-text-muted);
      font-size: 0.8125rem;
      line-height: 1.2;
    }

    .tenant-context-copy strong {
      display: block;
      color: var(--color-text);
      font-size: 0.9375rem;
      line-height: 1.35;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .tenant-context a {
      color: var(--color-primary);
      font-size: 0.8125rem;
      font-weight: 500;
      text-decoration: none;
      white-space: nowrap;
    }

    .tenant-context a:hover {
      text-decoration: underline;
    }

    .error-banner {
      background: rgba(220, 38, 38, 0.1);
      color: var(--color-error);
      padding: var(--space-3) var(--space-4);
      border-radius: var(--radius-md);
      font-size: 0.875rem;
      margin-bottom: var(--space-4);
    }

    .btn-submit {
      width: 100%;
      padding: var(--space-4);
      background: var(--color-primary);
      color: white;
      border: none;
      border-radius: var(--radius-md);
      font-size: 1rem;
      font-weight: 500;
      cursor: pointer;
      transition: background 0.15s ease;

      &:hover:not(:disabled) {
        background: var(--color-primary-hover);
      }

      &:disabled {
        opacity: 0.6;
        cursor: not-allowed;
      }
    }

    .auth-actions-foot {
      margin-top: var(--space-5);
      text-align: center;
      font-size: 0.9375rem;
      color: var(--color-text-muted);
      line-height: 1.6;
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      align-items: baseline;
      column-gap: 0;
      row-gap: var(--space-2);
    }
    .auth-actions-foot > a {
      color: var(--color-primary);
      font-weight: 500;
      margin-left: var(--space-2);
      text-decoration: none;
    }
    .auth-actions-foot > a:hover {
      text-decoration: underline;
    }
    .auth-foot-sep {
      margin: 0 var(--space-2);
      user-select: none;
    }

    .otp-prompt {
      color: var(--color-text-muted);
      font-size: 0.9375rem;
      margin-bottom: var(--space-2);
    }
    .otp-recovery-hint {
      color: var(--color-text-muted);
      font-size: 0.8125rem;
      margin-bottom: var(--space-4);
    }
    .btn-back {
      width: 100%;
      margin-top: var(--space-3);
      padding: var(--space-3);
      background: transparent;
      color: var(--color-text-muted);
      border: 1px solid var(--color-border);
      border-radius: var(--radius-md);
      font-size: 0.9375rem;
      cursor: pointer;
    }
    .btn-back:hover {
      background: var(--color-bg);
    }
    .forgot-row {
      margin-top: var(--space-2);
      text-align: end;
    }
    .forgot-row a {
      font-size: 0.875rem;
      color: var(--color-primary);
      text-decoration: none;
    }
    .forgot-row a:hover {
      text-decoration: underline;
    }

    .field-error {
      margin-top: var(--space-2);
      color: var(--color-error);
      font-size: 0.8125rem;
    }

    .auth-divider {
      display: flex;
      align-items: center;
      gap: var(--space-3);
      margin: var(--space-4) 0;
      color: var(--color-text-muted);
      font-size: 0.8125rem;
    }
    .auth-divider::before,
    .auth-divider::after {
      content: '';
      flex: 1;
      height: 1px;
      background: var(--color-border, #ddd);
    }
    .btn-passkey {
      width: 100%;
      padding: var(--space-3) var(--space-4);
      border: 1px solid var(--color-border, #ccc);
      border-radius: var(--radius-md);
      background: var(--color-surface);
      color: var(--color-text);
      font-size: 0.9375rem;
      cursor: pointer;
    }
    .btn-passkey:hover:not(:disabled) {
      background: var(--color-bg);
    }
    .btn-passkey:disabled {
      opacity: 0.6;
      cursor: not-allowed;
    }

    .passkey-setup .success-banner {
      background: rgba(22, 163, 74, 0.12);
      color: var(--color-success, #15803d);
      padding: var(--space-3) var(--space-4);
      border-radius: var(--radius-md);
      font-size: 0.875rem;
      margin-bottom: var(--space-4);
    }

  `]
})
export class LoginComponent implements OnInit {
  private fb = inject(FormBuilder);
  private api = inject(ApiService);
  private permissions = inject(PermissionService);
  private router = inject(Router);
  private route = inject(ActivatedRoute);
  translate = inject(TranslateService);
  private apiErr = inject(ApiErrorMessageService);
  private brand = inject(BrandService);

  readonly features = computed(() => this.brand.features());
  readonly supportEmail = computed(() => this.brand.supportEmail());

  legalTermsUrl = signal<string | null>(null);
  legalPrivacyUrl = signal<string | null>(null);
  selectedTenant = signal<TenantSummary | null>(null);
  selectedTenantLogoUrl = signal<string | null>(null);
  passkeysAvailable = signal(false);
  /** Flow A: user tried passkey with no credential; register after password login. */
  pendingPasskeyRegister = signal(false);
  showPasskeySetupStep = signal(false);
  passkeySetupSuccess = signal(false);
  private postAuthUser: User | null = null;

  ngOnInit(): void {
    this.api.getPublicLegalUrls().subscribe({
      next: (u) => {
        this.legalTermsUrl.set(u.terms_of_service_url ?? null);
        this.legalPrivacyUrl.set(u.privacy_policy_url ?? null);
      },
      error: () => {},
    });
    this.loadSelectedTenant();
    if (webauthnSupported()) {
      this.api.getWebAuthnConfig().subscribe({
        next: (c) => this.passkeysAvailable.set(!!c.enabled),
        error: () => this.passkeysAvailable.set(false),
      });
    }
  }

  error = signal<string>('');
  loading = signal(false);
  showOtpStep = signal(false);
  otpTempToken = signal<string | null>(null);
  otpCode = '';
  showCaptcha = signal(false);
  captchaId = signal<string | null>(null);
  captchaSvgUrl = signal<string | null>(null);
  captchaAnswer = '';

  form = this.fb.group({
    username: ['', [Validators.required, Validators.email]],
    password: ['', Validators.required]
  });
  showPassword = signal(false);

  /** Preserve tenant picker query param on forgot-password link. */
  get forgotPasswordQueryParams(): Record<string, string> {
    const t = this.route.snapshot.queryParamMap.get('tenant');
    return t ? { tenant: t } : {};
  }

  private loadSelectedTenant(): void {
    const tenantParam = this.route.snapshot.queryParamMap.get('tenant');
    const tenantId = tenantParam != null ? Number.parseInt(tenantParam, 10) : NaN;
    if (!Number.isInteger(tenantId) || tenantId <= 0) return;

    this.api.getPublicTenant(tenantId).subscribe({
      next: (tenant) => {
        this.selectedTenant.set(tenant);
        this.selectedTenantLogoUrl.set(this.api.getTenantLogoUrl(tenant.logo_filename, tenant.id));
      },
      error: () => {
        this.selectedTenant.set(null);
        this.selectedTenantLogoUrl.set(null);
      },
    });
  }

  /** iOS Safari Keychain can fill inputs without updating the reactive form model. */
  private syncLoginFieldsFromDom(): void {
    const emailEl = document.getElementById('email') as HTMLInputElement | null;
    const passwordEl = document.getElementById('password') as HTMLInputElement | null;
    this.form.patchValue(
      {
        username: emailEl?.value ?? this.form.get('username')?.value ?? '',
        password: passwordEl?.value ?? this.form.get('password')?.value ?? '',
      },
      { emitEvent: false },
    );
  }

  onSubmit() {
    this.syncLoginFieldsFromDom();
    this.form.updateValueAndValidity({ emitEvent: false });
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.error.set('');
    this.loading.set(true);

    const username = this.form.get('username')?.value ?? '';
    const password = this.form.get('password')?.value ?? '';
    const tenantId = this.route.snapshot.queryParams['tenant'];
    const id = tenantId != null ? parseInt(tenantId, 10) : undefined;
    const captcha =
      this.showCaptcha() && this.captchaId()
        ? { id: this.captchaId()!, answer: (this.captchaAnswer || '').trim() }
        : null;
    this.api.login(username, password, isNaN(id as number) ? undefined : id, undefined, captcha).subscribe({
      next: () => {
        this.clearCaptcha();
        this.afterAuthSuccess();
      },
      error: (err) => {
        this.loading.set(false);
        this.applyCaptchaFromError(err);
        if (err.status === 403 && err.error?.require_otp && err.error?.temp_token) {
          this.otpTempToken.set(err.error.temp_token);
          this.showOtpStep.set(true);
          this.error.set('');
        } else if (err.status === 429) {
          this.error.set(this.apiErr.fromHttpError(err, 'AUTH.LOGIN_RATE_LIMITED'));
        } else if (err.error?.require_captcha) {
          this.error.set(this.apiErr.fromHttpError(err, 'AUTH.CAPTCHA_REQUIRED'));
        } else {
          this.error.set(this.apiErr.fromHttpError(err, 'AUTH.LOGIN_FAILED'));
        }
      },
    });
  }

  async onPasskeyLogin(): Promise<void> {
    this.syncLoginFieldsFromDom();
    const emailCtrl = this.form.get('username');
    emailCtrl?.markAsTouched();
    if (emailCtrl?.invalid) {
      this.error.set(this.translate.instant('AUTH.INVALID_EMAIL'));
      return;
    }
    const email = (emailCtrl?.value || '').trim();
    if (!email) return;

    this.error.set('');
    this.loading.set(true);
    const tenantId = this.route.snapshot.queryParams['tenant'];
    const id = tenantId != null ? parseInt(tenantId, 10) : undefined;
    const tenantOpt = isNaN(id as number) ? undefined : id;

    try {
      const opts = await new Promise<{
        challenge_id: string;
        publicKey: Record<string, unknown>;
        has_credentials: boolean;
      }>((resolve, reject) => {
        this.api.webAuthnLoginOptions(email, tenantOpt).subscribe({ next: resolve, error: reject });
      });
      if (!opts.has_credentials) {
        // Flow A: no dead WebAuthn loop — guide to password, then register after login.
        this.pendingPasskeyRegister.set(true);
        this.loading.set(false);
        this.error.set(this.translate.instant('AUTH.PASSKEY_NONE_USE_PASSWORD'));
        document.getElementById('password')?.focus();
        return;
      }
      const credential = await getPasskey(opts.publicKey);
      await new Promise<void>((resolve, reject) => {
        this.api.webAuthnLoginVerify(opts.challenge_id, credential, tenantOpt).subscribe({
          next: () => resolve(),
          error: reject,
        });
      });
      this.afterAuthSuccess();
    } catch (err: unknown) {
      this.loading.set(false);
      const e = err as { status?: number; error?: unknown; message?: string };
      if (e?.message === 'webauthn_cancelled' || (err instanceof DOMException && err.name === 'NotAllowedError')) {
        this.error.set(this.translate.instant('AUTH.PASSKEY_CANCELLED'));
      } else {
        this.error.set(this.apiErr.fromHttpError(e, 'AUTH.PASSKEY_LOGIN_FAILED'));
      }
    }
  }

  private afterAuthSuccess(): void {
    this.api.checkAuth().subscribe((user) => {
      this.postAuthUser = user ?? null;
      this.maybeOfferPasskeySetup(user ?? null);
    });
  }

  /**
   * After password/OTP login: offer register-passkey when none exist (#537).
   * Flow A (pendingPasskeyRegister): always show setup. Flow B: soft prompt once per session.
   * Couriers/providers skip (staff/owner passkeys only).
   */
  private maybeOfferPasskeySetup(user: User | null): void {
    const force = this.pendingPasskeyRegister();
    this.pendingPasskeyRegister.set(false);

    const eligibleStaff =
      !!user &&
      user.role !== 'courier' &&
      user.provider_id == null &&
      user.tenant_id != null;

    if (!eligibleStaff || !this.passkeysAvailable() || !webauthnSupported()) {
      this.continueAfterAuth(user);
      return;
    }

    let skipped = false;
    try {
      skipped = sessionStorage.getItem(PASSKEY_SETUP_SKIP_KEY) === '1';
    } catch {
      skipped = false;
    }
    if (!force && skipped) {
      this.continueAfterAuth(user);
      return;
    }

    this.api.listWebAuthnCredentials().subscribe({
      next: (rows) => {
        if ((rows || []).length > 0) {
          this.continueAfterAuth(user);
          return;
        }
        // Flow A (came from passkey button): blocking setup step on /login.
        if (force) {
          this.error.set('');
          this.passkeySetupSuccess.set(false);
          this.showPasskeySetupStep.set(true);
          this.loading.set(false);
          return;
        }
        // Flow B: do not block app entry — flag a soft banner in the staff shell.
        if (!skipped) {
          try {
            sessionStorage.setItem(PASSKEY_SETUP_OFFER_KEY, '1');
          } catch {
            /* ignore */
          }
        }
        this.continueAfterAuth(user);
      },
      error: () => this.continueAfterAuth(user),
    });
  }

  async registerPasskeyFromLogin(): Promise<void> {
    this.error.set('');
    this.loading.set(true);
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
      this.loading.set(false);
      this.passkeySetupSuccess.set(true);
    } catch (err: unknown) {
      this.loading.set(false);
      const e = err as { message?: string };
      if (e?.message === 'webauthn_cancelled' || (err instanceof DOMException && err.name === 'NotAllowedError')) {
        // Stay logged in; clear message and remain on setup so they can skip or retry.
        this.error.set(this.translate.instant('AUTH.PASSKEY_CANCELLED'));
      } else {
        this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'AUTH.PASSKEY_SETUP_FAILED'));
      }
    }
  }

  skipPasskeySetup(): void {
    try {
      sessionStorage.setItem(PASSKEY_SETUP_SKIP_KEY, '1');
    } catch {
      /* ignore quota / private mode */
    }
    this.showPasskeySetupStep.set(false);
    this.continueAfterAuth(this.postAuthUser);
  }

  finishPasskeySetupAndContinue(): void {
    try {
      sessionStorage.removeItem(PASSKEY_SETUP_SKIP_KEY);
    } catch {
      /* ignore */
    }
    this.showPasskeySetupStep.set(false);
    this.continueAfterAuth(this.postAuthUser);
  }

  private continueAfterAuth(user: User | null | undefined): void {
    if (user?.role === 'courier') {
      void this.router.navigate(['/courier']);
    } else if (user?.provider_id != null) {
      void this.router.navigate(['/provider']);
    } else if (user?.tenant_id != null) {
      this.api.getSaasSubscription().subscribe({
        next: (sub) => {
          if (sub.enabled && !sub.has_access) {
            this.loading.set(false);
            void this.router.navigate(['/paywall']);
          } else {
            this.navigateStaffHome(user);
          }
        },
        error: () => {
          this.navigateStaffHome(user);
        },
      });
    } else {
      this.loading.set(false);
      void this.router.navigate([this.homePathForUser(user)]);
    }
  }

  /** Load tenant settings then land on staff home (#510). */
  private navigateStaffHome(user: User | null | undefined): void {
    this.api.getTenantSettings().subscribe({
      next: () => {
        this.loading.set(false);
        void this.router.navigate([this.homePathForUser(user)]);
      },
      error: () => {
        this.loading.set(false);
        void this.router.navigate([this.homePathForUser(user)]);
      },
    });
  }

  /** Accountant → Reports; table-first when opted in; else dashboard. */
  private homePathForUser(user: User | null | undefined): string {
    return resolveStaffHomePath({
      role: user?.role,
      staffHomeMode: this.api.staffHomeMode(),
      tablesModuleEnabled: this.api.isUiModuleEnabled('tables'),
      canAccessTables: this.permissions.canAccessRoute(user ?? null, '/tables'),
    });
  }

  refreshCaptcha(): void {
    this.api.getLoginCaptchaChallenge().subscribe({
      next: (c) => this.setCaptcha(c),
      error: () => {},
    });
  }

  private applyCaptchaFromError(err: { error?: { require_captcha?: boolean; captcha?: { id: string; svg: string } } }): void {
    if (err?.error?.require_captcha && err.error.captcha?.id && err.error.captcha?.svg) {
      this.setCaptcha(err.error.captcha);
    }
  }

  private setCaptcha(c: { id: string; svg: string }): void {
    this.showCaptcha.set(true);
    this.captchaId.set(c.id);
    this.captchaSvgUrl.set('data:image/svg+xml;charset=utf-8,' + encodeURIComponent(c.svg));
    this.captchaAnswer = '';
  }

  private clearCaptcha(): void {
    this.showCaptcha.set(false);
    this.captchaId.set(null);
    this.captchaSvgUrl.set(null);
    this.captchaAnswer = '';
  }

  onSubmitOtp() {
    const token = this.otpTempToken();
    const code = (this.otpCode || '').trim();
    if (!token || !this.canSubmitOtp()) return;
    this.error.set('');
    this.loading.set(true);
    this.api.loginWithOtp(token, code).subscribe({
      next: () => {
        this.showOtpStep.set(false);
        this.afterAuthSuccess();
      },
      error: (err) => {
        this.loading.set(false);
        this.error.set(this.apiErr.fromHttpError(err, 'API_ERRORS.INVALID_OTP_CODE'));
      }
    });
  }

  /** Accept 6-digit TOTP or an 8-char recovery code (with optional dashes). */
  canSubmitOtp(): boolean {
    const raw = (this.otpCode || '').trim();
    if (/^\d{6}$/.test(raw)) return true;
    const norm = raw.toUpperCase().replace(/[^A-Z0-9]/g, '');
    return norm.length === 8;
  }

  backToPassword() {
    this.showOtpStep.set(false);
    this.otpTempToken.set(null);
    this.otpCode = '';
    this.error.set('');
  }
}
