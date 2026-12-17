import { Component, inject, signal, computed, OnInit, ChangeDetectionStrategy } from '@angular/core';
import { DomSanitizer, SafeResourceUrl, SafeStyle } from '@angular/platform-browser';
import { ActivatedRoute } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { ApiService, Reservation, TenantSummary } from '../services/api.service';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import { RouterLink } from '@angular/router';
import { ConfirmationModalComponent } from '../shared/confirmation-modal.component';
import { reservationDietaryNotesDisplay } from '../shared/reservation-dietary-notes';
import { PublicGuestHeaderComponent } from '../shared/public-guest-header.component';
import { resolvePublicPrimaryColor } from '../shared/public-brand-colors';

@Component({
  selector: 'app-reservation-view',
  standalone: true,
  imports: [FormsModule, TranslatePipe, TranslateDirective, RouterLink, ConfirmationModalComponent, PublicGuestHeaderComponent],
  templateUrl: './reservation-view.component.html',
  changeDetection: ChangeDetectionStrategy.Eager,
  styleUrl: './reservation-view.component.scss',
})
export class ReservationViewComponent implements OnInit {
  readonly resolvePublicPrimaryColor = resolvePublicPrimaryColor;
  private route = inject(ActivatedRoute);
  private api = inject(ApiService);
  private translate = inject(TranslateService);
  private sanitizer = inject(DomSanitizer);

  loading = signal(true);
  error = signal<string | null>(null);
  reservation = signal<Reservation | null>(null);
  tenant = signal<TenantSummary | null>(null);
  logoUrl = signal<string | null>(null);
  showCancelConfirm = signal(false);
  delayNotice = '';
  updatingDelay = signal(false);
  delaySuccess = signal(false);
  delayRateLimited = signal(false);

  googleMapsUrl = computed(() => this.tenant()?.public_google_maps_url?.trim() || null);
  openstreetmapUrl = computed(() => this.tenant()?.public_openstreetmap_url?.trim() || null);

  getStatusKey(): string {
    const s = this.reservation()?.status;
    return s ? 'RESERVATIONS.STATUS_' + s.toUpperCase() : '';
  }

  dietaryNotesDisplay(): string | null {
    const r = this.reservation();
    return r ? reservationDietaryNotesDisplay(r) : null;
  }

  getLogoSafeUrl(url: string | null): SafeResourceUrl | null {
    if (!url) return null;
    return this.sanitizer.bypassSecurityTrustResourceUrl(url);
  }

  headerBackgroundStyle(): SafeStyle | null {
    const t = this.tenant();
    const url = t?.header_background_filename && t?.id
      ? this.api.getTenantHeaderBackgroundUrl(t.header_background_filename, t.id) : null;
    return url ? this.sanitizer.bypassSecurityTrustStyle('url("' + url + '")') : null;
  }

  ngOnInit() {
    const token = this.route.snapshot.queryParamMap.get('token');
    if (!token) {
      this.error.set(this.translate.instant('RESERVATIONS.ERROR_MISSING_TOKEN'));
      this.loading.set(false);
      return;
    }
    this.api.getReservationByToken(token).subscribe({
      next: (r) => {
        this.reservation.set(r);
        this.loadTenant(r.tenant_id);
        this.loading.set(false);
      },
      error: () => {
        this.error.set(this.translate.instant('RESERVATIONS.ERROR_NOT_FOUND'));
        this.loading.set(false);
      },
    });
  }

  private loadTenant(tenantId: number) {
    this.api.getPublicTenant(tenantId).subscribe({
      next: (t) => {
        this.tenant.set(t);
        const url = this.api.getTenantLogoUrl(t.logo_filename ?? undefined, t.id);
        this.logoUrl.set(url);
      },
      error: () => {},
    });
  }

  doCancel() {
    const r = this.reservation();
    const token = this.route.snapshot.queryParamMap.get('token');
    if (!r || !token) return;
    this.api.cancelReservationPublic(r.id, token).subscribe({
      next: (updated) => {
        this.reservation.set(updated);
        this.showCancelConfirm.set(false);
      },
      error: () => this.showCancelConfirm.set(false),
    });
  }

  submitDelayNotice() {
    const r = this.reservation();
    const token = this.route.snapshot.queryParamMap.get('token');
    if (!r || !token) return;
    this.updatingDelay.set(true);
    this.delaySuccess.set(false);
    this.delayRateLimited.set(false);
    this.api.updateReservationPublic(r.id, token, { delay_notice: this.delayNotice.trim() || null }).subscribe({
      next: (updated) => {
        this.reservation.set(updated);
        this.delayNotice = '';
        this.updatingDelay.set(false);
        this.delaySuccess.set(true);
      },
      error: (e) => {
        this.updatingDelay.set(false);
        if (e?.status === 429) {
          this.delayRateLimited.set(true);
        }
      },
    });
  }
}
