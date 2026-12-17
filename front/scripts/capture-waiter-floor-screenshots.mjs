#!/usr/bin/env node
/**
 * Capture Waiter floor screenshots for docs/0116 and the public handbook (#577).
 *
 * Usage (from repo root):
 *   LOGIN_EMAIL=... LOGIN_PASSWORD=... BASE_URL=http://127.0.0.1:14202 \
 *     node front/scripts/capture-waiter-floor-screenshots.mjs
 *   npm run capture-waiter-floor --prefix front
 *
 * Env: BASE_URL, LOGIN_EMAIL / DEMO_LOGIN_*, TENANT_ID, HEADLESS, PUPPETEER_EXECUTABLE_PATH
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
import { copyFileSync, existsSync, mkdirSync, readFileSync } from 'fs';
import { dirname, join, resolve } from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(__dirname, '../..');
const outDir = join(repoRoot, 'docs', 'screenshots');
const handbookImg = join(repoRoot, 'front', 'public', 'manual-usuario', 'img', 'waiter-floor.png');
const PAD = 36;

const CHROME_CANDIDATES = [
  process.env.PUPPETEER_EXECUTABLE_PATH,
  '/usr/bin/chromium-browser',
  '/usr/bin/chromium',
  '/usr/bin/google-chrome',
  '/snap/bin/chromium',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
].filter(Boolean);

function loadEnv() {
  for (const name of ['.env', 'config.env']) {
    const envPath = join(repoRoot, name);
    if (!existsSync(envPath)) continue;
    try {
      readFileSync(envPath, 'utf8')
        .split('\n')
        .forEach((line) => {
          const m = line.match(/^([^#=]+)=(.*)$/);
          if (m && !process.env[m[1].trim()]) {
            process.env[m[1].trim()] = m[2].trim().replace(/^["']|["']$/g, '');
          }
        });
    } catch {
      /* ignore */
    }
  }
}

async function detectBaseUrl() {
  if (process.env.BASE_URL) return process.env.BASE_URL.replace(/\/$/, '');
  for (const port of [14202, 4202, 4203, 4200]) {
    const url = `http://127.0.0.1:${port}`;
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(1500) });
      if (res.ok || res.status < 500) return url;
    } catch {
      /* try next */
    }
  }
  throw new Error('No BASE_URL responding (tried 14202/4202/4203/4200)');
}

