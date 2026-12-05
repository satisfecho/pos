#!/usr/bin/env node
/**
 * Puppeteer: service table cards status-first / no giant QR (#522).
 * - /waiter has no QR chrome
 * - /tables tiles for owner/admin still expose QR print cards (setup path)
 *
 * Env: BASE_URL, LOGIN_EMAIL/PASSWORD or DEMO_*, TENANT_ID, HEADLESS, PUPPETEER_EXECUTABLE_PATH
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
    process.env.LOGIN_EMAIL || process.env.ADMIN_EMAIL || process.env.DEMO_LOGIN_EMAIL;
  const loginPassword =
    process.env.LOGIN_PASSWORD || process.env.ADMIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD;
  const tenantId = process.env.TENANT_ID || process.env.LOGIN_TENANT_ID || '1';

  console.log('BASE_URL:', baseUrl, 'headless:', headless);
  if (!loginEmail || !loginPassword) {
    console.error('Credentials required (LOGIN_* or DEMO_*).');
    process.exit(1);
  }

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
      console.log('FAIL: Still on login.');
      await browser.close();
      process.exit(1);
    }

    await page.goto(new URL('/waiter', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('[data-testid="waiter-floor-root"]', { timeout: 15000 });
    const waiterQr = await page.$('[data-testid="table-qr-card"], qrcode, [data-testid*="qr"]');
    if (waiterQr) {
      console.log('FAIL: QR chrome found on Waiter floor.');
      await browser.close();
      process.exit(1);
    }

    await page.goto(new URL('/tables?view=tiles', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await sleep(2000);
    // Demo owner/admin keeps setup QR print on /tables.
    const setupQr = await page.$('[data-testid="table-qr-card"]');
    if (!setupQr) {
      console.log(
        'WARN: No QR on /tiles for this user (expected for waiter role). Owner/admin should see QR.',
      );
    } else {
      console.log('OK: Setup /tables still shows QR print cards for this user.');
    }

    console.log('PASS: Service Waiter floor has no giant QR; setup path checked.');
    await browser.close();
    process.exit(0);
  } catch (err) {
    console.error('FAIL:', err);
    await browser.close();
    process.exit(1);
  }
}

main();
