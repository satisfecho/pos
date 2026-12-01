#!/usr/bin/env node
/**
 * Puppeteer: tables canvas join/overlap hints must not shift the floor canvas (#480).
 * Logs in, opens /tables/canvas, asserts fixed-height hint strip, injects an overlap
 * banner into the strip, and checks .canvas-area top Y is unchanged.
 *
 * Usage (from repo root):
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-tables-join-hint-layout.mjs
 *
 * Env: BASE_URL, LOGIN_EMAIL / DEMO_LOGIN_EMAIL, LOGIN_PASSWORD / DEMO_LOGIN_PASSWORD,
 *      TENANT_ID (default 1), HEADLESS, PUPPETEER_EXECUTABLE_PATH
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
    : existsSync('/usr/bin/chromium')
      ? '/usr/bin/chromium'
      : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');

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
    baseUrl = baseUrl || 'http://127.0.0.1:4202';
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
  const tenantId = process.env.TENANT_ID != null ? process.env.TENANT_ID : '1';

  if (!loginEmail || !loginPassword) {
    console.error('LOGIN_EMAIL and LOGIN_PASSWORD (or DEMO_*) are required.');
    process.exit(1);
  }

  console.log('BASE_URL:', baseUrl);
  console.log('Headless:', headless);
  console.log('---');

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    defaultViewport: { width: 1280, height: 800 },
    args: [
      '--no-sandbox',
      '--disable-setuid-sandbox',
      '--disable-dev-shm-usage',
      `--user-data-dir=/tmp/pos-chromium-join-hint-${process.pid}`,
    ],
  });
  const page = await browser.newPage();
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  try {
    console.log('1. Login...');
    const loginUrl = new URL('/login', baseUrl);
    loginUrl.searchParams.set('tenant', tenantId);
    await page.goto(loginUrl.href, { waitUntil: 'networkidle2', timeout: 20000 });
    await page.type('input[type="email"]', loginEmail);
    await page.type('input[type="password"]', loginPassword);
    await page.click('button[type="submit"]');
    await sleep(3000);
    if (page.url().includes('/login')) {
      console.log('   FAIL: still on login');
      process.exit(1);
    }
    console.log('   OK');

    console.log('2. Open /tables/canvas...');
    await page.goto(new URL('/tables/canvas', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('[data-testid="tables-canvas-root"]', { timeout: 15000 });
    await page.waitForSelector('.canvas-area', { timeout: 10000 });
    await page.waitForSelector('.canvas-status-hints', { timeout: 10000 });
    console.log('   OK: canvas + hint strip present');

    console.log('3. Inject overlap hint; canvas top must not move...');
    const result = await page.evaluate(() => {
      const canvas = document.querySelector('.canvas-area');
      const strip = document.querySelector('.canvas-status-hints');
      if (!canvas || !strip) return { ok: false, reason: 'missing canvas or strip' };
      const beforeTop = canvas.getBoundingClientRect().top;
      const stripHeight = strip.getBoundingClientRect().height;
      const hint = document.createElement('p');
      hint.className = 'overlap-layout-hint';
      hint.setAttribute('data-testid', 'tables-layout-overlap-hint');
      hint.setAttribute('role', 'status');
      hint.textContent = 'Overlapping tables on this floor: T01, T02 (layout test).';
      strip.appendChild(hint);
      const afterTop = canvas.getBoundingClientRect().top;
      const afterStripHeight = strip.getBoundingClientRect().height;
      hint.remove();
      return {
        ok: Math.abs(afterTop - beforeTop) < 0.5 && Math.abs(afterStripHeight - stripHeight) < 0.5,
        beforeTop,
        afterTop,
        stripHeight,
        afterStripHeight,
      };
    });

    if (!result.ok) {
      console.log('   FAIL:', JSON.stringify(result));
      process.exit(1);
    }
    console.log(
      `   OK: canvas top stable (${result.beforeTop} → ${result.afterTop}), strip height ${result.stripHeight}px`
    );
    console.log('PASS');
    process.exit(0);
  } catch (err) {
    console.error('FAIL:', err);
    process.exit(1);
  } finally {
    await browser.close();
  }
}

main();
