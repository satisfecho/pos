import { Injectable, inject, signal, computed, PLATFORM_ID } from '@angular/core';
import { DOCUMENT, isPlatformBrowser } from '@angular/common';
import { TranslateService } from '@ngx-translate/core';
import { registerLocaleData } from '@angular/common';
import localeEnIn from '@angular/common/locales/en-IN';
import localeHiIn from '@angular/common/locales/hi';
import localeMrIn from '@angular/common/locales/mr';
import { intlLocaleFromTranslate } from '../shared/intl-locale';

/**
 * Centralized money formatting for the India POS product.
 *
 * Uses integer minor units (paise) internally, formats with Indian digit grouping
 * and the rupee symbol via Intl.NumberFormat with en-IN/hi-IN/mr-IN locale data.
 * This service is the single source of truth for all money display in the product.
 */
@Injectable({ providedIn: 'root' })
export class MoneyFormatService {
  private readonly platformId = inject(PLATFORM_ID);
  private readonly translate = inject(TranslateService);

  /** Current locale for formatting (en-IN, hi-IN, mr-IN). */
  readonly currentLocale = signal<'en-IN' | 'hi-IN' | 'mr-IN'>('en-IN');

  /** Currency code for formatting (always INR for India product). */
  readonly currencyCode = signal('INR');

  /** Tenant timezone for date formatting. */
  readonly tenantTimezone = signal<string>('Asia/Kolkata');

  constructor() {
    // Register Angular locale data for Indian locales
    registerLocaleData(localeEnIn, 'en-IN');
    registerLocaleData(localeHiIn, 'hi');
    registerLocaleData(localeMrIn, 'mr');
  }

  /** Update locale when language changes. */
  setLocale(langCode: string): void {
    const localeMap: Record<string, 'en-IN' | 'hi-IN' | 'mr-IN'> = {
      en: 'en-IN',
      hi: 'hi-IN',
      mr: 'mr-IN',
    };
    const locale = localeMap[langCode] || 'en-IN';
    this.currentLocale.set(locale);
  }

  /** Set tenant timezone from settings. */
  setTenantTimezone(tz: string): void {
    if (tz) this.tenantTimezone.set(tz);
  }

  /** Format paise as Indian rupees with proper grouping (₹1,23,456.78). */
  formatPaise(paise: number): string {
    const locale = this.currentLocale();
    const rupees = paise / 100;
    return new Intl.NumberFormat(locale, {
      style: 'currency',
      currency: 'INR',
      currencyDisplay: 'symbol',
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(rupees);
  }

  /** Format paise as plain number with Indian grouping (1,23,456.78). */
  formatNumberPaise(paise: number): string {
    const locale = this.currentLocale();
    const rupees = paise / 100;
    return new Intl.NumberFormat(locale, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(rupees);
  }

  /** Format paise with custom currency (for non-India tenants if needed). */
  formatPaiseWithCurrency(paise: number, currency: string): string {
    const locale = this.currentLocale();
    const major = paise / 100;
    return new Intl.NumberFormat(locale, {
      style: 'currency',
      currency,
      currencyDisplay: 'symbol',
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(major);
  }
}

/**
 * Centralized date/time formatting for the India POS product.
 *
 * Uses server/tenant timezone as authoritative (not browser timezone).
 * Formats with Indian conventions via Intl.DateTimeFormat with en-IN/hi-IN/mr-IN.
 */
@Injectable({ providedIn: 'root' })
export class DateFormatService {
  private readonly platformId = inject(PLATFORM_ID);
  private readonly translate = inject(TranslateService);

  /** Current locale for formatting (en-IN, hi-IN, mr-IN). */
  readonly currentLocale = signal<'en-IN' | 'hi-IN' | 'mr-IN'>('en-IN');

  /** Tenant timezone (authoritative for business dates). */
  readonly tenantTimezone = signal<string>('Asia/Kolkata');

  /** Update locale when language changes. */
  setLocale(langCode: string): void {
    const localeMap: Record<string, 'en-IN' | 'hi-IN' | 'mr-IN'> = {
      en: 'en-IN',
      hi: 'hi-IN',
      mr: 'mr-IN',
    };
    const locale = localeMap[langCode] || 'en-IN';
    this.currentLocale.set(locale);
  }

  /** Set tenant timezone from settings. */
  setTenantTimezone(tz: string): void {
    if (tz) this.tenantTimezone.set(tz);
  }

  /** Format date for display (e.g., 08/12/2026 for en-IN). */
  formatDate(date: Date | string | number, options?: Intl.DateTimeFormatOptions): string {
    const d = date instanceof Date ? date : new Date(date);
    const locale = this.currentLocale();
    const tz = this.tenantTimezone();
    return new Intl.DateTimeFormat(locale, {
      timeZone: tz,
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      ...options,
    }).format(d);
  }

  /** Format time for display (e.g., 14:30). */
  formatTime(date: Date | string | number, options?: Intl.DateTimeFormatOptions): string {
    const d = date instanceof Date ? date : new Date(date);
    const locale = this.currentLocale();
    const tz = this.tenantTimezone();
    return new Intl.DateTimeFormat(locale, {
      timeZone: tz,
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      ...options,
    }).format(d);
  }

  /** Format date and time together. */
  formatDateTime(date: Date | string | number): string {
    const d = date instanceof Date ? date : new Date(date);
    const locale = this.currentLocale();
    const tz = this.tenantTimezone();
    return new Intl.DateTimeFormat(locale, {
      timeZone: tz,
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    }).format(d);
  }

  /** Get business date string (YYYY-MM-DD) in tenant timezone. */
  getBusinessDateString(date: Date = new Date()): string {
    const tz = this.tenantTimezone();
    const d = new Date(date.toLocaleString('en-US', { timeZone: tz }));
    return d.toISOString().split('T')[0];
  }

  /** Check if a date is today in tenant timezone. */
  isToday(date: Date | string | number): boolean {
    const tz = this.tenantTimezone();
    const d = date instanceof Date ? date : new Date(date);
    const today = new Date();
    const todayStr = today.toLocaleString('en-US', { timeZone: tz }).split(',')[0];
    const dateStr = d.toLocaleString('en-US', { timeZone: tz }).split(',')[0];
    return todayStr === dateStr;
  }
}
