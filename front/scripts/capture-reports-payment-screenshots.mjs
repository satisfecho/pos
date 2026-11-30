#!/usr/bin/env node
/**
 * Capture Reports overview + By payment method (#470) for docs/screenshots.
 *
 * Usage (repo root, app up):
 *   LOGIN_EMAIL=... LOGIN_PASSWORD=... node front/scripts/capture-reports-payment-screenshots.mjs
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
import { existsSync, readFileSync, mkdirSync } from 'fs';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(__dirname, '../..');
const outDir = join(repoRoot, 'docs', 'screenshots');

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

function loadEnv() {
  for (const name of ['.env', 'config.env']) {
    const envPath = join(repoRoot, name);
    if (!existsSync(envPath)) continue;
    try {
      readFileSync(envPath, 'utf8').split('\n').forEach((line) => {
        const m = line.match(/^([^#=]+)=(.*)$/);
        if (m && !process.env[m[1].trim()]) {
          process.env[m[1].trim()] = m[2].trim().replace(/^["']|["']$/g, '');
        }
      });
    } catch (_) {}
  }
}
loadEnv();

const VIEWPORT = { width: 1280, height: 900 };

async function detectBaseUrl() {
  let baseUrl = process.env.BASE_URL;
  if (baseUrl) return baseUrl.replace(/\/$/, '');
  for (const port of [4202, 4203, 4200]) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/`, {
        method: 'head',
        signal: AbortSignal.timeout(2000),
      });
      if (res.ok || res.status < 500) return `http://127.0.0.1:${port}`;
    } catch (_) {}
  }
  return 'http://127.0.0.1:4202';
}

async function main() {
  const loginEmail = process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL;
  const loginPassword = process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD;
  if (!loginEmail || !loginPassword) {
    console.error('LOGIN_EMAIL and LOGIN_PASSWORD (or DEMO_LOGIN_*) are required.');
    process.exit(1);
  }
  mkdirSync(outDir, { recursive: true });
  const baseUrl = await detectBaseUrl();
  console.log('BASE_URL=', baseUrl);

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: isHeadless(),
    defaultViewport: VIEWPORT,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();
  await page.setViewport(VIEWPORT);

  await page.goto(new URL('/login', baseUrl).href, { waitUntil: 'networkidle2', timeout: 20000 });
  await page.type('input[type="email"]', loginEmail);
  await page.type('input[type="password"]', loginPassword);
  const submitBtn = await page.$('button[type="submit"]');
  if (submitBtn) await submitBtn.click();
  await new Promise((r) => setTimeout(r, 4000));
  if (page.url().includes('/login')) {
    throw new Error('Staff login failed');
  }

  await page.goto(new URL('/reports', baseUrl).href, { waitUntil: 'networkidle2', timeout: 30000 });
  await page.waitForSelector('[data-testid="reports-page"]', { timeout: 15000 });

  // Demo paid sales may be older than the default last-30-days window.
  // Set an explicit ~1 year range so cash/TPV (#470) sections render.
  const today = new Date();
  const from = new Date(today.getFullYear() - 1, today.getMonth(), today.getDate());
  const fmt = (d) =>
    `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const fromStr = fmt(from);
  const toStr = fmt(today);
  await page.$$eval(
    '.date-range input[type="date"]',
    (inputs, fromVal, toVal) => {
      const setDate = (el, val) => {
        if (!el) return;
        const proto = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
        proto?.set?.call(el, val);
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
      };
      setDate(inputs[0], fromVal);
      setDate(inputs[1], toVal);
    },
    fromStr,
    toStr,
  );
  const refreshBtn = await page.$('.header-actions .btn-primary, .page-header .btn-primary');
  if (refreshBtn) await refreshBtn.click();
  await page.waitForFunction(
    () => !!document.querySelector('[data-testid="reports-by-payment-method"]'),
    { timeout: 25000 },
  ).catch(() => {});
  await new Promise((r) => setTimeout(r, 1500));

  const overviewPath = join(outDir, 'reports.png');
  await page.screenshot({ path: overviewPath, fullPage: true });
  console.log('saved:', overviewPath);

  const paySection = await page.$('[data-testid="reports-by-payment-method"]');
  if (!paySection) {
    console.warn(
      'WARN: [data-testid="reports-by-payment-method"] not found. Overview saved only. Seed paid orders with payment legs, then re-run.',
    );
  } else {
    await paySection.scrollIntoViewIfNeeded();
    await new Promise((r) => setTimeout(r, 500));
    const cropPath = join(outDir, 'reports-payment-method.png');
    await paySection.screenshot({ path: cropPath });
    console.log('saved:', cropPath);
  }

  await browser.close();
  console.log('done');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
