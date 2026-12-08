import { Injectable, inject, signal } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';
import { MoneyFormatService } from './format.service';
import { DateFormatService } from './format.service';

/** India product supported languages. */
export const SUPPORTED_LANGUAGES = [
  { code: 'en', label: 'English', locale: 'en-IN' },
  { code: 'hi', label: 'हिन्दी', locale: 'hi-IN' },
  { code: 'mr', label: 'मराठी', locale: 'mr-IN' },
] as const;

export type LanguageCode = typeof SUPPORTED_LANGUAGES[number]['code'];

const LANG_STORAGE_KEY = 'pos_language';
const DEFAULT_LANGUAGE: LanguageCode = 'en';

// No RTL languages in India product (Urdu/Arabic removed)
const RTL_LANGUAGES: readonly LanguageCode[] = [];

@Injectable({
  providedIn: 'root'
})
export class LanguageService {
  private translate = inject(TranslateService);
  private moneyFormat = inject(MoneyFormatService);
  private dateFormat = inject(DateFormatService);

  currentLanguage = signal<LanguageCode>(DEFAULT_LANGUAGE);
  currentLocale = signal<string>('en-IN');

  constructor() {
    this.initializeLanguage();
  }

  private initializeLanguage(): void {
    // Set available languages
    const langCodes = SUPPORTED_LANGUAGES.map(l => l.code);
    this.translate.addLangs(langCodes);
    this.translate.setDefaultLang(DEFAULT_LANGUAGE);

    // Priority: stored user preference > browser language > default
    const stored = this.getStoredLanguage();
    const browserLang = this.getBrowserLanguage();
    const initialLang = stored || browserLang || DEFAULT_LANGUAGE;

    // Apply language WITHOUT storing (only store on explicit user change)
    this.applyLanguage(initialLang);
  }

  /**
   * Public method: Set language AND persist to localStorage.
   * Use this when user explicitly chooses a language.
   */
  setLanguage(lang: LanguageCode | string): void {
    this.applyLanguage(lang);
    // Persist user's explicit choice
    this.storeLanguage(this.currentLanguage());
  }

  /**
   * Apply language from a crawlable marketing URL (`/en/…`) without persisting.
   * URL wins over localStorage while the user stays on locale-prefixed marketing pages (#506).
   */
  applyMarketingLocale(lang: LanguageCode | string): void {
    this.applyLanguage(lang);
  }

  /** Browser language tags for marketing locale preference (en|hi|mr). */
  browserLanguages(): string[] {
    if (typeof navigator === 'undefined') return [];
    const nav = navigator as Navigator & { userLanguage?: string };
    if (Array.isArray(nav.languages) && nav.languages.length) {
      return [...nav.languages];
    }
    const single = nav.language || nav.userLanguage;
    return single ? [single] : [];
  }

  /**
   * Private method: Apply language without persisting.
   * Used for initial auto-detection from browser.
   */
  private applyLanguage(lang: LanguageCode | string): void {
    const normalizedLang = this.normalizeLanguageCode(lang);
    const langConfig = SUPPORTED_LANGUAGES.find(l => l.code === normalizedLang);

    if (!langConfig) {
      console.warn(`Unsupported language: ${lang}, falling back to ${DEFAULT_LANGUAGE}`);
      this.applyLanguage(DEFAULT_LANGUAGE);
      return;
    }

    this.translate.use(normalizedLang);
    this.currentLanguage.set(normalizedLang);
    this.currentLocale.set(langConfig.locale);

    // Sync format services
    this.moneyFormat.setLocale(normalizedLang);
    this.dateFormat.setLocale(normalizedLang);

    // Update document lang and dir attributes for accessibility and layout direction
    if (typeof document !== 'undefined') {
      document.documentElement.lang = normalizedLang;
      document.documentElement.dir = RTL_LANGUAGES.includes(normalizedLang) ? 'rtl' : 'ltr';
    }
  }

  /** True when the current language is written right-to-left. */
  isRtl(): boolean {
    return RTL_LANGUAGES.includes(this.currentLanguage());
  }

  getLanguage(): LanguageCode {
    return this.currentLanguage();
  }

  getLocale(): string {
    return this.currentLocale();
  }

  getSupportedLanguages() {
    return SUPPORTED_LANGUAGES;
  }

  /**
   * Normalize language codes from various formats:
   * - zh, zh-Hans, zh_CN -> zh-CN (not supported, falls back to en)
   * - es-MX, es_ES -> es (not supported, falls back to en)
   * - hi, hi-IN -> hi
   * - mr, mr-IN -> mr
   * - etc.
   */
  normalizeLanguageCode(lang: string): LanguageCode {
    if (!lang) return DEFAULT_LANGUAGE;

    const lowerLang = lang.toLowerCase().replace('_', '-');

    // Direct match
    const directMatch = SUPPORTED_LANGUAGES.find(
      l => l.code.toLowerCase() === lowerLang
    );
    if (directMatch) return directMatch.code;

    // Base language match (e.g., hi-IN -> hi)
    const baseLang = lowerLang.split('-')[0];
    const baseMatch = SUPPORTED_LANGUAGES.find(
      l => l.code.toLowerCase() === baseLang || l.code.toLowerCase().startsWith(baseLang + '-')
    );
    if (baseMatch) return baseMatch.code;

    return DEFAULT_LANGUAGE;
  }

  private getBrowserLanguage(): LanguageCode | null {
    if (typeof navigator === 'undefined') return null;

    const browserLang = navigator.language || (navigator as any).userLanguage;
    if (!browserLang) return null;

    const normalized = this.normalizeLanguageCode(browserLang);
    return SUPPORTED_LANGUAGES.some(l => l.code === normalized) ? normalized : null;
  }

  private getStoredLanguage(): LanguageCode | null {
    if (typeof localStorage === 'undefined') return null;

    const stored = localStorage.getItem(LANG_STORAGE_KEY);
    if (!stored) return null;

    const normalized = this.normalizeLanguageCode(stored);
    return SUPPORTED_LANGUAGES.some(l => l.code === normalized) ? normalized : null;
  }

  private storeLanguage(lang: LanguageCode): void {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(LANG_STORAGE_KEY, lang);
    }
  }

  /** @deprecated Use MoneyFormatService.formatPaise instead. */
  formatNumber(value: number, options?: Intl.NumberFormatOptions): string {
    return new Intl.NumberFormat(this.currentLocale(), options).format(value);
  }

  /** @deprecated Use MoneyFormatService.formatPaiseWithCurrency instead. */
  formatCurrency(value: number, currencyCode: string): string {
    return new Intl.NumberFormat(this.currentLocale(), {
      style: 'currency',
      currency: currencyCode,
      currencyDisplay: 'symbol'
    }).format(value);
  }

  /** @deprecated Use DateFormatService.formatDate instead. */
  formatDate(date: Date | string, options?: Intl.DateTimeFormatOptions): string {
    const dateObj = typeof date === 'string' ? new Date(date) : date;
    return new Intl.DateTimeFormat(this.currentLocale(), options).format(dateObj);
  }

  /**
   * Get Accept-Language header value for API requests
   */
  getAcceptLanguageHeader(): string {
    const current = this.currentLanguage();
    // Include current language with highest priority, then English as fallback
    if (current === 'en') {
      return 'en;q=1.0';
    }
    return `${current};q=1.0, en;q=0.5`;
  }
}
