#!/usr/bin/env node
/**
 * Puppeteer smoke: public /news list + one post detail, plus footer News scroll-to-top.
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:14202 npm run test:news --prefix front
 *   node front/scripts/test-news.mjs
 *
 * Env: BASE_URL, HEADLESS (default headless; 0/false/no = visible),
 *      PUPPETEER_EXECUTABLE_PATH
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  (process.platform === 'linux'
    ? '/usr/bin/chromium-browser'
    : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');

const SAMPLE_SLUG = '2026-12-05-weekly-features-roundup';

async function scrollToFooter(page) {
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await new Promise((r) => setTimeout(r, 250));
}

async function newsTitleViewport(page) {
  return page.evaluate(() => {
    const title = document.querySelector('[data-testid="news-title"]');
    const rect = title ? title.getBoundingClientRect() : null;
    return {
      url: location.pathname,
      scrollY: Math.round(window.scrollY),
      titleVisible: !!(rect && rect.top >= 0 && rect.bottom > 0 && rect.top < window.innerHeight),
      titleTop: rect ? Math.round(rect.top) : null,
    };
  });
}

async function waitForNewsTitleInView(page) {
  await page.waitForSelector('[data-testid="news-page"]', { timeout: 15000 });
  await page.waitForSelector('[data-testid="news-title"]', { timeout: 10000 });
  await page.waitForFunction(
    () => {
      const title = document.querySelector('[data-testid="news-title"]');
      if (!title) return false;
      const rect = title.getBoundingClientRect();
      return rect.top >= 0 && rect.bottom > 0 && rect.top < window.innerHeight && window.scrollY < 120;
    },
    { timeout: 8000 },
  );
}

async function assertFooterNewsScrollsToTop(page, baseUrl, fromPath) {
  await page.goto(new URL(fromPath, baseUrl).href, {
    waitUntil: 'networkidle2',
    timeout: 20000,
  });
  await page.waitForSelector('[data-testid="landing-news"]', { timeout: 15000 });
  await scrollToFooter(page);
  const before = await page.evaluate(() => Math.round(window.scrollY));
  if (before < 80) throw new Error(`Expected to scroll ${fromPath} to the footer, scrollY=${before}`);
  await page.click('[data-testid="landing-news"]');
  await waitForNewsTitleInView(page);
  const after = await newsTitleViewport(page);
  console.log(`   from ${fromPath}:`, after);
  if (!after.titleVisible || after.scrollY > 80) {
    throw new Error(`Footer News from ${fromPath} left the news title out of view`);
  }
}

async function resolveBaseUrl() {
  if (process.env.BASE_URL) return process.env.BASE_URL.replace(/\/$/, '');
  for (const port of [14202, 4203, 4202, 4200]) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/`, {
        method: 'head',
        signal: AbortSignal.timeout(1500),
      });
      if (res.ok || res.status < 500) return `http://127.0.0.1:${port}`;
    } catch (_) {}
  }
  return 'http://127.0.0.1:4202';
}

async function main() {
  const baseUrl = await resolveBaseUrl();
  const headless = isHeadless();
  console.log('BASE_URL:', baseUrl);
  console.log('Headless:', headless);
  console.log('---');

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    defaultViewport: headless ? { width: 1280, height: 720 } : null,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });

  const page = await browser.newPage();
  const pageErrors = [];
  const badResponses = [];
  page.on('pageerror', (err) => pageErrors.push(err.message));
  page.on('response', (res) => {
    const u = res.url();
    if (!u.includes('/news')) return;
    if (res.status() >= 400) badResponses.push(`${res.status()} ${u}`);
  });

  try {
    console.log('1. Loading /news ...');
    await page.goto(new URL('/news', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('[data-testid="news-page"]', { timeout: 15000 });
    await page.waitForSelector('[data-testid="news-title"]', { timeout: 10000 });
    await page.waitForSelector('[data-testid="news-list"]', { timeout: 10000 });

    const list = await page.evaluate(() => {
      const title = (document.querySelector('[data-testid="news-title"]')?.textContent || '').trim();
      const items = document.querySelectorAll('[data-testid="news-list"] li').length;
      const rawKey = title.includes('NEWS_PAGE.');
      return { title, items, rawKey };
    });
    console.log('   title:', list.title);
    console.log('   items:', list.items);
    if (!list.title || list.rawKey) throw new Error('News title missing or untranslated');
    if (list.items < 1) throw new Error('Expected at least one news item');

    console.log('2. Clicking first list article ...');
    const firstHref = await page.$eval('[data-testid^="news-item-"]', (a) => a.getAttribute('href') || '');
    console.log('   list href:', firstHref);
    if (!firstHref.includes('/news/')) throw new Error('List link missing /news/ path: ' + firstHref);
    await Promise.all([
      page.waitForNavigation({ waitUntil: 'networkidle2', timeout: 20000 }),
      page.click('[data-testid^="news-item-"]'),
    ]);
    await page.waitForSelector('[data-testid="news-detail-page"]', { timeout: 15000 });
    await page.waitForSelector('[data-testid="news-detail-body"]', { timeout: 10000 });

    const clicked = await page.evaluate(() => {
      const title = (document.querySelector('[data-testid="news-detail-title"]')?.textContent || '').trim();
      const body = (document.querySelector('[data-testid="news-detail-body"]')?.textContent || '').trim();
      const notFound = /not found/i.test(title);
      return { title, bodyLen: body.length, notFound, url: location.pathname };
    });
    console.log('   after click:', clicked.url);
    console.log('   detail title:', clicked.title.slice(0, 80));
    console.log('   body length:', clicked.bodyLen);
    if (clicked.notFound || !clicked.title || clicked.bodyLen < 40) {
      throw new Error('Click from list did not open article body');
    }

    console.log('3. Direct load post', SAMPLE_SLUG, '...');
    await page.goto(new URL(`/news/${SAMPLE_SLUG}`, baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('[data-testid="news-detail-page"]', { timeout: 15000 });
    await page.waitForSelector('[data-testid="news-detail-body"]', { timeout: 10000 });

    const detail = await page.evaluate(() => {
      const title = (document.querySelector('[data-testid="news-detail-title"]')?.textContent || '').trim();
      const body = (document.querySelector('[data-testid="news-detail-body"]')?.textContent || '').trim();
      return { title, bodyLen: body.length };
    });
    console.log('   detail title:', detail.title.slice(0, 80));
    console.log('   body length:', detail.bodyLen);
    if (!detail.title || detail.bodyLen < 40) throw new Error('News detail body too short');

    console.log('4. Static markdown must not locale-redirect (#569) ...');
    const mdUrl = new URL(`/news/${SAMPLE_SLUG}.md`, baseUrl).href;
    const mdRes = await fetch(mdUrl, { redirect: 'manual' });
    const mdLoc = mdRes.headers.get('location') || '';
    console.log('   markdown status:', mdRes.status, mdLoc ? `location=${mdLoc}` : '');
    if (mdRes.status >= 300 && mdRes.status < 400 && /\/(en|de|es)\/news\//.test(mdLoc)) {
      throw new Error('Markdown was locale-redirected (breaks detail fetch): ' + mdLoc);
    }
    if (!(mdRes.status === 200 || (mdRes.status >= 300 && mdRes.status < 400))) {
      // ng serve returns 200; prod nginx must return 200 (not 301 to /en/…). Allow other 3xx only if not locale.
      throw new Error('Unexpected markdown HTTP status: ' + mdRes.status);
    }
    if (mdRes.status === 200) {
      const mdText = await mdRes.text();
      if (!mdText.trimStart().startsWith('#')) {
        throw new Error('Markdown response is not markdown (SPA shell?)');
      }
    }

    console.log('5. Footer News from scrolled landing must show the list from the top (#683) ...');
    await assertFooterNewsScrollsToTop(page, baseUrl, '/');

    console.log('6. Footer News from scrolled /features must show the list from the top ...');
    await assertFooterNewsScrollsToTop(page, baseUrl, '/features');

    console.log('7. Same-URL footer News on /news must return to the top ...');
    await page.goto(new URL('/news', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('[data-testid="news-page"]', { timeout: 15000 });
    await page.waitForSelector('[data-testid="landing-news"]', { timeout: 10000 });
    await scrollToFooter(page);
    await page.click('[data-testid="landing-news"]');
    await waitForNewsTitleInView(page);
    const sameUrl = await newsTitleViewport(page);
    console.log('   same-URL:', sameUrl);
    if (!sameUrl.titleVisible || sameUrl.scrollY > 80) {
      throw new Error('Same-URL footer News did not scroll to the news title');
    }

    console.log('8. Marketing fragment /#guests still lands on the guests section ...');
    await page.goto(new URL('/news', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('a[href*="#guests"]', { timeout: 10000 });
    await Promise.all([
      page.waitForSelector('#guests', { timeout: 15000 }),
      page.click('a[href*="#guests"]'),
    ]);
    await page.waitForFunction(
      () => {
        const el = document.getElementById('guests');
        if (!el) return false;
        const top = el.getBoundingClientRect().top;
        return top < window.innerHeight && top > -80;
      },
      { timeout: 8000 },
    );
    const guests = await page.evaluate(() => {
      const el = document.getElementById('guests');
      const top = el ? Math.round(el.getBoundingClientRect().top) : null;
      return { url: location.pathname + location.hash, guestsTop: top, scrollY: Math.round(window.scrollY) };
    });
    console.log('   guests fragment:', guests);
    if (guests.guestsTop == null || guests.guestsTop > 200 || guests.scrollY < 80) {
      throw new Error('Landing #guests fragment did not scroll to the guests section');
    }

    if (pageErrors.length) throw new Error('pageerror: ' + pageErrors.join(' | '));
    if (badResponses.length) throw new Error('bad HTTP: ' + badResponses.join(' | '));

    console.log('---');
    console.log('PASS: /news list, click→detail, markdown static, and footer News scroll-to-top OK');
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error('FAIL:', err.message || err);
  process.exit(1);
});
