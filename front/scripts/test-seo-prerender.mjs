#!/usr/bin/env node
/**
 * SEO prerender / crawl smoke (#502 / #503).
 *
 * Checks that marketing URLs return HTML with page-specific title and an H1
 * inside the first response (JS-off), that robots/sitemap are not SPA HTML,
 * that sitemap lists core paths, and that unknown marketing paths are HTTP 404
 * (when the server is nginx/prod-like or serve:seo-static; ng serve may still
 * be 200 + Angular 404).
 *
 *   BASE_URL=http://127.0.0.1:8765 STRICT_404=1 node scripts/test-seo-prerender.mjs
 *   BASE_URL=https://satisfecho.de STRICT_404=1 node scripts/test-seo-prerender.mjs
 */
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
void __dirname;

const BASE = (process.env.BASE_URL || 'http://127.0.0.1:14202').replace(/\/$/, '');
const STRICT_404 = /^(1|true|yes)$/i.test(process.env.STRICT_404 || '');

const CORE = [
  { path: '/', titlePart: 'Satisfecho POS', h1Part: 'Reduce your application costs' },
  { path: '/features', titlePart: 'Restaurant POS features', h1Part: 'Everything Satisfecho offers' },
  { path: '/pricing', titlePart: 'Pricing', h1Part: 'Try free' },
  { path: '/about', titlePart: 'About Satisfecho', h1Part: 'About Satisfecho' },
  { path: '/news', titlePart: 'News', h1Part: 'News' },
  { path: '/terms', titlePart: 'Terms of service', h1Part: 'Terms of service' },
];

function stripTags(s) {
  return s.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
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
  console.log('SEO prerender smoke against', BASE, STRICT_404 ? '(STRICT_404)' : '');

  for (const page of CORE) {
    const { res, text } = await fetchText(page.path);
    if (res.status !== 200) {
      fail(`${page.path} expected 200 got ${res.status}`);
      continue;
    }
    const title = (text.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || '';
    const h1 = stripTags((text.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || '');
    const appInner = ((text.match(/<app-root[^>]*>([\s\S]*?)<\/app-root>/i) || [])[1] || '').trim();
    const metaDesc = ((text.match(/<meta[^>]+name=["']description["'][^>]*>/i) || [])[0] || '');
    console.log(
      `  ${page.path}: status=${res.status} title="${title.slice(0, 60)}" h1="${h1.slice(0, 60)}" app-root=${appInner.length}`,
    );
    if (!title.includes(page.titlePart)) {
      fail(`${page.path} title missing "${page.titlePart}" (got "${title.slice(0, 80)}")`);
    }
    if (appInner.length < 40) {
      fail(`${page.path} app-root looks empty (JS-required shell) length=${appInner.length}`);
    }
    if (!h1.includes(page.h1Part)) {
      fail(`${page.path} H1 missing "${page.h1Part}" (got "${h1.slice(0, 80)}")`);
    }
    if (!/content=/i.test(metaDesc)) {
      fail(`${page.path} missing meta description`);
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
  for (const needle of ['/pricing', '/features', '/news', '/about', '/manual-usuario']) {
    if (!sm.includes(needle)) fail(`sitemap missing ${needle}`);
  }
  if (/<loc>[^<]*\/blog<\/loc>/.test(sm)) fail('sitemap must not list /blog alias');

  const missing = '/this-page-definitely-missing-seo-502';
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

  // /blog should redirect to /news on prod-like servers (301); allow 200 news content if followed elsewhere
  const blog = await fetchText('/blog');
  console.log(`  /blog: status=${blog.res.status} location=${blog.res.headers.get('location') || ''}`);
  if (STRICT_404) {
    if (blog.res.status !== 301 && blog.res.status !== 302) {
      fail(`/blog expected redirect to /news got ${blog.res.status}`);
    } else {
      const loc = blog.res.headers.get('location') || '';
      if (!/\/news\/?$/.test(loc.replace(BASE, ''))) {
        fail(`/blog redirect location should be /news (got "${loc}")`);
      }
    }
  }

  // Same content for Googlebot (no cloaking)
  const { text: gb } = await fetchText('/', {
    headers: { 'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)' },
  });
  const { text: normal } = await fetchText('/');
  const gbH1 = stripTags((gb.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || '');
  const nH1 = stripTags((normal.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || [])[1] || '');
  if (gbH1 !== nH1) fail('Googlebot H1 differs from normal UA (cloaking?)');

  if (process.exitCode) {
    console.error('\nSEO prerender smoke: FAILED');
    process.exit(1);
  }
  console.log('\nSEO prerender smoke: OK');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
