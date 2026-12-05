#!/usr/bin/env node
/**
 * Generate crawl assets from the SEO registry SSOT (#504 / #506):
 * - front/public/sitemap.xml (indexable canonicals × en|de|es + xhtml hreflang)
 * - front/public/robots.txt (Allow lines aligned with registry + locale prefixes + guest paths)
 *
 * Sources:
 * - STATIC_MARKETING + feature landings via seo-registry.ts / feature-landings.ts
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
const LOCALES = ['en', 'de', 'es'];
const DEFAULT_LOCALE = 'en';

/** Guest / tenant public prefixes not listed as fixed marketing rows in the registry. */
const GUEST_ALLOW = [
  '/llms.txt',
  '/.well-known/llms.txt',
  '/book/',
  '/public-menu/',
  '/delivery/',
  '/waitlist/',
  '/feedback/',
  '/menu/',
  '/reservation',
];

/** Staff / auth shells - keep out of indexes (mirrors SeoService noindex). */
const STAFF_DISALLOW = [
  '/login',
  '/forgot-password',
  '/reset-password',
  '/paywall',
  '/dashboard',
  '/my-shift',
  '/products',
  '/catalog',
  '/tables',
  '/staff/',
  '/customers',
  '/kitchen',
  '/bar',
  '/settings',
  '/users',
  '/contracts',
  '/inventory',
  '/reports',
  '/working-plan',
  '/reservations',
  '/guest-feedback',
  '/provider/',
  '/courier/',
  '/platform/',
];

function readRegistrySrc() {
  return readFileSync(join(root, 'src/app/seo/seo-registry.ts'), 'utf8');
}

/** Extract top-level `{ ... }` object literals from an array body. */
function extractObjectLiterals(block) {
  const objs = [];
  let depth = 0;
  let start = -1;
  for (let i = 0; i < block.length; i++) {
    const ch = block[i];
    if (ch === '{') {
      if (depth === 0) start = i;
      depth++;
    } else if (ch === '}') {
      depth--;
      if (depth === 0 && start >= 0) {
        objs.push(block.slice(start, i + 1));
        start = -1;
      }
    }
  }
  return objs;
}

function arrayBodyAfterConst(src, constName) {
  const marker = `const ${constName}`;
  const start = src.indexOf(marker);
  if (start < 0) {
    throw new Error(`generate-seo-sitemap: ${constName} not found in seo-registry.ts`);
  }
  // Prefer `= [` so we skip TypeScript generics like `SeoRegistryEntry[]`.
  const eqBracket = src.indexOf('= [', start);
  const bracket = eqBracket >= 0 ? eqBracket + 2 : src.indexOf('[', start);
  if (bracket < 0 || src[bracket] !== '[') {
    throw new Error(`generate-seo-sitemap: ${constName} value array '[' not found`);
  }
  let depth = 0;
  let end = -1;
  for (let i = bracket; i < src.length; i++) {
    if (src[i] === '[') depth++;
    else if (src[i] === ']') {
      depth--;
      if (depth === 0) {
        end = i;
        break;
      }
    }
  }
  if (end < 0) {
    throw new Error(`generate-seo-sitemap: ${constName} array not closed`);
  }
  return src.slice(bracket + 1, end);
}

function parseStaticMarketing(src) {
  const body = arrayBodyAfterConst(src, 'STATIC_MARKETING');
  return extractObjectLiterals(body)
    .map((o) => {
      const id = /id:\s*'([^']+)'/.exec(o)?.[1];
      const path = /path:\s*'([^']+)'/.exec(o)?.[1];
      const indexable = /indexable:\s*(true|false)/.exec(o)?.[1] === 'true';
      const changefreq = /changefreq:\s*'([^']+)'/.exec(o)?.[1] || 'monthly';
      const priorityMatch = /priority:\s*([0-9.]+)/.exec(o);
      const priority = priorityMatch ? priorityMatch[1] : '0.5';
      return { id, path, indexable, changefreq, priority };
    })
    .filter((e) => e.path);
}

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

function localizedPath(locale, rest) {
  if (!rest || rest === '/') return `/${locale}`;
  return `/${locale}${rest}`;
}

function abs(path) {
  return `${ORIGIN}${path}`;
}

