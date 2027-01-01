#!/usr/bin/env node
/**
 * Puppeteer test: landing page shows version; optional login + sidebar navigation.
 *
 * Usage (from repo root):
 *   node front/scripts/test-landing-version.mjs
 *   BASE_URL=http://127.0.0.1:4202 node front/scripts/test-landing-version.mjs
 *
 * Env:
 *   BASE_URL   App URL (default: auto-detect port 4203, 4202, 4200 or http://satisfecho.de)
 *   HEADLESS   Default headless; set 0, false, or no for a visible browser.
 *   TENANT_ID  Login tenant (default 1). Used with DEMO_LOGIN_* / LOGIN_*.
 *   SKIP_LANDING_PACKAGE_VERSION_CHECK  Set to 1 to skip comparing footer semver to front/package.json
 *              (useful when BASE_URL points at a remote host whose deploy differs from this checkout).
 *   LANDING_VERSION_ONLY  Set to 1 or true to run only the landing/version check (no login/sidebar),
 *              even if `.env` defines DEMO_LOGIN_* / LOGIN_* (useful for production smoke when local
 *              demo credentials would 401 on the remote host).
 *   LANDING_SMOKE_NO_REACHABILITY_PROBE  Set to 1 to skip the HTTP reachability check before Puppeteer
 *              when BASE_URL is not localhost (default: probe so connection refused fails fast with a clear message).
 *
 * When LOGIN_EMAIL + LOGIN_PASSWORD or DEMO_LOGIN_EMAIL + DEMO_LOGIN_PASSWORD are set
 * (e.g. from repo root `.env`), after the landing check the script logs in at
 * `/login?tenant=1` and clicks every visible sidebar item (`a.nav-link`, then inventory
 * `a.nav-sublink` if present), asserting each navigation succeeds.
 * Without credentials, only the landing version assertion runs (smoke-friendly for CI).
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
import { readFileSync, existsSync, statSync } from 'fs';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const __dirname = dirname(fileURLToPath(import.meta.url));
const frontRoot = resolve(__dirname, '..');
const projectRoot = resolve(__dirname, '../..');
const envPath = resolve(projectRoot, '.env');
if (existsSync(envPath) && statSync(envPath).isFile()) {
  const content = readFileSync(envPath, 'utf8');
  for (const line of content.split('\n')) {
    const trimmed = line.trim();
    if (trimmed && !trimmed.startsWith('#')) {
      const idx = trimmed.indexOf('=');
      if (idx > 0) {
        const key = trimmed.slice(0, idx).trim();
        let val = trimmed.slice(idx + 1).trim();
        if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
          val = val.slice(1, -1);
        }
        if (!(key in process.env)) process.env[key] = val;
      }
    }
  }
}

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function readFrontPackageVersion() {
  try {
    const pkgPath = resolve(frontRoot, 'package.json');
    const pkg = JSON.parse(readFileSync(pkgPath, 'utf8'));
    return typeof pkg.version === 'string' ? pkg.version.trim() : null;
  } catch {
    return null;
  }
}

function readLandingDemoRestaurantName() {
  try {
    const i18nPath = resolve(frontRoot, 'public/i18n/en.json');
    const i18n = JSON.parse(readFileSync(i18nPath, 'utf8'));
    const name = i18n?.LANDING?.RESTAURANT_DEMO_NAME;
    return typeof name === 'string' ? name.trim() : null;
  } catch {
    return null;
  }
}

function isLocalBaseUrl(baseUrl) {
  try {
    const u = new URL(baseUrl);
    return (
      u.hostname === '127.0.0.1' ||
      u.hostname === 'localhost' ||
      u.hostname === '[::1]' ||
      u.hostname === '::1'
    );
  } catch {
    return false;
  }
}

/** Quick HTTP GET so sandbox / firewall issues surface before launching Chrome. */
async function assertRemoteBaseUrlReachable(baseUrl) {
  const url = new URL('/', baseUrl).href;
  const ac = new AbortController();
  const timer = setTimeout(() => ac.abort(), 12000);
  try {
    const res = await fetch(url, {
      method: 'GET',
      redirect: 'manual',
      signal: ac.signal,
    });
    res.body?.cancel?.();
    // Any TCP/TLS success with an HTTP status means the host is reachable for smoke purposes.
  } catch (e) {
    const msg = e?.name === 'AbortError' ? 'timeout (12s)' : e?.message || String(e);
    console.error(
      `Reachability probe failed for ${url}: ${msg}\n` +
        'Hint: run this script from a host with outbound HTTPS to BASE_URL (e.g. operator laptop, CI with egress, or curl from the app server). ' +
        'To skip this probe: LANDING_SMOKE_NO_REACHABILITY_PROBE=1'
    );
    process.exit(1);
  } finally {
    clearTimeout(timer);
  }
}

