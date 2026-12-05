#!/usr/bin/env node
/**
 * Puppeteer smoke: tenant staff_home_mode waiter_floor (#523).
 *
 * Sets mode via API, logs in, asserts landing on /waiter and brand href.
 * Restores previous mode afterward.
 *
 * Usage (from repo root):
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-staff-home-waiter-floor.mjs
 *
 * Env: LOGIN_EMAIL / LOGIN_PASSWORD or DEMO_LOGIN_*; optional WAITER_LOGIN_*;
 * TENANT_ID (default 1).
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
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

function normalizeMode(raw) {
  const m = String(raw || '')
    .trim()
    .toLowerCase();
  if (m === 'tables_canvas' || m === 'waiter_floor') return m;
  return 'dashboard';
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
  // Prefer waiter credentials when present; otherwise owner/admin still lands on
  // /waiter when staff_home_mode=waiter_floor.
  const loginEmail =
    process.env.WAITER_LOGIN_EMAIL ||
    process.env.LOGIN_EMAIL ||
    process.env.ADMIN_EMAIL ||
    process.env.DEMO_LOGIN_EMAIL;
  const loginPassword =
    process.env.WAITER_LOGIN_PASSWORD ||
    process.env.LOGIN_PASSWORD ||
    process.env.ADMIN_PASSWORD ||
    process.env.DEMO_LOGIN_PASSWORD;
  const tenantId = process.env.TENANT_ID || process.env.LOGIN_TENANT_ID || '1';

  if (!loginEmail || !loginPassword) {
    console.error('Credentials required: WAITER_LOGIN_* or LOGIN_* / DEMO_LOGIN_*');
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
    prevMode = normalizeMode(settings.staff_home_mode);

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
      'waiter_floor'
    );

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
    if (!/\/waiter(\?|$)/.test(new URL(afterLogin).pathname)) {
      console.log('FAIL: expected /waiter after login, got', afterLogin);
      process.exit(1);
    }
    console.log('OK: login landed on /waiter');

    const title = await page.$('[data-testid="waiter-floor-title"], h1');
    if (!title) {
      console.log('FAIL: Waiter floor heading missing');
      process.exit(1);
    }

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
    if (href !== '/waiter') {
      console.log('FAIL: brand href expected /waiter, got', href);
      process.exit(1);
    }

    const homeHref = await page.evaluate(() => {
      const links = Array.from(document.querySelectorAll('aside.sidebar a.nav-link'));
      const homeLink = links.find((a) => (a.getAttribute('href') || '') === '/dashboard');
      return homeLink ? homeLink.getAttribute('href') : null;
    });
    if (homeHref !== '/dashboard') {
      console.log('FAIL: NAV.HOME should stay /dashboard, got', homeHref);
      process.exit(1);
    }

    console.log('PASS: staff_home_mode waiter_floor login + brand; Home stays dashboard');
    process.exitCode = 0;
  } catch (err) {
    console.error('FAIL:', err);
    process.exitCode = 1;
  } finally {
    try {
      const apiBase = new URL('/api', baseUrl).href.replace(/\/$/, '');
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
