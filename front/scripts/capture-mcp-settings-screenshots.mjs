#!/usr/bin/env node
/**
 * Capture Settings → MCP / Agents screenshots for docs/0108 (#495, #538).
 * Redacts smcp_ secrets and long Bearer tokens in the DOM before capture.
 *
 * Usage (from repo root):
 *   LOGIN_EMAIL=... LOGIN_PASSWORD=... BASE_URL=http://127.0.0.1:4202 \
 *     node front/scripts/capture-mcp-settings-screenshots.mjs
 *
 * Env: BASE_URL, LOGIN_EMAIL / DEMO_LOGIN_*, HEADLESS, PUPPETEER_EXECUTABLE_PATH
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
import { existsSync, readFileSync, mkdirSync } from 'fs';
import { resolve, dirname, join } from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(__dirname, '../..');
const outDir = join(repoRoot, 'docs', 'screenshots');

const CHROME_CANDIDATES = [
  process.env.PUPPETEER_EXECUTABLE_PATH,
  '/usr/bin/chromium-browser',
  '/snap/bin/chromium',
  '/usr/bin/chromium',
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
  for (const port of [4202, 4203, 4200, 14202]) {
    const url = `http://127.0.0.1:${port}`;
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(1500) });
      if (res.ok || res.status < 500) return url;
    } catch {
      /* try next */
    }
  }
  throw new Error('No BASE_URL responding (tried 4202/4203/4200/14202)');
}

function chromePath() {
  for (const p of CHROME_CANDIDATES) {
    if (existsSync(p)) return p;
  }
  throw new Error('No Chromium/Chrome found; set PUPPETEER_EXECUTABLE_PATH');
}

async function staffLogin(page, baseUrl, email, password) {
  await page.goto(new URL('/login', baseUrl).href, { waitUntil: 'networkidle2', timeout: 30000 });
  await page.waitForSelector('input[type="email"], input[name="username"], input[type="text"]', {
    timeout: 15000,
  });
  const emailSel = (await page.$('input[type="email"]'))
    ? 'input[type="email"]'
    : (await page.$('input[name="username"]'))
      ? 'input[name="username"]'
      : 'input[type="text"]';
  await page.click(emailSel, { clickCount: 3 });
  await page.type(emailSel, email);
  await page.type('input[type="password"]', password);
  const submitBtn = await page.$('button[type="submit"]');
  if (submitBtn) await submitBtn.click();
  await new Promise((r) => setTimeout(r, 4000));
  if (page.url().includes('/login')) {
    throw new Error('Staff login failed (still on /login)');
  }
}

async function redactSecrets(page) {
  await page.evaluate(() => {
    const redact = (text) => {
      if (!text) return text;
      return String(text)
        .replace(/smcp_[A-Za-z0-9_\-]+/g, 'smcp_REDACTED_SECRET')
        .replace(/Bearer\s+smcp_[A-Za-z0-9_\-]+/gi, 'Bearer smcp_REDACTED_SECRET');
    };
    document.querySelectorAll('code, pre, [data-testid="mcp-token-once"] code').forEach((el) => {
      if (el.textContent && /smcp_/.test(el.textContent)) {
        el.textContent = redact(el.textContent);
      }
    });
  });
}

async function shot(page, file, selector) {
  await redactSecrets(page);
  const filePath = join(outDir, file);
  const el = selector ? await page.$(selector) : null;
  if (el) {
    await el.screenshot({ path: filePath });
  } else {
    await page.screenshot({ path: filePath, fullPage: false });
  }
  console.log('  saved:', file);
}

