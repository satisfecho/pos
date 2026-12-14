#!/usr/bin/env node
/**
 * Design-review surface smoke for agent 018.
 * Opens one path, checks fixed/sticky overlap heuristics, writes JSON + PNG under tmp/.
 *
 * Env:
 *   BASE_URL (default http://127.0.0.1:4202)
 *   DESIGN_SURFACE_PATH (default /)
 *   DESIGN_SURFACE_AUTH none|platform|staff
 *   DESIGN_VIEWPORT mobile|desktop
 *   PLATFORM_OPERATOR_EMAIL / PLATFORM_OPERATOR_PASSWORD
 *   LOGIN_EMAIL / LOGIN_PASSWORD (staff)
 *   HEADLESS
 */
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { isHeadless } from './puppeteer-headless.mjs';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../..');
const TMP = path.join(REPO_ROOT, 'tmp');

const BASE_URL = process.env.BASE_URL || 'http://127.0.0.1:4202';
const SURFACE_PATH = process.env.DESIGN_SURFACE_PATH || '/';
const AUTH = process.env.DESIGN_SURFACE_AUTH || 'none';
const VIEWPORT = process.env.DESIGN_VIEWPORT || 'mobile';
const PLATFORM_EMAIL = process.env.PLATFORM_OPERATOR_EMAIL || 'platform-test@amvara.de';
const PLATFORM_PASSWORD = process.env.PLATFORM_OPERATOR_PASSWORD || 'test-platform-ops-123';
const STAFF_EMAIL = process.env.LOGIN_EMAIL || process.env.DEMO_LOGIN_EMAIL || '';
const STAFF_PASSWORD = process.env.LOGIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD || '';

const CHROME_PATH =
  process.env.CHROME_PATH ||
  (process.platform === 'darwin'
    ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    : process.platform === 'win32'
      ? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
      : '/usr/bin/google-chrome');

function viewportOpts() {
  if (VIEWPORT === 'desktop') {
    return { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false };
  }
  return { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true };
}

async function loginPlatform(page) {
  await page.goto(`${BASE_URL}/platform/login`, { waitUntil: 'networkidle0', timeout: 30000 });
  await page.waitForSelector('input#email', { timeout: 10000 });
  await page.type('input#email', PLATFORM_EMAIL);
  await page.type('input#password', PLATFORM_PASSWORD);
  await page.click('button[type="submit"]');
  await page.waitForFunction(() => location.pathname.startsWith('/platform'), { timeout: 15000 });
}

async function loginStaff(page) {
  if (!STAFF_EMAIL || !STAFF_PASSWORD) {
    throw new Error('Staff design surface needs LOGIN_EMAIL / LOGIN_PASSWORD (or DEMO_LOGIN_*)');
  }
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle0', timeout: 30000 });
  await page.waitForSelector('input[type="email"], input#email', { timeout: 10000 });
  const emailSel = (await page.$('input#email')) ? 'input#email' : 'input[type="email"]';
  const passSel = (await page.$('input#password')) ? 'input#password' : 'input[type="password"]';
  await page.type(emailSel, STAFF_EMAIL);
  await page.type(passSel, STAFF_PASSWORD);
  await page.click('button[type="submit"]');
  await page.waitForFunction(() => !location.pathname.includes('/login'), { timeout: 20000 });
}

async function main() {
  fs.mkdirSync(TMP, { recursive: true });
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const safeId = SURFACE_PATH.replace(/[^\w/-]+/g, '_').replace(/\//g, '-').replace(/^-/, '') || 'root';
  const jsonPath = path.join(TMP, `design-review-${safeId}-${stamp}.json`);
  const pngPath = path.join(TMP, `design-review-${safeId}-${stamp}.png`);

  const browser = await puppeteer.launch({
    headless: isHeadless(),
    executablePath: CHROME_PATH,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();
  await page.setViewport(viewportOpts());

  try {
    if (AUTH === 'platform') await loginPlatform(page);
    else if (AUTH === 'staff') await loginStaff(page);

    const url = `${BASE_URL}${SURFACE_PATH.startsWith('/') ? SURFACE_PATH : `/${SURFACE_PATH}`}`;
    await page.goto(url, { waitUntil: 'networkidle0', timeout: 45000 });
    await new Promise((r) => setTimeout(r, 800));

    const findings = await page.evaluate(() => {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const out = [];
      const nodes = [...document.querySelectorAll('body *')];
      for (const el of nodes) {
        const st = getComputedStyle(el);
        const pos = st.position;
        if (pos !== 'fixed' && pos !== 'sticky') continue;
        const r = el.getBoundingClientRect();
        if (r.width < 8 || r.height < 8) continue;
        const area = r.width * r.height;
        const vpArea = vw * vh;
        const frac = area / vpArea;
        const bottomHeavy = r.top > vh * 0.55 && r.height > vh * 0.18;
        const coversCenter =
          r.left < vw * 0.2 && r.right > vw * 0.8 && r.top < vh * 0.4 && r.bottom > vh * 0.6;
        if (frac >= 0.22 || bottomHeavy || coversCenter) {
          const text = (el.innerText || '').trim().slice(0, 80).replace(/\s+/g, ' ');
          out.push({
            tag: el.tagName.toLowerCase(),
            className: String(el.className || '').slice(0, 120),
            position: pos,
            frac: Math.round(frac * 1000) / 1000,
            heightPx: Math.round(r.height),
            top: Math.round(r.top),
            text,
            reason: frac >= 0.22 ? 'large_fraction' : bottomHeavy ? 'large_bottom_bar' : 'covers_center',
          });
        }
      }
      // Deduplicate similar
      const seen = new Set();
      return out.filter((f) => {
        const k = `${f.className}|${f.reason}|${f.heightPx}`;
        if (seen.has(k)) return false;
        seen.add(k);
        return true;
      });
    });

    await page.screenshot({ path: pngPath, fullPage: false });

    const report = {
      ok: findings.length === 0,
      baseUrl: BASE_URL,
      path: SURFACE_PATH,
      auth: AUTH,
      viewport: VIEWPORT,
      screenshot: pngPath,
      findings,
      checkedAt: new Date().toISOString(),
    };
    fs.writeFileSync(jsonPath, JSON.stringify(report, null, 2));
    console.log(`OK: wrote ${jsonPath}`);
    console.log(`OK: screenshot ${pngPath}`);
    console.log(`FINDINGS: ${findings.length}`);
    for (const f of findings) {
      console.log(`- ${f.reason} ${f.tag}.${f.className} h=${f.heightPx} frac=${f.frac} "${f.text}"`);
    }
    if (findings.length) process.exitCode = 2;
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error('FAIL:', err.message || err);
  process.exit(1);
});
