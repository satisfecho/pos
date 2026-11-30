import { ChangeDetectionStrategy, Component } from '@angular/core';

/**
 * Satisfecho brand mark: four hollow squares (same asset as production favicon).
 * Decorative next to brand name text; keep alt empty and aria-hidden.
 */
@Component({
  selector: 'app-satisfecho-brand-mark',
  standalone: true,
  template: `
    <img
      class="satisfecho-brand-mark"
      src="/favicon.svg"
      width="28"
      height="28"
      alt=""
      aria-hidden="true"
      data-testid="satisfecho-brand-mark"
    />
  `,
  styles: `
    :host {
      display: inline-flex;
      flex-shrink: 0;
      line-height: 0;
    }
    .satisfecho-brand-mark {
      display: block;
      width: 28px;
      height: 28px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.Eager,
})
export class SatisfechoBrandMarkComponent {}
