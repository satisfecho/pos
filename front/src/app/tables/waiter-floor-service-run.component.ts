import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { TranslatePipe, TranslateDirective, TranslateService } from '@ngx-translate/core';
import {
  ApiService,
  ServiceRunState,
  ServiceRunStepState,
} from '../services/api.service';
import { ApiErrorMessageService } from '../services/api-error-message.service';
import { PermissionService } from '../services/permission.service';

@Component({
  selector: 'app-waiter-floor-service-run',
  standalone: true,
  imports: [CommonModule, FormsModule, TranslatePipe, TranslateDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (state(); as run) {
      @if (run.enabled && run.visit_active && run.flow) {
        <section class="service-run" data-testid="waiter-floor-service-run">
          @if (guestVisible(run)) {
            <div class="guest-strip" data-testid="waiter-floor-service-run-guest">
              @if (run.guest.customer_name) {
                <span class="guest-name">{{ run.guest.customer_name }}</span>
              }
              @if (run.guest.vip_tier) {
                <span class="guest-badge vip" [attr.data-vip]="run.guest.vip_tier">
                  {{ vipLabel(run.guest.vip_tier) }}
                </span>
              }
              @if (run.guest.allergies_has) {
                <span class="guest-badge allergy" data-testid="waiter-floor-service-run-allergy">
                  {{ 'WAITER_FLOOR.SERVICE_RUN_ALLERGY' | translate }}
                  @if (run.guest.allergies_detail) {
                    <span class="allergy-detail">{{ run.guest.allergies_detail }}</span>
                  }
                </span>
              }
            </div>
          }

          <div class="service-run-header">
            <h3>{{ 'WAITER_FLOOR.SERVICE_RUN_TITLE' | translate }}</h3>
            <span class="flow-name">{{ run.flow.name }}</span>
          </div>

          @if (currentStep(run); as step) {
            <div class="current-step" data-testid="waiter-floor-service-run-current">
              <div class="step-title">{{ step.title }}</div>
              <p class="step-instruction">{{ step.instruction }}</p>
              @if (step.reminders?.length) {
                <ul class="reminder-chips" data-testid="waiter-floor-service-run-reminders">
                  @for (chip of step.reminders; track chip) {
                    <li>{{ chip }}</li>
                  }
                </ul>
              }
              <div class="step-actions">
                <button
                  type="button"
                  class="btn btn-primary"
                  data-testid="waiter-floor-service-run-done"
                  [disabled]="busy()"
                  (click)="fulfill(step, 'done')"
                >
                  @if (busy()) {
                    {{ 'COMMON.SAVING' | translate }}
                  } @else {
                    {{ 'WAITER_FLOOR.SERVICE_RUN_DONE' | translate }}
                  }
                </button>
                @if (step.optional) {
                  <button
                    type="button"
                    class="btn btn-secondary"
                    data-testid="waiter-floor-service-run-skip"
                    [disabled]="busy()"
                    (click)="fulfill(step, 'skipped')"
                  >
                    {{ 'WAITER_FLOOR.SERVICE_RUN_SKIP' | translate }}
                  </button>
                }
              </div>
              @if (showAllergyConfirm(run, step)) {
                <div class="allergy-confirm" data-testid="waiter-floor-service-run-allergy-confirm">
                  <label>
                    <span>{{ 'WAITER_FLOOR.SERVICE_RUN_ALLERGY_CONFIRM' | translate }}</span>
                    <input
                      type="text"
                      [(ngModel)]="allergyDraft"
                      name="allergy_draft"
                      [placeholder]="'WAITER_FLOOR.SERVICE_RUN_ALLERGY_PLACEHOLDER' | translate"
                    />
                  </label>
                  <button
                    type="button"
                    class="btn btn-ghost btn-sm"
                    [disabled]="busy() || !canWriteReservation()"
                    (click)="saveAllergy(run)"
                    data-testid="waiter-floor-service-run-allergy-save"
                  >
                    {{ 'WAITER_FLOOR.SERVICE_RUN_ALLERGY_SAVE' | translate }}
                  </button>
                </div>
              }
            </div>
          } @else {
            <p class="service-run-complete" data-testid="waiter-floor-service-run-complete">
              {{ 'WAITER_FLOOR.SERVICE_RUN_COMPLETE' | translate }}
            </p>
          }

          @if (completedSteps(run).length) {
            <details class="completed-steps">
              <summary>
                {{
                  'WAITER_FLOOR.SERVICE_RUN_COMPLETED_COUNT'
                    | translate: { count: completedSteps(run).length }
                }}
              </summary>
              <ul>
                @for (step of completedSteps(run); track step.step_key) {
                  <li [attr.data-status]="step.fulfillment?.status">
                    <span class="tick" aria-hidden="true">✓</span>
                    {{ step.title }}
                    <span class="status">{{ step.fulfillment?.status }}</span>
                  </li>
                }
              </ul>
            </details>
          }

          @if (error()) {
            <p class="service-run-error" role="alert">{{ error() }}</p>
          }
        </section>
      }
    }
  `,
  styles: `
    .service-run {
      margin: 0.65rem 0;
      padding: 0.65rem 0.7rem;
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.65rem;
      background: var(--color-subtle, #f9fafb);
      display: flex;
      flex-direction: column;
      gap: 0.55rem;
    }
    .guest-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 0.35rem;
      align-items: center;
    }
    .guest-name {
      font-weight: 700;
      font-size: 0.9rem;
      color: var(--color-text, #111827);
    }
    .guest-badge {
      font-size: 0.7rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      padding: 0.15rem 0.4rem;
      border-radius: 0.35rem;
      background: #e5e7eb;
      color: #374151;
    }
    .guest-badge.vip[data-vip='gold'] {
      background: #fef3c7;
      color: #92400e;
    }
    .guest-badge.vip[data-vip='silver'] {
      background: #e5e7eb;
      color: #1f2937;
    }
    .guest-badge.allergy {
      background: #fee2e2;
      color: #991b1b;
      text-transform: none;
      font-weight: 600;
      max-width: 100%;
    }
    .allergy-detail {
      font-weight: 500;
      margin-left: 0.25rem;
    }
    .service-run-header {
      display: flex;
      justify-content: space-between;
      gap: 0.5rem;
      align-items: baseline;
    }
    .service-run-header h3 {
      margin: 0;
      font-size: 0.8rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--color-text-muted, #6b7280);
    }
    .flow-name {
      font-size: 0.75rem;
      color: var(--color-text-muted, #6b7280);
    }
    .current-step {
      display: flex;
      flex-direction: column;
      gap: 0.4rem;
    }
    .step-title {
      font-size: 1.15rem;
      font-weight: 700;
      color: var(--color-text, #111827);
      line-height: 1.25;
    }
    .step-instruction {
      margin: 0;
      font-size: 0.9rem;
      color: var(--color-text, #111827);
      line-height: 1.35;
    }
    .reminder-chips {
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 0.3rem;
    }
    .reminder-chips li {
      font-size: 0.72rem;
      padding: 0.2rem 0.45rem;
      border-radius: 0.35rem;
      background: #fff;
      border: 1px solid var(--color-border, #d1d5db);
      color: var(--color-text, #111827);
    }
    .step-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
    }
    .step-actions .btn {
      flex: 1 1 auto;
      min-width: 5.5rem;
    }
    .allergy-confirm {
      display: flex;
      flex-direction: column;
      gap: 0.35rem;
      margin-top: 0.25rem;
      padding-top: 0.35rem;
      border-top: 1px dashed var(--color-border, #d1d5db);
    }
    .allergy-confirm label {
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
      font-size: 0.8rem;
      color: var(--color-text, #111827);
    }
    .allergy-confirm input {
      border: 1px solid var(--color-border, #d1d5db);
      border-radius: 0.4rem;
      padding: 0.35rem 0.45rem;
      font-size: 0.85rem;
    }
    .service-run-complete {
      margin: 0;
      font-size: 0.9rem;
      font-weight: 600;
      color: #065f46;
    }
    .completed-steps {
      font-size: 0.8rem;
      color: var(--color-text-muted, #6b7280);
    }
    .completed-steps ul {
      list-style: none;
      margin: 0.35rem 0 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 0.2rem;
    }
    .completed-steps li {
      display: flex;
      gap: 0.35rem;
      align-items: center;
    }
    .completed-steps .tick {
      color: #059669;
      font-weight: 700;
    }
    .completed-steps .status {
      margin-left: auto;
      font-size: 0.7rem;
      text-transform: uppercase;
    }
    .service-run-error {
      margin: 0;
      color: #991b1b;
      font-size: 0.8rem;
    }
  `,
})
export class WaiterFloorServiceRunComponent {
  private api = inject(ApiService);
  private apiErr = inject(ApiErrorMessageService);
  private permissions = inject(PermissionService);
  private translate = inject(TranslateService);

  tableId = input.required<number | null>();
  fulfilled = output<ServiceRunState>();

  state = signal<ServiceRunState | null>(null);
  busy = signal(false);
  error = signal('');
  allergyDraft = '';

  constructor() {
    effect(() => {
      const id = this.tableId();
      if (id == null) {
        this.state.set(null);
        this.error.set('');
        return;
      }
      this.load(id);
    });
  }

  canWriteReservation(): boolean {
    return this.permissions.hasPermission(this.api.getCurrentUser(), 'reservation:write');
  }

  guestVisible(run: ServiceRunState): boolean {
    const g = run.guest;
    return !!(g.customer_name || g.allergies_has || g.vip_tier);
  }

  currentStep(run: ServiceRunState): ServiceRunStepState | null {
    if (!run.current_step_key) return null;
    return run.steps.find((s) => s.step_key === run.current_step_key) ?? null;
  }

  completedSteps(run: ServiceRunState): ServiceRunStepState[] {
    return run.steps.filter((s) => s.completed);
  }

  showAllergyConfirm(run: ServiceRunState, step: ServiceRunStepState): boolean {
    return (
      step.step_key === 'settle' &&
      !run.guest.allergies_has &&
      !!run.guest.reservation_id &&
      this.canWriteReservation()
    );
  }

  vipLabel(tier: string): string {
    if (tier === 'gold') return this.translate.instant('WAITER_FLOOR.SERVICE_RUN_VIP_GOLD');
    if (tier === 'silver') return this.translate.instant('WAITER_FLOOR.SERVICE_RUN_VIP_SILVER');
    return tier;
  }

  load(tableId: number): void {
    this.error.set('');
    this.api.getTableServiceRun(tableId).subscribe({
      next: (state) => {
        this.state.set(state);
        if (state.guest.allergies_detail) {
          this.allergyDraft = state.guest.allergies_detail;
        } else {
          this.allergyDraft = '';
        }
      },
      error: (err: unknown) => {
        this.state.set(null);
        this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'COMMON.API_REQUEST_FAILED'));
      },
    });
  }

  fulfill(step: ServiceRunStepState, status: 'done' | 'skipped'): void {
    const id = this.tableId();
    if (id == null || this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    this.api.fulfillTableServiceRunStep(id, step.step_key, { status }).subscribe({
      next: (state) => {
        this.busy.set(false);
        this.state.set(state);
        this.fulfilled.emit(state);
      },
      error: (err: unknown) => {
        this.busy.set(false);
        this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'WAITER_FLOOR.SERVICE_RUN_FAIL'));
      },
    });
  }

  saveAllergy(run: ServiceRunState): void {
    const reservationId = run.guest.reservation_id;
    if (!reservationId || !this.canWriteReservation()) return;
    const detail = (this.allergyDraft || '').trim();
    this.busy.set(true);
    this.error.set('');
    this.api
      .updateReservation(reservationId, {
        allergies_has: !!detail,
        allergies_detail: detail || null,
      })
      .subscribe({
        next: () => {
          this.busy.set(false);
          const id = this.tableId();
          if (id != null) this.load(id);
        },
        error: (err: unknown) => {
          this.busy.set(false);
          this.error.set(this.apiErr.fromHttpError(err as { error?: unknown; status?: number }, 'WAITER_FLOOR.SERVICE_RUN_ALLERGY_FAIL'));
        },
      });
  }
}
