#!/usr/bin/env node
/**
 * Puppeteer: tables canvas soft snap-to-grid (#534).
 * Asserts snap chrome, localStorage prefs, magnetic snap near a grid line,
 * Alt-drag free placement, and toggle-off free drag.
 *
 * Usage (from repo root):
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-tables-canvas-soft-snap.mjs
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
const SNAP_KEY = 'tables-canvas.snap.v1';
const GRID = 20;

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

function onGrid(n, size = GRID) {
  return Math.abs(n - Math.round(n / size) * size) < 0.51;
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
      `--user-data-dir=/tmp/pos-chromium-soft-snap-${process.pid}`,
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

    console.log('2. Open /tables/canvas with snap prefs...');
    await page.evaluateOnNewDocument(
      (key, grid) => {
        try {
          localStorage.setItem(key, JSON.stringify({ enabled: true, gridSize: grid }));
        } catch (_) {}
      },
      SNAP_KEY,
      GRID
    );
    await page.goto(new URL('/tables/canvas', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('[data-testid="tables-canvas-root"]', { timeout: 15000 });
    await page.waitForSelector('[data-testid="tables-canvas-snap-toggle"]', { timeout: 10000 });
    await page.waitForSelector('svg.canvas-svg g.table-group', { timeout: 15000 });

    const pressed = await page.$eval(
      '[data-testid="tables-canvas-snap-toggle"]',
      (el) => el.getAttribute('aria-pressed')
    );
    if (pressed !== 'true') {
      console.log('   FAIL: snap toggle should be on (aria-pressed=true), got', pressed);
      process.exit(1);
    }
    if (!(await page.$('[data-testid="tables-canvas-snap-grid"]'))) {
      console.log('   FAIL: snap grid select missing while snap is on');
      process.exit(1);
    }
    console.log('   OK: snap chrome visible');

    console.log('3. Soft-snap helper near a grid line (empty region)...');
    // Place one table in a quiet area and ask the same helper the canvas uses while dragging.
    const helper = await page.evaluate((grid) => {
      const host = document.querySelector('app-tables-canvas');
      const c = window.ng?.getComponent?.(host);
      if (!c?.applySoftSnapAndClamp) return { err: 'no component helper' };
      const tables = c.tablesOnCurrentFloor();
      const t = tables[0];
      if (!t?.id) return { err: 'no table' };
      // Quiet corner away from demo cluster (~120-620).
      const raw = { x: 903.4, y: 706.8 };
      const snapped = c.applySoftSnapAndClamp(
        raw.x,
        raw.y,
        { width: t.width ?? 100, height: t.height ?? 70 },
        { excludeTableId: t.id }
      );
      c.tables.update((list) =>
        list.map((row) =>
          row.id === t.id ? { ...row, x_position: snapped.x, y_position: snapped.y } : row
        )
      );
      c.selectedTable.set({ ...t, x_position: snapped.x, y_position: snapped.y });
      c.markLayoutDirty?.();
      return {
        id: t.id,
        raw,
        snapped,
        guides: c.snapGuides(),
        onGridX: Math.abs(snapped.x - Math.round(snapped.x / grid) * grid) < 0.51,
        onGridY: Math.abs(snapped.y - Math.round(snapped.y / grid) * grid) < 0.51,
      };
    }, GRID);
    if (helper.err) {
      console.log('   FAIL:', helper.err);
      process.exit(1);
    }
    if (!helper.onGridX || !helper.onGridY) {
      console.log('   FAIL: expected soft snap onto grid; got', helper);
      process.exit(1);
    }
    if (!helper.guides?.length) {
      console.log('   FAIL: expected snap guides while helper snaps; got', helper);
      process.exit(1);
    }
    console.log(`   OK: helper snapped to (${helper.snapped.x}, ${helper.snapped.y})`);

    console.log('4. Alt disables snap for the move (helper)...');
    // Headless Alt+mouse is unreliable across hosts; exercise the same path the drag handler uses.
    const altHelper = await page.evaluate(() => {
      const c = window.ng?.getComponent?.(document.querySelector('app-tables-canvas'));
      if (!c?.applySoftSnapAndClamp) return { err: 'no helper' };
      const t = c.selectedTable() || c.tablesOnCurrentFloor()[0];
      // Stay within threshold (~8) of a grid line so non-Alt path snaps at least one axis.
      const raw = { x: (t.x_position ?? 0) + 6.5, y: (t.y_position ?? 0) + 5.5 };
      const withAlt = c.applySoftSnapAndClamp(
        raw.x,
        raw.y,
        { width: t.width ?? 100, height: t.height ?? 70 },
        { altKey: true, excludeTableId: t.id }
      );
      const guidesWithAlt = [...(c.snapGuides() || [])];
      const withoutAlt = c.applySoftSnapAndClamp(
        raw.x,
        raw.y,
        { width: t.width ?? 100, height: t.height ?? 70 },
        { altKey: false, excludeTableId: t.id }
      );
      const guidesWithoutAlt = [...(c.snapGuides() || [])];
      c.tables.update((list) =>
        list.map((row) =>
          row.id === t.id ? { ...row, x_position: withAlt.x, y_position: withAlt.y } : row
        )
      );
      c.selectedTable.set({ ...t, x_position: withAlt.x, y_position: withAlt.y });
      return { raw, withAlt, withoutAlt, guidesWithAlt, guidesWithoutAlt };
    });
    if (altHelper.err) {
      console.log('   FAIL:', altHelper.err);
      process.exit(1);
    }
    if (
      altHelper.withAlt.x !== altHelper.raw.x ||
      altHelper.withAlt.y !== altHelper.raw.y ||
      altHelper.guidesWithAlt.length !== 0
    ) {
      console.log('   FAIL: Alt path should keep raw coords and no guides; got', altHelper);
      process.exit(1);
    }
    const snappedAxis =
      altHelper.withoutAlt.x !== altHelper.raw.x || altHelper.withoutAlt.y !== altHelper.raw.y;
    if (!snappedAxis || altHelper.guidesWithoutAlt.length === 0) {
      console.log('   FAIL: without Alt, same raw should soft-snap; got', altHelper);
      process.exit(1);
    }
    console.log(
      `   OK: Alt free (${altHelper.withAlt.x.toFixed(1)}, ${altHelper.withAlt.y.toFixed(1)}) vs snapped (${altHelper.withoutAlt.x}, ${altHelper.withoutAlt.y})`
    );

    console.log('5. Toggle snap off → free placement + prefs persist...');
    await page.click('[data-testid="tables-canvas-snap-toggle"]');
    await sleep(200);
    const pressedOff = await page.$eval(
      '[data-testid="tables-canvas-snap-toggle"]',
      (el) => el.getAttribute('aria-pressed')
    );
    if (pressedOff !== 'false') {
      console.log('   FAIL: snap should be off after toggle');
      process.exit(1);
    }
    if (await page.$('[data-testid="tables-canvas-snap-grid"]')) {
      console.log('   FAIL: grid select should hide when snap is off');
      process.exit(1);
    }
    const stored = await page.evaluate((key) => localStorage.getItem(key), SNAP_KEY);
    const parsed = stored ? JSON.parse(stored) : null;
    if (!parsed || parsed.enabled !== false) {
      console.log('   FAIL: localStorage should store enabled=false; got', stored);
      process.exit(1);
    }
    const offHelper = await page.evaluate(() => {
      const c = window.ng?.getComponent?.(document.querySelector('app-tables-canvas'));
      if (!c?.applySoftSnapAndClamp) return { err: 'no helper' };
      const t = c.selectedTable() || c.tablesOnCurrentFloor()[0];
      const raw = { x: 811.25, y: 533.75 };
      const free = c.applySoftSnapAndClamp(
        raw.x,
        raw.y,
        { width: t.width ?? 100, height: t.height ?? 70 },
        { excludeTableId: t.id }
      );
      return { raw, free, snapEnabled: c.snapEnabled() };
    });
    if (offHelper.err || offHelper.snapEnabled !== false) {
      console.log('   FAIL: snap should be disabled for helper; got', offHelper);
      process.exit(1);
    }
    if (offHelper.free.x !== offHelper.raw.x || offHelper.free.y !== offHelper.raw.y) {
      console.log('   FAIL: with snap off, coords must stay free; got', offHelper);
      process.exit(1);
    }
    console.log(
      `   OK: free at (${offHelper.free.x}, ${offHelper.free.y}); prefs persisted`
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
