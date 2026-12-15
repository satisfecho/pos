#!/usr/bin/env node
/**
 * SEO prerender / JS-off regression (#502 / #503 / #505 / #506).
 *
 * Against a prerendered tree (prod nginx or `serve:seo-static`):
 * - Indexable marketing pages under /en|de|es: HTTP 200, non-empty app-root,
 *   page-specific title / meta description / H1 / canonical / reciprocal hreflang
 * - Titles and descriptions unique across indexable paths (known aliases allowed)
 * - robots.txt / sitemap.xml are not SPA HTML; sitemap lists locale URLs + hreflang
 * - `/` redirects to a marketing locale; legacy unprefixed → /en/…
 * - Unknown marketing path is HTTP 404 when STRICT_404=1
 *
 *   BASE_URL=http://127.0.0.1:8765 STRICT_404=1 node scripts/test-seo-prerender.mjs
 *   BASE_URL=https://satisfecho.de STRICT_404=1 node scripts/test-seo-prerender.mjs
 *
 * CI helper (build + serve + this script): `npm run test:seo-js-off`
 */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, '..');

const BASE = (process.env.BASE_URL || 'http://127.0.0.1:14202').replace(/\/$/, '');
const STRICT_404 = /^(1|true|yes)$/i.test(process.env.STRICT_404 || '');
/** Cap feature detail checks (all when unset / 0). */
const FEATURE_LIMIT = Number(process.env.SEO_FEATURE_LIMIT || 0) || 0;
const ORIGIN = 'https://satisfecho.de';

/** Paths that intentionally share title/description with another canonical. */
const TITLE_ALIASES = new Map();

const SEO_LOCALES = ['en', 'de', 'es'];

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
  if (start < 0) throw new Error(`${constName} not found`);
  const eqBracket = src.indexOf('= [', start);
  const bracket = eqBracket >= 0 ? eqBracket + 2 : src.indexOf('[', start);
  if (bracket < 0 || src[bracket] !== '[') throw new Error(`${constName} array not found`);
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
  if (end < 0) throw new Error(`${constName} array not closed`);
  return src.slice(bracket + 1, end);
}

function fieldString(objSrc, name, defaults = {}) {
  const re = new RegExp(
    `${name}:\\s*(?:\`([\\s\\S]*?)\`|'([^']*)'|"([^"]*)"|([A-Z][A-Z0-9_]*))`,
  );
  const m = re.exec(objSrc);
  if (!m) return '';
  if (m[4]) return defaults[m[4]] || '';
  return (m[1] ?? m[2] ?? m[3] ?? '').replace(/\$\{BRAND\}/g, 'Satisfecho').trim();
}

function loadRegistryDefaults(src) {
  const pick = (name) =>
    new RegExp(`const ${name}\\s*=\\s*\\n?\\s*'([^']+)'`).exec(src)?.[1] ||
    new RegExp(`const ${name}\\s*=\\s*\\n?\\s*"([^"]+)"`).exec(src)?.[1] ||
    '';
  return {
    DEFAULT_DESCRIPTION: pick('DEFAULT_DESCRIPTION'),
    DEFAULT_DESCRIPTION_DE: pick('DEFAULT_DESCRIPTION_DE'),
    DEFAULT_DESCRIPTION_ES: pick('DEFAULT_DESCRIPTION_ES'),
  };
}

function copyFromLiteral(objSrc, defaults) {
  return {
    title: fieldString(objSrc, 'title', defaults),
    description: fieldString(objSrc, 'description', defaults),
    h1: fieldString(objSrc, 'h1', defaults),
  };
}

/** Extract `de:` / `es:` object bodies from a `localized: { … }` block. */
function extractLocalizedLocales(objSrc, defaults) {
  const locales = {};
  const locIdx = objSrc.indexOf('localized:');
  if (locIdx < 0) return locales;
  const brace = objSrc.indexOf('{', locIdx);
  if (brace < 0) return locales;
  let depth = 0;
  let end = -1;
  for (let i = brace; i < objSrc.length; i++) {
    if (objSrc[i] === '{') depth++;
    else if (objSrc[i] === '}') {
      depth--;
      if (depth === 0) {
        end = i;
        break;
      }
    }
  }
  if (end < 0) return locales;
  const block = objSrc.slice(brace, end + 1);
  for (const locale of ['de', 'es']) {
    const marker = `${locale}:`;
    const mIdx = block.indexOf(marker);
    if (mIdx < 0) continue;
    const oStart = block.indexOf('{', mIdx);
    if (oStart < 0) continue;
    let d = 0;
    let oEnd = -1;
    for (let i = oStart; i < block.length; i++) {
      if (block[i] === '{') d++;
      else if (block[i] === '}') {
        d--;
        if (d === 0) {
          oEnd = i;
          break;
        }
      }
    }
    if (oEnd < 0) continue;
    locales[locale] = copyFromLiteral(block.slice(oStart, oEnd + 1), defaults);
  }
  return locales;
}

