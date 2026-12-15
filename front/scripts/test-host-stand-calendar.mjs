#!/usr/bin/env node
/**
 * Puppeteer: Host-stand multi-day calendar (#579) on /reservations?view=calendar.
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:4202 npm run test:host-stand-calendar --prefix front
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
  const tenantId = process.env.TENANT_ID || process.env.LOGIN_TENANT_ID || '1';

  console.log('BASE_URL:', baseUrl);
  console.log('Tenant:', tenantId);
  console.log('Headless:', headless);
  if (!loginEmail || !loginPassword) {
    console.error('Credentials required: LOGIN_EMAIL/LOGIN_PASSWORD or DEMO_* in .env');
    process.exit(1);
  }

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    defaultViewport: { width: 1400, height: 900 },
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const consoleErrors = [];
  page.on('console', (msg) => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });

  try {
    console.log('1. Login...');
    await page.goto(new URL('/login?tenant=' + tenantId, baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 60000,
    });
    await page.waitForSelector('input[type="email"], input[name="email"]', { timeout: 20000 });
    await page.type('input[type="email"], input[name="email"]', loginEmail, { delay: 10 });
    await page.type('input[type="password"], input[name="password"]', loginPassword, { delay: 10 });
    await Promise.all([
      page.waitForNavigation({ waitUntil: 'networkidle2', timeout: 60000 }).catch(() => null),
      page.click('button[type="submit"]'),
    ]);
    await sleep(1500);

    console.log('2. Open /reservations?view=calendar...');
    await page.goto(new URL('/reservations?view=calendar', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 60000,
    });
    await page.waitForSelector('[data-testid="host-stand-calendar"]', { timeout: 30000 });
    await page.waitForSelector('[data-testid="host-cal-grid"]', { timeout: 30000 });
    const dayCount = await page.$$eval('[data-testid^="host-cal-day-"]', (els) => els.length);
    if (dayCount < 7) {
      throw new Error(`Expected 7 day columns, got ${dayCount}`);
    }
    console.log('   Day columns:', dayCount);

    console.log('3. Week navigation...');
    await page.click('[data-testid="host-cal-next"]');
    await sleep(800);
    await page.waitForSelector('[data-testid="host-cal-grid"]', { timeout: 15000 });
    await page.click('[data-testid="host-cal-today"]');
    await sleep(800);
    await page.waitForSelector('[data-testid="host-cal-grid"]', { timeout: 15000 });

    console.log('4. Waiter floor host-calendar link...');
    await page.goto(new URL('/waiter', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 60000,
    });
    await page.waitForSelector('[data-testid="waiter-floor-reservations"]', { timeout: 30000 });
    // Expand reservations panel if collapsed
    const collapsed = await page.$('[data-testid="waiter-floor-reservations"].side-panel--collapsed');
    if (collapsed) {
      await page.click('[data-testid="waiter-floor-reservations-toggle"]');
      await sleep(400);
    }
    await page.waitForSelector('[data-testid="waiter-floor-host-calendar-link"]', { timeout: 15000 });
    await page.click('[data-testid="waiter-floor-host-calendar-link"]');
    await page.waitForSelector('[data-testid="host-stand-calendar"]', { timeout: 30000 });

    const serious = consoleErrors.filter(
      (t) =>
        !/favicon|Download the React DevTools|NG0[0-9]+|failed to load resource/i.test(t) &&
        !/websocket|sockjs/i.test(t),
    );
    if (serious.length) {
      console.error('Console errors:', serious.slice(0, 10));
      throw new Error(`Console errors: ${serious.length}`);
    }

    console.log('PASS: host-stand calendar (#579)');
    await browser.close();
    process.exit(0);
  } catch (err) {
    console.error('FAIL:', err.message || err);
    await browser.close().catch(() => {});
    process.exit(1);
  }
}

main();
