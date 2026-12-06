#!/usr/bin/env node
/**
 * Puppeteer: Waiter floor (#520/#521) — read-only plan, upcoming reservations panel,
 * no QR/setup chrome, tap → staff orders.
 *
 * Usage (from repo root or front/):
 *   BASE_URL=http://127.0.0.1:14202 node front/scripts/test-waiter-floor.mjs
 *   BASE_URL=http://127.0.0.1:4202 HEADLESS=1 npm run test:waiter-floor --prefix front
 *
 * Env: LOGIN_EMAIL/PASSWORD or DEMO_* from .env, TENANT_ID default 1.
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
import { readFileSync, existsSync } from 'fs';
import { join, resolve } from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = resolve(fileURLToPath(import.meta.url), '..');
const repoRoot = resolve(__dirname, '..', '..');

function loadEnv() {
  const envPath = join(repoRoot, '.env');
  if (existsSync(envPath)) {
    try {
      readFileSync(envPath, 'utf8')
        .split('\n')
        .forEach((line) => {
          const m = line.match(/^([^#=]+)=(.*)$/);
          if (m && !process.env[m[1].trim()]) {
            process.env[m[1].trim()] = m[2].trim().replace(/^["']|["']$/g, '');
          }
        });
    } catch (_) {}
  }
}
loadEnv();

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  (existsSync('/usr/bin/chromium-browser')
    ? '/usr/bin/chromium-browser'
    : existsSync('/snap/bin/chromium')
      ? '/snap/bin/chromium'
      : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');

async function main() {
  let baseUrl = process.env.BASE_URL;
  if (!baseUrl) {
    for (const port of [14202, 4203, 4202, 4200]) {
      try {
        const res = await fetch(`http://127.0.0.1:${port}/`, {
          method: 'head',
          signal: AbortSignal.timeout(1500),
        });
        if (res.ok || res.status < 500) {
          baseUrl = `http://127.0.0.1:${port}`;
          break;
        }
      } catch (_) {}
    }
    baseUrl = baseUrl || 'http://localhost:4202';
  }

  const headless = isHeadless();
  const loginEmail =
    process.env.LOGIN_EMAIL ||
    process.env.ADMIN_EMAIL ||
    process.env.DEMO_LOGIN_EMAIL;
  const loginPassword =
    process.env.LOGIN_PASSWORD ||
    process.env.ADMIN_PASSWORD ||
    process.env.DEMO_LOGIN_PASSWORD;

  console.log('BASE_URL:', baseUrl);
  console.log('Headless:', headless);
  if (!loginEmail || !loginPassword) {
    console.error(
      'Credentials required: LOGIN_EMAIL/LOGIN_PASSWORD or DEMO_LOGIN_EMAIL/DEMO_LOGIN_PASSWORD in .env (tenant=1).'
    );
    process.exit(1);
  }
  const tenantId = process.env.TENANT_ID || process.env.LOGIN_TENANT_ID || '1';

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    defaultViewport: { width: 1280, height: 720 },
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });

  const page = await browser.newPage();
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  try {
    await page.goto(new URL('/login?tenant=' + tenantId, baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.type('input[type="email"]', loginEmail);
    await page.type('input[type="password"]', loginPassword);
    const submitBtn = await page.$('button[type="submit"]');
    if (submitBtn) {
      await submitBtn.click();
      await sleep(4000);
    }
    if (page.url().includes('/login')) {
      console.log('FAIL: Still on login (check credentials).');
      await browser.close();
      process.exit(1);
    }

    await page.goto(new URL('/waiter', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    if (!page.url().includes('/waiter')) {
      console.log('FAIL: Not on /waiter. url=', page.url());
      await browser.close();
      process.exit(1);
    }

    await page.waitForSelector('[data-testid="waiter-floor-root"]', { timeout: 15000 });
    const title = await page.$('[data-testid="waiter-floor-title"]');
    if (!title) {
      console.log('FAIL: Missing waiter floor title.');
      await browser.close();
      process.exit(1);
    }

    await page.waitForSelector('[data-testid="waiter-floor-reservations"]', { timeout: 15000 });
    const reservationsPanel = await page.$('[data-testid="waiter-floor-reservations"]');
    if (!reservationsPanel) {
      console.log('FAIL: Missing upcoming reservations panel (#521).');
      await browser.close();
      process.exit(1);
    }

    // No QR chrome / layout edit controls on this screen.
    const forbidden = await page.evaluate(() => {
      const qr = document.querySelector('qrcode, canvas.qr, [data-testid*="qr"], .table-qr, app-qrcode');
      const addTable = document.querySelector('[data-testid="tables-canvas-add-table-btn"]');
      const saveLayout = document.querySelector('[data-testid="tables-canvas-save-layout"]');
      const palette = document.querySelector('[data-testid="tables-canvas-shape-palette"]');
      return {
        qr: !!qr,
        addTable: !!addTable,
        saveLayout: !!saveLayout,
        palette: !!palette,
      };
    });
    if (forbidden.qr || forbidden.addTable || forbidden.saveLayout || forbidden.palette) {
      console.log('FAIL: Setup/QR chrome found on Waiter floor:', forbidden);
      await browser.close();
      process.exit(1);
    }

    const table = await page.$('[data-testid^="waiter-floor-table-"]');
    if (!table) {
      const emptyFloors = await page.$('[data-testid="waiter-floor-empty-floors"]');
      const emptyTables = await page.$('[data-testid="waiter-floor-empty-tables"]');
      if (emptyFloors || emptyTables) {
        console.log('WARN: No tables on Waiter floor (empty state). Pass for empty tenant; seed demo tables for full tap check.');
        console.log('PASS: Waiter floor loads without QR/setup chrome.');
        await browser.close();
        process.exit(0);
      }
      console.log('FAIL: No table groups and no empty-state marker.');
      await browser.close();
      process.exit(1);
    }

    // Capture the first /staff/orders navigation (orders page clears focus* params afterward).
    const navPromise = page.waitForFunction(
      () => location.pathname.includes('/staff/orders'),
      { timeout: 10000 }
    );
    let firstOrdersUrl = null;
    const onFrame = (frame) => {
      const u = frame.url();
      if (u.includes('/staff/orders') && !firstOrdersUrl) firstOrdersUrl = u;
    };
    page.on('framenavigated', onFrame);
    await table.click();
    await navPromise;
    await sleep(800);
    page.off('framenavigated', onFrame);
    const after = firstOrdersUrl || page.url();
    if (!String(after).includes('/staff/orders')) {
      console.log('FAIL: Tap table did not navigate to /staff/orders. url=', after);
      await browser.close();
      process.exit(1);
    }
    const u = new URL(after, baseUrl);
    const focusOrder = u.searchParams.get('focusOrder');
    const focusTableId = u.searchParams.get('focusTableId');
    const tableId = u.searchParams.get('table');
    // Deep-link uses focusOrder / focusTableId; orders then may strip those and keep table=.
    if (!focusOrder && !focusTableId && !tableId) {
      console.log('FAIL: Missing focusOrder/focusTableId/table on orders URL:', after);
      await browser.close();
      process.exit(1);
    }

    console.log('PASS: Waiter floor read-only + reservations panel; tap opened staff orders with', {
      focusOrder,
      focusTableId,
      tableId,
      after,
    });
    await browser.close();
    process.exit(0);
  } catch (err) {
    console.error('FAIL:', err);
    await browser.close();
    process.exit(1);
  }
}

main();
