import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe, TranslateDirective } from '@ngx-translate/core';
import { StaffToastService } from '../services/staff-toast.service';

/**
 * Compact fixed-corner staff toast. Mount once on the staff shell (`app-sidebar`).
 * Use `StaffToastService` from any staff page - do not add per-page toast CSS (#563).
 */
@Component({
  selector: 'app-staff-toast',
  standalone: true,
  imports: [TranslatePipe, TranslateDirective],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (staffToast.toast(); as t) {
      <div
        class="staff-toast"
        [class.staff-toast--success]="t.type === 'success'"
        [class.staff-toast--error]="t.type === 'error'"
        [class.staff-toast--info]="t.type === 'info'"
        data-testid="staff-toast"
        role="status"
        aria-live="polite"
      >
        <span class="staff-toast__msg">{{ t.message }}</span>
        <button
          type="button"
          class="staff-toast__close"
          (click)="staffToast.dismiss()"
          [attr.aria-label]="'COMMON.CLOSE' | translate"
          data-testid="staff-toast-close"
        >
          ×
        </button>
      </div>
    }
  `,
  styles: `
    .staff-toast {
      position: fixed;
      top: 1rem;
      right: 1rem;
      z-index: 1400;
      display: flex;
      align-items: flex-start;
      gap: 0.65rem;
      max-width: min(21rem, calc(100vw - 2rem));
      padding: 0.55rem 0.7rem;
      border-radius: 0.5rem;
      box-shadow: 0 6px 18px rgba(15, 23, 42, 0.16);
      font-size: 0.8125rem;
      line-height: 1.35;
      animation: staff-toast-in 0.18s ease-out;
    }
    .staff-toast__msg {
      flex: 1;
      min-width: 0;
    }
    .staff-toast--success {
      background: #ecfdf5;
      color: #065f46;
      border: 1px solid #a7f3d0;
    }
    .staff-toast--error {
      background: #fef2f2;
      color: #991b1b;
      border: 1px solid #fecaca;
    }
    .staff-toast--info {
      background: #eff6ff;
      color: #1e3a8a;
      border: 1px solid #bfdbfe;
    }
    .staff-toast__close {
      border: none;
      background: transparent;
      color: inherit;
      font-size: 1.1rem;
      line-height: 1;
      cursor: pointer;
      padding: 0 0.1rem;
      flex-shrink: 0;
      opacity: 0.75;
    }
    .staff-toast__close:hover {
      opacity: 1;
    }
    @keyframes staff-toast-in {
      from {
        opacity: 0;
        transform: translateY(-0.35rem);
      }
      to {
        opacity: 1;
        transform: translateY(0);
      }
    }
  `,
})
export class StaffToastComponent {
  readonly staffToast = inject(StaffToastService);
}
