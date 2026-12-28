#!/usr/bin/env node
/**
 * Smoke: public booking accepts /{slug}/book and numeric /book/{id} (#415).
 * Also checks mobile Arabic month-calendar weekday headers stay in seven columns (#682).
 *
 * Usage (from front/):
 *   BASE_URL=http://127.0.0.1:4202 npm run test:public-book-slug
 */
import { isHeadless } from './puppeteer-headless.mjs';
import { existsSync } from 'fs';
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  (existsSync('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    : existsSync('/usr/bin/chromium-browser')
      ? '/usr/bin/chromium-browser'
      : existsSync('/snap/bin/chromium')
        ? '/snap/bin/chromium'
        : '/usr/bin/google-chrome');

async function resolveBase() {
  if (process.env.BASE_URL) return process.env.BASE_URL.replace(/\/$/, '');
  for (const port of [4203, 4202, 4200]) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/`, {
        method: 'head',
        signal: AbortSignal.timeout(1500),
      });
      if (res.ok || res.status === 304) return `http://127.0.0.1:${port}`;
    } catch {
      /* try next */
    }
  }
  return 'http://127.0.0.1:4202';
}

async function main() {
  const BASE = await resolveBase();
  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: isHeadless(),
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();
  page.setDefaultTimeout(45000);

  const apiRes = await fetch(`${BASE}/api/public/tenants/1`);
  if (!apiRes.ok) throw new Error(`GET /public/tenants/1 → ${apiRes.status}`);
  const apiBody = await apiRes.json();
  const slug = (apiBody.public_slug || '').trim();
  if (!slug) throw new Error('tenant 1 missing public_slug');
  console.log(`slug=${slug}`);

  await page.goto(`${BASE}/${slug}/book`, { waitUntil: 'networkidle0' });
  await page.waitForSelector('[data-testid="public-guest-header"]');
  await page.waitForSelector('[data-testid="book-hero-cta"], #book-form, #book-form-card');
  const slugUrl = page.url();
  if (!slugUrl.includes(`/${slug}/book`)) {
    throw new Error(`expected /${slug}/book, got ${slugUrl}`);
  }
  console.log('PASS slug book URL loads');

  await page.goto(`${BASE}/book/1`, { waitUntil: 'networkidle0' });
  await page.waitForSelector('[data-testid="public-guest-header"]');
  await new Promise((r) => setTimeout(r, 1000));
  const afterId = page.url();
  if (!afterId.includes(`/${slug}/book`) && !afterId.includes('/book/1')) {
    throw new Error(`unexpected URL after numeric open: ${afterId}`);
  }
  console.log(`PASS numeric /book/1 (url=${afterId})`);

  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  await page.goto(`${BASE}/book/1`, { waitUntil: 'networkidle0' });
  await page.waitForSelector('.book-month-weekday', { timeout: 25000 });
  await page.waitForSelector('select.language-select', { timeout: 15000 });
  await page.select('select.language-select', 'ar');
  await page.waitForFunction(() => document.documentElement.dir === 'rtl', { timeout: 10000 });
  await new Promise((r) => setTimeout(r, 600));
  const arLayout = await page.evaluate(() => {
    const headers = [...document.querySelectorAll('.book-month-weekday')];
    const days = [...document.querySelectorAll('.book-month-day')];
    const headerRects = headers.map((el) => el.getBoundingClientRect());
    const firstDay = days[0]?.getBoundingClientRect();
    const widths = headerRects.map((r) => r.width);
    const maxW = Math.max(...widths);
    const minW = Math.min(...widths);
    let overlap = 0;
    for (let i = 0; i < headerRects.length; i++) {
      for (let j = i + 1; j < headerRects.length; j++) {
        const a = headerRects[i];
        const b = headerRects[j];
        overlap = Math.max(overlap, Math.min(a.right, b.right) - Math.max(a.left, b.left));
      }
    }
    const labels = headers.map((el) => (el.textContent || '').trim());
    return {
      count: headers.length,
      labels,
      minW,
      maxW,
      overlap,
      firstDayWidth: firstDay?.width ?? 0,
      longArabic: labels.some((t) => t.length > 4),
    };
  });
  if (arLayout.count !== 7) {
    throw new Error(`Arabic calendar expected 7 weekday headers, got ${arLayout.count}`);
  }
  if (arLayout.maxW - arLayout.minW > 2) {
    throw new Error(
      `Arabic weekday headers are not equal columns (min=${arLayout.minW.toFixed(1)} max=${arLayout.maxW.toFixed(1)})`
    );
  }
  if (arLayout.overlap > 1) {
    throw new Error(`Arabic weekday headers overlap by ${arLayout.overlap.toFixed(1)}px`);
  }
  if (arLayout.longArabic) {
    throw new Error(`Arabic weekday headers still use long labels: ${arLayout.labels.join('|')}`);
  }
  console.log(`PASS Arabic mobile weekday headers (${arLayout.labels.join(' ')})`);

  await browser.close();
  console.log('OK public-book slug smoke');
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
