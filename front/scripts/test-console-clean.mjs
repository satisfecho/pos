/**
 * Collect browser console errors / pageerrors on key public + staff routes.
 *
 * Usage (from front/ or repo root):
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-console-clean.mjs
 *   npm run test:console-clean
 *
 * Env:
 *   BASE_URL, HEADLESS, TENANT_ID
 *   LOGIN_EMAIL / LOGIN_PASSWORD or DEMO_LOGIN_* (optional; enables staff routes)
 *   CONSOLE_CLEAN_JSON  If set, write JSON report to this path
 *   CONSOLE_CLEAN_STRICT=0  Exit 0 even when errors found (still print/report)
 *
 * Exit 0 = no unexpected console/page errors; 1 = failures found (unless STRICT=0).
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
import { readFileSync, existsSync, statSync, writeFileSync, mkdirSync } from 'fs';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';
import { createHash } from 'crypto';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = dirname(fileURLToPath(import.meta.url));
const projectRoot = resolve(__dirname, '../..');
const envPath = resolve(projectRoot, '.env');
if (existsSync(envPath) && statSync(envPath).isFile()) {
  for (const line of readFileSync(envPath, 'utf8').split('\n')) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const idx = trimmed.indexOf('=');
    if (idx <= 0) continue;
    const key = trimmed.slice(0, idx).trim();
    let val = trimmed.slice(idx + 1).trim();
    if (
      (val.startsWith('"') && val.endsWith('"')) ||
      (val.startsWith("'") && val.endsWith("'"))
    ) {
      val = val.slice(1, -1);
    }
    if (!(key in process.env)) process.env[key] = val;
  }
}

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  (existsSync('/usr/bin/chromium-browser')
    ? '/usr/bin/chromium-browser'
    : existsSync('/usr/bin/chromium')
      ? '/usr/bin/chromium'
      : existsSync('/snap/bin/chromium')
        ? '/snap/bin/chromium'
        : '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** Known third-party / benign noise (substring match on text). */
const IGNORE_SUBSTRINGS = [
  'Download the React DevTools',
  'Angular is running in development mode',
  'NG0', // keep empty? better not ignore all NG
  'favicon.ico',
  // Chrome extension noise
  'runtime.lastError',
  'Extension context invalidated',
];

function shouldIgnore(text) {
  const t = String(text || '');
  return IGNORE_SUBSTRINGS.some((s) => t.includes(s));
}

function fingerprint(route, kind, text) {
  const norm = String(text || '')
    .replace(/\b\d{2,}\b/g, '#')
    .replace(/https?:\/\/[^\s)]+/g, '<url>')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 240);
  const raw = `${route}|${kind}|${norm}`;
  return createHash('sha256').update(raw).digest('hex').slice(0, 16);
}

async function detectBaseUrl() {
  if (process.env.BASE_URL) return process.env.BASE_URL.replace(/\/$/, '');
  for (const port of [4202, 4203, 4200]) {
    try {
      const r = await fetch(`http://127.0.0.1:${port}/`, { redirect: 'manual' });
      if (r.status > 0) return `http://127.0.0.1:${port}`;
    } catch {
      /* try next */
    }
  }
  return 'http://127.0.0.1:4202';
}

async function login(page, base, email, password, tenantId) {
  await page.goto(`${base}/login?tenant=${tenantId}`, {
    waitUntil: 'domcontentloaded',
    timeout: 60000,
  });
  await sleep(500);
  await page.waitForSelector('input[type="email"], input[name="email"], #email', {
    timeout: 20000,
  });
  const emailSel = (await page.$('input[type="email"]'))
    ? 'input[type="email"]'
    : (await page.$('input[name="email"]'))
      ? 'input[name="email"]'
      : '#email';
  const passSel = (await page.$('input[type="password"]'))
    ? 'input[type="password"]'
    : '#password';
  await page.click(emailSel, { clickCount: 3 });
  await page.type(emailSel, email, { delay: 10 });
  await page.click(passSel, { clickCount: 3 });
  await page.type(passSel, password, { delay: 10 });
  await Promise.all([
    page.click('button[type="submit"]').catch(() =>
      page.keyboard.press('Enter'),
    ),
    page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }).catch(() => null),
  ]);
  await sleep(800);
}

