#!/usr/bin/env node
/**
 * Generate front/public/sitemap.xml from the SEO registry sources (#502):
 * - static marketing paths (mirrored from seo-registry.ts)
 * - feature landing slugs from feature-landings.ts
 * - news posts from public/news/index.json
 *
 * Run: node scripts/generate-seo-sitemap.mjs
 * (also wired from package.json prebuild)
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, '..');
const ORIGIN = 'https://satisfecho.de';

/** Keep in sync with STATIC_MARKETING indexable prerender rows in seo-registry.ts */
const STATIC = [
  { path: '/', changefreq: 'weekly', priority: '1.0' },
  { path: '/features', changefreq: 'weekly', priority: '0.9' },
  { path: '/about', changefreq: 'monthly', priority: '0.7' },
  { path: '/pricing', changefreq: 'weekly', priority: '0.9' },
  { path: '/signup', changefreq: 'monthly', priority: '0.8' },
  { path: '/news', changefreq: 'weekly', priority: '0.8' },
  { path: '/register', changefreq: 'monthly', priority: '0.8' },
  { path: '/orders', changefreq: 'monthly', priority: '0.7' },
  { path: '/terms', changefreq: 'yearly', priority: '0.3' },
  { path: '/privacy', changefreq: 'yearly', priority: '0.3' },
  { path: '/manual-usuario', changefreq: 'monthly', priority: '0.5' },
];

function featureSlugs() {
  const src = readFileSync(join(root, 'src/app/features/feature-landings.ts'), 'utf8');
  const slugs = [];
  const re = /item\(\s*'([^']+)'/g;
  let m;
  while ((m = re.exec(src))) {
    slugs.push(m[1]);
  }
  return [...new Set(slugs)];
}

function newsSlugs() {
  const raw = readFileSync(join(root, 'public/news/index.json'), 'utf8');
  const items = JSON.parse(raw);
  if (!Array.isArray(items)) return [];
  return items.map((n) => n.slug).filter(Boolean);
}

function locXml(path, changefreq, priority) {
  const loc = path === '/' ? `${ORIGIN}/` : `${ORIGIN}${path}`;
  return `  <url>
    <loc>${loc}</loc>
    <changefreq>${changefreq}</changefreq>
    <priority>${priority}</priority>
  </url>`;
}

const urls = [];
for (const s of STATIC) {
  urls.push(locXml(s.path, s.changefreq, s.priority));
}
for (const slug of newsSlugs()) {
  urls.push(locXml(`/news/${slug}`, 'monthly', '0.6'));
}
for (const slug of featureSlugs()) {
  urls.push(locXml(`/features/${slug}`, 'monthly', '0.8'));
}

const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.join('\n')}
</urlset>
`;

const out = join(root, 'public/sitemap.xml');
writeFileSync(out, xml);
console.log(`generate-seo-sitemap: wrote ${urls.length} URLs to public/sitemap.xml`);
