import { inject } from '@angular/core';
import { CanMatchFn } from '@angular/router';
import { BrandService } from './brand.service';

/** Platform operator portal is not part of the India product. */
export const platformPortalCanMatch: CanMatchFn = () =>
  inject(BrandService).features().platformPortal;

/** SaaS subscription paywall is not part of the India product. */
export const saasBillingCanMatch: CanMatchFn = () => inject(BrandService).features().saasBilling;
