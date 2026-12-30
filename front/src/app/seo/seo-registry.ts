/**
 * Single source of truth for public marketing SEO (#502 / #504 / #514).
 * Drives SeoService meta, generated sitemap/robots (`npm run generate:sitemap`),
 * and Angular prerender route expectations.
 * Do not leak tenant/guest PII into entries.
 */
import { FEATURE_LANDINGS } from '../features/feature-landings';
import {
  MARKETING_DEFAULT_LOCALE,
  splitMarketingLocalePath,
  type MarketingSeoLocale,
} from './marketing-locale';

export type SeoRenderMode = 'prerender' | 'client';

/** Per-locale title / description / H1 for indexable marketing pages (#514). */
export interface SeoLocalizedCopy {
  title: string;
  description: string;
  h1: string;
}

export interface SeoRegistryEntry {
  /** Stable id for tests / docs. */
  id: string;
  /** Path without origin, e.g. `/features/qr-menu`. Home is `/`. */
  path: string;
  /** English (default) copy - also used when a locale override is missing. */
  title: string;
  description: string;
  /** Visible H1 expectation for smoke tests. */
  h1: string;
  /**
   * de/es (and optional en) overrides for meta + H1 expectations.
   * Missing locale falls back to the English top-level fields.
   */
  localized?: Partial<Record<MarketingSeoLocale, SeoLocalizedCopy>>;
  indexable: boolean;
  renderMode: SeoRenderMode;
  changefreq?: 'always' | 'hourly' | 'daily' | 'weekly' | 'monthly' | 'yearly' | 'never';
  priority?: number;
}

const BRAND = 'Satisfecho';
const DEFAULT_DESCRIPTION =
  'Satisfecho POS: open-source restaurant POS with QR menus, table ordering, reservations, payments, kitchen display, shifts, inventory, and reports. Self-host under AGPLv3 or use hosted Satisfecho.';

const DEFAULT_DESCRIPTION_DE =
  'Satisfecho POS: Open-Source-Restaurant-POS mit QR-Speisekarten, Tischbestellung, Reservierung, Zahlung, Küchen-Display, Schichten, Inventar und Berichten. Self-Host unter AGPLv3 oder Hosted Satisfecho.';

const DEFAULT_DESCRIPTION_ES =
  'Satisfecho POS: TPV de código abierto para restaurantes con cartas QR, pedidos en mesa, reservas, pagos, pantalla de cocina, turnos, inventario e informes. Autohospeda bajo AGPLv3 o usa Satisfecho alojado.';

