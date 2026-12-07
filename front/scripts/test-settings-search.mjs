#!/usr/bin/env node
/**
 * Smoke: Settings search (#535) - type a keyword, assert matching section activates.
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:4202 npm run test:settings-search --prefix front
 * Env: LOGIN_EMAIL / LOGIN_PASSWORD (or DEMO_LOGIN_*), HEADLESS
 */
import { createRequire } from 'module';
import { readFileSync, existsSync } from 'fs';
import { join, resolve } from 'path';
import { fileURLToPath } from 'url';
import { isHeadless } from './puppeteer-headless.mjs';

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
    } catch {
      /* ignore */
    }
  }
}

function chromePath() {
  const candidates = [
    process.env.CHROME_PATH,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean);
  return candidates.find((p) => existsSync(p));
}

async function detectBaseUrl() {
  if (process.env.BASE_URL) return process.env.BASE_URL.replace(/\/$/, '');
  for (const port of [4203, 4202, 4200]) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/`);
      if (res.ok || res.status === 304) return `http://127.0.0.1:${port}`;
    } catch {
      /* try next */
    }
  }
  throw new Error('No app on 4203/4202/4200');
}

loadEnv();
const baseUrl = await detectBaseUrl();
const email = process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL;
const password = process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD;
if (!email || !password) {
  console.error('Need LOGIN_EMAIL/PASSWORD or DEMO_LOGIN_*');
  process.exit(1);
}

const chrome = chromePath();
if (!chrome) {
  console.error('FAIL: Chrome/Chromium not found');
  process.exit(1);
}

const browser = await puppeteer.launch({
  headless: isHeadless(),
  executablePath: chrome,
  args: ['--no-sandbox', '--disable-setuid-sandbox'],
});
const page = await browser.newPage();
let failed = false;

try {
  await page.setViewport({ width: 1280, height: 900 });
  await page.goto(`${baseUrl}/login?tenant=1`, { waitUntil: 'networkidle2' });
  await page.waitForSelector('input[type="email"], input[name="email"]', { timeout: 15000 });
  await page.type('input[type="email"], input[name="email"]', email);
  await page.type('input[type="password"], input[name="password"]', password);
  await Promise.all([
    page.click('button[type="submit"]'),
    page.waitForNavigation({ waitUntil: 'networkidle2' }).catch(() => {}),
  ]);

  await page.goto(`${baseUrl}/settings`, { waitUntil: 'networkidle2' });
  await page.waitForSelector('[data-testid="settings-search-input"]', { timeout: 15000 });

  const search = await page.$('[data-testid="settings-search-input"]');
  await search.click({ clickCount: 3 });
  await search.type('passkey', { delay: 20 });

  await page.waitForSelector('[data-testid="settings-search-results"]', { timeout: 5000 });
  await page.waitForSelector('[data-testid="settings-search-hit-security"]', { timeout: 5000 });
  console.log('search results for passkey ok');

  await page.click('[data-testid="settings-search-hit-security"]');
  await page.waitForSelector('[data-testid="settings-security-section"]', { timeout: 10000 });
  await page.waitForFunction(
    () =>
      location.search.includes('section=security') &&
      location.hash === '#security' &&
      !!document.querySelector('[data-testid="settings-passkeys-card"]'),
    { timeout: 10000 }
  );
  console.log('passkey hit opened Security + passkeys card');

  // Empty query restores full nav
  await page.click('[data-testid="settings-search-input"]', { clickCount: 3 });
  await page.keyboard.press('Backspace');
  await page.waitForFunction(
    () => !document.querySelector('[data-testid="settings-search-results"]'),
    { timeout: 5000 }
  );
  const navRestored = await page.evaluate(
    () => !!document.querySelector('[data-testid="settings-payments-tab"]')
  );
  console.log('nav restored after clear', navRestored);
  if (!navRestored) {
    console.error('FAIL: full settings nav should return when search is cleared');
    failed = true;
  }

  // No matches empty state
  await page.type('[data-testid="settings-search-input"]', 'zzzz-not-a-setting', { delay: 10 });
  await page.waitForSelector('[data-testid="settings-search-empty"]', { timeout: 5000 });
  console.log('empty state ok');

  await page.keyboard.press('Escape');
  await page.waitForFunction(() => {
    const input = document.querySelector('[data-testid="settings-search-input"]');
    return input instanceof HTMLInputElement && input.value === '';
  }, { timeout: 5000 });
  console.log('escape clears search');
} catch (e) {
  console.error(e);
  failed = true;
} finally {
  await browser.close();
}

if (failed) {
  console.error('>>> RESULT: Settings search smoke FAILED');
  process.exit(1);
}
console.log('>>> RESULT: Settings search smoke passed.');
