/**
 * Single source of truth for public marketing SEO (#502 / #504).
 * Drives SeoService meta, generated sitemap/robots (`npm run generate:sitemap`),
 * and Angular prerender route expectations.
 * Do not leak tenant/guest PII into entries.
 */
import { FEATURE_LANDINGS } from '../features/feature-landings';
import { splitMarketingLocalePath } from './marketing-locale';

export type SeoRenderMode = 'prerender' | 'client';

export interface SeoRegistryEntry {
  /** Stable id for tests / docs. */
  id: string;
  /** Path without origin, e.g. `/features/qr-menu`. Home is `/`. */
  path: string;
  title: string;
  description: string;
  /** Visible H1 expectation for smoke tests (English crawler copy when fixed). */
  h1: string;
  indexable: boolean;
  renderMode: SeoRenderMode;
  changefreq?: 'always' | 'hourly' | 'daily' | 'weekly' | 'monthly' | 'yearly' | 'never';
  priority?: number;
}

const BRAND = 'Satisfecho';
const DEFAULT_DESCRIPTION =
  'Satisfecho POS: open-source restaurant point of sale — QR menus, ordering, reservations, payments, kitchen & bar displays, shifts, inventory, and reports. Self-host or try the demo.';

/** Fixed marketing shells (not feature detail / news detail). */
const STATIC_MARKETING: SeoRegistryEntry[] = [
  {
    id: 'home',
    path: '/',
    title: `${BRAND} POS — Open-source restaurant point of sale`,
    description: DEFAULT_DESCRIPTION,
    h1: 'Reduce your application costs',
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'weekly',
    priority: 1.0,
  },
  {
    id: 'features',
    path: '/features',
    title: `Restaurant POS features — ${BRAND}`,
    description:
      'Satisfecho POS features: QR menus, online payments, kitchen displays, shift planning, inventory, reservations, and more — one open-source platform for guests, staff, and owners.',
    h1: 'Everything Satisfecho offers',
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'weekly',
    priority: 0.9,
  },
  {
    id: 'about',
    path: '/about',
    title: `About Satisfecho POS — ${BRAND}`,
    description:
      'Satisfecho POS is an open-source restaurant point of sale operated by Amvara Consulting S.L. Learn who we are and how the product helps restaurants.',
    h1: 'About Satisfecho',
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'monthly',
    priority: 0.7,
  },
  {
    id: 'pricing',
    path: '/pricing',
    title: `Pricing — ${BRAND} POS`,
    description:
      'Satisfecho POS pricing: free QR-menu starting options, hosted SaaS plans, and self-host under AGPLv3 with no Satisfecho license fee.',
    h1: 'Try free, then one flat monthly plan',
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'weekly',
    priority: 0.9,
  },
  {
    id: 'news',
    path: '/news',
    title: `News — ${BRAND} POS`,
    description:
      'Product news from Satisfecho POS: weekly changelog digests and shipping milestones for the open-source restaurant platform. Newest posts first — no login required.',
    h1: 'News',
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'weekly',
    priority: 0.8,
  },
  {
    id: 'blog',
    path: '/blog',
    title: `News — ${BRAND} POS`,
    description:
      'Product news from Satisfecho POS: weekly changelog digests and shipping milestones for the open-source restaurant platform. Newest posts first — no login required.',
    h1: 'News',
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
    indexable: true,
    renderMode: 'prerender',
    changefreq: 'monthly',
    priority: 0.8,
  },
  {
    id: 'orders',
    path: '/orders',
    title: `Order online — ${BRAND}`,
    description: `Find restaurants on ${BRAND} and place take-away or home orders online.`,
    h1: 'Take away & Home ordering',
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
