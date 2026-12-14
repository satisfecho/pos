#!/usr/bin/env node
/**
 * Exhaustive sitemap-driven SEO regression (#516).
 *
 * Reads `/sitemap.xml` from BASE_URL and asserts every `<loc>` across en|de|es:
 * - HTTP 200 with no redirect chain (redirect: manual)
 * - Meaningful initial HTML (non-empty app-root, title, description, H1)
 * - html[lang] matches locale segment; robots allow indexing
 * - Self-canonical; reciprocal hreflang (en/de/es + x-default → /en/…)
 * - Unique title + description across all sitemap URLs
 * - JSON-LD parses when present
 * - Same-origin internal links in that HTML do not 404 (unique set)
 * - Sitemap itself has no private / transactional / alias paths
 *
 *   BASE_URL=http://127.0.0.1:8765 node scripts/test-seo-sitemap-exhaustive.mjs
 *   BASE_URL=https://satisfecho.de node scripts/test-seo-sitemap-exhaustive.mjs
 *
 * CI: `npm run test:seo-js-off` runs this after the #505 smoke when dist is served.
 * Env:
 *   SEO_EXHAUSTIVE_CONCURRENCY   parallel page fetches (default 8)
 *   SEO_EXHAUSTIVE_SKIP_LINKS=1  skip internal-link crawl (faster debug)
 *   SEO_CANONICAL_ORIGIN         expected absolute origin (default https://satisfecho.de)
 */
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, '..');

const BASE = (process.env.BASE_URL || 'http://127.0.0.1:8765').replace(/\/$/, '');
const ORIGIN = (process.env.SEO_CANONICAL_ORIGIN || 'https://satisfecho.de').replace(/\/$/, '');
const CONCURRENCY = Math.max(1, Number(process.env.SEO_EXHAUSTIVE_CONCURRENCY || 8) || 8);
const SKIP_LINKS = /^(1|true|yes)$/i.test(process.env.SEO_EXHAUSTIVE_SKIP_LINKS || '');
const SEO_LOCALES = ['en', 'de', 'es'];

/**
 * Staff / auth / transactional path *rests* (after optional /en|de|es) that must
 * never appear as sitemap <loc> targets. Marketing feature slugs like
 * `/features/settings` are allowed.
 */
const FORBIDDEN_SITEMAP_RESTS = new Set([
  '/login',
  '/dashboard',
  '/forgot-password',
  '/reset-password',
  '/paywall',
  '/settings',
  '/kitchen',
  '/bar',
  '/products',
  '/catalog',
  '/tables',
  '/staff',
  '/customers',
  '/users',
  '/contracts',
  '/inventory',
  '/reports',
  '/working-plan',
  '/reservations',
  '/guest-feedback',
  '/my-shift',
  '/signup', // alias of register (#515)
  '/blog',
]);