function loadIndexableStaticPages() {
  const src = readFileSync(join(root, 'src/app/seo/seo-registry.ts'), 'utf8');
  const defaults = loadRegistryDefaults(src);
  const body = arrayBodyAfterConst(src, 'STATIC_MARKETING');
  return extractObjectLiterals(body)
    .map((o) => {
      const path = /path:\s*'([^']+)'/.exec(o)?.[1];
      const indexable = /indexable:\s*(true|false)/.exec(o)?.[1] === 'true';
      const renderMode = /renderMode:\s*'([^']+)'/.exec(o)?.[1];
      const en = copyFromLiteral(o, defaults);
      const locales = { en, ...extractLocalizedLocales(o, defaults) };
      return {
        path,
        indexable,
        renderMode,
        title: en.title,
        description: en.description,
        h1: en.h1,
        locales,
      };
    })
    .filter((e) => e.path && e.indexable && e.renderMode === 'prerender');
}

function loadFeatureSample() {
  const src = readFileSync(join(root, 'src/app/features/feature-landings.ts'), 'utf8');
  const slugs = [];
  const re = /item\(\s*'([^']+)'/g;
  let m;
  while ((m = re.exec(src))) slugs.push(m[1]);
  const unique = [...new Set(slugs)];
  const picked = FEATURE_LIMIT > 0 ? unique.slice(0, FEATURE_LIMIT) : unique;
  return picked.map((slug) => ({
    path: `/en/features/${slug}`,
    titlePart: null,
    h1Part: null,
    expectCanonical: true,
  }));
}

function expectedCanonical(path) {
  return path === '/' ? `${ORIGIN}/` : `${ORIGIN}${path}`;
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

function localizedPath(locale, rest) {
  if (!rest || rest === '/') return `/${locale}`;
  return `/${locale}${rest}`;
}

async function fetchText(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, {
    redirect: 'manual',
    headers: opts.headers || {},
  });
  const buf = await res.arrayBuffer();
  const text = new TextDecoder('utf-8').decode(buf);
  return { res, text, ctype: res.headers.get('content-type') || '' };
}

function fail(msg) {
  console.error('FAIL:', msg);
  process.exitCode = 1;
}

