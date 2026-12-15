#!/usr/bin/env node
/**
 * SEO Phase 2 production acceptance gate (#513).
 *
 * Hits both public hosts after deploy and fails on critical SEO regressions:
 * - release SHA / app-version (when EXPECTED_* set)
 * - discovery assets Content-Type (not SPA HTML)
 * - JS-off HTML: title, H1, non-empty app-root
 * - sitemap loc reachability sample, canonicals, robots, real 404
 * - www → apex host redirect (301/302 to SEO_CANONICAL_ORIGIN, path preserved)
 * - normal UA vs crawler-like UA (no cloaking)
 *
 * Tip-of-tree registry assertions (localized H1/meta, signup→register, etc.) belong
 * in `npm run test:seo-js-off` against the built artifact. Optionally nest that smoke
 * against live hosts with SEO_RUN_PRERENDER_SMOKE=1 after those slices are deployed.
 *
 *   EXPECTED_COMMIT=$(git rev-parse --short HEAD) \
 *     EXPECTED_VERSION=$(node -p "require('./package.json').version") \
 *     npm run test:seo-production-acceptance
 *
 * Env:
 *   SEO_PROD_HOSTS     comma list (default https://satisfecho.de,https://www.satisfecho.de)
 *   SEO_CANONICAL_ORIGIN  default https://satisfecho.de
 *   EXPECTED_COMMIT    optional short SHA (prefix match against footer / landing-commit)
 *   EXPECTED_VERSION   optional semver (app-version meta or footer)
 *   SEO_FEATURE_LIMIT  forwarded to nested prerender (default 3)
 *   SEO_RUN_PRERENDER_SMOKE=1  also spawn test-seo-prerender.mjs STRICT_404 on apex
 *   SEO_SKIP_PRERENDER_SMOKE=1  force-disable nested smoke (overrides RUN)
 *   SEO_ACCEPTANCE_RETRIES  default 4 (post-deploy warm-up)
 *   SEO_ACCEPTANCE_RETRY_MS default 15000
 */
import { spawn } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));

const CANONICAL_ORIGIN = (process.env.SEO_CANONICAL_ORIGIN || 'https://satisfecho.de').replace(
  /\/$/,
  '',
);
const HOSTS = (process.env.SEO_PROD_HOSTS || `${CANONICAL_ORIGIN},https://www.satisfecho.de`)
  .split(',')
  .map((s) => s.trim().replace(/\/$/, ''))
  .filter(Boolean);

const EXPECTED_COMMIT = (process.env.EXPECTED_COMMIT || '').trim().toLowerCase();
const EXPECTED_VERSION = (process.env.EXPECTED_VERSION || '').trim();
const FEATURE_LIMIT = process.env.SEO_FEATURE_LIMIT || '3';
const SKIP_PRERENDER = /^(1|true|yes)$/i.test(process.env.SEO_SKIP_PRERENDER_SMOKE || '');
const RUN_PRERENDER = /^(1|true|yes)$/i.test(process.env.SEO_RUN_PRERENDER_SMOKE || '');
/** Nested tip-of-tree prerender is opt-in so live prod can pass before #514/#515 ship. */
const NEST_PRERENDER = RUN_PRERENDER && !SKIP_PRERENDER;
const RETRIES = Math.max(1, Number(process.env.SEO_ACCEPTANCE_RETRIES || 4) || 4);
const RETRY_MS = Math.max(1000, Number(process.env.SEO_ACCEPTANCE_RETRY_MS || 15000) || 15000);

const GOOGLEBOT =
  'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)';

const SAMPLE_PATHS = ['/en', '/en/features', '/en/pricing', '/en/about'];
const DISCOVERY = [
  { path: '/robots.txt', expectCtype: /text\/plain/i },
  { path: '/sitemap.xml', expectCtype: /xml/i },
  { path: '/llms.txt', expectCtype: /text\/plain/i },
];

/** Hard JSON 404 for agent discovery probes (#565) - never soft HTML via error_page. */
const AGENT_JSON_404 = ['/.well-known/ard.json', '/.well-known/ai-catalog.json'];

let failed = false;

