import {
  Component,
  ChangeDetectionStrategy,
  OnInit,
  OnDestroy,
  inject,
  input,
  output,
  signal,
  computed,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import {
  ApiService,
  HostCalendarDay,
  Reservation,
  WaitingListEntry,
  CanvasTable,
} from '../services/api.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';
import { StaffToastService } from '../services/staff-toast.service';

/** Multi-day host calendar: bookings + waitlist across days (#579). */
@Component({
  selector: 'app-host-stand-calendar',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, TranslatePipe, TranslateDirective],
  template: `
    <div class="host-cal" data-testid="host-stand-calendar">
      <div class="host-cal-toolbar">
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          (click)="shiftWindow(-7)"
          data-testid="host-cal-prev"
          [attr.aria-label]="'RESERVATIONS.HOST_CAL_PREV' | translate"
        >
          ←
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          (click)="goToday()"
          data-testid="host-cal-today"
        >
          {{ 'RESERVATIONS.HOST_CAL_TODAY' | translate }}
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          (click)="shiftWindow(7)"
          data-testid="host-cal-next"
          [attr.aria-label]="'RESERVATIONS.HOST_CAL_NEXT' | translate"
        >
          →
        </button>
        <span class="host-cal-range" data-testid="host-cal-range">{{ rangeLabel() }}</span>
        <button type="button" class="btn btn-ghost btn-sm" (click)="load()" data-testid="host-cal-refresh">
          {{ 'ORDERS.REFRESH' | translate }}
        </button>
      </div>

      @if (loading()) {
        <p class="host-cal-empty" data-testid="host-cal-loading">{{ 'RESERVATIONS.LOADING' | translate }}</p>
      } @else if (error()) {
        <p class="host-cal-error" role="alert" data-testid="host-cal-error">{{ error() }}</p>
      } @else {
        <div class="host-cal-grid" data-testid="host-cal-grid">
          @for (day of days(); track day.date) {
            <section
              class="host-cal-day"
              [class.host-cal-day--today]="day.is_today"
              [attr.data-date]="day.date"
              [attr.data-testid]="'host-cal-day-' + day.date"
            >
              <header class="host-cal-day-header">
                <div class="host-cal-day-title">
                  <span class="host-cal-weekday">{{ weekdayLabel(day.date) }}</span>
                  <span class="host-cal-date">{{ day.date.slice(5) }}</span>
                  @if (day.is_today) {
                    <span class="host-cal-today-badge">{{ 'RESERVATIONS.HOST_CAL_TODAY' | translate }}</span>
                  }
                </div>
                <div class="host-cal-day-counts">
                  <span>{{ day.reservations.length }} {{ 'RESERVATIONS.HOST_CAL_BOOKINGS' | translate }}</span>
                  <span aria-hidden="true">·</span>
                  <span>{{ day.waitlist.length }} {{ 'RESERVATIONS.HOST_CAL_WAITLIST' | translate }}</span>
                </div>
                @if (canWrite()) {
                  <div class="host-cal-day-actions">
                    <button
                      type="button"
                      class="btn btn-ghost btn-sm"
                      (click)="createReservation.emit(day.date)"
                      [attr.data-testid]="'host-cal-new-res-' + day.date"
                    >
                      {{ 'RESERVATIONS.NEW' | translate }}
                    </button>
                    <button
                      type="button"
                      class="btn btn-ghost btn-sm"
                      (click)="openAddWaitlist(day.date)"
                      [attr.data-testid]="'host-cal-add-wl-' + day.date"
                    >
                      {{ 'RESERVATIONS.HOST_CAL_ADD_WAITLIST' | translate }}
                    </button>
                  </div>
                }
              </header>

              <div class="host-cal-section">
                <h3 class="host-cal-section-title">{{ 'RESERVATIONS.TAB_RESERVATIONS' | translate }}</h3>
                @if (day.reservations.length === 0) {
                  <p class="host-cal-muted">{{ 'RESERVATIONS.NONE' | translate }}</p>
                } @else {
                  <ul class="host-cal-list">
                    @for (r of day.reservations; track r.id) {
                      <li class="host-cal-card host-cal-card--res" [attr.data-testid]="'host-cal-res-' + r.id">
                        <button type="button" class="host-cal-card-main" (click)="editReservation.emit(r)">
                          <span class="host-cal-time">{{ formatTime(r.reservation_time) }}</span>
                          <span class="host-cal-name">{{ r.customer_name }}</span>
                          <span class="host-cal-party">×{{ r.party_size }}</span>
                          @if (r.table_name) {
                            <span class="host-cal-table">{{ r.table_name }}</span>
                          }
                          <span class="host-cal-status" [attr.data-status]="r.status">{{ r.status }}</span>
                        </button>
                        @if (canWrite() && r.status === 'booked') {
                          <button
                            type="button"
                            class="btn btn-ghost btn-sm"
                            (click)="seatReservation.emit(r)"
                            [attr.data-testid]="'host-cal-seat-res-' + r.id"
                          >
                            {{ 'RESERVATIONS.SEAT_AT_TABLE' | translate }}
                          </button>
                        }
                      </li>
                    }
                  </ul>
                }
              </div>

              <div class="host-cal-section">
                <h3 class="host-cal-section-title">{{ 'RESERVATIONS.TAB_WAITLIST' | translate }}</h3>
                @if (day.waitlist.length === 0) {
                  <p class="host-cal-muted">{{ 'RESERVATIONS.HOST_CAL_WAITLIST_EMPTY' | translate }}</p>
                } @else {
                  <ul class="host-cal-list">
                    @for (w of day.waitlist; track w.id) {
                      <li class="host-cal-card host-cal-card--wl" [attr.data-testid]="'host-cal-wl-' + w.id">
                        <div class="host-cal-card-main">
                          <span class="host-cal-name">{{ w.customer_name }}</span>
                          <span class="host-cal-party">×{{ w.party_size }}</span>
                          <span class="host-cal-status" [attr.data-status]="w.status">{{ w.status }}</span>
                        </div>
                        @if (canWrite()) {
                          <div class="host-cal-wl-actions">
                            <button
                              type="button"
                              class="btn btn-ghost btn-sm"
                              (click)="notifyWaitlist(w)"
                              [disabled]="actionId() === w.id"
                              [attr.data-testid]="'host-cal-wl-notify-' + w.id"
                            >
                              {{ 'RESERVATIONS.WL_NOTIFY' | translate }}
                            </button>
                            <button
                              type="button"
                              class="btn btn-ghost btn-sm"
                              (click)="openSeatWaitlist(w)"
                              [disabled]="actionId() === w.id"
                              [attr.data-testid]="'host-cal-wl-seat-' + w.id"
                            >
                              {{ 'RESERVATIONS.WL_MARK_SEATED' | translate }}
                            </button>
                            <button
                              type="button"
                              class="btn btn-ghost btn-sm"
                              (click)="removeWaitlist(w)"
                              [disabled]="actionId() === w.id"
                              [attr.data-testid]="'host-cal-wl-remove-' + w.id"
                            >
                              {{ 'WAITER_FLOOR.WAITLIST_REMOVE' | translate }}
                            </button>
                          </div>
                        }
                      </li>
                    }
                  </ul>
                }
              </div>
            </section>
          }
        </div>
      }

      @if (addWaitlistDate(); as wlDate) {
        <div class="modal-overlay" data-testid="host-cal-wl-form-modal" (click)="closeAddWaitlist()">
          <div class="modal" (click)="$event.stopPropagation()" role="dialog" aria-modal="true">
            <h3>{{ 'RESERVATIONS.HOST_CAL_ADD_WAITLIST' | translate }} · {{ wlDate }}</h3>
            <form (ngSubmit)="submitAddWaitlist()">
              <label>
                {{ 'RESERVATIONS.CUSTOMER_NAME' | translate }}
                <input type="text" [(ngModel)]="wlFormName" name="wlName" required data-testid="host-cal-wl-name" />
              </label>
              <label>
                {{ 'RESERVATIONS.CUSTOMER_PHONE' | translate }}
                <input type="tel" [(ngModel)]="wlFormPhone" name="wlPhone" data-testid="host-cal-wl-phone" />
              </label>
              <label>
                {{ 'RESERVATIONS.PARTY_SIZE' | translate }}
                <input
                  type="number"
                  min="1"
                  max="99"
                  [(ngModel)]="wlFormParty"
                  name="wlParty"
                  required
                  data-testid="host-cal-wl-party"
                />
              </label>
              @if (wlFormError()) {
                <p class="host-cal-error" role="alert">{{ wlFormError() }}</p>
              }
              <div class="modal-actions">
                <button type="button" class="btn btn-ghost" (click)="closeAddWaitlist()">
                  {{ 'COMMON.CANCEL' | translate }}
                </button>
                <button type="submit" class="btn btn-primary" [disabled]="wlSubmitting()" data-testid="host-cal-wl-submit">
                  {{ 'COMMON.SAVE' | translate }}
                </button>
              </div>
            </form>
          </div>
        </div>
      }

      @if (waitlistToSeat(); as seatGuest) {
        <div class="modal-overlay" data-testid="host-cal-wl-seat-modal" (click)="closeSeatWaitlist()">
          <div class="modal" (click)="$event.stopPropagation()" role="dialog" aria-modal="true">
            <h3>{{ 'RESERVATIONS.WL_MARK_SEATED' | translate }}</h3>
            <p>{{ seatGuest.customer_name }} · ×{{ seatGuest.party_size }}</p>
            <div class="table-list">
              @for (t of seatableTables(seatGuest); track t.id) {
                <button
                  type="button"
                  class="table-option"
                  (click)="confirmSeatWaitlist(t.id!)"
                  [attr.data-testid]="'host-cal-wl-seat-table-' + t.id"
                >
                  {{ t.name }} ({{ t.seat_count }})
                </button>
              } @empty {
                <p class="host-cal-muted">{{ 'RESERVATIONS.NO_AVAILABLE_TABLES' | translate }}</p>
              }
            </div>
            @if (seatError()) {
              <p class="host-cal-error" role="alert">{{ seatError() }}</p>
            }
            <div class="modal-actions">
              <button type="button" class="btn btn-ghost" (click)="closeSeatWaitlist()">
                {{ 'COMMON.CANCEL' | translate }}
              </button>
            </div>
          </div>
        </div>
      }
    </div>
  `,
  styles: [
    `
      .host-cal {
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .host-cal-toolbar {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.5rem;
      }
      .host-cal-range {
        font-weight: 600;
        margin-inline: 0.25rem;
      }
      .host-cal-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
        gap: 0.75rem;
      }
      .host-cal-day {
        border: 1px solid #e5e7eb;
        border-radius: 8px;
        background: #fff;
        padding: 0.75rem;
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
        min-height: 12rem;
      }
      .host-cal-day--today {
        border-color: var(--color-primary, #2563eb);
        box-shadow: inset 0 0 0 1px var(--color-primary, #2563eb);
      }
      .host-cal-day-header {
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
        border-bottom: 1px solid #f3f4f6;
        padding-bottom: 0.5rem;
      }
      .host-cal-day-title {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 0.35rem;
      }
      .host-cal-weekday {
        font-weight: 700;
        text-transform: capitalize;
      }
      .host-cal-date {
        color: #6b7280;
        font-size: 0.9rem;
      }
      .host-cal-today-badge {
        font-size: 0.7rem;
        font-weight: 600;
        color: var(--color-primary, #2563eb);
        text-transform: uppercase;
      }
      .host-cal-day-counts {
        font-size: 0.8rem;
        color: #6b7280;
        display: flex;
        gap: 0.35rem;
      }
      .host-cal-day-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.25rem;
      }
      .host-cal-section-title {
        margin: 0;
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #6b7280;
      }
      .host-cal-list {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
      }
      .host-cal-card {
        border: 1px solid #e5e7eb;
        border-radius: 6px;
        padding: 0.35rem 0.5rem;
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        background: #f9fafb;
      }
      .host-cal-card--res {
        background: #eff6ff;
      }
      .host-cal-card--wl {
        background: #fff7ed;
      }
      .host-cal-card-main {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.35rem;
        border: none;
        background: transparent;
        padding: 0;
        text-align: left;
        cursor: pointer;
        font: inherit;
        color: inherit;
      }
      .host-cal-time {
        font-weight: 700;
        font-variant-numeric: tabular-nums;
      }
      .host-cal-name {
        font-weight: 600;
      }
      .host-cal-party,
      .host-cal-table,
      .host-cal-status {
        font-size: 0.8rem;
        color: #4b5563;
      }
      .host-cal-wl-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.25rem;
      }
      .host-cal-muted {
        margin: 0;
        font-size: 0.85rem;
        color: #9ca3af;
      }
      .host-cal-empty,
      .host-cal-error {
        margin: 0.5rem 0;
      }
      .host-cal-error {
        color: #b91c1c;
      }
      .modal-overlay {
        position: fixed;
        inset: 0;
        background: rgba(0, 0, 0, 0.4);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1000;
        padding: 1rem;
      }
      .modal {
        background: #fff;
        border-radius: 8px;
        padding: 1rem 1.25rem;
        max-width: 28rem;
        width: 100%;
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .modal label {
        display: flex;
        flex-direction: column;
        gap: 0.25rem;
        font-size: 0.9rem;
      }
      .modal input {
        padding: 0.4rem 0.5rem;
        border: 1px solid #d1d5db;
        border-radius: 4px;
      }
      .modal-actions {
        display: flex;
        justify-content: flex-end;
        gap: 0.5rem;
      }
      .table-list {
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
        max-height: 14rem;
        overflow: auto;
      }
      .table-option {
        padding: 0.5rem 0.75rem;
        text-align: left;
        border: 1px solid #e5e7eb;
        border-radius: 4px;
        background: #fff;
        cursor: pointer;
      }
      .table-option:hover {
        background: #f3f4f6;
      }
    `,
  ],
})
export class HostStandCalendarComponent implements OnInit, OnDestroy {
  canWrite = input(false);

