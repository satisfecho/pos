#!/usr/bin/env node
/**
 * Smoke test: platform operator login and dashboard.
 * Usage: BASE_URL=http://127.0.0.1:4202 node front/scripts/test-platform-operator.mjs
 */
import { createRequire } from 'module';
import { isHeadless } from './puppeteer-headless.mjs';

const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const BASE_URL = process.env.BASE_URL || 'http://127.0.0.1:4202';
const EMAIL = process.env.PLATFORM_OPERATOR_EMAIL || 'platform-test@amvara.de';
const PASSWORD = process.env.PLATFORM_OPERATOR_PASSWORD || 'test-platform-ops-123';

const CHROME_PATH =
  process.env.CHROME_PATH ||
  (process.platform === 'darwin'
    ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    : process.platform === 'win32'
      ? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
      : '/usr/bin/google-chrome');

async function main() {
  const browser = await puppeteer.launch({
    headless: isHeadless(),
    executablePath: CHROME_PATH,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 800 });
  try {
    await page.goto(`${BASE_URL}/platform/login`, { waitUntil: 'networkidle0', timeout: 30000 });
    await page.waitForSelector('input#email', { timeout: 10000 });
    await page.type('input#email', EMAIL);
    await page.type('input#password', PASSWORD);
    await page.click('button[type="submit"]');
    await page.waitForFunction(() => window.location.pathname === '/platform', { timeout: 15000 });
    await page.waitForSelector('.metric-card', { timeout: 15000 });
    const title = await page.$eval('h1', (el) => el.textContent?.trim() || '');
    if (!title) throw new Error('Dashboard title missing');
    const metrics = await page.$$('.metric-card');
    if (metrics.length < 6) throw new Error(`Expected at least 6 metric cards, got ${metrics.length}`);
    for (const key of ['logins_total', 'last_login', 'logins_24h', 'logins_7d']) {
      const el = await page.$(`[data-metric="${key}"]`);
      if (!el) throw new Error(`Missing metric card: ${key}`);
      const label = await el.$eval('h2', (h) => h.textContent?.trim() || '');
      if (!label || label.includes('PLATFORM_DASHBOARD.')) {
        throw new Error(`Metric ${key} label missing or untranslated: ${label}`);
      }
    }
    console.log('OK: platform operator login and dashboard');
    console.log('OK: login metrics visible (total, last, 24h, 7d)');

    await page.waitForSelector('[data-testid="usage-chart"]', { timeout: 10000 });
    const usageTitle = await page.$eval('[data-testid="usage-chart"] h2', (el) => el.textContent?.trim() || '');
    if (!usageTitle || usageTitle.includes('PLATFORM_DASHBOARD.')) {
      throw new Error(`Usage chart title missing or untranslated: ${usageTitle}`);
    }
    for (const days of [7, 30, 90, 365, 1095]) {
      const btn = await page.$(`[data-testid="usage-days-${days}"]`);
      if (!btn) throw new Error(`Missing usage period button: ${days}`);
    }
    await page.waitForSelector('svg.usage-graph text.usage-x-label', { timeout: 10000 });
    for (const days of [7, 30, 90, 365, 1095]) {
      await page.click(`[data-testid="usage-days-${days}"]`);
      await new Promise((r) => setTimeout(r, 400));
      await page.waitForFunction(
        (period) => {
          const el = document.querySelector(`[data-testid="usage-days-${period}"]`);
          const pressed = el?.getAttribute('aria-pressed');
          const wrap = document.querySelector('.usage-graph-wrap');
          const loading = wrap?.classList.contains('usage-loading');
          return (pressed === 'true' || el?.classList.contains('active')) && !loading;
        },
        { timeout: 15000 },
        days,
      );
      await page.waitForSelector('svg.usage-graph text.usage-x-label', { timeout: 10000 });
      const axisClip = await page.evaluate(() => {
        const svg = document.querySelector('svg.usage-graph');
        if (!svg) return { ok: false, reason: 'missing svg.usage-graph' };
        const svgBox = svg.getBoundingClientRect();
        const labels = [...svg.querySelectorAll('text.usage-x-label')];
        if (labels.length < 1) return { ok: false, reason: 'no usage x-axis labels' };
        const items = labels.map((el) => {
          const box = el.getBoundingClientRect();
          const text = (el.textContent || '').trim();
          const inside =
            text.length > 0 &&
            box.width > 0 &&
            box.left >= svgBox.left - 0.5 &&
            box.right <= svgBox.right + 0.5;
          return {
            text,
            inside,
            left: Math.round(box.left),
            right: Math.round(box.right),
            svgLeft: Math.round(svgBox.left),
            svgRight: Math.round(svgBox.right),
          };
        });
        return { ok: items.every((item) => item.inside), items };
      });
      if (!axisClip.ok) {
        throw new Error(
          `Usage chart x-axis labels should stay inside the SVG for ${days}d: ${JSON.stringify(axisClip)}`,
        );
      }
      const lastLabel = axisClip.items[axisClip.items.length - 1]?.text || '';
      console.log(`OK: usage chart x-axis dates fully inside SVG for ${days}d (last ${lastLabel})`);
    }
    console.log(`OK: usage chart visible (${usageTitle}) with 7/30/90/1y/3y periods`);

    await page.waitForSelector('[data-testid="top-active-tenants"]', { timeout: 10000 });
    const topTitle = await page.$eval('[data-testid="top-active-tenants"] h2', (el) => el.textContent?.trim() || '');
    if (!topTitle || topTitle.includes('PLATFORM_DASHBOARD.')) {
      throw new Error(`Top active title missing or untranslated: ${topTitle}`);
    }
    console.log(`OK: top active clients section visible (${topTitle})`);

    await page.waitForSelector('[data-testid="tenants-grid"] .ag-root', { timeout: 15000 });
    await page.waitForSelector('[data-testid="tenant-filter"]', { timeout: 5000 });
    await page.$eval('[data-testid="tenant-filter"]', (el) => {
      el.scrollIntoView({ block: 'center' });
      el.value = '';
      el.dispatchEvent(new Event('input', { bubbles: true }));
    });
    const placeholderFit = await page.evaluate(async () => {
      const input = document.querySelector('[data-testid="tenant-filter"]');
      if (!input) return { ok: false, reason: 'missing tenant-filter' };
      const shown = (input.getAttribute('placeholder') || '').trim();
      if (!shown || shown.includes('PLATFORM_DASHBOARD.')) {
        return { ok: false, reason: 'placeholder missing or untranslated', shown };
      }
      const style = getComputedStyle(input);
      const canvas = document.createElement('canvas');
      const ctx = canvas.getContext('2d');
      ctx.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      const padL = parseFloat(style.paddingLeft) || 0;
      const padR = parseFloat(style.paddingRight) || 0;
      const contentWidth = input.clientWidth - padL - padR;
      const locales = ['en', 'es', 'de', 'fr', 'ca', 'bg', 'zh-CN', 'hi', 'ur', 'ar', 'ja'];
      const items = [];
      for (const loc of locales) {
        const res = await fetch(`/i18n/${loc}.json`);
        if (!res.ok) return { ok: false, reason: `i18n fetch failed for ${loc}` };
        const json = await res.json();
        const placeholder = String(json?.PLATFORM_DASHBOARD?.FILTER_PLACEHOLDER || '').trim();
        const textWidth = ctx.measureText(placeholder).width;
        items.push({
          loc,
          placeholder,
          textWidth: Math.round(textWidth * 10) / 10,
          contentWidth: Math.round(contentWidth * 10) / 10,
          ok: placeholder.length > 0 && textWidth <= contentWidth + 1,
        });
      }
      const shownWidth = ctx.measureText(shown).width;
      return {
        ok: shownWidth <= contentWidth + 1 && items.every((item) => item.ok),
        shown,
        shownWidth: Math.round(shownWidth * 10) / 10,
        contentWidth: Math.round(contentWidth * 10) / 10,
        inputWidth: Math.round(input.getBoundingClientRect().width * 10) / 10,
        items,
      };
    });
    if (!placeholderFit.ok) {
      throw new Error(
        `All tenants search placeholder should be fully visible: ${JSON.stringify(placeholderFit)}`,
      );
    }
    console.log(
      `OK: tenant filter placeholder fully visible (${placeholderFit.shown}; field ${placeholderFit.inputWidth}px)`,
    );
    const pager = await page.$('.ag-paging-panel');
    if (!pager) throw new Error('Expected AG Grid pagination panel');
    const pageSizeText = await page.$eval('.ag-paging-panel', (el) => el.textContent || '');
    if (!/500/.test(pageSizeText) && !/Page/.test(pageSizeText)) {
      // Page size selector may show 500 in a select; accept any pagination chrome.
      console.log(`WARN: pagination text did not clearly show 500: ${pageSizeText.slice(0, 80)}`);
    }
    console.log('OK: tenants AG Grid with pagination');

    const tenantLoginCell = await page.$('[data-testid="tenant-login-count"]');
    if (!tenantLoginCell) throw new Error('Missing tenant login count in AG Grid');
    const tenantLoginText = await tenantLoginCell.evaluate((el) => {
      const count = el.querySelector('.activity-count');
      return (count?.textContent || el.textContent || '').trim();
    });
    if (!/^\d+$/.test(tenantLoginText)) {
      throw new Error(`Tenant login count should be a number, got: ${tenantLoginText}`);
    }
    const loginLayout = await tenantLoginCell.evaluate((el) => {
      const count = el.querySelector('.activity-count');
      const last = el.querySelector('.activity-last');
      if (!count || !last) {
        return { ok: false, reason: 'missing .activity-count or .activity-last' };
      }
      const countBox = count.getBoundingClientRect();
      const lastBox = last.getBoundingClientRect();
      const smashed = (el.textContent || '').replace(/\s+/g, '');
      const stacked = lastBox.top >= countBox.bottom - 1;
      const dateReadable =
        lastBox.width > 0 &&
        last.scrollWidth <= last.clientWidth + 1 &&
        (last.textContent || '').trim().length > 0;
      return {
        ok: stacked && dateReadable,
        stacked,
        dateReadable,
        smashed,
        countDisplay: getComputedStyle(count).display,
        lastDisplay: getComputedStyle(last).display,
        dateText: (last.textContent || '').trim(),
      };
    });
    if (!loginLayout.ok) {
      throw new Error(
        `Client logins cell should stack count and date (not smashed "${loginLayout.smashed}"): ${JSON.stringify(loginLayout)}`,
      );
    }
    console.log(
      `OK: All tenants shows tenant login count (${tenantLoginText}) stacked above ${loginLayout.dateText}`,
    );

    await page.$eval('[data-testid="tenants-grid"]', (el) => el.scrollIntoView({ block: 'center' }));
    const actionGap = await page.evaluate(() => {
      const links = [...document.querySelectorAll('[data-testid="tenants-grid"] a.action-link')];
      if (links.length < 2) return { ok: false, reason: 'need Menu and Details links', count: links.length };
      const a = links[0].getBoundingClientRect();
      const b = links[1].getBoundingClientRect();
      const gap = b.left - a.right;
      return { ok: gap >= 8, gap, labels: links.slice(0, 2).map((el) => (el.textContent || '').trim()) };
    });
    if (!actionGap.ok) {
      throw new Error(`Actions links should stay visually separate, got: ${JSON.stringify(actionGap)}`);
    }
    console.log(`OK: Actions Menu/Details gap ${Math.round(actionGap.gap)}px`);

    const firstName = await page.$eval('[data-testid="tenants-grid"] a.tenant-link', (el) => el.textContent?.trim() || '');
    if (firstName) {
      const needle = firstName.slice(0, Math.min(8, firstName.length));
      await page.focus('[data-testid="tenant-filter"]');
      await page.$eval('[data-testid="tenant-filter"]', (el) => {
        el.value = '';
        el.dispatchEvent(new Event('input', { bubbles: true }));
      });
      await page.type('[data-testid="tenant-filter"]', needle);
      await page.waitForFunction(
        (name) => {
          const links = [...document.querySelectorAll('[data-testid="tenants-grid"] a.tenant-link')];
          return links.length >= 1 && links.every((a) => (a.textContent || '').toLowerCase().includes(name.slice(0, 3).toLowerCase()));
        },
        { timeout: 10000 },
        firstName,
      );
      console.log(`OK: tenant quick-filter narrows grid for "${firstName}"`);
      await page.$eval('[data-testid="tenant-filter"]', (el) => {
        el.value = '';
        el.dispatchEvent(new Event('input', { bubbles: true }));
      });
      await page.waitForSelector('[data-testid="tenants-grid"] a.tenant-link', { timeout: 10000 });
    }

    // Owner mailto + Menu (new tab) + Details (#619) before navigating away via Name.
    const ownerHref = await page.$eval(
      '[data-testid="tenants-grid"] a.owner-link',
      (el) => el.getAttribute('href') || '',
    );
    if (!ownerHref.startsWith('mailto:')) {
      throw new Error(`Owner link should be mailto:, got: ${ownerHref}`);
    }
    const ownerPathBefore = await page.evaluate(() => window.location.pathname);
    await page.evaluate(() => {
      document.querySelector('[data-testid="tenants-grid"] a.owner-link')?.closest('.ag-cell')?.click();
    });
    await new Promise((r) => setTimeout(r, 300));
    const ownerPathAfter = await page.evaluate(() => window.location.pathname);
    if (ownerPathAfter !== ownerPathBefore) {
      throw new Error(`Owner click should not change route (was ${ownerPathBefore}, now ${ownerPathAfter})`);
    }
    console.log(`OK: owner contact mailto (${ownerHref}) without SPA navigation`);

    const gridMenuHref = await page.$eval(
      '[data-testid="tenants-grid"] a.action-link[target="_blank"]',
      (el) => el.getAttribute('href') || '',
    );
    if (!gridMenuHref.includes('/public-menu/')) {
      throw new Error(`Menu action link should open public-menu, got: ${gridMenuHref}`);
    }
    const [menuPopup] = await Promise.all([
      new Promise((resolve) => {
        const t = setTimeout(() => resolve(null), 5000);
        browser.once('targetcreated', async (target) => {
          clearTimeout(t);
          resolve(await target.page());
        });
      }),
      page.evaluate(() => {
        document
          .querySelector('[data-testid="tenants-grid"] a.action-link[target="_blank"]')
          ?.click();
      }),
    ]);
    if (menuPopup) {
      await menuPopup.waitForFunction(() => location.href.includes('/public-menu/'), {
        timeout: 10000,
      });
      console.log(`OK: Menu (Karte) opens new tab → ${menuPopup.url()}`);
      await menuPopup.close();
    } else {
      console.log(`WARN: Menu popup not captured; href ok → ${gridMenuHref}`);
    }

    const nameHref = await page.$eval(
      '[data-testid="tenants-grid"] a.tenant-link',
      (el) => el.getAttribute('href') || '',
    );
    if (!/^\/platform\/tenants\/\d+$/.test(nameHref)) {
      throw new Error(`Name link should be /platform/tenants/{id}, got: ${nameHref}`);
    }

    // Navigate via Actions → Details (and cellClicked) so Actions stay covered (#619).
    const detailsClicked = await page.evaluate(() => {
      const links = [...document.querySelectorAll('[data-testid="tenants-grid"] a.action-link')];
      const details = links.find(
        (a) => !a.target && (a.getAttribute('href') || '').includes('/platform/tenants/'),
      );
      if (!details) return false;
      details.click();
      return true;
    });
    if (!detailsClicked) throw new Error('Details action-link missing in tenants grid');
    await page.waitForFunction(
      () => /^\/platform\/tenants\/\d+$/.test(window.location.pathname),
      { timeout: 15000 },
    );
    console.log(`OK: Name href ${nameHref}; Actions Details navigates to tenant detail`);
    const tenantId = await page.evaluate(() => {
      const m = window.location.pathname.match(/\/platform\/tenants\/(\d+)$/);
      return m ? m[1] : null;
    });
    if (!tenantId) throw new Error('Tenant detail URL missing tenant id');

    await page.waitForSelector('[data-testid="staff-login-count"]', { timeout: 10000 });
    const staffLoginText = await page.$eval(
      '[data-testid="staff-login-count"]',
      (el) => el.textContent?.trim() || '',
    );
    if (!/^\d+$/.test(staffLoginText)) {
      throw new Error(`Staff login count should be a number, got: ${staffLoginText}`);
    }
    console.log(`OK: tenant staff table shows login count (${staffLoginText})`);

    await page.waitForSelector(`a.link-btn[href$="/public-menu/${tenantId}"]`, { timeout: 10000 });
    const menuHref = await page.$eval(
      `a.link-btn[href$="/public-menu/${tenantId}"]`,
      (el) => el.getAttribute('href') || '',
    );
    if (!menuHref.endsWith(`/public-menu/${tenantId}`)) {
      throw new Error(`Expected public-menu link ending with /public-menu/${tenantId}, got ${menuHref}`);
    }
    console.log(`OK: tenant detail public-menu link → ${menuHref}`);

    await page.waitForSelector(`a.link-btn[href$="/delivery/${tenantId}"]`, { timeout: 10000 });
    const deliveryHref = await page.$eval(
      `a.link-btn[href$="/delivery/${tenantId}"]`,
      (el) => el.getAttribute('href') || '',
    );
    const expectedSuffix = `/delivery/${tenantId}`;
    if (!deliveryHref.endsWith(expectedSuffix)) {
      throw new Error(`Expected delivery link ending with ${expectedSuffix}, got ${deliveryHref}`);
    }
    const deliveryLabel = await page.$eval(
      `a.link-btn[href$="/delivery/${tenantId}"]`,
      (el) => el.textContent?.trim() || '',
    );
    if (!deliveryLabel || deliveryLabel.includes('LINK_DELIVERY')) {
      throw new Error(`Delivery link label missing or untranslated: ${deliveryLabel}`);
    }
    console.log(`OK: tenant detail delivery link → ${deliveryHref}`);

    await page.goto(`${BASE_URL}/platform/feature-digest`, {
      waitUntil: 'networkidle0',
      timeout: 30000,
    });
    await page.waitForSelector('[data-testid="digest-test-send"]', { timeout: 15000 });
    const testEmailInput = await page.$('[data-testid="digest-test-email"]');
    const testSendBtn = await page.$('[data-testid="digest-test-send-btn"]');
    if (!testEmailInput || !testSendBtn) {
      throw new Error('Feature digest test-email controls missing');
    }
    console.log('OK: feature digest test-email UI visible');

    await page.goto(`${BASE_URL}/platform/signup-congrats`, {
      waitUntil: 'networkidle0',
      timeout: 30000,
    });
    await page.waitForSelector('[data-testid="signup-congrats-templates"]', { timeout: 15000 });
    const congratsTitle = await page.$eval('h1', (el) => el.textContent?.trim() || '');
    if (!congratsTitle || congratsTitle.includes('PLATFORM_CONGRATS.')) {
      throw new Error(`Signup congrats title missing or untranslated: ${congratsTitle}`);
    }
    const localeSelect = await page.$('[data-testid="signup-congrats-locale"]');
    const subjectInput = await page.$('[data-testid="signup-congrats-subject"]');
    const bodyInput = await page.$('[data-testid="signup-congrats-body"]');
    const ccInput = await page.$('[data-testid="signup-congrats-cc"]');
    if (!localeSelect || !subjectInput || !bodyInput || !ccInput) {
      throw new Error('Signup congrats template editor controls missing');
    }
    const subjectVal = await page.$eval(
      '[data-testid="signup-congrats-subject"]',
      (el) => el.value || '',
    );
    if (!subjectVal.trim()) {
      throw new Error('Signup congrats default subject is empty');
    }
    console.log('OK: signup congrats template editor visible');
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error('FAIL:', err.message || err);
  process.exit(1);
});
