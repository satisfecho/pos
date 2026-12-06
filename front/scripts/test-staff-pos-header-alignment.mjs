#!/usr/bin/env node
/**
 * Puppeteer: staff POS shared header (#526) — Orders / Waiter Floor / Tables canvas
 * keep the segment toolbar at the same top + height.
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-staff-pos-header-alignment.mjs
 *   BASE_URL=http://127.0.0.1:4202 npm run test:staff-pos-header-alignment --prefix front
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
const TOLERANCE_PX = 2;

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

async function measureToolbar(page) {
  await page.waitForSelector('[data-testid="staff-pos-toolbar-slot"]', { timeout: 15000 });
  await page.waitForSelector('[data-testid="staff-flow-orders-link"]', { timeout: 10000 });
  return page.evaluate(() => {
    const slot = document.querySelector('[data-testid="staff-pos-toolbar-slot"]');
    const segment = document.querySelector('.staff-pos-segment');
    if (!slot || !segment) return null;
    const slotRect = slot.getBoundingClientRect();
    const segRect = segment.getBoundingClientRect();
    return {
      slotTop: Math.round(slotRect.top * 10) / 10,
      slotHeight: Math.round(slotRect.height * 10) / 10,
      segmentTop: Math.round(segRect.top * 10) / 10,
      segmentHeight: Math.round(segRect.height * 10) / 10,
    };
  });
}

function withinTol(a, b, tol = TOLERANCE_PX) {
  return Math.abs(a - b) <= tol;
}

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
  const routes = [
    { path: '/staff/orders', label: 'orders' },
    { path: '/waiter', label: 'waiter' },
    { path: '/tables/canvas', label: 'tables-canvas' },
  ];
  const measures = {};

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

    for (const route of routes) {
      await page.goto(new URL(route.path, baseUrl).href, {
        waitUntil: 'networkidle2',
        timeout: 20000,
      });
      await sleep(500);
      const m = await measureToolbar(page);
      if (!m) {
        console.log(`FAIL: Missing staff toolbar on ${route.path}`);
        await browser.close();
        process.exit(1);
      }
      measures[route.label] = m;
      console.log(`${route.label}:`, m);
    }

    const base = measures.orders;
    let ok = true;
    for (const label of ['waiter', 'tables-canvas']) {
      const m = measures[label];
      if (!withinTol(m.slotTop, base.slotTop) || !withinTol(m.slotHeight, base.slotHeight)) {
        console.log(
          `FAIL: toolbar slot mismatch vs orders (${label}): top ${m.slotTop} vs ${base.slotTop}, height ${m.slotHeight} vs ${base.slotHeight}`
        );
        ok = false;
      }
      if (
        !withinTol(m.segmentTop, base.segmentTop) ||
        !withinTol(m.segmentHeight, base.segmentHeight)
      ) {
        console.log(
          `FAIL: segment mismatch vs orders (${label}): top ${m.segmentTop} vs ${base.segmentTop}, height ${m.segmentHeight} vs ${base.segmentHeight}`
        );
        ok = false;
      }
    }

    if (!ok) {
      await browser.close();
      process.exit(1);
    }

    // Active segment still highlights per route.
    await page.goto(new URL('/waiter', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    const waiterActive = await page.$('[data-testid="staff-flow-waiter-floor-link"].active');
    if (!waiterActive) {
      console.log('FAIL: Waiter Floor segment not active on /waiter');
      await browser.close();
      process.exit(1);
    }

    console.log('PASS: staff POS toolbar top/height aligned across Orders, Waiter Floor, Tables canvas.');
    await browser.close();
    process.exit(0);
  } catch (err) {
    console.error('FAIL:', err?.message || err);
    await browser.close();
    process.exit(1);
  }
}

main();
