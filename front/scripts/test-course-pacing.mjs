#!/usr/bin/env node
/**
 * Puppeteer: kitchen course pacing hold/fire (#511).
 * Login → /kitchen → Timer settings → enable course pacing → save → assert Hold/Fire when lines exist.
 *
 * Usage:
 *   LOGIN_EMAIL=... LOGIN_PASSWORD=... node front/scripts/test-course-pacing.mjs
 *   BASE_URL=http://127.0.0.1:4202 npm run test:course-pacing --prefix front
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

async function main() {
  let baseUrl = process.env.BASE_URL;
  if (!baseUrl) {
    for (const port of [4202, 4203, 4200]) {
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
    baseUrl = baseUrl || 'http://127.0.0.1:4202';
  }

  const headless = isHeadless();
  const loginEmail = process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL;
  const loginPassword = process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD;

  console.log('BASE_URL:', baseUrl);
  if (!loginEmail || !loginPassword) {
    console.error('LOGIN_EMAIL and LOGIN_PASSWORD are required.');
    process.exit(1);
  }

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    defaultViewport: headless ? { width: 1280, height: 800 } : null,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });

  const page = await browser.newPage();
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  try {
    console.log('1. Logging in...');
    const loginPath = process.env.LOGIN_TENANT_ID
      ? `/login?tenant=${encodeURIComponent(process.env.LOGIN_TENANT_ID)}`
      : '/login?tenant=1';
    await page.goto(new URL(loginPath, baseUrl).href, { waitUntil: 'networkidle2', timeout: 20000 });
    await page.type('input[type="email"]', loginEmail);
    await page.type('input[type="password"]', loginPassword);
    await page.click('button[type="submit"]');
    await sleep(4000);
    if (page.url().includes('/login')) {
      console.error('FAIL: Login failed.');
      process.exit(1);
    }

    console.log('2. Opening /kitchen...');
    await page.goto(new URL('/kitchen', baseUrl).href, { waitUntil: 'networkidle2', timeout: 20000 });
    if (!page.url().includes('/kitchen')) {
      console.error('FAIL: Not on /kitchen.');
      process.exit(1);
    }
    await sleep(1500);

    console.log('3. Enabling course pacing in Timer settings...');
    const timerBtn = await page.$('button.timer-settings-btn');
    if (!timerBtn) {
      console.error('FAIL: Timer settings button missing.');
      process.exit(1);
    }
    await timerBtn.click();
    await sleep(800);
    const pacingToggle = await page.$('[data-testid="kitchen-course-pacing"] input[type="checkbox"]');
    if (!pacingToggle) {
      console.error('FAIL: Course pacing checkbox missing.');
      process.exit(1);
    }
    const alreadyOn = await page.$eval(
      '[data-testid="kitchen-course-pacing"] input[type="checkbox"]',
      (el) => el.checked
    );
    if (!alreadyOn) {
      await pacingToggle.click();
      await sleep(200);
    }
    const saveBtn = await page.$('.timer-settings-modal .btn-primary');
    if (!saveBtn) {
      console.error('FAIL: Save button missing in Timer settings.');
      process.exit(1);
    }
    await saveBtn.click();
    await sleep(1500);

    // Re-open to confirm persisted
    await timerBtn.click();
    await sleep(600);
    const persisted = await page.$eval(
      '[data-testid="kitchen-course-pacing"] input[type="checkbox"]',
      (el) => el.checked
    );
    if (!persisted) {
      console.error('FAIL: course_pacing_enabled did not persist after save.');
      process.exit(1);
    }
    const cancel = await page.$('.timer-settings-modal .btn-secondary');
    if (cancel) await cancel.click();
    await sleep(500);
    console.log('   course pacing enabled and persisted.');

    console.log('4. Hold → Fire when an active pending/preparing line exists...');
    await page.reload({ waitUntil: 'networkidle2' });
    await sleep(1500);

    let holdBtn = await page.$('[data-testid="kitchen-hold-btn"]');
    let fireBtn = await page.$('[data-testid="kitchen-fire-btn"]');

    if (holdBtn) {
      await holdBtn.click();
      await sleep(1500);
      fireBtn = await page.$('[data-testid="kitchen-fire-btn"]');
      const heldBadge = await page.$('[data-testid="kitchen-held-badge"]');
      if (!fireBtn && !heldBadge) {
        console.error('FAIL: After Hold, expected Fire button or Held badge.');
        process.exit(1);
      }
      console.log('   Hold OK.');
      fireBtn = fireBtn || (await page.$('[data-testid="kitchen-fire-btn"]'));
      if (fireBtn) {
        await fireBtn.click();
        await sleep(1500);
        console.log('   Fire OK.');
      }
    } else if (fireBtn) {
      await fireBtn.click();
      await sleep(1500);
      console.log('   Fired an already-held line.');
    } else {
      console.log('   No hold/fire targets (empty kitchen). Settings path still PASS.');
    }

    console.log('PASS: course pacing kitchen controls.');
    process.exit(0);
  } catch (err) {
    console.error('FAIL:', err);
    process.exit(1);
  } finally {
    await browser.close();
  }
}

main();