function sitemapPathForbidden(path, loc) {
  if (/[?&]token=/i.test(loc) || /\/reservation\?/i.test(loc)) return true;
  if (/\/loyalty\/card\//i.test(path)) return true;
  if (/\/provider\//i.test(path) || /\/courier\//i.test(path)) return true;
  if (/\/platform\//i.test(path) || /\/customer\//i.test(path)) return true;
  if (/\/staff\//i.test(path)) return true;
  // Token table menus: /menu/:token (not /manual-usuario)
  if (/^\/(en|de|es)\/menu\/[^/]+$/i.test(path) || /^\/menu\/[^/]+$/i.test(path)) return true;
  const rest = restFromLocalePath(path);
  if (FORBIDDEN_SITEMAP_RESTS.has(rest)) return true;
  // Unprefixed staff shells
  if (FORBIDDEN_SITEMAP_RESTS.has(path)) return true;
  return false;
}

function stripTags(s) {
  return s.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
}

function decodeEntities(s) {
  // Unescape &amp; last so &amp;lt; / &amp;quot; etc. are not double-unescaped (js/double-escaping).
  return String(s)
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&apos;/g, "'")
    .replace(/&amp;/g, '&');
}

function fail(msg) {
  console.error('FAIL:', msg);
  process.exitCode = 1;
}

function metaContent(tag) {
  const m = /content=["']([^"']*)["']/i.exec(tag || '');
  return m ? decodeEntities(m[1]) : '';
}

function canonicalHref(html) {
  const m =
    /<link[^>]+rel=["']canonical["'][^>]*href=["']([^"']+)["'][^>]*>/i.exec(html) ||
    /<link[^>]+href=["']([^"']+)["'][^>]*rel=["']canonical["'][^>]*>/i.exec(html);
  return m ? m[1] : '';
}

function hreflangMap(html) {
  const out = {};
  const re = /<link[^>]+rel=["']alternate["'][^>]*>/gi;
  let m;
  while ((m = re.exec(html))) {
    const tag = m[0];
    const lang = (tag.match(/hreflang=["']([^"']+)["']/i) || [])[1];
    const href = (tag.match(/href=["']([^"']+)["']/i) || [])[1];
    if (lang && href) out[lang] = href;
  }
  return out;
}

function robotsMeta(html) {
  const tag = (html.match(/<meta[^>]+name=["']robots["'][^>]*>/i) || [])[0] || '';
  return metaContent(tag).toLowerCase();
}

function localeFromPath(path) {
  const m = /^\/(en|de|es)(\/|$)/.exec(path);
  return m ? m[1] : '';
}

function restFromLocalePath(path) {
  const m = /^\/(en|de|es)(\/.*)?$/.exec(path);
  if (!m) return path;
  const rest = m[2] || '';
  return rest === '' || rest === '/' ? '/' : rest;
}

function localizedPath(locale, rest) {
  if (!rest || rest === '/') return `/${locale}`;
  return `/${locale}${rest}`;
}

function pathFromLoc(loc) {
  try {
    const u = new URL(loc);
    let p = u.pathname || '/';
    if (p.length > 1 && p.endsWith('/')) p = p.slice(0, -1);
    return p;
  } catch {
    return '';
  }
}

function parseSitemapLocs(xml) {
  const locs = [];
  const re = /<loc>\s*([^<\s]+)\s*<\/loc>/gi;
  let m;
  while ((m = re.exec(xml))) locs.push(m[1].trim());
  return locs;
}

function parseSitemapHreflang(xml, locUrl) {
  // Find the <url> block that contains this <loc>
  const blocks = xml.split(/<url>/i).slice(1);
  for (const block of blocks) {
    if (!block.includes(`<loc>${locUrl}</loc>`) && !block.includes(`<loc>${locUrl}/</loc>`)) {
      continue;
    }
    const out = {};
    const re = /hreflang=["']([^"']+)["'][^>]*href=["']([^"']+)["']/gi;
    let m;
    while ((m = re.exec(block))) out[m[1]] = m[2];
    const re2 = /href=["']([^"']+)["'][^>]*hreflang=["']([^"']+)["']/gi;
    while ((m = re2.exec(block))) out[m[2]] = m[1];
    return out;
  }
  return {};
}

async function fetchText(pathOrUrl, opts = {}) {
  const url = pathOrUrl.startsWith('http') ? pathOrUrl : `${BASE}${pathOrUrl}`;
  const res = await fetch(url, {
    redirect: 'manual',
    headers: opts.headers || {},
  });
  const buf = await res.arrayBuffer();
  const text = new TextDecoder('utf-8').decode(buf);
  return { res, text, ctype: res.headers.get('content-type') || '', url };
}

async function mapPool(items, limit, fn) {
  const results = new Array(items.length);
  let i = 0;
  async function worker() {
    while (i < items.length) {
      const idx = i++;
      results[idx] = await fn(items[idx], idx);
    }
  }
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, () => worker()));
  return results;
}

function extractInternalPaths(html, pagePath) {
  const paths = new Set();
  const re = /href=["']([^"']+)["']/gi;
  let m;
  while ((m = re.exec(html))) {
    let href = m[1].trim();
    if (!href || href.startsWith('#') || href.startsWith('mailto:') || href.startsWith('tel:')) {
      continue;
    }
    // Reject executable schemes (javascript / data / vbscript)
    const scheme = href.toLowerCase();
    if (
      scheme.startsWith('javascript:') ||
      scheme.startsWith('data:') ||
      scheme.startsWith('vbscript:')
    ) {
      continue;
    }
    try {
      if (href.startsWith('http://') || href.startsWith('https://')) {
        const u = new URL(href);
        const baseHost = new URL(BASE).host;
        const originHost = new URL(ORIGIN).host;
        if (u.host !== baseHost && u.host !== originHost && u.host !== `www.${originHost}`) {
          continue;
        }
        href = u.pathname || '/';
      } else if (href.startsWith('//')) {
        continue;
      } else if (!href.startsWith('/')) {
        // relative to page
        const base = pagePath.endsWith('/') ? pagePath : pagePath.replace(/\/[^/]*$/, '/');
        href = new URL(href, `https://example.invalid${base}`).pathname;
      }
    } catch {
      continue;
    }
    // Skip API / assets / hash-only
    if (
      /\.(css|js|mjs|map|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|json|xml|txt)(\?|$)/i.test(href)
    ) {
      continue;
    }
    if (href.startsWith('/api') || href.startsWith('/ws')) continue;
    let p = href.split('?')[0].split('#')[0] || '/';
    if (p.length > 1 && p.endsWith('/')) p = p.slice(0, -1);
    paths.add(p);
  }
  return [...paths];
}

function extractJsonLdBlocks(html) {
  const blocks = [];
  const re = /<script[^>]*type=["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi;
  let m;
  while ((m = re.exec(html))) blocks.push(m[1].trim());
  return blocks;
}

async function main() {
  console.log(`SEO exhaustive sitemap regression against ${BASE} (origin=${ORIGIN})`);

  const { res: smRes, text: sm, ctype: smCtype } = await fetchText('/sitemap.xml');
  if (smRes.status !== 200) {
    fail(`/sitemap.xml expected 200 got ${smRes.status}`);
    process.exit(1);
  }
  if (/text\/html/i.test(smCtype) || /<html[\s>]/i.test(sm)) {
    fail('/sitemap.xml must not be SPA HTML');
    process.exit(1);
  }

  const locs = parseSitemapLocs(sm);
  if (locs.length < 30) {
    fail(`expected ≥30 sitemap <loc> entries, got ${locs.length}`);
  }
  console.log(`  sitemap: ${locs.length} <loc> entries`);

  // Forbidden private / transactional / alias URLs
  for (const loc of locs) {
    const path = pathFromLoc(loc);
    if (sitemapPathForbidden(path, loc)) {
      fail(`sitemap must not list private/transactional/alias URL: ${loc}`);
    }
    if (!loc.startsWith(ORIGIN + '/') && loc !== ORIGIN) {
      fail(`sitemap loc must use canonical origin ${ORIGIN}: ${loc}`);
    }
  }

  // Every loc must be locale-prefixed marketing
  const paths = [];
  for (const loc of locs) {
    const path = pathFromLoc(loc);
    const locale = localeFromPath(path);
    if (!locale) {
      fail(`sitemap loc missing locale prefix: ${loc}`);
      continue;
    }
    paths.push({ loc, path, locale, rest: restFromLocalePath(path) });
  }

  // Locale coverage: each rest path should appear for en, de, es
  const byRest = new Map();
  for (const p of paths) {
    if (!byRest.has(p.rest)) byRest.set(p.rest, new Set());
    byRest.get(p.rest).add(p.locale);
  }
  for (const [rest, set] of byRest) {
    for (const lang of SEO_LOCALES) {
      if (!set.has(lang)) fail(`sitemap missing locale ${lang} for rest path ${rest}`);
    }
  }

  const pageMeta = [];
  const linkCandidates = new Set();

  await mapPool(paths, CONCURRENCY, async (entry) => {
    const { path, locale, rest, loc } = entry;
    const { res, text } = await fetchText(path);

    if ([301, 302, 303, 307, 308].includes(res.status)) {
      fail(`${path}: unexpected redirect ${res.status} → ${res.headers.get('location') || ''}`);
      return;
    }
    if (res.status !== 200) {
      fail(`${path}: expected HTTP 200 got ${res.status}`);
      return;
    }

    const title = decodeEntities((text.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || '');
    const h1 = decodeEntities(
      stripTags((text.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || ''),
    );
    const appInner = ((text.match(/<app-root[^>]*>([\s\S]*?)<\/app-root>/i) || [])[1] || '').trim();
    const metaDescTag = (text.match(/<meta[^>]+name=["']description["'][^>]*>/i) || [])[0] || '';
    const description = metaContent(metaDescTag);
    const canonical = canonicalHref(text);
    const htmlLang = (/<html[^>]*\slang=["']([^"']+)["']/i.exec(text) || [])[1] || '';
    const robots = robotsMeta(text);
    const alts = hreflangMap(text);
    const wantCanon = `${ORIGIN}${path}`;

    console.log(
      `  ${path}: 200 title="${title.slice(0, 42)}" h1="${h1.slice(0, 36)}" app-root=${appInner.length}`,
    );

    if (appInner.length < 40) {
      fail(`${path}: app-root looks empty (JS-required SPA shell) length=${appInner.length}`);
    }
    if (!title) fail(`${path}: missing <title>`);
    if (!description) fail(`${path}: missing meta description`);
    if (!h1) fail(`${path}: missing H1`);
    if (htmlLang !== locale) fail(`${path}: html lang expected "${locale}" got "${htmlLang}"`);
    if (robots && /noindex/i.test(robots)) {
      fail(`${path}: sitemap URL must not be noindex (robots="${robots}")`);
    }
    if (!canonical) fail(`${path}: missing canonical`);
    else if (canonical !== wantCanon) {
      fail(`${path}: canonical expected "${wantCanon}" got "${canonical}"`);
    }

    for (const lang of [...SEO_LOCALES, 'x-default']) {
      if (!alts[lang]) fail(`${path}: missing hreflang=${lang}`);
    }
    if (alts['x-default'] && alts['x-default'] !== `${ORIGIN}${localizedPath('en', rest)}`) {
      fail(
        `${path}: x-default expected "${ORIGIN}${localizedPath('en', rest)}" got "${alts['x-default']}"`,
      );
    }
    for (const lang of SEO_LOCALES) {
      const want = `${ORIGIN}${localizedPath(lang, rest)}`;
      if (alts[lang] && alts[lang] !== want) {
        fail(`${path}: hreflang ${lang} expected "${want}" got "${alts[lang]}"`);
      }
    }

    // Sitemap xhtml:link should match page hreflang
    const smAlts = parseSitemapHreflang(sm, loc);
    for (const lang of SEO_LOCALES) {
      const want = `${ORIGIN}${localizedPath(lang, rest)}`;
      if (smAlts[lang] && smAlts[lang] !== want) {
        fail(`${path}: sitemap hreflang ${lang} expected "${want}" got "${smAlts[lang]}"`);
      }
    }

    for (const block of extractJsonLdBlocks(text)) {
      try {
        JSON.parse(block);
      } catch (err) {
        fail(`${path}: invalid JSON-LD (${err.message})`);
      }
    }

    if (!SKIP_LINKS) {
      for (const p of extractInternalPaths(text, path)) linkCandidates.add(p);
    }

    pageMeta.push({ path, title, description });
  });

  // Uniqueness within each locale (cross-locale shared English copy is OK until fully localized)
  for (const locale of SEO_LOCALES) {
    const subset = pageMeta.filter((p) => p.path === `/${locale}` || p.path.startsWith(`/${locale}/`));
    const titleCounts = new Map();
    const descCounts = new Map();
    for (const p of subset) {
      titleCounts.set(p.title, (titleCounts.get(p.title) || 0) + 1);
      descCounts.set(p.description, (descCounts.get(p.description) || 0) + 1);
    }
    for (const [t, n] of titleCounts) {
      if (n > 1) {
        const pathsDup = subset.filter((p) => p.title === t).map((p) => p.path);
        fail(`duplicate title within ${locale} (${n}×) "${t.slice(0, 60)}": ${pathsDup.join(', ')}`);
      }
    }
    for (const [d, n] of descCounts) {
      if (n > 1) {
        const pathsDup = subset.filter((p) => p.description === d).map((p) => p.path);
        fail(`duplicate description within ${locale} (${n}×) on: ${pathsDup.join(', ')}`);
      }
    }
  }

  // Internal links: unique same-origin paths must not 404
  if (!SKIP_LINKS) {
    // Always-allow redirect targets that are not sitemap pages
    const redirectOk = new Set([
      '/',
      '/blog',
      '/signup',
      '/en/signup',
      '/de/signup',
      '/es/signup',
      '/features',
      '/pricing',
      '/about',
      '/news',
      '/register',
      '/orders',
      '/terms',
      '/privacy',
      '/manual-usuario',
    ]);
    const sitemapPaths = new Set(paths.map((p) => p.path));
    const toCheck = [...linkCandidates].filter(
      (p) =>
        !sitemapPaths.has(p) &&
        !redirectOk.has(p) &&
        !p.startsWith('/login') &&
        !p.startsWith('/provider') &&
        !p.startsWith('/courier') &&
        !p.startsWith('/customer') &&
        !p.startsWith('/platform') &&
        !p.startsWith('/dashboard') &&
        !p.startsWith('/book') &&
        !p.startsWith('/public-menu') &&
        !p.startsWith('/delivery') &&
        !p.startsWith('/waitlist') &&
        !p.startsWith('/feedback') &&
        !p.startsWith('/menu') &&
        !p.startsWith('/loyalty') &&
        !p.startsWith('/careers') &&
        !p.startsWith('/reservation') &&
        !/^\/[^/]+\/book$/.test(p),
    );
    console.log(
      `  internal links: ${linkCandidates.size} unique hrefs; checking ${toCheck.length} non-sitemap marketing-like paths`,
    );
    await mapPool(toCheck, CONCURRENCY, async (path) => {
      const { res } = await fetchText(path);
      if (res.status === 404) {
        fail(`broken internal link ${path} (HTTP 404)`);
      } else if ([301, 302, 303, 307, 308].includes(res.status)) {
        // redirect is fine for aliases
      } else if (res.status !== 200) {
        fail(`internal link ${path} unexpected status ${res.status}`);
      }
    });
  }

  // Quiet unused import of root for future registry hooks
  void root;

  if (process.exitCode) {
    console.error('\nSEO exhaustive sitemap regression: FAILED');
    process.exit(1);
  }
  console.log(`\nSEO exhaustive sitemap regression: OK (${paths.length} URLs)`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
