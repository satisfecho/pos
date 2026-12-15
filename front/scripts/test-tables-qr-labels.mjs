#!/usr/bin/env node
/**
 * Puppeteer smoke: table QR cards show distinct human-readable labels and platform host (#498).
 * Logs in, opens /tables (tiles), asserts at least two QR cards with different labels and
 * a platform host matching the page origin host.
 *
 * Env (or .env): BASE_URL, LOGIN_EMAIL / LOGIN_PASSWORD (or DEMO_*), TENANT_ID, HEADLESS
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
import { readFileSync, existsSync } from 'fs';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = dirname(fileURLToPath(import.meta.url));
const projectRoot = resolve(__dirname, '../..');
const envPath = resolve(projectRoot, '.env');
if (existsSync(envPath)) {
  const content = readFileSync(envPath, 'utf8');
  for (const line of content.split('\n')) {
    const trimmed = line.trim();
    if (trimmed && !trimmed.startsWith('#')) {
      const idx = trimmed.indexOf('=');
      if (idx > 0) {
        const key = trimmed.slice(0, idx).trim();
        let val = trimmed.slice(idx + 1).trim();
        if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
          val = val.slice(1, -1);
        }
        if (!(key in process.env)) process.env[key] = val;
      }
    }
  }
}

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

async function main() {
  let baseUrl = process.env.BASE_URL;
  if (!baseUrl) {
    for (const port of [4203, 4202, 4200]) {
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
    baseUrl = baseUrl || 'http://satisfecho.de';
  }

  const headless = isHeadless();
  const loginEmail = process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL;
  const loginPassword = process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD;
  const tenantId = process.env.TENANT_ID != null ? process.env.TENANT_ID : '1';

  if (!loginEmail || !loginPassword) {
    console.error('LOGIN_EMAIL and LOGIN_PASSWORD (or DEMO_*) are required.');
    process.exit(1);
  }

  const expectedHost = new URL(baseUrl).host;
  console.log('BASE_URL=', baseUrl, 'expectedHost=', expectedHost, 'headless=', headless);

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });

  try {
    const page = await browser.newPage();
    await page.setViewport({ width: 1280, height: 900 });

    const loginUrl = `${baseUrl.replace(/\/$/, '')}/login?tenant=${encodeURIComponent(tenantId)}`;
    await page.goto(loginUrl, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForSelector('input[type="email"], input[name="email"]', { timeout: 30000 });
    await page.type('input[type="email"], input[name="email"]', loginEmail, { delay: 10 });
    await page.type('input[type="password"], input[name="password"]', loginPassword, { delay: 10 });
    await Promise.all([
      page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }).catch(() => null),
      page.click('button[type="submit"]'),
    ]);

    await page.goto(`${baseUrl.replace(/\/$/, '')}/tables`, {
      waitUntil: 'domcontentloaded',
      timeout: 60000,
    });
    await page.waitForSelector('[data-testid="table-qr-card"], .qr-card', { timeout: 45000 });

    const tilesBtn = await page.$('[data-testid="view-mode-tiles"]');
    if (tilesBtn) await tilesBtn.click();

    await page.waitForSelector('[data-testid="qr-table-label"]', { timeout: 20000 });

    const result = await page.evaluate(() => {
      const cards = Array.from(document.querySelectorAll('[data-testid="table-qr-card"]'));
      const labels = cards
        .map((c) => c.querySelector('[data-testid="qr-table-label"] .qr-table-name')?.textContent?.trim() || '')
        .filter(Boolean);
      const hosts = cards
        .map((c) => c.querySelector('[data-testid="qr-platform-host"]')?.textContent?.trim() || '')
        .filter(Boolean);
      const branded = cards.filter((c) => c.querySelector('[data-testid="branded-qr"]')).length;
      const powered = cards
        .map((c) => c.querySelector('[data-testid="branded-qr-powered"]')?.textContent?.trim() || '')
        .filter(Boolean);
      const canvases = cards.filter((c) => c.querySelector('[data-testid="branded-qr"] canvas')).length;
      return { cardCount: cards.length, labels, hosts, branded, powered, canvases };
    });

    console.log(
      'QR cards:',
      result.cardCount,
      'labels:',
      result.labels.slice(0, 5),
      'hosts:',
      [...new Set(result.hosts)],
      'branded:',
      result.branded,
      'canvases:',
      result.canvases,
    );

    if (result.cardCount < 2) {
      throw new Error(`Expected at least 2 QR cards, got ${result.cardCount}`);
    }
    const uniqueLabels = new Set(result.labels);
    if (uniqueLabels.size < 2) {
      throw new Error(`Expected distinct QR table labels, got: ${JSON.stringify(result.labels)}`);
    }
    if (!result.hosts.length || result.hosts.some((h) => h !== expectedHost)) {
      throw new Error(
        `Platform host mismatch: expected ${expectedHost}, got ${JSON.stringify(result.hosts)}`,
      );
    }
    if (result.branded < 2 || result.canvases < 2) {
      throw new Error(
        `Expected branded QR canvases on cards: branded=${result.branded} canvases=${result.canvases}`,
      );
    }
    if (!result.powered.length || result.powered.some((t) => !/satisfecho\.de/i.test(t))) {
      throw new Error(`Expected powered-by satisfecho.de labels, got ${JSON.stringify(result.powered)}`);
    }

    console.log('OK: table QR labels, branded logo QR, powered-by, and platform host match', expectedHost);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