/** One <url> block per locale with reciprocal xhtml hreflang + x-default → /en/… */
function locXmlBlocks(rest, changefreq, priority) {
  const blocks = [];
  for (const locale of LOCALES) {
    const path = localizedPath(locale, rest);
    const alternates = [
      ...LOCALES.map(
        (l) =>
          `    <xhtml:link rel="alternate" hreflang="${l}" href="${abs(localizedPath(l, rest))}"/>`,
      ),
      `    <xhtml:link rel="alternate" hreflang="x-default" href="${abs(localizedPath(DEFAULT_LOCALE, rest))}"/>`,
    ];
    blocks.push(`  <url>
    <loc>${abs(path)}</loc>
    <changefreq>${changefreq}</changefreq>
    <priority>${priority}</priority>
${alternates.join('\n')}
  </url>`);
  }
  return blocks;
}

function buildSitemap(staticRows, featurePaths, newsPaths) {
  const urls = [];
  for (const s of staticRows.filter((e) => e.indexable)) {
    urls.push(...locXmlBlocks(s.path, s.changefreq, s.priority));
  }
  for (const path of newsPaths) {
    urls.push(...locXmlBlocks(path, 'monthly', '0.6'));
  }
  for (const path of featurePaths) {
    urls.push(...locXmlBlocks(path, 'monthly', '0.8'));
  }
  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
        xmlns:xhtml="http://www.w3.org/1999/xhtml">
${urls.join('\n')}
</urlset>
`;
}

function buildRobots(staticRows) {
  const allowMarketing = [];
  allowMarketing.push('Allow: /');
  for (const locale of LOCALES) {
    allowMarketing.push(`Allow: /${locale}`);
    allowMarketing.push(`Allow: /${locale}/`);
  }
  for (const e of staticRows) {
    if (e.path === '/') continue;
    allowMarketing.push(`Allow: ${e.path}`);
    for (const locale of LOCALES) {
      allowMarketing.push(`Allow: ${localizedPath(locale, e.path)}`);
    }
  }
  const guest = GUEST_ALLOW.map((p) => `Allow: ${p}`);
  const disallow = STAFF_DISALLOW.map((p) => `Disallow: ${p}`);
  return `# Satisfecho POS public site - ${ORIGIN}
# Marketing Allow lines generated from seo-registry.ts (#504/#506). Do not edit by hand;
# run: npm run generate:sitemap
User-agent: *
${allowMarketing.join('\n')}
${guest.join('\n')}

# Staff / auth portals - prefer not to index app shells
${disallow.join('\n')}

Sitemap: ${ORIGIN}/sitemap.xml
`;
}

const registrySrc = readRegistrySrc();
const staticRows = parseStaticMarketing(registrySrc);
if (staticRows.length < 5) {
  throw new Error(
    `generate-seo-sitemap: expected ≥5 STATIC_MARKETING rows, got ${staticRows.length}`,
  );
}
const indexableStatic = staticRows.filter((e) => e.indexable);
if (!indexableStatic.some((e) => e.path === '/pricing')) {
  throw new Error('generate-seo-sitemap: registry missing indexable /pricing');
}
if (!indexableStatic.some((e) => e.path === '/news')) {
  throw new Error('generate-seo-sitemap: registry missing indexable /news');
}

const featurePaths = featureSlugs().map((slug) => `/features/${slug}`);
const newsPaths = newsSlugs().map((slug) => `/news/${slug}`);

const xml = buildSitemap(staticRows, featurePaths, newsPaths);
const restCount = indexableStatic.length + featurePaths.length + newsPaths.length;
const urlCount = restCount * LOCALES.length;
writeFileSync(join(root, 'public/sitemap.xml'), xml);

const robots = buildRobots(staticRows);
writeFileSync(join(root, 'public/robots.txt'), robots);

console.log(
  `generate-seo-sitemap: wrote ${urlCount} URLs to public/sitemap.xml ` +
    `(${restCount} rest paths × ${LOCALES.length} locales; ${indexableStatic.length} static indexable, ` +
    `${featurePaths.length} features, ${newsPaths.length} news); ` +
    `robots Allow aligned with registry + locale prefixes`,
);
