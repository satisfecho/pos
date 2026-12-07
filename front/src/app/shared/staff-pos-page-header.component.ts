import { Component, ChangeDetectionStrategy, input } from '@angular/core';
import { StaffPosToolbarComponent } from './staff-pos-toolbar.component';

/**
 * Shared staff POS chrome: fixed toolbar slot + page title/actions row.
 * Keeps Orders / Waiter Floor / Tables segment bar at a stable position across routes (#526).
 */
@Component({
  selector: 'app-staff-pos-page-header',
  standalone: true,
  imports: [StaffPosToolbarComponent],
  template: `
    <div
      class="page-header page-header--staff-flow"
      [class.page-header--sticky]="sticky()"
      [attr.data-testid]="testId() || null"
    >
      <div class="staff-pos-toolbar-slot" data-testid="staff-pos-toolbar-slot">
        <app-staff-pos-toolbar />
      </div>
      <div class="page-header-row">
        <ng-content />
      </div>
    </div>
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  styles: `
    :host {
      display: block;
    }

    .page-header.page-header--staff-flow {
      display: flex;
      flex-direction: column;
      align-items: stretch;
      gap: 0;
      /* Single box model for all staff POS routes — do not override per page. */
      margin: 0 0 var(--space-4);
      padding: 0;
      box-sizing: border-box;
    }

    .page-header--sticky {
      position: sticky;
      top: 0;
      z-index: 20;
      background: var(--color-bg);
    }

    .staff-pos-toolbar-slot {
      /* Fixed chrome box so segment buttons do not jump across staff POS routes (#526). */
      display: flex;
      flex-direction: column;
      justify-content: center;
      min-height: 52px;
      margin-bottom: var(--space-4);
      padding-bottom: var(--space-3);
      border-bottom: 1px solid var(--color-border);
      box-sizing: border-box;
    }

    .page-header-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: var(--space-4);
      flex-wrap: wrap;
      min-height: 2.5rem;
    }
  `,
})
export class StaffPosPageHeaderComponent {
  /** When true, header sticks under the viewport top (tables canvas). */
  readonly sticky = input(false);
  /** Optional data-testid on the outer header (e.g. tables-canvas-header). */
  readonly testId = input<string | undefined>(undefined);
}
