#!/usr/bin/env node
/**
 * Puppeteer smoke: Settings → Security shows login/security activity (#543).
 * Asserts Reports no longer hosts reports-activity-audit.
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:4202 LOGIN_EMAIL=... LOGIN_PASSWORD=... node front/scripts/test-settings-activity-audit.mjs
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
  if (!existsSync(envPath)) return;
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
loadEnv();

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

async function detectBaseUrl() {
  if (process.env.BASE_URL) return process.env.BASE_URL.replace(/\/$/, '');
  for (const port of [4203, 4202, 4200]) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/`, {
        method: 'head',
        signal: AbortSignal.timeout(1500),
      });
      if (res.ok || res.status < 500) return `http://127.0.0.1:${port}`;
    } catch (_) {}
  }
  return 'http://127.0.0.1:4202';
}

async function main() {
  const baseUrl = await detectBaseUrl();
  const loginEmail =
    process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL || process.env.ADMIN_EMAIL;
  const loginPassword =
    process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD || process.env.ADMIN_PASSWORD;
  if (!loginEmail || !loginPassword) {
    console.error('FAIL: set LOGIN_EMAIL and LOGIN_PASSWORD (or DEMO_LOGIN_*)');
    process.exit(1);
  }

  console.log('BASE_URL:', baseUrl);
  console.log('LOGIN:', loginEmail);

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: isHeadless(),
    defaultViewport: { width: 1280, height: 900 },
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();
  page.setDefaultTimeout(30000);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  try {
    await page.goto(`${baseUrl}/login`, { waitUntil: 'networkidle2' });
    await page.waitForSelector('input[type="email"]');
    await page.type('input[type="email"]', loginEmail, { delay: 5 });
    await page.type('input[type="password"]', loginPassword, { delay: 5 });
    await page.click('button[type="submit"]');
    await sleep(3500);
    if (page.url().includes('/login')) {
      console.error('FAIL: still on login');
      await browser.close();
      process.exit(1);
    }

    console.log('1. Reports must not show activity audit...');
    await page.goto(`${baseUrl}/reports`, { waitUntil: 'networkidle2' });
    await sleep(2000);
    const onReports = await page.$('[data-testid="reports-activity-audit"]');
    if (onReports) {
      console.error('FAIL: reports-activity-audit still on /reports');
      await browser.close();
      process.exit(1);
    }
    console.log('   OK: not on Reports.');

    console.log('2. Settings → Security must show activity audit...');
    await page.goto(`${baseUrl}/settings?section=security#security`, {
      waitUntil: 'networkidle2',
    });
    await sleep(2500);
    const block = await page.waitForSelector('[data-testid="settings-activity-audit"]', {
      timeout: 15000,
    });
    if (!block) {
      console.error('FAIL: settings-activity-audit missing');
      await browser.close();
      process.exit(1);
    }
    const hasFilters = await page.$('[data-testid="settings-activity-category"]');
    const hasRefresh = await page.$('[data-testid="settings-activity-refresh"]');
    if (!hasFilters || !hasRefresh) {
      console.error('FAIL: activity filters/refresh missing');
      await browser.close();
      process.exit(1);
    }
    console.log('   OK: Settings → Security has login/security activity.');

    await browser.close();
    console.log('\n>>> RESULT: Settings activity audit smoke passed.');
    process.exit(0);
  } catch (err) {
    console.error('Error:', err.message);
    await browser.close();
    process.exit(1);
  }
}

main();