async function main() {
  console.log('SEO JS-off / prerender smoke against', BASE, STRICT_404 ? '(STRICT_404)' : '');

  const registryPages = loadIndexableStaticPages();
  if (registryPages.length < 5) {
    fail(`expected ≥5 indexable prerender static pages from registry, got ${registryPages.length}`);
  }

  const pageResults = [];

  // Prefer /en/… as the JS-off crawl surface (#506); registry paths are unprefixed rest.
  const pagesToCheck = registryPages.map((page) => ({
    ...page,
    path: localizedPath('en', page.path),
    rest: page.path,
  }));

  for (const page of pagesToCheck) {
    const { res, text } = await fetchText(page.path);
    if (res.status !== 200) {
      fail(`${page.path} expected 200 got ${res.status}`);
      continue;
    }
    const title = decodeEntities((text.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || '');
    const h1 = decodeEntities(
      stripTags((text.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || ''),
    );
    const appInner = ((text.match(/<app-root[^>]*>([\s\S]*?)<\/app-root>/i) || [])[1] || '').trim();
    const metaDescTag = (text.match(/<meta[^>]+name=["']description["'][^>]*>/i) || [])[0] || '';
    const description = metaContent(metaDescTag);
    const canonical = canonicalHref(text);

    console.log(
      `  ${page.path}: status=${res.status} title="${title.slice(0, 50)}" h1="${h1.slice(0, 50)}" ` +
        `app-root=${appInner.length} canonical=${canonical || '(missing)'}`,
    );

    if (appInner.length < 40) {
      fail(`${page.path} app-root looks empty (JS-required SPA shell) length=${appInner.length}`);
    }
    if (!title) fail(`${page.path} missing <title>`);
    if (!description) fail(`${page.path} missing meta description`);
    if (!h1) fail(`${page.path} missing H1`);
    if (!canonical) fail(`${page.path} missing canonical link`);

    if (page.title) {
      const tip = page.title.split('—')[0].trim().slice(0, 20);
      if (title !== page.title && !title.includes(tip)) {
        fail(
          `${page.path} title mismatch: got "${title.slice(0, 80)}" expected ~"${page.title.slice(0, 80)}"`,
        );
      }
    }
    if (page.h1 && !h1.includes(page.h1)) {
      fail(`${page.path} H1 missing "${page.h1}" (got "${h1.slice(0, 80)}")`);
    }
    if (page.description && !description.includes(page.description.slice(0, 40))) {
      fail(
        `${page.path} description mismatch: got "${description.slice(0, 80)}" ` +
          `expected ~"${page.description.slice(0, 80)}"`,
      );
    }
    const htmlLang = (/<html[^>]*\slang=["']([^"']+)["']/i.exec(text) || [])[1] || '';
    if (htmlLang !== 'en') fail(`${page.path} html lang expected "en" got "${htmlLang}"`);
    const ogLocale = metaContent(
      (text.match(/<meta[^>]+property=["']og:locale["'][^>]*>/i) || [])[0] || '',
    );
    if (ogLocale && ogLocale !== 'en_US') {
      fail(`${page.path} og:locale expected "en_US" got "${ogLocale}"`);
    }

    const wantCanon = expectedCanonical(page.path);
    if (canonical !== wantCanon) {
      fail(`${page.path} canonical expected "${wantCanon}" got "${canonical}"`);
    }

    const alts = hreflangMap(text);
    for (const lang of [...SEO_LOCALES, 'x-default']) {
      if (!alts[lang]) fail(`${page.path} missing hreflang=${lang}`);
    }
    if (alts['x-default'] && !alts['x-default'].includes('/en')) {
      fail(`${page.path} x-default should point at /en/… (got ${alts['x-default']})`);
    }
    for (const lang of SEO_LOCALES) {
      const want = expectedCanonical(localizedPath(lang, page.rest));
      if (alts[lang] && alts[lang] !== want) {
        fail(`${page.path} hreflang ${lang} expected "${want}" got "${alts[lang]}"`);
      }
    }

    pageResults.push({ path: page.path, title, description, h1 });
  }

  // Locale metadata for de/es (#514): title, description, H1, html lang, OG/Twitter.
  const localeMetaPaths = ['/', '/features', '/pricing'];
  for (const locale of ['de', 'es']) {
    for (const rest of localeMetaPaths) {
      const page = registryPages.find((p) => p.path === rest);
      if (!page?.locales?.[locale]) continue;
      const expected = page.locales[locale];
      const path = localizedPath(locale, rest);
      const { res, text } = await fetchText(path);
      if (res.status !== 200) {
        if (STRICT_404) fail(`${path} expected 200 got ${res.status}`);
        else console.warn(`WARN: ${path} status ${res.status} (dev may lack prerender)`);
        continue;
      }
      const title = decodeEntities((text.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || '');
      const h1 = decodeEntities(
        stripTags((text.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || ''),
      );
      const metaDescTag = (text.match(/<meta[^>]+name=["']description["'][^>]*>/i) || [])[0] || '';
      const description = metaContent(metaDescTag);
      const ogTitleTag =
        (text.match(/<meta[^>]+property=["']og:title["'][^>]*>/i) || [])[0] || '';
      const ogLocaleTag =
        (text.match(/<meta[^>]+property=["']og:locale["'][^>]*>/i) || [])[0] || '';
      const twTitleTag =
        (text.match(/<meta[^>]+name=["']twitter:title["'][^>]*>/i) || [])[0] || '';
      const htmlLang = (/<html[^>]*\slang=["']([^"']+)["']/i.exec(text) || [])[1] || '';
      const ogLocale = metaContent(ogLocaleTag);
      const wantOgLocale = locale === 'de' ? 'de_DE' : 'es_ES';

      console.log(
        `  ${path}: lang=${htmlLang || '(missing)'} title="${title.slice(0, 40)}" h1="${h1.slice(0, 40)}"`,
      );

      if (htmlLang !== locale) fail(`${path} html lang expected "${locale}" got "${htmlLang}"`);
      if (expected.h1 && !h1.includes(expected.h1)) {
        fail(`${path} H1 missing "${expected.h1}" (got "${h1.slice(0, 80)}")`);
      }
      if (expected.title) {
        const tip = expected.title.split('—')[0].trim().slice(0, 18);
        if (title !== expected.title && !title.includes(tip)) {
          fail(`${path} title mismatch: got "${title.slice(0, 80)}" expected ~"${expected.title.slice(0, 80)}"`);
        }
      }
      if (expected.description && !description.includes(expected.description.slice(0, 36))) {
        fail(
          `${path} description mismatch: got "${description.slice(0, 80)}" ` +
            `expected ~"${expected.description.slice(0, 80)}"`,
        );
      }
      if (metaContent(ogTitleTag) !== title) {
        fail(`${path} og:title should match document title`);
      }
      if (metaContent(twTitleTag) !== title) {
        fail(`${path} twitter:title should match document title`);
      }
      if (ogLocale !== wantOgLocale) {
        fail(`${path} og:locale expected "${wantOgLocale}" got "${ogLocale}"`);
      }
      const alts = hreflangMap(text);
      for (const lang of [...SEO_LOCALES, 'x-default']) {
        if (!alts[lang]) fail(`${path} missing hreflang=${lang}`);
      }
    }
  }

  // Spot-check feature landings (prerendered) for non-empty JS-off body + canonical.
  for (const feat of loadFeatureSample()) {
    const { res, text } = await fetchText(feat.path);
    if (res.status !== 200) {
      fail(`${feat.path} expected 200 got ${res.status}`);
      continue;
    }
    const title = decodeEntities((text.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || '');
    const h1 = decodeEntities(
      stripTags((text.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || ''),
    );
    const appInner = ((text.match(/<app-root[^>]*>([\s\S]*?)<\/app-root>/i) || [])[1] || '').trim();
    const canonical = canonicalHref(text);
    console.log(
      `  ${feat.path}: status=${res.status} title="${title.slice(0, 40)}" h1="${h1.slice(0, 40)}" app-root=${appInner.length}`,
    );
    if (appInner.length < 40) fail(`${feat.path} empty SPA shell`);
    if (!title) fail(`${feat.path} missing title`);
    if (!h1) fail(`${feat.path} missing H1`);
    if (canonical !== expectedCanonical(feat.path)) {
      fail(`${feat.path} canonical expected "${expectedCanonical(feat.path)}" got "${canonical}"`);
    }
  }

  for (const asset of [
    { path: '/robots.txt', expectCtype: /text\/plain/i },
    { path: '/sitemap.xml', expectCtype: /xml/i },
  ]) {
    const { res, text, ctype } = await fetchText(asset.path);
    const looksHtml = /text\/html/i.test(ctype) || /<html[\s>]/i.test(text);
    console.log(`  ${asset.path}: status=${res.status} ctype=${ctype} html=${looksHtml}`);
    if (res.status !== 200) fail(`${asset.path} expected 200`);
    if (looksHtml) fail(`${asset.path} must not be SPA HTML`);
    if (ctype && !asset.expectCtype.test(ctype)) {
      fail(`${asset.path} content-type expected ${asset.expectCtype} got ${ctype}`);
    }
  }

  const { text: sm } = await fetchText('/sitemap.xml');
  for (const needle of [
    '/en/pricing',
    '/en/features',
    '/en/news',
    '/en/about',
    '/en/manual-usuario',
    'hreflang="x-default"',
    'hreflang="de"',
  ]) {
    if (!sm.includes(needle)) fail(`sitemap missing ${needle}`);
  }
  if (sm.includes('<loc>https://satisfecho.de/features</loc>')) {
    fail('sitemap must list locale-prefixed paths, not bare /features');
  }
  if (/<loc>[^<]*\/blog<\/loc>/.test(sm)) fail('sitemap must not list /blog alias');
  if (/\/signup<\/loc>/.test(sm)) fail('sitemap must not list /signup (canonical is /register)');
  if (!sm.includes('/en/register')) fail('sitemap missing /en/register');

  // Signup → register canonical story (#515)
  for (const [from, to] of [
    ['/signup', '/en/register'],
    ['/en/signup', '/en/register'],
    ['/de/signup', '/de/register'],
    ['/es/signup', '/es/register'],
  ]) {
    const { res } = await fetchText(from);
    const loc = (res.headers.get('location') || '').replace(/^https?:\/\/[^/]+/, '');
    console.log(`  ${from}: status=${res.status} location=${loc}`);
    if (STRICT_404) {
      if (![301, 302, 303, 307, 308].includes(res.status)) {
        fail(`${from} expected redirect to ${to} got ${res.status}`);
      } else if (!loc.replace(/\/$/, '').endsWith(to.replace(/\/$/, ''))) {
        fail(`${from} redirect location should be ${to} (got "${loc}")`);
      }
    } else if (res.status === 200) {
      console.warn(`WARN: ${from} returned 200 (dev may lack nginx signup→register redirect)`);
    }
  }

  const missing = '/en/this-page-definitely-missing-seo-502';
  const { res: missRes, text: missText } = await fetchText(missing);
  const missH1 = stripTags((missText.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || '');
  console.log(`  ${missing}: status=${missRes.status} h1="${missH1.slice(0, 40)}"`);
  if (STRICT_404) {
    if (missRes.status !== 404) fail(`${missing} expected HTTP 404 got ${missRes.status}`);
    if (!/not found/i.test(missH1) && !/not found/i.test(missText)) {
      fail(`${missing} 404 body should mention "not found"`);
    }
  } else if (missRes.status === 200) {
    if (!/not found/i.test(missH1) && !/not found/i.test(missText)) {
      console.warn(
        `WARN: ${missing} is HTTP 200 without a clear not-found page (dev soft-404). Prod nginx / serve:seo-static should 404 (STRICT_404=1).`,
      );
    }
  }

  // Root → marketing locale
  {
    const { res } = await fetchText('/');
    const loc = res.headers.get('location') || '';
    console.log(`  /: status=${res.status} location=${loc}`);
    if (STRICT_404) {
      if (![301, 302, 303, 307, 308].includes(res.status)) {
        fail(`/ expected redirect to /{lang}/ got ${res.status}`);
      } else if (!/\/(en|de|es)\/?$/.test(loc.replace(/^https?:\/\/[^/]+/, ''))) {
        fail(`/ redirect location should be /en|de|es/ (got ${loc})`);
      }
    } else if (res.status === 200) {
      console.warn('WARN: / returned 200 (dev client redirect?). Prod nginx / serve:seo-static should 302 to /{lang}/.');
    }
  }

  const blog = await fetchText('/blog');
  console.log(`  /blog: status=${blog.res.status} location=${blog.res.headers.get('location') || ''}`);
  if (STRICT_404) {
    if (blog.res.status !== 301 && blog.res.status !== 302) {
      fail(`/blog expected redirect to /en/news got ${blog.res.status}`);
    } else {
      const loc = blog.res.headers.get('location') || '';
      if (!/\/en\/news\/?$/.test(loc.replace(BASE, ''))) {
        fail(`/blog redirect location should be /en/news (got "${loc}")`);
      }
    }
  }

  const { text: gb } = await fetchText('/', {
    headers: { 'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)' },
  });
  const { text: normal } = await fetchText('/');
  const gbH1 = stripTags((gb.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || '');
  const nH1 = stripTags((normal.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || '');
  if (gbH1 !== nH1) fail('Googlebot H1 differs from normal UA (cloaking?)');

  // Uniqueness summary for static indexable pages (excluding aliases)
  const titles = pageResults.filter((p) => !TITLE_ALIASES.has(p.path)).map((p) => p.title);
  const descs = pageResults.filter((p) => !TITLE_ALIASES.has(p.path)).map((p) => p.description);
  if (new Set(titles).size !== titles.length) fail('duplicate titles among indexable static pages');
  if (new Set(descs).size !== descs.length) fail('duplicate descriptions among indexable static pages');

  if (process.exitCode) {
    console.error('\nSEO prerender / JS-off smoke: FAILED');
    process.exit(1);
  }
  console.log('\nSEO prerender / JS-off smoke: OK');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