  createReservation = output<string>();
  editReservation = output<Reservation>();
  seatReservation = output<Reservation>();

  private api = inject(ApiService);
  private apiErr = inject(ApiErrorMessageService);
  private toast = inject(StaffToastService);
  private translate = inject(TranslateService);

  loading = signal(false);
  error = signal<string | null>(null);
  days = signal<HostCalendarDay[]>([]);
  windowStart = signal('');
  actionId = signal<number | null>(null);
  tables = signal<CanvasTable[]>([]);

  addWaitlistDate = signal<string | null>(null);
  wlFormName = '';
  wlFormPhone = '';
  wlFormParty = 2;
  wlFormError = signal<string | null>(null);
  wlSubmitting = signal(false);

  waitlistToSeat = signal<WaitingListEntry | null>(null);
  seatError = signal<string | null>(null);

  rangeLabel = computed(() => {
    const d = this.days();
    if (d.length === 0) return '';
    return `${d[0].date} → ${d[d.length - 1].date}`;
  });

  private wsSub?: Subscription;

  ngOnInit(): void {
    this.windowStart.set(this.localToday());
    this.loadTables();
    this.load();
    try {
      this.api.connectWebSocket();
      this.wsSub = this.api.reservationUpdates$.subscribe(() => this.load(true));
    } catch {
      /* optional */
    }
  }

