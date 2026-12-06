#!/usr/bin/env node
/**
 * Puppeteer: tables canvas edge clamp (#527).
 * Drag a table toward the top of the black floor; center Y must be allowed below the
 * old hard 50px barrier (footprint clamp with small inset).
 *
 * Usage (from repo root):
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-tables-canvas-edge-drag.mjs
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

function parseTranslate(transform) {
  if (!transform) return null;
  const m = transform.match(/translate\(\s*([-\d.]+)[,\s]+([-\d.]+)\s*\)/);
  if (!m) return null;
  return { x: Number(m[1]), y: Number(m[2]) };
}

async function main() {
  let baseUrl = process.env.BASE_URL;
  if (!baseUrl) {
    for (const port of [4203, 4202, 4200, 14202]) {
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
      `--user-data-dir=/tmp/pos-chromium-edge-drag-${process.pid}`,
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
    await page.waitForSelector('svg.canvas-svg g.table-group', { timeout: 15000 });
    console.log('   OK');

    console.log('3. Drag a table toward the top edge...');
    const before = await page.$eval('svg.canvas-svg g.table-group', (el) =>
      el.getAttribute('transform')
    );
    const beforePt = parseTranslate(before);
    if (!beforePt) {
      console.log('   FAIL: could not parse initial transform:', before);
      process.exit(1);
    }

    const box = await page.$eval('svg.canvas-svg g.table-group', (el) => {
      const r = el.getBoundingClientRect();
      return { x: r.x, y: r.y, w: r.width, h: r.height };
    });
    const startX = box.x + box.w / 2;
    const startY = box.y + box.h / 2;
    // Drag well above the table so the pointer asks for a center near y≈0 in SVG space.
    const endY = Math.max(40, box.y - 500);

    await page.mouse.move(startX, startY);
    await page.mouse.down();
    await page.mouse.move(startX, endY, { steps: 25 });
    await page.mouse.up();
    await sleep(800);

    const after = await page.$eval('svg.canvas-svg g.table-group.dragging, svg.canvas-svg g.table-group', (el) =>
      el.getAttribute('transform')
    );
    // Prefer the selected/moved table: re-read first group (demo floor often reorders by DOM).
    const transforms = await page.$$eval('svg.canvas-svg g.table-group', (els) =>
      els.map((el) => el.getAttribute('transform'))
    );
    const pts = transforms.map(parseTranslate).filter(Boolean);
    const minY = Math.min(...pts.map((p) => p.y));
    const oldBarrier = 50;

    if (!(minY < oldBarrier)) {
      console.log(
        `   FAIL: expected at least one table center Y < ${oldBarrier} after top drag; minY=${minY}; before=${beforePt.y}`
      );
      process.exit(1);
    }
    console.log(
      `   OK: table center reached Y=${minY.toFixed(1)} (old barrier was ${oldBarrier}; before ${beforePt.y.toFixed(1)})`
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