function pathnameMatches(actual, expected) {
  if (actual === expected) return true;
  if (expected !== '/' && actual.startsWith(expected + '/')) return true;
  return false;
}

async function waitForPath(page, expectedPath, timeout = 20000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    let p;
    try {
      p = new URL(page.url()).pathname;
    } catch {
      await sleep(50);
      continue;
    }
    if (pathnameMatches(p, expectedPath)) return;
    await sleep(100);
  }
  throw new Error(
    `Timeout waiting for path ${expectedPath}, last URL was ${page.url()}`
  );
}

async function clickSidebarNavLink(page, href, baseUrl) {
  const pathOnly = (href || '').split('?')[0];
  const expectedPath = new URL(pathOnly, baseUrl).pathname;
  const clicked = await page.evaluate((path) => {
    const norm = (h) => (h || '').split('?')[0];
    const links = Array.from(document.querySelectorAll('aside.sidebar > nav a.nav-link'));
    const a = links.find((el) => norm(el.getAttribute('href')) === path);
    if (a) {
      a.click();
      return true;
    }
    return false;
  }, pathOnly);
  if (!clicked) {
    throw new Error(`Sidebar nav-link not found for href ${pathOnly}`);
  }
  await waitForPath(page, expectedPath);
  await sleep(300);
}

async function clickSidebarSublink(page, href, baseUrl) {
  const pathOnly = (href || '').split('?')[0];
  const expectedPath = new URL(pathOnly, baseUrl).pathname;
  const clicked = await page.evaluate((path) => {
    const norm = (h) => (h || '').split('?')[0];
    const links = Array.from(document.querySelectorAll('aside.sidebar a.nav-sublink'));
    const a = links.find((el) => norm(el.getAttribute('href')) === path);
    if (a) {
      a.click();
      return true;
    }
    return false;
  }, pathOnly);
  if (!clicked) {
    throw new Error(`Sidebar nav-sublink not found for href ${pathOnly}`);
  }
  await waitForPath(page, expectedPath);
  await sleep(300);
}

async function ensureInventoryOpen(page) {
  const header = await page.$('aside.sidebar .nav-section button.nav-section-header');
  if (!header) return false;
  let n = await page.$$eval('aside.sidebar a.nav-sublink', (els) => els.length);
  if (n === 0) {
    await header.click();
    await sleep(400);
    n = await page.$$eval('aside.sidebar a.nav-sublink', (els) => els.length);
  }
  if (n === 0) {
    await header.click();
    await sleep(400);
  }
  return (await page.$$eval('aside.sidebar a.nav-sublink', (els) => els.length)) > 0;
}

