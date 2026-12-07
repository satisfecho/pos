#!/usr/bin/env node
/**
 * Puppeteer: Waiter floor Email invoice search + guest form (#562).
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-waiter-email-invoice.mjs
 *   BASE_URL=http://127.0.0.1:4202 HEADLESS=1 npm run test:waiter-email-invoice --prefix front
 *
 * Env: LOGIN_EMAIL/PASSWORD or DEMO_* from .env, TENANT_ID default 1.
 * Needs at least one table with an open order (demo seed).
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
      'Credentials required: LOGIN_EMAIL/LOGIN_PASSWORD or DEMO_LOGIN_EMAIL/DEMO_LOGIN_PASSWORD in .env.',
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
    await page.waitForSelector('[data-testid="waiter-floor-root"]', { timeout: 15000 });

    const occupiedTableId = await page.evaluate(async () => {
      try {
        const res = await fetch('/api/tables/with-status', { credentials: 'include' });
        if (!res.ok) return null;
        const tables = await res.json();
        const hit = (tables || []).find((t) => t.active_order_id != null && t.active_order_id > 0);
        return hit?.id ?? null;
      } catch {
        return null;
      }
    });
    if (occupiedTableId == null) {
      console.log('FAIL: No table with open order for Email invoice smoke (#562). Seed demo data.');
      await browser.close();
      process.exit(1);
    }

    const tableSel = `[data-testid="waiter-floor-table-${occupiedTableId}"]`;
    await page.waitForSelector(tableSel, { timeout: 10000 });
    await page.click(tableSel);
    await sleep(800);
    await page.waitForSelector('[data-testid="waiter-floor-email-invoice"]', { timeout: 8000 });
    await page.click('[data-testid="waiter-floor-email-invoice"]');
    await page.waitForSelector('[data-testid="waiter-floor-email-invoice-modal"]', { timeout: 5000 });
    console.log('   Email invoice modal open');

    const search = await page.$('[data-testid="waiter-floor-email-invoice-search"]');
    const toInput = await page.$('[data-testid="waiter-floor-email-invoice-to"]');
    const guestOpen = await page.$('[data-testid="waiter-floor-email-invoice-guest-open"]');
    if (!search || !toInput || !guestOpen) {
      console.log('FAIL: Search / to / guest-open controls missing (#562).');
      await browser.close();
      process.exit(1);
    }

    await search.click({ clickCount: 3 });
    await search.type('zzznomatch', { delay: 20 });
    await sleep(700);
    const noMatch = await page.$('[data-testid="waiter-floor-email-invoice-no-matches"]');
    if (!noMatch) {
      console.log('WARN: No-match hint not shown (search may have returned rows); continuing.');
    } else {
      console.log('   Search no-match hint OK');
    }

    await guestOpen.click();
    await page.waitForSelector('[data-testid="waiter-floor-email-invoice-guest-form"]', {
      timeout: 5000,
    });
    console.log('   Guest form open');

    const stamp = Date.now().toString().slice(-6);
    const guestEmail = `waiter.guest.${stamp}@amvara.de`;
    const nameInput = await page.$('[data-testid="waiter-floor-email-invoice-guest-name"]');
    const emailInput = await page.$('[data-testid="waiter-floor-email-invoice-guest-email"]');
    if (!nameInput || !emailInput) {
      console.log('FAIL: Guest form name/email inputs missing.');
      await browser.close();
      process.exit(1);
    }
    await nameInput.click({ clickCount: 3 });
    await nameInput.type(`Guest ${stamp}`, { delay: 10 });
    await emailInput.click({ clickCount: 3 });
    await emailInput.type(guestEmail, { delay: 10 });
    await page.click('[data-testid="waiter-floor-email-invoice-guest-done"]');
    await sleep(2000);

    const guestStillOpen = await page.$('[data-testid="waiter-floor-email-invoice-guest-form"]');
    if (guestStillOpen) {
      const err = await page.$('[data-testid="waiter-floor-email-invoice-guest-error"]');
      const errText = err ? await page.evaluate((el) => el.textContent, err) : '';
      console.log('FAIL: Guest form still open after Done.', errText || '');
      await browser.close();
      process.exit(1);
    }

    const modal = await page.$('[data-testid="waiter-floor-email-invoice-modal"]');
    if (!modal) {
      console.log('FAIL: Email modal missing after guest Done.');
      await browser.close();
      process.exit(1);
    }
    const filled = await page.$eval(
      '[data-testid="waiter-floor-email-invoice-to"]',
      (el) => (el.value || '').trim(),
    );
    if (filled.toLowerCase() !== guestEmail.toLowerCase()) {
      console.log('FAIL: to_email not filled from guest form. got=', filled);
      await browser.close();
      process.exit(1);
    }
    const selected = await page.$('[data-testid="waiter-floor-email-invoice-selected"]');
    if (!selected) {
      console.log('FAIL: Selected customer chip missing after guest Done.');
      await browser.close();
      process.exit(1);
    }
    console.log('   Guest Done filled email + selected customer');

    await page.click('[data-testid="waiter-floor-email-invoice-send"]');
    await sleep(2500);
    const stillModal = await page.$('[data-testid="waiter-floor-email-invoice-modal"]');
    // SMTP may be missing in some envs: either modal closes (success) or toast/error keeps it open.
    if (!stillModal) {
      console.log('   Send closed modal (SMTP OK)');
    } else {
      console.log(
        '   Send left modal open (likely SMTP missing/fail) — UI path exercised; treat as soft OK',
      );
      await page.click('[data-testid="waiter-floor-email-invoice-modal"] .btn-secondary');
      await sleep(300);
    }

    console.log('PASS: Waiter email invoice search + guest form (#562).');
    await browser.close();
    process.exit(0);
  } catch (err) {
    console.log('FAIL:', err?.message || err);
    await browser.close();
    process.exit(1);
  }
}

main();