function fail(msg) {
  console.error('FAIL:', msg);
  failed = true;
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

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function fetchOnce(url, opts = {}) {
  const res = await fetch(url, {
    redirect: opts.redirect || 'manual',
    headers: opts.headers || { 'User-Agent': 'Satisfecho-SEO-Acceptance/1.0' },
  });
  const buf = await res.arrayBuffer();
  const text = new TextDecoder('utf-8').decode(buf);
  return {
    res,
    text,
    ctype: res.headers.get('content-type') || '',
    location: res.headers.get('location') || '',
  };
}

async function fetchWithRetry(url, opts = {}) {
  let lastErr;
  for (let i = 1; i <= RETRIES; i++) {
    try {
      const out = await fetchOnce(url, opts);
      if (out.res.status > 0) return out;
    } catch (err) {
      lastErr = err;
      console.warn(`  retry ${i}/${RETRIES} ${url}: ${err.message || err}`);
      if (i < RETRIES) await sleep(RETRY_MS);
    }
  }
  throw lastErr || new Error(`fetch failed: ${url}`);
}

function metaContent(html, name) {
  const re = new RegExp(
    `<meta[^>]+name=["']${name}["'][^>]*content=["']([^"']*)["'][^>]*>`,
    'i',
  );
  const re2 = new RegExp(
    `<meta[^>]+content=["']([^"']*)["'][^>]*name=["']${name}["'][^>]*>`,
    'i',
  );
  const m = re.exec(html) || re2.exec(html);
  return m ? decodeEntities(m[1]) : '';
}

function titleOf(html) {
  return decodeEntities((html.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || '');
}

function h1Of(html) {
  return decodeEntities(stripTags((html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || ''));
}

function appRootLen(html) {
  return ((html.match(/<app-root[^>]*>([\s\S]*?)<\/app-root>/i) || [])[1] || '').trim().length;
}

function canonicalOf(html) {
  const m =
    /<link[^>]+rel=["']canonical["'][^>]*href=["']([^"']+)["'][^>]*>/i.exec(html) ||
    /<link[^>]+href=["']([^"']+)["'][^>]*rel=["']canonical["'][^>]*>/i.exec(html);
  return m ? m[1] : '';
}

function robotsMeta(html) {
  return metaContent(html, 'robots');
}

function extractRelease(html) {
  const versionMeta = metaContent(html, 'app-version');
  const footer =
    (html.match(/data-testid=["']landing-version["'][\s\S]{0,1200}/i) || [])[0] || '';
  const commit =
    (footer.match(/class=["']landing-commit["'][^>]*>([^<]*)</i) || [])[1]?.trim() ||
    (html.match(/class=["']landing-commit["'][^>]*>([^<]*)</i) || [])[1]?.trim() ||
    '';
  const footerSemver = (footer.match(/(\d+\.\d+\.\d+)/) || [])[1] || '';
  return {
    version: versionMeta || footerSemver || '',
    commit: (commit || '').toLowerCase(),
  };
}

function assertDiscovery(host, path, res, text, ctype, expectCtype) {
  const looksHtml = /text\/html/i.test(ctype) || /<html[\s>]/i.test(text.slice(0, 500));
  console.log(`  ${host}${path}: status=${res.status} ctype=${ctype} html=${looksHtml}`);
  if (res.status !== 200) fail(`${host}${path} expected 200 got ${res.status}`);
  if (looksHtml) fail(`${host}${path} must not be SPA HTML`);
  if (ctype && !expectCtype.test(ctype)) {
    fail(`${host}${path} content-type expected ${expectCtype} got ${ctype}`);
  }
}

function isWwwAliasHost(host) {
  try {
    const h = new URL(host).hostname.toLowerCase();
    const c = new URL(CANONICAL_ORIGIN).hostname.toLowerCase();
    return h === `www.${c}`;
  } catch {
    return false;
  }
}

/** www must host-redirect to apex (path preserved). Content checks run on apex only. */
async function checkWwwRedirectHost(host) {
  console.log(`\n=== Host ${host} (www → apex redirect) ===`);
  const paths = [
    '/',
    '/robots.txt',
    '/sitemap.xml',
    '/llms.txt',
    '/.well-known/ard.json',
    ...SAMPLE_PATHS,
    '/en/this-page-definitely-missing-seo-502',
  ];
  for (const path of paths) {
    const { res, location } = await fetchWithRetry(`${host}${path}`);
    console.log(`  ${path}: status=${res.status} location=${location}`);
    if (![301, 302, 303, 307, 308].includes(res.status)) {
      fail(`${host}${path} expected host redirect to ${CANONICAL_ORIGIN} got ${res.status}`);
      continue;
    }
    let dest;
    try {
      dest = new URL(location, `${host}/`);
    } catch {
      fail(`${host}${path} redirect location unparseable: ${location}`);
      continue;
    }
    const canonHost = new URL(CANONICAL_ORIGIN).hostname.toLowerCase();
    if (dest.hostname.toLowerCase() !== canonHost) {
      fail(
        `${host}${path} redirect host must be ${canonHost} (got ${dest.hostname} via ${location})`,
      );
      continue;
    }
    const wantPath = path === '/' ? '/' : path;
    const gotPath = dest.pathname || '/';
    // Allow optional trailing slash differences on locale roots.
    const norm = (p) => (p.length > 1 && p.endsWith('/') ? p.slice(0, -1) : p);
    if (norm(gotPath) !== norm(wantPath) && !(wantPath === '/' && norm(gotPath) === '/')) {
      // Root may land on / or stay / before apex locale redirect.
      if (!(path === '/' && (gotPath === '/' || /\/(en|de|es)\/?$/.test(gotPath)))) {
        fail(`${host}${path} redirect path expected ${wantPath} got ${gotPath} (${location})`);
      }
    }
  }
  console.log(`  www host-redirect to ${CANONICAL_ORIGIN} OK`);
  return null;
}

async function checkHost(host) {
  console.log(`\n=== Host ${host} ===`);

  // Root → locale
  {
    const { res, location } = await fetchWithRetry(`${host}/`);
    console.log(`  /: status=${res.status} location=${location}`);
    if (![301, 302, 303, 307, 308].includes(res.status)) {
      fail(`${host}/ expected redirect to /{lang}/ got ${res.status}`);
    } else {
      const pathOnly = location.replace(/^https?:\/\/[^/]+/, '');
      if (!/\/(en|de|es)\/?$/.test(pathOnly)) {
        fail(`${host}/ redirect should be /en|de|es/ (got ${location})`);
      }
    }
  }

  for (const asset of DISCOVERY) {
    const { res, text, ctype } = await fetchWithRetry(`${host}${asset.path}`);
    assertDiscovery(host, asset.path, res, text, ctype, asset.expectCtype);
  }

  for (const path of AGENT_JSON_404) {
    const { res, text, ctype } = await fetchWithRetry(`${host}${path}`);
    if (res.status !== 404) {
      fail(`${host}${path} expected HTTP 404 got ${res.status}`);
    }
    if (!ctype || !/application\/json/i.test(ctype)) {
      fail(`${host}${path} expected application/json 404 (not soft HTML); got ${ctype || '(missing)'}`);
    }
    if (/<!DOCTYPE|<html[\s>]/i.test(text)) {
      fail(`${host}${path} soft HTML 404 body (must be JSON)`);
    }
    try {
      JSON.parse(text);
    } catch {
      fail(`${host}${path} body must be JSON`);
    }
    console.log(`  ${path}: 404 application/json OK`);
  }

  // Sitemap sample locs reachable on this host
  {
    const { text: sm } = await fetchWithRetry(`${host}/sitemap.xml`);
    const locs = [...sm.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
    if (locs.length < 10) fail(`${host}/sitemap.xml expected ≥10 locs got ${locs.length}`);
    const sample = locs.filter((u) => u.includes('/en/')).slice(0, 5);
    for (const loc of sample) {
      const path = loc.replace(/^https?:\/\/[^/]+/, '') || '/';
      const { res } = await fetchWithRetry(`${host}${path}`);
      if (res.status !== 200) fail(`${host} sitemap loc ${path} expected 200 got ${res.status}`);
    }
    console.log(`  sitemap: ${locs.length} locs; sampled ${sample.length} /en/ URLs OK`);
  }

  let homeRelease = null;
  for (const path of SAMPLE_PATHS) {
    const { res, text } = await fetchWithRetry(`${host}${path}`);
    const title = titleOf(text);
    const h1 = h1Of(text);
    const bodyLen = appRootLen(text);
    const canonical = canonicalOf(text);
    const robots = robotsMeta(text);
    console.log(
      `  ${path}: status=${res.status} title="${title.slice(0, 48)}" h1="${h1.slice(0, 40)}" ` +
        `app-root=${bodyLen} canonical=${canonical || '(missing)'} robots=${robots || '(missing)'}`,
    );
    if (res.status !== 200) {
      fail(`${host}${path} expected 200 got ${res.status}`);
      continue;
    }
    if (!title) fail(`${host}${path} missing <title>`);
    if (!h1) fail(`${host}${path} missing H1`);
    if (bodyLen < 40) fail(`${host}${path} empty JS-off body (app-root=${bodyLen})`);
    if (!canonical) fail(`${host}${path} missing canonical`);
    else if (!canonical.startsWith(CANONICAL_ORIGIN)) {
      fail(
        `${host}${path} canonical must use apex origin ${CANONICAL_ORIGIN} (got ${canonical})`,
      );
    }
    if (robots && /noindex/i.test(robots)) {
      fail(`${host}${path} unexpected noindex on marketing page (${robots})`);
    }
    if (path === '/en') homeRelease = extractRelease(text);
  }

  // Real 404
  {
    const missing = '/en/this-page-definitely-missing-seo-502';
    const { res, text } = await fetchWithRetry(`${host}${missing}`);
    const h1 = h1Of(text);
    console.log(`  ${missing}: status=${res.status} h1="${h1.slice(0, 40)}"`);
    if (res.status !== 404) fail(`${host}${missing} expected 404 got ${res.status}`);
  }

  // Crawler vs normal on /en
  {
    const normal = await fetchWithRetry(`${host}/en`);
    const bot = await fetchWithRetry(`${host}/en`, {
      headers: { 'User-Agent': GOOGLEBOT },
    });
    const nTitle = titleOf(normal.text);
    const bTitle = titleOf(bot.text);
    const nH1 = h1Of(normal.text);
    const bH1 = h1Of(bot.text);
    console.log(`  UA check: normal title="${nTitle.slice(0, 40)}" bot title="${bTitle.slice(0, 40)}"`);
    if (nTitle !== bTitle) fail(`${host}/en Googlebot title differs from normal UA`);
    if (nH1 !== bH1) fail(`${host}/en Googlebot H1 differs from normal UA`);
    if (appRootLen(bot.text) < 40) fail(`${host}/en Googlebot saw empty app-root`);
  }

  if (homeRelease) {
    console.log(
      `  release: version=${homeRelease.version || '(none)'} commit=${homeRelease.commit || '(none)'}`,
    );
    if (EXPECTED_VERSION) {
      if (homeRelease.version !== EXPECTED_VERSION) {
        fail(
          `${host} version expected ${EXPECTED_VERSION} got ${homeRelease.version || '(missing)'}`,
        );
      }
    }
    if (EXPECTED_COMMIT) {
      const got = homeRelease.commit;
      if (!got) {
        fail(`${host} missing landing commit hash (expected ${EXPECTED_COMMIT})`);
      } else if (!EXPECTED_COMMIT.startsWith(got) && !got.startsWith(EXPECTED_COMMIT)) {
        fail(`${host} commit expected prefix ${EXPECTED_COMMIT} got ${got}`);
      }
    }
  }

  return homeRelease;
}

function runPrerenderSmoke(apexHost) {
  return new Promise((resolve, reject) => {
    const script = join(__dirname, 'test-seo-prerender.mjs');
    console.log(`\n=== STRICT_404 prerender smoke → ${apexHost} ===`);
    const child = spawn(process.execPath, [script], {
      cwd: join(__dirname, '..'),
      stdio: 'inherit',
      env: {
        ...process.env,
        BASE_URL: apexHost,
        STRICT_404: '1',
        SEO_FEATURE_LIMIT: String(FEATURE_LIMIT),
      },
    });
    child.on('error', reject);
    child.on('exit', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`test-seo-prerender.mjs exited ${code}`));
    });
  });
}

async function main() {
  console.log('SEO production acceptance gate (#513)');
  console.log('Hosts:', HOSTS.join(', '));
  console.log('Canonical origin:', CANONICAL_ORIGIN);
  if (EXPECTED_COMMIT) console.log('Expected commit:', EXPECTED_COMMIT);
  if (EXPECTED_VERSION) console.log('Expected version:', EXPECTED_VERSION);

  for (const host of HOSTS) {
    if (isWwwAliasHost(host)) {
      await checkWwwRedirectHost(host);
    } else {
      await checkHost(host);
    }
  }

  const apex = HOSTS.find((h) => h === CANONICAL_ORIGIN) || HOSTS.find((h) => !isWwwAliasHost(h)) || HOSTS[0];

  if (NEST_PRERENDER) {
    try {
      await runPrerenderSmoke(apex);
    } catch (err) {
      fail(String(err.message || err));
    }
  } else {
    console.log(
      '\nSkipping nested tip-of-tree prerender smoke (default). ' +
        'Set SEO_RUN_PRERENDER_SMOKE=1 after localized/canonical slices are live; ' +
        'use npm run test:seo-js-off for tip assertions against the build.',
    );
  }

  if (failed) {
    console.error('\nSEO production acceptance: FAILED');
    process.exit(1);
  }
  console.log('\nSEO production acceptance: OK');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
