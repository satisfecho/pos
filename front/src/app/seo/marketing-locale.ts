/**
 * Crawlable marketing locales (#506).
 * Human decision on issue #506: `/en/` default for crawlers; browser locale for humans.
 */

/** Locales with crawlable URL prefixes and reciprocal hreflang. */
export const MARKETING_SEO_LOCALES = ['en', 'de', 'es'] as const;
export type MarketingSeoLocale = (typeof MARKETING_SEO_LOCALES)[number];

/** x-default and crawler fallback. */
export const MARKETING_DEFAULT_LOCALE: MarketingSeoLocale = 'en';

/** Unprefixed marketing paths that redirect into `/{lang}/…` (#506 migration). */
export const LEGACY_MARKETING_PATHS = [
  '',
  'features',
  'pricing',
  'about',
  'news',
  'blog',
  'register',
  'signup',
  'orders',
  'terms',
  'privacy',
  'manual-usuario',
] as const;

export function isMarketingSeoLocale(value: string | null | undefined): value is MarketingSeoLocale {
  return !!value && (MARKETING_SEO_LOCALES as readonly string[]).includes(value);
}

/**
 * Strip a leading marketing locale from a normalized path.
 * `/en/features` → `{ locale: 'en', rest: '/features' }`
 * `/features` → `{ locale: null, rest: '/features' }`
 */
export function splitMarketingLocalePath(path: string): {
  locale: MarketingSeoLocale | null;
  rest: string;
} {
  const normalized = normalizeMarketingPath(path);
  if (normalized === '/') {
    return { locale: null, rest: '/' };
  }
  const parts = normalized.split('/').filter(Boolean);
  const first = parts[0]?.toLowerCase() ?? '';
  if (isMarketingSeoLocale(first)) {
    const restParts = parts.slice(1);
    return {
      locale: first,
      rest: restParts.length ? `/${restParts.join('/')}` : '/',
    };
  }
  return { locale: null, rest: normalized };
}

export function normalizeMarketingPath(rawUrl: string): string {
  const withoutQuery = rawUrl.split('?')[0].split('#')[0];
  if (!withoutQuery || withoutQuery === '/') return '/';
  return withoutQuery.endsWith('/') && withoutQuery.length > 1
    ? withoutQuery.slice(0, -1)
    : withoutQuery;
}

/** Build `/{lang}` or `/{lang}/features` from a rest path (`/` or `/features`). */
export function localizedMarketingPath(locale: MarketingSeoLocale, restPath: string): string {
  const rest = normalizeMarketingPath(restPath);
  if (rest === '/') return `/${locale}`;
  return `/${locale}${rest}`;
}

/**
 * Prefer browser languages that map to en|de|es; else default `en`.
 * Crawlers typically send Accept-Language: en → land on `/en/`.
 */
export function preferredMarketingLocale(
  languages: readonly string[] | null | undefined,
): MarketingSeoLocale {
  if (!languages?.length) return MARKETING_DEFAULT_LOCALE;
  for (const raw of languages) {
    const lower = (raw || '').toLowerCase().replace('_', '-');
    if (!lower) continue;
    if (isMarketingSeoLocale(lower)) return lower;
    const base = lower.split('-')[0] ?? '';
    if (isMarketingSeoLocale(base)) return base;
  }
  return MARKETING_DEFAULT_LOCALE;
}

/** Absolute or path-only sibling URL for hreflang reciprocity. */
export function hreflangAlternates(
  restPath: string,
  origin = '',
): { hreflang: string; href: string }[] {
  const rest = normalizeMarketingPath(restPath);
  const abs = (locale: MarketingSeoLocale) => {
    const path = localizedMarketingPath(locale, rest);
    return origin ? `${origin.replace(/\/$/, '')}${path}` : path;
  };
  return [
    ...MARKETING_SEO_LOCALES.map((locale) => ({
      hreflang: locale,
      href: abs(locale),
    })),
    { hreflang: 'x-default', href: abs(MARKETING_DEFAULT_LOCALE) },
  ];
}
