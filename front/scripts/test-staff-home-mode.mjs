#!/usr/bin/env node
/**
 * Puppeteer smoke: tenant staff_home_mode tables_canvas (#510).
 *
 * Sets mode via API, logs in, asserts landing on /tables/canvas and brand href.
 * Restores dashboard mode afterward.
 *
 * Usage (from repo root):
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-staff-home-mode.mjs
 *
 * Env: LOGIN_EMAIL / LOGIN_PASSWORD or DEMO_LOGIN_*; TENANT_ID (default 1).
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
      readFileSync(envPath, 'utf8').split('\n').forEach((line) => {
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
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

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
  const tenantId = process.env.TENANT_ID || process.env.LOGIN_TENANT_ID || '1';

  if (!loginEmail || !loginPassword) {
    console.error('Credentials required: LOGIN_* or DEMO_LOGIN_*');
    process.exit(1);
  }

  console.log('BASE_URL:', baseUrl);
  console.log('Login as:', loginEmail);

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    defaultViewport: { width: 1280, height: 720 },
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  let prevMode = 'dashboard';

  try {
    // Login once to establish session cookies for API restore/set.
    await page.goto(new URL('/login?tenant=' + tenantId, baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.type('input[type="email"]', loginEmail);
    await page.type('input[type="password"]', loginPassword);
    await page.click('button[type="submit"]');
    await sleep(5000);
    if (page.url().includes('/login')) {
      console.log('FAIL: still on login');
      process.exit(1);
    }

    const apiBase = new URL('/api', baseUrl).href.replace(/\/$/, '');
    const settings = await page.evaluate(async (api) => {
      const r = await fetch(`${api}/tenant/settings`, { credentials: 'include' });
      if (!r.ok) throw new Error('GET settings ' + r.status);
      return r.json();
    }, apiBase);
    prevMode =
      settings.staff_home_mode === 'waiter_floor'
        ? 'waiter_floor'
        : settings.staff_home_mode === 'tables_canvas'
          ? 'tables_canvas'
          : 'dashboard';

    await page.evaluate(
      async (api, mode) => {
        const r = await fetch(`${api}/tenant/settings`, {
          method: 'PUT',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ staff_home_mode: mode }),
        });
        if (!r.ok) throw new Error('PUT settings ' + r.status + ' ' + (await r.text()));
      },
      apiBase,
      'tables_canvas'
    );

    // Logout and login again so post-login routing uses the new mode.
    await page.evaluate(async (api) => {
      await fetch(`${api}/logout`, { method: 'POST', credentials: 'include' });
    }, apiBase);
    await page.goto(new URL('/login?tenant=' + tenantId, baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 20000,
    });
    await page.type('input[type="email"]', loginEmail);
    await page.type('input[type="password"]', loginPassword);
    await page.click('button[type="submit"]');
    await sleep(6000);

    const afterLogin = page.url();
    if (!afterLogin.includes('/tables/canvas')) {
      console.log('FAIL: expected /tables/canvas after login, got', afterLogin);
      process.exit(1);
    }
    console.log('OK: login landed on /tables/canvas');

    await page.goto(new URL('/staff/orders', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 15000,
    });
    await sleep(1500);
    const brand = await page.$('aside.sidebar a[data-testid="sidebar-brand-home"]');
    if (!brand) {
      console.log('FAIL: sidebar brand link missing');
      process.exit(1);
    }
    const href = await page.evaluate((el) => el.getAttribute('href'), brand);
    if (href !== '/tables/canvas') {
      console.log('FAIL: brand href expected /tables/canvas, got', href);
      process.exit(1);
    }

    // Home nav should still point at dashboard.
    const homeHref = await page.evaluate(() => {
      const links = Array.from(document.querySelectorAll('aside.sidebar a.nav-link'));
      const homeLink = links.find((a) => (a.getAttribute('href') || '') === '/dashboard');
      return homeLink ? homeLink.getAttribute('href') : null;
    });
    if (homeHref !== '/dashboard') {
      console.log('FAIL: NAV.HOME should stay /dashboard, got', homeHref);
      process.exit(1);
    }

    console.log('PASS: staff_home_mode tables_canvas login + brand; Home stays dashboard');
    process.exitCode = 0;
  } catch (err) {
    console.error('FAIL:', err);
    process.exitCode = 1;
  } finally {
    try {
      const apiBase = new URL('/api', baseUrl).href.replace(/\/$/, '');
      // Ensure we can restore even if mid-test logout left us logged out.
      if (page.url().includes('/login')) {
        await page.type('input[type="email"]', loginEmail);
        await page.type('input[type="password"]', loginPassword);
        await page.click('button[type="submit"]');
        await sleep(4000);
      }
      await page.evaluate(
        async (api, mode) => {
          await fetch(`${api}/tenant/settings`, {
            method: 'PUT',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ staff_home_mode: mode }),
          });
        },
        apiBase,
        prevMode || 'dashboard'
      );
      console.log('Restored staff_home_mode to', prevMode || 'dashboard');
    } catch (e) {
      console.warn('Could not restore staff_home_mode:', e);
    }
    await browser.close();
    process.exit(process.exitCode || 0);
  }
}

main();
