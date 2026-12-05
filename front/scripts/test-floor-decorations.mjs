#!/usr/bin/env node
/**
 * Puppeteer + API: Floor decorations (#524) — place wall/plant on canvas, persist, show on waiter floor.
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:4202 HEADLESS=1 node front/scripts/test-floor-decorations.mjs
 *   npm run test:floor-decorations --prefix front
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

function apiBase(baseUrl) {
  const fromEnv = (process.env.API_URL || '').trim();
  // Ignore relative API_URL from .env (e.g. "/api"); use absolute URL against BASE_URL.
  if (fromEnv && /^https?:\/\//i.test(fromEnv)) {
    return fromEnv.replace(/\/$/, '');
  }
  return new URL('/api', baseUrl).href.replace(/\/$/, '');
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
  const api = apiBase(baseUrl);

  // API path: login + put decorations + reload
  const loginRes = await fetch(`${api}/token?tenant_id=${encodeURIComponent(tenantId)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({
      username: loginEmail,
      password: loginPassword,
    }),
  });
  if (!loginRes.ok) {
    console.error('API login failed', loginRes.status, await loginRes.text());
    process.exit(1);
  }
  // POS login sets httpOnly access_token cookie (JSON body has no bearer).
  let cookieHeader = '';
  if (typeof loginRes.headers.getSetCookie === 'function') {
    cookieHeader = loginRes.headers
      .getSetCookie()
      .map((c) => c.split(';')[0].trim())
      .filter(Boolean)
      .join('; ');
  } else {
    const single = loginRes.headers.get('set-cookie');
    if (single) cookieHeader = single.split(',').map((c) => c.split(';')[0].trim()).join('; ');
  }
  if (!cookieHeader.includes('access_token=')) {
    console.error('No access_token cookie from /token');
    process.exit(1);
  }
  const auth = { Cookie: cookieHeader };

  const floorsRes = await fetch(`${api}/floors`, { headers: auth });
  if (!floorsRes.ok) {
    console.error('GET /floors failed', floorsRes.status);
    process.exit(1);
  }
  const floors = await floorsRes.json();
  if (!floors.length) {
    console.error('No floors for tenant; seed demo tables first');
    process.exit(1);
  }
  const floor = floors[0];
  const decorIdWall = `test-wall-${Date.now()}`;
  const decorIdPlant = `test-plant-${Date.now()}`;
  const decorations = [
    {
      id: decorIdWall,
      kind: 'wall',
      x: 140,
      y: 60,
      width: 180,
      height: 16,
      rotation: 0,
    },
    {
      id: decorIdPlant,
      kind: 'plant',
      x: 280,
      y: 160,
      width: 36,
      height: 36,
      rotation: 0,
    },
  ];
  const putRes = await fetch(`${api}/floors/${floor.id}`, {
    method: 'PUT',
    headers: { ...auth, 'Content-Type': 'application/json' },
    body: JSON.stringify({ decorations }),
  });
  if (!putRes.ok) {
    console.error('PUT decorations failed', putRes.status, await putRes.text());
    process.exit(1);
  }
  const putBody = await putRes.json();
  if (!Array.isArray(putBody.decorations) || putBody.decorations.length < 2) {
    console.error('PUT response missing decorations', putBody);
    process.exit(1);
  }
  console.log('API: saved wall + plant on floor', floor.id);

  const reload = await fetch(`${api}/floors`, { headers: auth });
  const reloaded = (await reload.json()).find((f) => f.id === floor.id);
  const ids = new Set((reloaded?.decorations || []).map((d) => d.id));
  if (!ids.has(decorIdWall) || !ids.has(decorIdPlant)) {
    console.error('Reload missing décor ids', reloaded?.decorations);
    process.exit(1);
  }
  console.log('API: decorations survive reload');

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
    await page.type('input[type="email"], input[name="email"], #email', loginEmail, {
      delay: 10,
    });
    await page.type('input[type="password"], input[name="password"], #password', loginPassword, {
      delay: 10,
    });
    await Promise.all([
      page.waitForNavigation({ waitUntil: 'networkidle2', timeout: 20000 }).catch(() => null),
      page.click('button[type="submit"]'),
    ]);
    await sleep(800);

    await page.goto(new URL('/tables/canvas', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('[data-testid="tables-canvas-root"]', { timeout: 15000 });
    await sleep(1000);

    const wallOnCanvas = await page.$('[data-testid^="floor-decor-wall-"]');
    const plantOnCanvas = await page.$('[data-testid^="floor-decor-plant-"]');
    if (!wallOnCanvas || !plantOnCanvas) {
      console.error('Canvas missing wall/plant décor after API seed');
      process.exit(1);
    }
    console.log('UI: décor visible on Tables canvas');

    const palette = await page.$('[data-testid="floor-decor-palette"]');
    if (!palette) {
      // May be hidden if a table is selected — click empty canvas area
      await page.click('[data-testid="tables-canvas-root"]');
      await sleep(400);
    }
    const palette2 = await page.$('[data-testid="floor-decor-palette"]');
    if (!palette2) {
      console.warn('UI: décor palette not visible (table selected?); continuing');
    } else {
      console.log('UI: décor palette present');
    }

    await page.goto(new URL('/waiter', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.waitForSelector('[data-testid="waiter-floor-root"]', { timeout: 15000 });
    await sleep(1000);
    const wfWall = await page.$('[data-testid="waiter-floor-decor-wall"]');
    const wfPlant = await page.$('[data-testid="waiter-floor-decor-plant"]');
    if (!wfWall || !wfPlant) {
      console.error('Waiter floor missing décor');
      process.exit(1);
    }
    console.log('UI: décor visible on Waiter floor (read-only)');

    // Cleanup: clear test decorations we added (keep other décor if any)
    const keep = (reloaded?.decorations || []).filter(
      (d) => d.id !== decorIdWall && d.id !== decorIdPlant
    );
    await fetch(`${api}/floors/${floor.id}`, {
      method: 'PUT',
      headers: { ...auth, 'Content-Type': 'application/json' },
      body: JSON.stringify({ decorations: keep }),
    });

    console.log('PASS: floor decorations (#524)');
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
