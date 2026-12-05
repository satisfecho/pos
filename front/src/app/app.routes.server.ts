import { RenderMode, ServerRoute } from '@angular/ssr';
import { FEATURE_LANDINGS } from './features/feature-landings';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { MARKETING_SEO_LOCALES } from './seo/marketing-locale';

/** News slugs from public index (build-time only). */
function newsSlugs(): string[] {
  try {
    const raw = readFileSync(join(process.cwd(), 'public/news/index.json'), 'utf8');
    const items = JSON.parse(raw) as Array<{ slug?: string }>;
    return items.map((n) => n.slug).filter((s): s is string => !!s);
  } catch {
    return [];
  }
}

function localeParams(): Array<{ lang: string }> {
  return MARKETING_SEO_LOCALES.map((lang) => ({ lang }));
}

/**
 * Hybrid rendering (#502/#506): prerender marketing HTML × en|de|es at build time;
 * keep staff/auth/tenant and other operational routes as client-only (nginx serves index.csr.html).
 */
export const serverRoutes: ServerRoute[] = [
  // Locale marketing homes and shells
  {
    path: ':lang',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/features',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/features/:slug',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      const out: Array<{ lang: string; slug: string }> = [];
      for (const lang of MARKETING_SEO_LOCALES) {
        for (const f of FEATURE_LANDINGS) {
          out.push({ lang, slug: f.slug });
        }
      }
      return out;
    },
  },
  {
    path: ':lang/pricing',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/about',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/news',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/news/:slug',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      const out: Array<{ lang: string; slug: string }> = [];
      for (const lang of MARKETING_SEO_LOCALES) {
        for (const slug of newsSlugs()) {
          out.push({ lang, slug });
        }
      }
      return out;
    },
  },
  {
    path: ':lang/register',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/signup',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/orders',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/terms',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/privacy',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  {
    path: ':lang/manual-usuario',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return localeParams();
    },
  },
  // Bare `/` and legacy unprefixed paths redirect in the client / nginx (#506).
  { path: '', renderMode: RenderMode.Client },
  // Everything else (staff, auth, tenant guest flows, wildcards) stays CSR.
  { path: '**', renderMode: RenderMode.Client },
];