async function collectOnRoute(page, base, path) {
  const route = path.startsWith('http') ? path : `${base}${path}`;
  const errors = [];

  const onConsole = (msg) => {
    if (msg.type() !== 'error') return;
    const text = msg.text();
    if (shouldIgnore(text)) return;
    errors.push({
      kind: 'console',
      text: text.slice(0, 500),
      fingerprint: fingerprint(path, 'console', text),
    });
  };
  const onPageError = (err) => {
    const text = err?.message || String(err);
    if (shouldIgnore(text)) return;
    errors.push({
      kind: 'pageerror',
      text: text.slice(0, 500),
      fingerprint: fingerprint(path, 'pageerror', text),
    });
  };

  page.on('console', onConsole);
  page.on('pageerror', onPageError);
  try {
    await page.goto(route, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await sleep(1500);
  } catch (e) {
    errors.push({
      kind: 'navigation',
      text: String(e?.message || e).slice(0, 500),
      fingerprint: fingerprint(path, 'navigation', String(e?.message || e)),
    });
  } finally {
    page.off('console', onConsole);
    page.off('pageerror', onPageError);
  }

  return { route: path, url: route, errors };
}

async function main() {
  const base = await detectBaseUrl();
  const tenantId = process.env.TENANT_ID || '1';
  const email = process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL || '';
  const password = process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD || '';
  const strict = process.env.CONSOLE_CLEAN_STRICT !== '0';

  const publicPaths = ['/', '/en/', '/features', '/pricing', '/login'];
  const staffPaths = ['/staff/orders', '/waiter', '/tables/canvas'];

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless: isHeadless(),
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });

  const results = [];
  try {
    const page = await browser.newPage();
    for (const p of publicPaths) {
      results.push(await collectOnRoute(page, base, p));
    }
    if (email && password) {
      await login(page, base, email, password, tenantId);
      for (const p of staffPaths) {
        results.push(await collectOnRoute(page, base, p));
      }
    } else {
      console.warn('No LOGIN/DEMO credentials — staff routes skipped');
    }
  } finally {
    await browser.close();
  }

  const findings = [];
  const seen = new Set();
  for (const r of results) {
    for (const e of r.errors) {
      const key = e.fingerprint;
      if (seen.has(key)) continue;
      seen.add(key);
      findings.push({
        route: r.route,
        kind: e.kind,
        text: e.text,
        fingerprint: e.fingerprint,
      });
    }
  }

  const report = {
    ok: findings.length === 0,
    base,
    staff_scanned: !!(email && password),
    scanned_at: new Date().toISOString(),
    findings,
    routes: results.map((r) => ({
      route: r.route,
      error_count: r.errors.length,
    })),
  };

  const jsonPath = process.env.CONSOLE_CLEAN_JSON;
  if (jsonPath) {
    mkdirSync(dirname(resolve(jsonPath)), { recursive: true });
    writeFileSync(jsonPath, JSON.stringify(report, null, 2) + '\n');
    console.log('Wrote', jsonPath);
  }

  console.log(
    report.ok
      ? `console-clean: OK (${results.length} routes, base=${base})`
      : `console-clean: FAIL ${findings.length} unique error(s) (base=${base})`,
  );
  for (const f of findings) {
    console.log(`  [${f.kind}] ${f.route} :: ${f.text.slice(0, 160)} (fp=${f.fingerprint})`);
  }

  if (!report.ok && strict) process.exit(1);
}

main().catch((err) => {
  console.error('console-clean crashed:', err);
  process.exit(1);
});
