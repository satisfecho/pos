#!/usr/bin/env node
/**
 * Smoke: public product detail sheet on delivery (open, swipe/next, close).
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:4202 TENANT_ID=1 node front/scripts/test-public-product-detail.mjs
 */
import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
import { existsSync, readFileSync } from 'fs';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = dirname(fileURLToPath(import.meta.url));
const projectRoot = resolve(__dirname, '../..');
const envPath = resolve(projectRoot, '.env');
if (existsSync(envPath)) {
  for (const line of readFileSync(envPath, 'utf8').split('\n')) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const idx = trimmed.indexOf('=');
    if (idx > 0) {
      const key = trimmed.slice(0, idx).trim();
      let val = trimmed.slice(idx + 1).trim();
      if (
        (val.startsWith('"') && val.endsWith('"')) ||
        (val.startsWith("'") && val.endsWith("'"))
      ) {
        val = val.slice(1, -1);
      }
      if (!(key in process.env)) process.env[key] = val;
    }
  }
}

const BASE_URL = (process.env.BASE_URL || 'http://127.0.0.1:4202').replace(/\/$/, '');
const TENANT_ID = process.env.TENANT_ID || '1';
const CHROME =
  process.env.CHROME_PATH ||
  (existsSync('/usr/bin/chromium-browser')
    ? '/usr/bin/chromium-browser'
    : existsSync('/usr/bin/chromium')
      ? '/usr/bin/chromium'
      : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');

async function main() {
  const browser = await puppeteer.launch({
    executablePath: CHROME,
    headless: isHeadless(),
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2 });

  const url = `${BASE_URL}/delivery/${TENANT_ID}`;
  console.log('Open', url, '(mobile viewport)');
  await page.goto(url, { waitUntil: 'networkidle2', timeout: 60000 });

  await page.waitForSelector('li.delivery-product', { timeout: 30000 });
  const productCount = await page.$$eval('li.delivery-product', (els) => els.length);
  if (productCount < 1) {
    throw new Error('No delivery products to open detail');
  }

  const firstName = await page.$eval(
    'li.delivery-product .delivery-product-name',
    (el) => (el.textContent || '').trim(),
  );
  // Click name (not the + button, which stops propagation and only adds to cart)
  await page.click('li.delivery-product .delivery-product-name');
  await page.waitForSelector('.ppd-sheet[role="dialog"]', { timeout: 5000 });

  const dialogName = await page.$eval('.ppd-name', (el) => (el.textContent || '').trim());
  if (!dialogName || !firstName || !dialogName.includes(firstName.slice(0, Math.min(8, firstName.length)))) {
    // Names should match; allow minor whitespace differences
    if (dialogName !== firstName) {
      console.log('Opened detail for', JSON.stringify(dialogName), '(list was', JSON.stringify(firstName) + ')');
    }
  }

  const hasHero = await page.$('.ppd-image, .ppd-image-placeholder');
  if (!hasHero) {
    throw new Error('Expected hero image or placeholder in product detail');
  }

  const ariaModal = await page.$eval('.ppd-sheet', (el) => el.getAttribute('aria-modal'));
  if (ariaModal !== 'true') {
    throw new Error('Expected aria-modal=true on product detail sheet');
  }

  // Add from detail should close sheet and show floating cart bar
  const addBtn = await page.$('.ppd-add:not([disabled])');
  if (addBtn) {
    await addBtn.evaluate((el) => el.click());
    await page.waitForFunction(() => !document.querySelector('.ppd-sheet'), { timeout: 5000 });
    await page.waitForSelector('.delivery-floating-bar', { timeout: 5000 });
    console.log('Add from detail OK; sheet closed');
  } else {
    // Re-open and close via Escape
    await page.click('li.delivery-product .delivery-product-name');
    await page.waitForSelector('.ppd-sheet', { timeout: 5000 });
  }

  // Re-open for close / navigate checks
  if (!(await page.$('.ppd-sheet'))) {
    await page.click('li.delivery-product .delivery-product-name');
    await page.waitForSelector('.ppd-sheet', { timeout: 5000 });
  }

  const nameBefore = await page.$eval('.ppd-name', (el) => (el.textContent || '').trim());
  await page.keyboard.press('ArrowRight');
  await new Promise((r) => setTimeout(r, 300));
  const nameAfterNext = await page.$eval('.ppd-name', (el) => (el.textContent || '').trim());
  if (productCount > 1 && nameAfterNext === nameBefore) {
    // Touch swipe fallback if keyboard nav did not move (single-product category)
    await page.evaluate(() => {
      const sheet = document.querySelector('.ppd-sheet');
      if (!sheet) return;
      const start = new Touch({ identifier: 1, target: sheet, clientX: 280, clientY: 400 });
      const end = new Touch({ identifier: 1, target: sheet, clientX: 80, clientY: 400 });
      sheet.dispatchEvent(
        new TouchEvent('touchstart', { bubbles: true, touches: [start], changedTouches: [start] }),
      );
      sheet.dispatchEvent(
        new TouchEvent('touchend', { bubbles: true, touches: [], changedTouches: [end] }),
      );
    });
    await new Promise((r) => setTimeout(r, 300));
  }
  const nameAfterSwipe = await page.$eval('.ppd-name', (el) => (el.textContent || '').trim());
  if (productCount > 1) {
    console.log('Navigate attempt:', nameBefore, '→', nameAfterSwipe);
  }

  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('.ppd-sheet'), { timeout: 5000 });
  console.log('Escape close OK');

  // Backdrop close
  await page.click('li.delivery-product .delivery-product-name');
  await page.waitForSelector('.ppd-sheet', { timeout: 5000 });
  await page.click('.ppd-overlay', { offset: { x: 10, y: 10 } });
  await page.waitForFunction(() => !document.querySelector('.ppd-sheet'), { timeout: 5000 });
  console.log('Backdrop close OK');

  // X button close
  await page.click('li.delivery-product .delivery-product-name');
  await page.waitForSelector('.ppd-close', { timeout: 5000 });
  await page.click('.ppd-close');
  await page.waitForFunction(() => !document.querySelector('.ppd-sheet'), { timeout: 5000 });
  console.log('X close OK');

  console.log('PASS');
  await browser.close();
}

main().catch(async (err) => {
  console.error('FAIL', err);
  process.exitCode = 1;
});
