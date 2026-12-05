import { Component, ChangeDetectionStrategy } from '@angular/core';

/** Never shown: paired with legacy/root marketing redirect guards (#506). */
@Component({
  selector: 'app-marketing-redirect-stub',
  standalone: true,
  template: '',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MarketingRedirectStubComponent {}