async function main() {
  let baseUrl = process.env.BASE_URL;
  if (!baseUrl) {
    for (const port of [4203, 4202, 4200]) {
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
    baseUrl = baseUrl || 'http://satisfecho.de';
  }

  const tenantId = process.env.TENANT_ID != null ? String(process.env.TENANT_ID) : '1';
  const loginEmail =
    process.env.LOGIN_EMAIL || process.env.ADMIN_EMAIL || process.env.DEMO_LOGIN_EMAIL;
  const loginPassword =
    process.env.LOGIN_PASSWORD || process.env.ADMIN_PASSWORD || process.env.DEMO_LOGIN_PASSWORD;
  const landingVersionOnly =
    process.env.LANDING_VERSION_ONLY === '1' || process.env.LANDING_VERSION_ONLY === 'true';
  const hasLoginCreds = !landingVersionOnly && !!(loginEmail && loginPassword);

  const headless = isHeadless();
  console.log('BASE_URL:', baseUrl);
  console.log('Headless:', headless);
  if (landingVersionOnly) {
    console.log('Login + sidebar: skip (LANDING_VERSION_ONLY)');
  } else if (hasLoginCreds) {
    console.log('Login + sidebar: yes (tenant=' + tenantId + ')');
  } else {
    console.log('Login + sidebar: skip (set DEMO_LOGIN_EMAIL/DEMO_LOGIN_PASSWORD or LOGIN_* in .env)');
  }
  console.log('---');

  const skipReachabilityProbe =
    process.env.LANDING_SMOKE_NO_REACHABILITY_PROBE === '1' ||
    process.env.LANDING_SMOKE_NO_REACHABILITY_PROBE === 'true';
  if (!isLocalBaseUrl(baseUrl) && !skipReachabilityProbe) {
    console.log('0. Reachability probe (remote BASE_URL)...');
    await assertRemoteBaseUrlReachable(baseUrl);
    console.log('   OK: Host responds over HTTP(S).');
  } else if (!isLocalBaseUrl(baseUrl) && skipReachabilityProbe) {
    console.log('0. Reachability probe: skipped (LANDING_SMOKE_NO_REACHABILITY_PROBE)');
  }

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    defaultViewport: headless ? { width: 1280, height: 720 } : null,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });

  const page = await browser.newPage();
  page.on('console', (msg) => console.log('[browser]', msg.text()));

  try {
    await page.deleteCookie();

    console.log('1. Loading landing page (/)...');
    await page.goto(new URL('/', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });

    const urlAfterLanding = page.url();
    const pathAfterLanding = new URL(urlAfterLanding).pathname;
    if (pathAfterLanding === '/dashboard' || pathAfterLanding.startsWith('/login')) {
      console.log(
        '   Redirected to',
        pathAfterLanding,
        '- not on landing. Version check skipped (page is not landing).'
      );
      await browser.close();
      process.exit(0);
    }

    await page.waitForSelector('.landing-page', { timeout: 10000 });
    await page.waitForFunction(
      () => {
        const el =
          document.querySelector('[data-testid="landing-version"]') ||
          document.querySelector('.landing-version-bar');
        return el?.textContent?.trim().length > 0;
      },
      { timeout: 15000 }
    );

    const versionVisible = await page.evaluate(() => {
      const el =
        document.querySelector('[data-testid="landing-version"]') ||
        document.querySelector('.landing-version-bar');
      if (!el) return { found: false, text: '' };
      const style = window.getComputedStyle(el);
      const rect = el.getBoundingClientRect();
      const isVisible =
        style.display !== 'none' &&
        style.visibility !== 'hidden' &&
        style.opacity !== '0' &&
        rect.width > 0 &&
        rect.height > 0;
      return { found: true, text: (el.textContent || '').trim(), visible: isVisible };
    });

    if (!versionVisible.found) {
      console.log('   FAIL: [data-testid="landing-version"] not found in DOM.');
      await browser.close();
      process.exit(1);
    }

    if (!versionVisible.visible) {
      console.log('   FAIL: Version element exists but is not visible (display/opacity/rect).');
      await browser.close();
      process.exit(1);
    }

    const semverMatch = versionVisible.text.match(/(\d+\.\d+\.\d+)/);
    const semverInFooter = semverMatch ? semverMatch[1] : null;
    if (!versionVisible.text || !semverInFooter) {
      console.log('   FAIL: Version text missing or invalid:', JSON.stringify(versionVisible.text));
      await browser.close();
      process.exit(1);
    }

    const pkgVersion = readFrontPackageVersion();
    const skipPkgCheck =
      process.env.SKIP_LANDING_PACKAGE_VERSION_CHECK === '1' ||
      process.env.SKIP_LANDING_PACKAGE_VERSION_CHECK === 'true';
    if (
      !skipPkgCheck &&
      pkgVersion &&
      isLocalBaseUrl(baseUrl) &&
      semverInFooter !== pkgVersion
    ) {
      console.log(
        '   FAIL: Landing semver',
        JSON.stringify(semverInFooter),
        '!== package.json',
        JSON.stringify(pkgVersion),
        '(run `node front/scripts/get-commit-hash.js` after bumping version, or rebuild front)'
      );
      await browser.close();
      process.exit(1);
    }

    console.log('   Version element text:', versionVisible.text);

    console.log('1b. Landing restaurant demo card...');
    const expectedDemoName = readLandingDemoRestaurantName();
    await page.waitForFunction(
      () => {
        const loading = document.querySelector('.landing-restaurants .loading');
        return !loading;
      },
      { timeout: 15000 }
    );
    const restaurantCards = await page.evaluate(() => {
      const cards = Array.from(document.querySelectorAll('[data-testid="landing-tenant-card"]'));
      const names = cards.map((c) => {
        const el = c.querySelector('[data-testid="landing-tenant-name"]');
        return (el?.textContent || '').trim();
      });
      return { count: cards.length, names };
    });
    if (restaurantCards.count !== 1) {
      console.log(
        '   FAIL: Expected exactly 1 restaurant card on landing, found',
        restaurantCards.count
      );
      await browser.close();
      process.exit(1);
    }
    if (!expectedDemoName) {
      console.log('   FAIL: Could not read LANDING.RESTAURANT_DEMO_NAME from public/i18n/en.json');
      await browser.close();
      process.exit(1);
    }
    if (restaurantCards.names[0] !== expectedDemoName) {
      console.log(
        '   FAIL: Restaurant card name',
        JSON.stringify(restaurantCards.names[0]),
        '!== expected',
        JSON.stringify(expectedDemoName)
      );
      await browser.close();
      process.exit(1);
    }
    console.log('   OK: One restaurant card titled', JSON.stringify(expectedDemoName));

    console.log('1c. Branded demo QR (centre logo + powered by)...');
    await page.evaluate(() => document.querySelector('#demo')?.scrollIntoView());
    await page.waitForSelector('[data-testid="landing-tenant-card"] [data-testid="branded-qr"] canvas', {
      timeout: 15000,
    });
    const brandedQr = await page.evaluate(() => {
      const card = document.querySelector('[data-testid="landing-tenant-card"]');
      const branded = card?.querySelector('[data-testid="branded-qr"]');
      const powered =
        branded?.querySelector('[data-testid="branded-qr-powered"]')?.textContent?.trim() || '';
      const canvas = branded?.querySelector('canvas');
      let centreLight = false;
      if (canvas) {
        const ctx = canvas.getContext('2d');
        if (ctx) {
          const x = Math.floor(canvas.width / 2);
          const y = Math.floor(canvas.height / 2);
          const d = ctx.getImageData(x, y, 1, 1).data;
          centreLight = d[0] > 200 && d[1] > 200 && d[2] > 200;
        }
      }
      return {
        hasBranded: !!branded,
        powered,
        canvasW: canvas?.width || 0,
        centreLight,
      };
    });
    if (!brandedQr.hasBranded || !brandedQr.canvasW) {
      console.log('   FAIL: Branded QR canvas missing on landing demo card', brandedQr);
      await browser.close();
      process.exit(1);
    }
    if (!/satisfecho\.de/i.test(brandedQr.powered)) {
      console.log('   FAIL: powered-by label missing satisfecho.de:', JSON.stringify(brandedQr.powered));
      await browser.close();
      process.exit(1);
    }
    if (!brandedQr.centreLight) {
      console.log('   FAIL: QR centre is not light (logo white pad missing)', brandedQr);
      await browser.close();
      process.exit(1);
    }
    console.log('   OK: Branded QR with logo pad and', JSON.stringify(brandedQr.powered));

    console.log('1d. Mobile guest menu-link row (#672)...');
    await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    await page.evaluate(() => document.querySelector('#guests')?.scrollIntoView({ block: 'center' }));
    await page.waitForSelector('#landing-table-code', { timeout: 10000 });
    await sleep(300);
    const guestRowMobile = await page.evaluate(() => {
      const input = document.querySelector('.landing-guests__input');
      const submit = document.querySelector('.landing-guests__submit');
      const row = document.querySelector('.landing-guests__row');
      if (!input || !submit || !row) {
        return { ok: false, reason: 'guest row controls missing' };
      }
      const measureFits = (el, text) => {
        const cs = getComputedStyle(el);
        const canvas = document.createElement('canvas');
        const ctx = canvas.getContext('2d');
        if (!ctx) return false;
        ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
        const pad = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight);
        return ctx.measureText(text).width + pad <= el.getBoundingClientRect().width + 2;
      };
      const originalPlaceholder = input.getAttribute('placeholder') || '';
      const longPlaceholder = 'Поставете QR линк към менюто';
      const ir = input.getBoundingClientRect();
      const sr = submit.getBoundingClientRect();
      const rr = row.getBoundingClientRect();
      const stacked = sr.top >= ir.bottom - 2;
      const sameRow = Math.abs(ir.top - sr.top) < 8;
      const placeholderFits = measureFits(input, originalPlaceholder);
      const longFits = measureFits(input, longPlaceholder);
      const submitCompact = sr.width + 8 < rr.width && sr.width <= ir.width + 2;
      const ok =
        placeholderFits &&
        longFits &&
        submitCompact &&
        (stacked || (sameRow && sr.width <= ir.width));
      return {
        ok,
        placeholder: originalPlaceholder,
        inputW: Math.round(ir.width),
        submitW: Math.round(sr.width),
        rowW: Math.round(rr.width),
        stacked,
        sameRow,
        placeholderFits,
        longFits,
        submitCompact,
      };
    });
    if (!guestRowMobile.ok) {
      console.log('   FAIL: Guest menu-link row unusable at 390px:', guestRowMobile);
      await browser.close();
      process.exit(1);
    }
    console.log(
      '   OK: Guest field readable at 390px (input',
      guestRowMobile.inputW + 'px, Go',
      guestRowMobile.submitW + 'px, stacked=' + guestRowMobile.stacked + ')'
    );

    console.log('1e. Mobile landing nav CTA in viewport (#707)...');
    await page.evaluate(() => window.scrollTo(0, 0));
    await sleep(200);

    const measureNavCta = async () =>
      page.evaluate(() => {
        const cta = document.querySelector('.landing-nav__cta');
        if (!cta) return { ok: false, reason: 'landing-nav__cta missing' };
        const r = cta.getBoundingClientRect();
        const vw = window.innerWidth;
        const text = (cta.textContent || '').replace(/\s+/g, ' ').trim();
        const inViewport = r.left >= -1 && r.right <= vw + 1 && r.width > 8 && r.height > 8;
        const noInnerClip = cta.scrollWidth <= cta.clientWidth + 2;
        return {
          ok: inViewport && noInnerClip && text.length > 0,
          text,
          left: Math.round(r.left),
          right: Math.round(r.right),
          width: Math.round(r.width),
          vw,
          inViewport,
          noInnerClip,
          dir: document.documentElement.dir || 'ltr',
        };
      });

    const switchLandingLang = async (code) => {
      const select = await page.$('.landing-nav .language-select');
      if (!select) throw new Error('landing language select missing');
      await page.select('.landing-nav .language-select', code);
      await page.waitForFunction(
        (lang) => document.documentElement.lang === lang || document.documentElement.lang.startsWith(lang),
        { timeout: 8000 },
        code
      );
      await sleep(400);
    };

    const assertNavCta = (label, result) => {
      if (!result.ok) {
        console.log('   FAIL: Nav CTA clipped at 390px (' + label + '):', result);
        return false;
      }
      console.log(
        '   OK: Nav CTA in viewport (' + label + '):',
        JSON.stringify(result.text),
        'left=' + result.left,
        'right=' + result.right,
        'vw=' + result.vw
      );
      return true;
    };

    let navCtaOk = true;
    await page.goto(new URL('/en', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });
    await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    await page.waitForSelector('.landing-nav__cta', { timeout: 10000 });
    await sleep(300);
    navCtaOk = assertNavCta('en', await measureNavCta()) && navCtaOk;

    await page.goto(new URL('/de', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });
    await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    await page.waitForSelector('.landing-nav__cta', { timeout: 10000 });
    await sleep(300);
    navCtaOk = assertNavCta('de', await measureNavCta()) && navCtaOk;

    await switchLandingLang('fr');
    navCtaOk = assertNavCta('fr', await measureNavCta()) && navCtaOk;

    await switchLandingLang('ar');
    navCtaOk = assertNavCta('ar', await measureNavCta()) && navCtaOk;

    if (!navCtaOk) {
      await browser.close();
      process.exit(1);
    }

    await page.goto(new URL('/en', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });
    await page.setViewport({ width: 1280, height: 720 });
    await sleep(200);
    const navDesktop = await page.evaluate(() => {
      const cta = document.querySelector('.landing-nav__cta');
      const login = document.querySelector('.landing-nav__login');
      const picker = document.querySelector('.landing-nav .language-select');
      if (!cta || !login || !picker) {
        return { ok: false, reason: 'desktop nav controls missing' };
      }
      const cr = cta.getBoundingClientRect();
      const lr = login.getBoundingClientRect();
      const pr = picker.getBoundingClientRect();
      const loginVisible = getComputedStyle(login).display !== 'none' && lr.width > 0;
      const pickerVisible = pr.width > 0;
      const ctaInView = cr.left >= -1 && cr.right <= window.innerWidth + 1;
      return {
        ok: loginVisible && pickerVisible && ctaInView,
        loginVisible,
        pickerVisible,
        ctaInView,
        ctaRight: Math.round(cr.right),
      };
    });
    if (!navDesktop.ok) {
      console.log('   FAIL: Desktop landing nav unusable at 1280px:', navDesktop);
      await browser.close();
      process.exit(1);
    }
    console.log('   OK: Desktop nav login + picker + CTA usable at 1280px');

    if (!hasLoginCreds) {
      await browser.close();
      console.log('\n>>> RESULT: Landing page shows version, demo restaurant card, and branded QR.');
      process.exit(0);
    }

    console.log('2. Logging in (tenant=' + tenantId + ')...');
    const loginUrl = new URL('/login', baseUrl);
    loginUrl.searchParams.set('tenant', tenantId);
    await page.goto(loginUrl.href, { waitUntil: 'networkidle2', timeout: 15000 });
    await page.type('input[type="email"]', loginEmail);
    await page.type('input[type="password"]', loginPassword);
    const submitBtn = await page.$('button[type="submit"]');
    if (submitBtn) {
      await submitBtn.click();
      await sleep(3500);
    }
    if (page.url().includes('/login')) {
      console.log('   FAIL: Still on login page (check credentials / tenant).');
      await browser.close();
      process.exit(1);
    }
    console.log('   OK: Logged in, URL:', page.url());

    await page.waitForSelector('aside.sidebar > nav a.nav-link', { timeout: 15000 });

    const topHrefs = await page.evaluate(() => {
      const norm = (h) => (h || '').split('?')[0];
      const links = Array.from(document.querySelectorAll('aside.sidebar > nav a.nav-link'));
      const out = [];
      const seen = new Set();
      for (const a of links) {
        const h = norm(a.getAttribute('href'));
        if (h && !h.startsWith('http') && !seen.has(h)) {
          seen.add(h);
          out.push(h);
        }
      }
      return out;
    });

    if (topHrefs.length === 0) {
      console.log('   FAIL: No sidebar nav-link items found.');
      await browser.close();
      process.exit(1);
    }

    console.log('3. Clicking sidebar nav links (' + topHrefs.length + ')...');
    // Fullscreen routes (e.g. /kitchen, /bar) omit the sidebar — always open links from /dashboard.
    for (let i = 0; i < topHrefs.length; i++) {
      const h = topHrefs[i];
      console.log('   [' + (i + 1) + '/' + topHrefs.length + '] -> ' + h);
      await page.goto(new URL('/dashboard', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });
      await page.waitForSelector('aside.sidebar > nav a.nav-link', { timeout: 15000 });
      await sleep(400);
      await clickSidebarNavLink(page, h, baseUrl);
    }
    console.log('   OK: All top-level nav links navigated.');

    console.log('4. Inventory submenu (if visible for user)...');
    await page.goto(new URL('/dashboard', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });
    await sleep(500);
    const opened = await ensureInventoryOpen(page);
    if (opened) {
      const subHrefs = await page.evaluate(() => {
        const norm = (x) => (x || '').split('?')[0];
        return Array.from(document.querySelectorAll('aside.sidebar a.nav-sublink'))
          .map((a) => norm(a.getAttribute('href')))
          .filter((h) => h && !h.startsWith('http'));
      });
      console.log('   Sublinks:', subHrefs.length);
      for (let i = 0; i < subHrefs.length; i++) {
        const h = subHrefs[i];
        console.log('   [inv ' + (i + 1) + '/' + subHrefs.length + '] -> ' + h);
        await page.goto(new URL('/dashboard', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });
        await page.waitForSelector('aside.sidebar > nav a.nav-link', { timeout: 15000 });
        await sleep(400);
        const ok = await ensureInventoryOpen(page);
        if (!ok) {
          throw new Error('Inventory submenu did not open before clicking ' + h);
        }
        await clickSidebarSublink(page, h, baseUrl);
      }
      console.log('   OK: Inventory sublinks navigated.');
    } else {
      console.log('   (No inventory section or submenu — skipped.)');
    }

    await browser.close();
    console.log('\n>>> RESULT: Landing version OK; demo restaurant card OK; demo login (tenant=' + tenantId + ') OK; sidebar nav OK.');
    process.exit(0);
  } catch (err) {
    console.error('Error:', err.message);
    await browser.close();
    process.exit(1);
  }
}

main();