async function main() {
  loadEnv();
  const baseUrl = await detectBaseUrl();
  const email = process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL;
  const password = process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD;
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
    defaultViewport: { width: 1280, height: 900 },
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();

  try {
    await staffLogin(page, baseUrl, email, password);
    await page.goto(new URL('/settings#mcp', baseUrl).href, {
      waitUntil: 'networkidle2',
      timeout: 30000,
    });
    await new Promise((r) => setTimeout(r, 1500));
    // Fragment routing can race; click MCP tab explicitly
    const mcpTab = await page.$('[data-testid="settings-mcp-tab"]');
    if (mcpTab) {
      await mcpTab.click();
      await new Promise((r) => setTimeout(r, 1000));
    } else {
      await page.evaluate(() => {
        const el = [...document.querySelectorAll('button, a')].find((b) =>
          /mcp\s*\/\s*(agents|claude)|mcp|agents/i.test(b.textContent || ''),
        );
        el?.click();
      });
      await new Promise((r) => setTimeout(r, 1000));
    }
    await page.waitForSelector('[data-testid="settings-mcp-section"]', { timeout: 20000 });
    await new Promise((r) => setTimeout(r, 1200));

    // Enable MCP if toggle is present and unchecked
    const toggle = await page.$('[data-testid="mcp-enabled-toggle"]');
    if (toggle) {
      const checked = await page.$eval('[data-testid="mcp-enabled-toggle"]', (el) => el.checked);
      if (!checked) {
        await toggle.click();
        await new Promise((r) => setTimeout(r, 1500));
      }
    }

    await shot(page, 'mcp-settings-overview.png', '[data-testid="settings-mcp-section"]');

    // Create-key panel (scope hint visible)
    await shot(page, 'mcp-settings-create-key.png', '[data-testid="mcp-create-key"]');

    // Create a disposable key so token-once + list populate (revoked after shots)
    const createBtn = await page.$('[data-testid="mcp-create-btn"]');
    if (createBtn) {
      await page.$eval('[data-testid="mcp-create-key"] input[type="text"]', (el) => {
        el.value = 'Docs screenshot key';
        el.dispatchEvent(new Event('input', { bubbles: true }));
      });
      await createBtn.click();
      await page.waitForSelector('[data-testid="mcp-token-once"]', { timeout: 15000 }).catch(() => null);
      await new Promise((r) => setTimeout(r, 800));
      await redactSecrets(page);
      // Prefer the one-time secret card (redacted) as the create-key doc shot
      if (await page.$('[data-testid="mcp-token-once"]')) {
        await shot(page, 'mcp-settings-create-key.png', '[data-testid="mcp-token-once"]');
      }
    }

    await page.waitForSelector('[data-testid="mcp-key-list"]', { timeout: 10000 }).catch(() => null);
    if (await page.$('[data-testid="mcp-key-list"]')) {
      await shot(page, 'mcp-settings-keys.png', '[data-testid="mcp-key-list"]');
    } else {
      await shot(page, 'mcp-settings-keys.png', '[data-testid="settings-mcp-section"]');
    }

    const refresh = await page.$('button');
    // Prefer explicit refresh activity control via text walk
    await page.evaluate(() => {
      const buttons = [...document.querySelectorAll('button')];
      const btn = buttons.find((b) => /refresh activity|actividad|aktualisieren/i.test(b.textContent || ''));
      btn?.click();
    });
    await new Promise((r) => setTimeout(r, 1000));
    if (await page.$('[data-testid="mcp-activity-list"]')) {
      await shot(page, 'mcp-settings-activity.png', '[data-testid="mcp-activity-list"]');
    } else {
      await shot(page, 'mcp-settings-activity.png', '[data-testid="settings-mcp-section"]');
    }

    // Best-effort revoke of the docs key (dialog must be handled before click)
    page.once('dialog', async (d) => {
      try {
        await d.accept();
      } catch {
        /* ignore */
      }
    });
    await page.evaluate(() => {
      const items = [...document.querySelectorAll('[data-testid="mcp-key-list"] li')];
      const docs = items.find((li) => /Docs screenshot key/i.test(li.textContent || ''));
      const revoke =
        docs &&
        [...docs.querySelectorAll('button')].find((b) =>
          /revoke|revocar|widerrufen/i.test(b.textContent || ''),
        );
      revoke?.click();
    });
    await new Promise((r) => setTimeout(r, 1200));

    console.log('Done MCP screenshots.');
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
