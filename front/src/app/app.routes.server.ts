import { RenderMode, ServerRoute } from '@angular/ssr';
import { FEATURE_LANDINGS } from './features/feature-landings';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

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

/**
 * Hybrid rendering (#502): prerender marketing HTML at build time; keep staff/auth/tenant
 * and other operational routes as client-only (nginx serves index.csr.html).
 */
export const serverRoutes: ServerRoute[] = [
  { path: '', renderMode: RenderMode.Prerender },
  { path: 'features', renderMode: RenderMode.Prerender },
  {
    path: 'features/:slug',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return FEATURE_LANDINGS.map((f) => ({ slug: f.slug }));
    },
  },
  { path: 'pricing', renderMode: RenderMode.Prerender },
  { path: 'about', renderMode: RenderMode.Prerender },
  { path: 'news', renderMode: RenderMode.Prerender },
  {
    path: 'news/:slug',
    renderMode: RenderMode.Prerender,
    async getPrerenderParams() {
      return newsSlugs().map((slug) => ({ slug }));
    },
  },
  { path: 'register', renderMode: RenderMode.Prerender },
  { path: 'signup', renderMode: RenderMode.Prerender },
  { path: 'orders', renderMode: RenderMode.Prerender },
  { path: 'terms', renderMode: RenderMode.Prerender },
  { path: 'privacy', renderMode: RenderMode.Prerender },
  { path: 'manual-usuario', renderMode: RenderMode.Prerender },
  // Everything else (staff, auth, tenant guest flows, wildcards) stays CSR.
  { path: '**', renderMode: RenderMode.Client },
];