function chromePath() {
  for (const p of CHROME_CANDIDATES) {
    if (existsSync(p)) return p;
  }
  throw new Error('No Chromium/Chrome found; set PUPPETEER_EXECUTABLE_PATH');
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function staffLogin(page, baseUrl, email, password, tenantId) {
  await page.goto(new URL('/login?tenant=' + tenantId, baseUrl).href, {
    waitUntil: 'networkidle2',
    timeout: 30000,
  });
  await page.waitForSelector('input[type="email"], input[name="username"]', { timeout: 15000 });
  const emailSel = (await page.$('input[type="email"]')) ? 'input[type="email"]' : 'input[name="username"]';
  await page.click(emailSel, { clickCount: 3 });
  await page.type(emailSel, email);
  await page.type('input[type="password"]', password);
  const submitBtn = await page.$('button[type="submit"]');
  if (submitBtn) await submitBtn.click();
  await sleep(4000);
  if (page.url().includes('/login')) {
    throw new Error('Staff login failed (still on /login)');
  }
}

async function shotPadded(page, file, selector) {
  const filePath = join(outDir, file);
  const vp = page.viewport() || { width: 1400, height: 900 };
  const el = selector ? await page.$(selector) : null;
  if (!el) {
    throw new Error('screenshot selector missing: ' + selector);
  }
  const box = await el.boundingBox();
  if (!box) {
    await page.screenshot({ path: filePath });
    console.log('  saved (full viewport, no box):', file);
    return;
  }
  const x = Math.max(0, Math.floor(box.x - PAD));
  const y = Math.max(0, Math.floor(box.y - PAD));
  const width = Math.min(vp.width - x, Math.ceil(box.width + PAD * 2));
  const height = Math.min(vp.height - y, Math.ceil(box.height + PAD * 2));
  await page.screenshot({ path: filePath, clip: { x, y, width, height } });
  console.log('  saved:', file);
}

async function openWaiter(page, baseUrl) {
  await page.evaluate(() => {
    Object.keys(localStorage)
      .filter(
        (k) =>
          k.startsWith('waiter-floor.panels.v1.') ||
          k === 'waiter-floor.reservationsCollapsed' ||
          k === 'waiter-floor.stripCollapsed',
      )
      .forEach((k) => localStorage.removeItem(k));
  });
  await page.goto(new URL('/waiter', baseUrl).href, {
    waitUntil: 'networkidle2',
    timeout: 30000,
  });
    await page.waitForSelector('[data-testid="waiter-floor-hub"]', { timeout: 20000 });
    await page.waitForSelector('[data-testid="waiter-floor-waitlist"], [data-testid="waiter-floor-reservations"]', {
      timeout: 15000,
    }).catch(() => null);
    await sleep(1800);
}

async function main() {
  loadEnv();
  const baseUrl = await detectBaseUrl();
  const email = process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL;
  const password = process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD;
  const tenantId = process.env.TENANT_ID || process.env.LOGIN_TENANT_ID || '1';
  if (!email || !password) {
    console.error('LOGIN_EMAIL and LOGIN_PASSWORD (or DEMO_LOGIN_*) required');
    process.exit(1);
  }
  if (!existsSync(outDir)) mkdirSync(outDir, { recursive: true });

  console.log('BASE_URL:', baseUrl);
  console.log('Output:', outDir);

  const browser = await puppeteer.launch({
    executablePath: chromePath(),
    headless: isHeadless(),
    defaultViewport: { width: 1400, height: 900 },
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();

  try {
    await staffLogin(page, baseUrl, email, password, tenantId);
    await openWaiter(page, baseUrl);

    await shotPadded(page, 'waiter-floor.png', '[data-testid="waiter-floor-root"]');
    copyFileSync(join(outDir, 'waiter-floor.png'), handbookImg);
    console.log('  copied handbook:', handbookImg);

    const resCollapsed = await page.$eval('[data-testid="waiter-floor-reservations"]', (el) =>
      el.classList.contains('collapsed'),
    );
    if (resCollapsed) {
      await page.click('[data-testid="waiter-floor-reservations-toggle"]');
      await sleep(400);
    }

    const seatBtnSel = 'button[data-testid^="waiter-floor-wl-seat-"]';
    await page.waitForSelector(seatBtnSel, { timeout: 8000, visible: true }).catch(() => null);
    let seatClicked = false;
    const seatBtn = await page.$(seatBtnSel);
    if (seatBtn) {
      await seatBtn.evaluate((el) => {
        el.scrollIntoView({ block: 'center', inline: 'nearest' });
        el.click();
      });
      seatClicked = true;
    }
    if (seatClicked) {
      await page.waitForSelector('[data-testid="waiter-floor-wl-seat-modal"]', { timeout: 8000 });
      await page.waitForSelector('[data-testid="waiter-floor-wl-seat-modal"] .waitlist-seat-modal', {
        timeout: 5000,
      }).catch(() => null);
      await sleep(400);
      const innerSeat = (await page.$('[data-testid="waiter-floor-wl-seat-modal"] .waitlist-seat-modal'))
        ? '[data-testid="waiter-floor-wl-seat-modal"] .waitlist-seat-modal'
        : '[data-testid="waiter-floor-wl-seat-modal"]';
      await shotPadded(page, 'waiter-floor-waitlist-seat.png', innerSeat);
      const cancel = await page.$('[data-testid="waiter-floor-wl-seat-cancel"]');
      if (cancel) await cancel.click();
      await sleep(300);
    } else {
      await shotPadded(page, 'waiter-floor-waitlist-seat.png', '[data-testid="waiter-floor-waitlist"]');
      console.log('  (no Seat button; captured waitlist section instead)');
    }

    await page.click('[data-testid="waiter-floor-overflow"]');
    await page.waitForSelector('[data-testid="waiter-floor-overflow-menu"]', { timeout: 5000 });
    await sleep(300);
    await shotPadded(page, 'waiter-floor-overflow-themes.png', '[data-testid="waiter-floor-overflow-menu"]');
    await page.keyboard.press('Escape');
    await sleep(200);

    const tableTestIds = await page.$$eval('[data-testid^="waiter-floor-table-"]', (els) =>
      els
        .map((el) => el.getAttribute('data-testid'))
        .filter((id) => id && /^waiter-floor-table-\d+$/.test(id)),
    );

    const clickTableSel = async (sel) => {
      const handle = await page.$(`[data-testid="${sel}"]`);
      if (!handle) return false;
      try {
        await handle.click({ delay: 20 });
      } catch {
        await page.evaluate((testid) => {
          document.querySelector(`[data-testid="${testid}"]`)?.dispatchEvent(
            new MouseEvent('click', { bubbles: true, cancelable: true }),
          );
        }, sel);
      }
      try {
        await page.waitForSelector('[data-testid="waiter-floor-table-detail"]', { timeout: 4000 });
      } catch {
        return false;
      }
      await sleep(700);
      return true;
    };

    if (!tableTestIds.length) {
      console.log('  (no tables; skip detail/pay shots)');
      console.log('Done waiter-floor screenshots.');
      return;
    }

    let detailSel = tableTestIds[0];
    let paySel = null;
    let freeSel = null;
    const scanIds = tableTestIds.slice(0, 4);
    for (const sel of scanIds) {
      const opened = await clickTableSel(sel);
      if (!opened) continue;
      const flags = await page.evaluate(() => ({
        pay: !!document.querySelector('[data-testid="waiter-floor-pay"]'),
        free: !!document.querySelector('[data-testid="waiter-floor-free-now"]'),
        order: !!document.querySelector('[data-testid="waiter-floor-table-detail-order"]'),
        assign: !!document.querySelector('[data-testid="waiter-floor-assign-waiter"]'),
      }));
      if (flags.order && flags.assign) detailSel = sel;
      else if (flags.assign && detailSel === tableTestIds[0]) detailSel = sel;
      if (flags.pay && !paySel) paySel = sel;
      if (flags.free && !freeSel) freeSel = sel;
      if (flags.pay || flags.free || flags.order) {
        console.log('  table', sel, flags);
      }
    }

    await clickTableSel(detailSel);
    await shotPadded(page, 'waiter-floor-table-detail.png', '[data-testid="waiter-floor-side-rail"]');

    let recentShot = false;
    for (const sel of tableTestIds.slice(0, 12)) {
      const opened = await clickTableSel(sel);
      if (!opened) continue;
      const row = await page.$('[data-testid="waiter-floor-recent-orders-list"] button');
      if (!row) continue;
      await row.click();
      try {
        await page.waitForSelector('[data-testid="waiter-floor-recent-order-modal"]', { timeout: 4000 });
      } catch {
        continue;
      }
      await sleep(300);
      await shotPadded(
        page,
        'waiter-floor-recent-order.png',
        '[data-testid="waiter-floor-recent-order-modal"] .recent-order-modal',
      );
      await page.keyboard.press('Escape');
      await sleep(200);
      recentShot = true;
      break;
    }
    if (!recentShot) {
      console.log('  (no recent-order row; skip waiter-floor-recent-order.png)');
    }

    let payShot = false;
    if (paySel) {
      await clickTableSel(paySel);
      const payBtn = await page.$('[data-testid="waiter-floor-pay"]');
      if (payBtn) {
        await payBtn.click();
        await page.waitForSelector('[data-testid="payment-modal"]', { timeout: 8000 });
        await sleep(500);
        await shotPadded(page, 'waiter-floor-pay.png', '[data-testid="payment-modal"]');
        await page.keyboard.press('Escape');
        await sleep(300);
        payShot = true;
      }
    }
    if (!payShot && freeSel) {
      await clickTableSel(freeSel);
      if (await page.$('[data-testid="waiter-floor-free-now"]')) {
        await shotPadded(page, 'waiter-floor-pay.png', '[data-testid="waiter-floor-table-detail"]');
        console.log('  (no Pay now; captured Free now on paid table)');
        payShot = true;
      }
    }
    if (!payShot) {
      await page.goto(new URL('/staff/orders', baseUrl).href, {
        waitUntil: 'networkidle2',
        timeout: 30000,
      });
      await sleep(1500);
      const openedPay = await page.evaluate(() => {
        const btn = [...document.querySelectorAll('button')].find((b) =>
          /pay now|pagar|bezahlen/i.test((b.textContent || '').trim()),
        );
        if (!btn) return false;
        btn.click();
        return true;
      });
      if (openedPay) {
        await page.waitForSelector('[data-testid="payment-modal"]', { timeout: 8000 }).catch(() => null);
        await sleep(400);
        if (await page.$('[data-testid="payment-modal"]')) {
          await shotPadded(page, 'waiter-floor-pay.png', '[data-testid="payment-modal"]');
          console.log('  (Pay now missing on /waiter; captured shared payment-modal from Orders)');
          payShot = true;
          await page.keyboard.press('Escape');
        }
      }
    }
    if (!payShot) {
      await shotPadded(page, 'waiter-floor-pay.png', '[data-testid="waiter-floor-table-detail"]');
      console.log('  (no Pay now / Free now; captured table detail)');
    }

    console.log('Done waiter-floor screenshots.');
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