/** Fixed marketing shells (not feature detail / news detail). */
const STATIC_MARKETING: SeoRegistryEntry[] = [
  {
    id: 'home',
    path: '/',
    title: `${BRAND} POS — Open-source restaurant point of sale`,
    description: DEFAULT_DESCRIPTION,
    h1: 'Open-source POS system for restaurants',
    localized: {
      de: {
        title: `${BRAND} POS — Open-Source-Kassensystem für die Gastronomie`,
        description: DEFAULT_DESCRIPTION_DE,
        h1: 'Open-Source-Kassensystem für die Gastronomie',
      },
      es: {
        title: `${BRAND} POS — TPV de código abierto para restaurantes`,
        description: DEFAULT_DESCRIPTION_ES,
        h1: 'TPV de código abierto para restaurantes',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'weekly',
    priority: 1.0,
  },
  {
    id: 'features',
    path: '/features',
    title: `Restaurant POS features — ${BRAND}`,
    description: 'Satisfecho POS features: QR menus and table ordering, kitchen display, reservations, payments, inventory, and more. Open-source restaurant POS you can self-host or run hosted.',
    h1: 'Restaurant POS features',
    localized: {
      de: {
        title: `Restaurant-POS-Funktionen — ${BRAND}`,
        description: 'Satisfecho POS Funktionen: QR-Speisekarten und Tischbestellung, Küchen-Display, Reservierungen, Zahlung, Inventar und mehr. Open-Source-Restaurant-POS zum Self-Hosten oder Hosted.',
        h1: 'Restaurant-POS-Funktionen',
      },
      es: {
        title: `Funciones del TPV para restaurantes — ${BRAND}`,
        description: 'Funciones de Satisfecho POS: cartas QR y pedidos en mesa, pantalla de cocina, reservas, pagos, inventario y más. TPV de código abierto para restaurantes, autohospedado o alojado.',
        h1: 'Funciones del TPV para restaurantes',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'weekly',
    priority: 0.9,
  },
  {
    id: 'about',
    path: '/about',
    title: `About Satisfecho POS — ${BRAND}`,
    description: 'Satisfecho POS is an open-source restaurant point of sale operated by Amvara Consulting S.L. Learn who we are and how the product helps restaurants.',
    h1: 'About Satisfecho',
    localized: {
      de: {
        title: `Über Satisfecho POS — ${BRAND}`,
        description: 'Satisfecho POS ist ein Open-Source-Kassensystem für Restaurants, betrieben von Amvara Consulting S.L. Erfahren Sie, wer wir sind und wie das Produkt Restaurants hilft.',
        h1: 'Über Satisfecho',
      },
      es: {
        title: `Sobre Satisfecho POS — ${BRAND}`,
        description: 'Satisfecho POS es un TPV de código abierto para restaurantes operado por Amvara Consulting S.L. Conoce quiénes somos y cómo el producto ayuda a los restaurantes.',
        h1: 'Sobre Satisfecho',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'monthly',
    priority: 0.7,
  },
  {
    id: 'pricing',
    path: '/pricing',
    title: `Pricing — ${BRAND} POS`,
    description: 'Satisfecho POS pricing: free QR-menu starting options, hosted SaaS plans, and self-host under AGPLv3 with no Satisfecho license fee.',
    h1: 'Try free, then one flat monthly plan',
    localized: {
      de: {
        title: `Preise — ${BRAND} POS`,
        description: 'Satisfecho POS Preise: kostenloses QR-Menü zum Einstieg, Hosted-SaaS-Pläne und Self-Hosting unter AGPLv3 ohne Satisfecho-Lizenzgebühr.',
        h1: 'Kostenlos testen, dann ein flacher Monatspreis',
      },
      es: {
        title: `Precios — ${BRAND} POS`,
        description: 'Precios de Satisfecho POS: menú QR gratis para empezar, planes SaaS alojados y autohospedaje bajo AGPLv3 sin cuota de licencia de Satisfecho.',
        h1: 'Prueba gratis, luego un plan mensual fijo',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'weekly',
    priority: 0.9,
  },
  {
    id: 'news',
    path: '/news',
    title: `News — ${BRAND} POS`,
    description: 'Product news from Satisfecho POS: weekly changelog digests and shipping milestones for the open-source restaurant platform. Newest posts first — no login required.',
    h1: 'News',
    localized: {
      de: {
        title: `News — ${BRAND} POS`,
        description: 'Produkt-News von Satisfecho POS: wöchentliche Changelog-Digests und Meilensteine der Open-Source-Restaurantplattform. Neueste zuerst — ohne Login.',
        h1: 'News',
      },
      es: {
        title: `Noticias — ${BRAND} POS`,
        description: 'Novedades de Satisfecho POS: resúmenes del changelog y hitos de la plataforma open source para restaurantes. Lo más nuevo primero — sin iniciar sesión.',
        h1: 'Noticias',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'weekly',
    priority: 0.8,
  },
  {
    id: 'blog',
    path: '/blog',
    title: `News — ${BRAND} POS`,
    description: 'Product news from Satisfecho POS: weekly changelog digests and shipping milestones for the open-source restaurant platform. Newest posts first — no login required.',
    h1: 'News',
    localized: {
      de: {
        title: `News — ${BRAND} POS`,
        description: 'Produkt-News von Satisfecho POS: wöchentliche Changelog-Digests und Meilensteine der Open-Source-Restaurantplattform. Neueste zuerst — ohne Login.',
        h1: 'News',
      },
      es: {
        title: `Noticias — ${BRAND} POS`,
        description: 'Novedades de Satisfecho POS: resúmenes del changelog y hitos de la plataforma open source para restaurantes. Lo más nuevo primero — sin iniciar sesión.',
        h1: 'Noticias',
      },
    },
    /** Alias of /news - keep out of sitemap to avoid duplicate URLs. */
    indexable: false,
    renderMode: 'client',
  },
  {
    id: 'register',
    path: '/register',
    title: `Create your restaurant — ${BRAND} POS`,
    description: `Sign up for ${BRAND} POS and launch QR menus, ordering, and reservations for your restaurant.`,
    h1: 'Set up your restaurant',
    localized: {
      de: {
        title: `Restaurant anlegen — ${BRAND} POS`,
        description: `Registrieren Sie sich bei ${BRAND} POS und starten Sie QR-Speisekarten, Bestellung und Reservierungen für Ihr Restaurant.`,
        h1: 'Restaurant einrichten',
      },
      es: {
        title: `Crea tu restaurante — ${BRAND} POS`,
        description: `Regístrate en ${BRAND} POS y lanza cartas QR, pedidos y reservas para tu restaurante.`,
        h1: 'Configura tu restaurante',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'monthly',
    priority: 0.8,
  },
  {
    id: 'signup',
    path: '/signup',
    title: `Create your restaurant — ${BRAND} POS`,
    description: `Sign up for ${BRAND} POS and launch QR menus, ordering, and reservations for your restaurant.`,
    h1: 'Set up your restaurant',
    localized: {
      de: {
        title: `Restaurant anlegen — ${BRAND} POS`,
        description: `Registrieren Sie sich bei ${BRAND} POS und starten Sie QR-Speisekarten, Bestellung und Reservierungen für Ihr Restaurant.`,
        h1: 'Restaurant einrichten',
      },
      es: {
        title: `Crea tu restaurante — ${BRAND} POS`,
        description: `Regístrate en ${BRAND} POS y lanza cartas QR, pedidos y reservas para tu restaurante.`,
        h1: 'Configura tu restaurante',
      },
    },
    /** Alias of /register - nginx + Angular redirect; keep out of sitemap (#515). */
    indexable: false,
    renderMode: 'client',
  },
  {
    id: 'orders',
    path: '/orders',
    title: `Order online — ${BRAND}`,
    description: `Find restaurants on ${BRAND} and place take-away or home orders online.`,
    h1: 'Take away & Home ordering',
    localized: {
      de: {
        title: `Online bestellen — ${BRAND}`,
        description: `Finden Sie Restaurants auf ${BRAND} und bestellen Sie zur Abholung oder Lieferung online.`,
        h1: 'Mitnahme & Lieferservice',
      },
      es: {
        title: `Pedir online — ${BRAND}`,
        description: `Encuentra restaurantes en ${BRAND} y pide para llevar o a domicilio online.`,
        h1: 'Para llevar y pedido a domicilio',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'monthly',
    priority: 0.7,
  },
  {
    id: 'terms',
    path: '/terms',
    title: `Terms of service — ${BRAND}`,
    description: `Terms of service for the ${BRAND} restaurant POS platform.`,
    h1: 'Terms of service',
    localized: {
      de: {
        title: `Nutzungsbedingungen — ${BRAND}`,
        description: `Nutzungsbedingungen der ${BRAND} Restaurant-POS-Plattform.`,
        h1: 'Nutzungsbedingungen',
      },
      es: {
        title: `Términos del servicio — ${BRAND}`,
        description: `Términos del servicio de la plataforma TPV para restaurantes ${BRAND}.`,
        h1: 'Términos del servicio',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'yearly',
    priority: 0.3,
  },
  {
    id: 'privacy',
    path: '/privacy',
    title: `Privacy policy — ${BRAND}`,
    description: `Privacy policy for the ${BRAND} restaurant POS platform.`,
    h1: 'Privacy policy',
    localized: {
      de: {
        title: `Datenschutzerklärung — ${BRAND}`,
        description: `Datenschutzerklärung der ${BRAND} Restaurant-POS-Plattform.`,
        h1: 'Datenschutzerklärung',
      },
      es: {
        title: `Política de privacidad — ${BRAND}`,
        description: `Política de privacidad de la plataforma TPV para restaurantes ${BRAND}.`,
        h1: 'Política de privacidad',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'yearly',
    priority: 0.3,
  },
  {
    id: 'manual-usuario',
    path: '/manual-usuario',
    title: `User manual — ${BRAND} POS`,
    description: `User manual for ${BRAND} POS staff and owners.`,
    h1: 'How to use Satisfecho POS from start to finish',
    localized: {
      de: {
        title: `Benutzerhandbuch — ${BRAND} POS`,
        description: `Benutzerhandbuch für ${BRAND} POS Team und Inhaber.`,
        h1: 'Satisfecho POS von Anfang bis Ende nutzen',
      },
      es: {
        title: `Manual de usuario — ${BRAND} POS`,
        description: `Manual de usuario para el equipo y propietarios de ${BRAND} POS.`,
        h1: 'Cómo usar Satisfecho POS de principio a fin',
      },
    },
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'monthly',
    priority: 0.5,
  },
];

const FEATURE_ENTRIES: SeoRegistryEntry[] = FEATURE_LANDINGS.map((f) => ({
  id: `feature-${f.slug}`,
  path: `/features/${f.slug}`,
  title: f.seoTitle,
  description: f.seoDescription,
  h1: f.seoTitle.split('—')[0]?.trim() || f.seoTitle,
  // Locale meta for feature details is applied at runtime via i18n (#514).
  indexable: true,
  renderMode: 'prerender' as const,
  changefreq: 'monthly' as const,
  priority: 0.8,
}));

/**
 * News detail rows are merged at sitemap / prerender time from `public/news/index.json`
 * so editorial posts stay file-driven. Shell `/news` is in STATIC_MARKETING.
 */
export interface NewsIndexItem {
  slug: string;
  title: string;
  seoDescription?: string;
  summary?: string;
}

export function newsEntriesFromIndex(items: NewsIndexItem[]): SeoRegistryEntry[] {
  return items.map((n) => ({
    id: `news-${n.slug}`,
    path: `/news/${n.slug}`,
    title: `${n.title} — ${BRAND}`,
    description: n.seoDescription || n.summary || n.title,
    h1: n.title,
    indexable: true,
    renderMode: 'prerender' as const,
    changefreq: 'monthly' as const,
    priority: 0.6,
  }));
}

/** Resolve title / description / H1 for a registry entry and marketing locale (#514). */
export function resolveSeoCopy(
  entry: SeoRegistryEntry,
  locale: MarketingSeoLocale | null | undefined,
): SeoLocalizedCopy {
  const lang = locale && entry.localized?.[locale] ? locale : MARKETING_DEFAULT_LOCALE;
  const fromLocale = entry.localized?.[lang];
  if (fromLocale) return fromLocale;
  return { title: entry.title, description: entry.description, h1: entry.h1 };
}

/** Core registry without dynamic news posts (always available to the Angular app). */
export const SEO_REGISTRY_CORE: SeoRegistryEntry[] = [...STATIC_MARKETING, ...FEATURE_ENTRIES];

export function getSeoEntryByPath(path: string): SeoRegistryEntry | undefined {
  const normalized = normalizeSeoPath(path);
  const direct = SEO_REGISTRY_CORE.find((e) => e.path === normalized);
  if (direct) return direct;
  // Locale-prefixed marketing URLs share the unprefixed registry entry (#506).
  const { rest, locale } = splitMarketingLocalePath(normalized);
  if (locale) {
    return SEO_REGISTRY_CORE.find((e) => e.path === rest);
  }
  return undefined;
}

export function indexableSeoPaths(extra: SeoRegistryEntry[] = []): string[] {
  return [...SEO_REGISTRY_CORE, ...extra].filter((e) => e.indexable).map((e) => e.path);
}

export function prerenderPathSpecs(): {
  staticPaths: string[];
  featureSlugs: string[];
} {
  const staticPaths = STATIC_MARKETING.filter((e) => e.renderMode === 'prerender').map((e) =>
    e.path === '/' ? '' : e.path.replace(/^\//, ''),
  );
  return {
    staticPaths,
    featureSlugs: FEATURE_LANDINGS.map((f) => f.slug),
  };
}

export function normalizeSeoPath(rawUrl: string): string {
  const withoutQuery = rawUrl.split('?')[0].split('#')[0];
  if (!withoutQuery || withoutQuery === '/') {
    return '/';
  }
  return withoutQuery.endsWith('/') && withoutQuery.length > 1
    ? withoutQuery.slice(0, -1)
    : withoutQuery;
}

export const SEO_CANONICAL_ORIGIN = 'https://satisfecho.de';
export const SEO_DEFAULT_DESCRIPTION = DEFAULT_DESCRIPTION;
export const SEO_BRAND = BRAND;

/** Open Graph locale tags for marketing SEO locales. */
export const SEO_OG_LOCALE: Record<MarketingSeoLocale, string> = {
  en: 'en_US',
  de: 'de_DE',
  es: 'es_ES',
};
