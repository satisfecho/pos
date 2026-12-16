import { Component, inject, signal, OnInit, ChangeDetectionStrategy } from '@angular/core';
import { DomSanitizer, SafeResourceUrl, SafeStyle } from '@angular/platform-browser';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService, TenantSummary } from '../services/api.service';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import { PublicGuestHeaderComponent } from '../shared/public-guest-header.component';
import { resolvePublicPrimaryColor } from '../shared/public-brand-colors';
import { publicBookRouterLink } from '../shared/public-book-path';
import { LegalLinksComponent } from '../shared/legal-links.component';
import { contactEmailValid, contactPhoneValid } from '../shared/contact-validators';
import { ApiErrorMessageService } from '../services/api-error-message.service';

@Component({
  selector: 'app-waitlist-public',
  standalone: true,
  imports: [FormsModule, TranslatePipe, TranslateDirective, PublicGuestHeaderComponent, LegalLinksComponent, RouterLink],
  templateUrl: './waitlist-public.component.html',
  changeDetection: ChangeDetectionStrategy.Eager,
  styleUrls: ['../book/book.component.scss', './waitlist-public.component.scss'],
})
export class WaitlistPublicComponent implements OnInit {
  readonly resolvePublicPrimaryColor = resolvePublicPrimaryColor;
  private route = inject(ActivatedRoute);
  private api = inject(ApiService);
  private translate = inject(TranslateService);
  private sanitizer = inject(DomSanitizer);
  private apiErr = inject(ApiErrorMessageService);

  tenantId = signal(0);
  tenant = signal<TenantSummary | null>(null);
  logoUrl = signal<string | null>(null);
  loading = signal(true);
  submitting = signal(false);
  success = signal(false);
  error = signal<string | null>(null);

  formName = '';
  formPartySize = 2;
  formPhone = '';
  formEmail = '';
  formNotifyWhatsapp = false;
  formNotifyEmail = false;

  termsOfServiceUrl = signal<string | null>(null);
  privacyPolicyUrl = signal<string | null>(null);

  ngOnInit(): void {
    const idParam = this.route.snapshot.paramMap.get('tenantId');
    const n = idParam ? parseInt(idParam, 10) : 0;
    if (!n || Number.isNaN(n)) {
      this.loading.set(false);
      this.error.set(this.translate.instant('WAITLIST.ERROR_INVALID_LINK'));
      return;
    }
    this.tenantId.set(n);
    this.api.getPublicTenant(n).subscribe({
      next: (t) => {
        this.tenant.set(t);
        this.logoUrl.set(this.api.getTenantLogoUrl(t.logo_filename ?? undefined, t.id));
        this.termsOfServiceUrl.set(t.terms_of_service_url?.trim() || null);
        this.privacyPolicyUrl.set(t.privacy_policy_url?.trim() || null);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.error.set(this.translate.instant('WAITLIST.ERROR_INVALID_LINK'));
      },
    });
  }

  getLogoSafeUrl(url: string | null): SafeResourceUrl | null {
    if (!url) return null;
    return this.sanitizer.bypassSecurityTrustResourceUrl(url);
  }

  headerBackgroundStyle(): SafeStyle | null {
    const t = this.tenant();
    const url =
      t?.header_background_filename && t?.id
        ? this.api.getTenantHeaderBackgroundUrl(t.header_background_filename, t.id)
        : null;
    return url ? this.sanitizer.bypassSecurityTrustStyle('url("' + url + '")') : null;
  }

  /** Canonical guest booking link (#415). */
  bookRouterLink(): (string | number)[] {
    const t = this.tenant();
    if (t) return publicBookRouterLink(t);
    return ['/book', this.tenantId()];
  }

  submit(): void {
    this.error.set(null);
    const tid = this.tenantId();
    if (!tid) {
      this.error.set(this.translate.instant('WAITLIST.ERROR_INVALID_LINK'));
      return;
    }
    const name = this.formName.trim();
    if (!name) {
      this.error.set(this.translate.instant('RESERVATIONS.CUSTOMER_NAME'));
      return;
    }
    const phone = this.formPhone.trim();
    const email = this.formEmail.trim();
    if (!phone && !email) {
      this.error.set(this.translate.instant('WAITLIST.CONTACT_REQUIRED'));
      return;
    }
    if (phone && !contactPhoneValid(phone)) {
      this.error.set(this.translate.instant('WAITLIST.INVALID_PHONE'));
      return;
    }
    if (email && !contactEmailValid(email)) {
      this.error.set(this.translate.instant('WAITLIST.INVALID_EMAIL'));
      return;
    }
    if (this.formPartySize < 1 || this.formPartySize > 99) {
      this.error.set(this.translate.instant('RESERVATIONS.ERROR_PARTY_SIZE_RANGE'));
      return;
    }
    this.submitting.set(true);
    this.api.submitPublicWaitingList(tid, {
      customer_name: name,
      customer_phone: phone || null,
      customer_email: email || null,
      party_size: this.formPartySize,
      notify_whatsapp: !!(this.formNotifyWhatsapp && phone),
      notify_email: !!(this.formNotifyEmail && email),
    }).subscribe({
      next: () => {
        this.success.set(true);
        this.submitting.set(false);
      },
      error: (e) => {
        this.error.set(this.apiErr.fromHttpError(e, 'WAITLIST.ERROR_FAILED'));
        this.submitting.set(false);
      },
    });
  }
}