  ngOnDestroy(): void {
    this.wsSub?.unsubscribe();
  }

  localToday(): string {
    const n = new Date();
    const y = n.getFullYear();
    const m = String(n.getMonth() + 1).padStart(2, '0');
    const d = String(n.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }

  private addDays(yyyyMmDd: string, delta: number): string {
    const [y, m, d] = yyyyMmDd.split('-').map(Number);
    const dt = new Date(y, m - 1, d);
    dt.setDate(dt.getDate() + delta);
    const yy = dt.getFullYear();
    const mm = String(dt.getMonth() + 1).padStart(2, '0');
    const dd = String(dt.getDate()).padStart(2, '0');
    return `${yy}-${mm}-${dd}`;
  }

  shiftWindow(deltaDays: number): void {
    this.windowStart.set(this.addDays(this.windowStart(), deltaDays));
    this.load();
  }

  goToday(): void {
    this.windowStart.set(this.localToday());
    this.load();
  }

  load(quiet = false): void {
    if (!quiet) this.loading.set(true);
    this.error.set(null);
    const from = this.windowStart();
    const to = this.addDays(from, 6);
    this.api.getHostCalendar({ from_date: from, to_date: to }).subscribe({
      next: (res) => {
        this.days.set(res.days);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        this.error.set(this.apiErr.fromHttpError(err, 'COMMON.API_REQUEST_FAILED'));
      },
    });
  }

  private loadTables(): void {
    this.api.getTablesWithStatus().subscribe({
      next: (list) => this.tables.set(list),
      error: () => this.tables.set([]),
    });
  }

  weekdayLabel(dateStr: string): string {
    const [y, m, d] = dateStr.split('-').map(Number);
    const dt = new Date(y, m - 1, d);
    try {
      return dt.toLocaleDateString(undefined, { weekday: 'short' });
    } catch {
      return dateStr;
    }
  }

  formatTime(t: string): string {
    return (t || '').slice(0, 5);
  }

  openAddWaitlist(dateStr: string): void {
    this.addWaitlistDate.set(dateStr);
    this.wlFormName = '';
    this.wlFormPhone = '';
    this.wlFormParty = 2;
    this.wlFormError.set(null);
  }

  closeAddWaitlist(): void {
    this.addWaitlistDate.set(null);
  }

  submitAddWaitlist(): void {
    const dateStr = this.addWaitlistDate();
    if (!dateStr) return;
    const name = this.wlFormName.trim();
    const phone = this.wlFormPhone.trim();
    if (!name) {
      this.wlFormError.set(this.translate.instant('RESERVATIONS.HOST_CAL_NAME_REQUIRED'));
      return;
    }
    if (!phone) {
      this.wlFormError.set(this.translate.instant('RESERVATIONS.HOST_CAL_PHONE_REQUIRED'));
      return;
    }
    this.wlSubmitting.set(true);
    this.wlFormError.set(null);
    this.api
      .createWaitingListEntry({
        customer_name: name,
        customer_phone: phone,
        party_size: this.wlFormParty || 1,
        preferred_date: dateStr,
      })
      .subscribe({
        next: () => {
          this.wlSubmitting.set(false);
          this.closeAddWaitlist();
          this.toast.success(this.translate.instant('RESERVATIONS.HOST_CAL_WAITLIST_ADDED'));
          this.load(true);
        },
        error: (err) => {
          this.wlSubmitting.set(false);
          this.wlFormError.set(this.apiErr.fromHttpError(err, 'WAITER_FLOOR.WAITLIST_ADD_FAIL'));
        },
      });
  }

  notifyWaitlist(w: WaitingListEntry): void {
    this.actionId.set(w.id);
    this.api.notifyWaitingListEntry(w.id).subscribe({
      next: () => {
        this.actionId.set(null);
        this.toast.success(this.translate.instant('WAITER_FLOOR.WAITLIST_NOTIFIED_OK'));
        this.load(true);
      },
      error: (err) => {
        this.actionId.set(null);
        this.toast.error(this.apiErr.fromHttpError(err, 'WAITER_FLOOR.WAITLIST_NOTIFY_FAIL'));
      },
    });
  }

  removeWaitlist(w: WaitingListEntry): void {
    this.actionId.set(w.id);
    this.api.softDeleteWaitingListEntry(w.id).subscribe({
      next: () => {
        this.actionId.set(null);
        this.toast.success(this.translate.instant('WAITER_FLOOR.WAITLIST_REMOVED_OK'));
        this.load(true);
      },
      error: (err) => {
        this.actionId.set(null);
        this.toast.error(this.apiErr.fromHttpError(err, 'WAITER_FLOOR.WAITLIST_REMOVE_FAIL'));
      },
    });
  }

  openSeatWaitlist(w: WaitingListEntry): void {
    this.waitlistToSeat.set(w);
    this.seatError.set(null);
    this.loadTables();
  }

  closeSeatWaitlist(): void {
    this.waitlistToSeat.set(null);
    this.seatError.set(null);
  }

  seatableTables(w: WaitingListEntry): CanvasTable[] {
    return this.tables().filter(
      (t) =>
        t.id != null &&
        (t.status === 'available' || t.status === 'reserved') &&
        (t.seat_count ?? 0) >= w.party_size,
    );
  }

  confirmSeatWaitlist(tableId: number): void {
    const w = this.waitlistToSeat();
    if (!w) return;
    this.actionId.set(w.id);
    this.seatError.set(null);
    this.api.updateWaitingListStatus(w.id, 'seated', { table_id: tableId }).subscribe({
      next: () => {
        this.actionId.set(null);
        this.closeSeatWaitlist();
        this.toast.success(this.translate.instant('RESERVATIONS.HOST_CAL_SEATED'));
        this.load(true);
      },
      error: (err) => {
        this.actionId.set(null);
        this.seatError.set(this.apiErr.fromHttpError(err, 'WAITER_FLOOR.WAITLIST_SEAT_FAIL'));
      },
    });
  }
}
