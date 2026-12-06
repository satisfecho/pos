#!/usr/bin/env node
/**
 * Puppeteer smoke test: Reports page (Sales & Revenue).
 * Requires an owner or admin user (Reports is admin-only).
 *
 * Usage (from repo root):
 *   LOGIN_EMAIL=owner@amvara.de LOGIN_PASSWORD=secret node front/scripts/test-reports.mjs
 *   BASE_URL=http://127.0.0.1:4202 HEADLESS=1 npm run test:reports --prefix front
 *
 * Env:
 *   BASE_URL       App URL (default: auto-detect 4203, 4202, 4200 or http://satisfecho.de)
 *   LOGIN_EMAIL    Owner/admin email (required)
 *   LOGIN_PASSWORD Password
 *   HEADLESS       Default headless; set 0, false, or no for a visible browser.
 */

import { isHeadless } from './puppeteer-headless.mjs';
import { createRequire } from 'module';
const require = createRequire(import.meta.url);
const puppeteer = require('puppeteer-core');

const CHROME_PATH =
  process.env.PUPPETEER_EXECUTABLE_PATH ||
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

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

  const headless = isHeadless();
  const loginEmail = process.env.LOGIN_EMAIL;
  const loginPassword = process.env.LOGIN_PASSWORD;

  console.log('BASE_URL:', baseUrl);
  console.log('Headless:', headless);
  if (!loginEmail || !loginPassword) {
    console.error('LOGIN_EMAIL and LOGIN_PASSWORD are required (use an owner or admin user).');
    process.exit(1);
  }
  console.log('---');

  const browser = await puppeteer.launch({
    executablePath: CHROME_PATH,
    headless,
    defaultViewport: headless ? { width: 1280, height: 720 } : null,
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });

  const page = await browser.newPage();
  page.on('console', (msg) => console.log('[browser]', msg.text()));
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  try {
    console.log('1. Logging in...');
    await page.goto(new URL('/login', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });
    await page.type('input[type="email"]', loginEmail);
    await page.type('input[type="password"]', loginPassword);
    const submitBtn = await page.$('button[type="submit"]');
    if (submitBtn) {
      await submitBtn.click();
      await sleep(4000);
    }
    const afterLogin = page.url();
    if (afterLogin.includes('/login')) {
      console.log('   FAIL: Still on login page (check credentials; user must be owner or admin).');
      await browser.close();
      process.exit(1);
    }
    console.log('   Logged in, URL:', afterLogin);

    console.log('2. Opening /reports...');
    await page.goto(new URL('/reports', baseUrl).href, { waitUntil: 'networkidle2', timeout: 15000 });
    const reportsUrl = page.url();
    if (!reportsUrl.includes('/reports')) {
      console.log('   FAIL: Not on /reports (redirected to', reportsUrl, '- user may lack report:read).');
      await browser.close();
      process.exit(1);
    }

    console.log('3. Waiting for Reports page content...');
    await page.waitForSelector('[data-testid="reports-page"]', { timeout: 10000 });
    const hasDateInputs = await page.evaluate(() => {
      const root = document.querySelector('[data-testid="reports-page"]');
      return root && root.querySelectorAll('input[type="date"]').length >= 2;
    });
    if (!hasDateInputs) {
      console.log('   FAIL: Reports page loaded but date range inputs not found.');
      await browser.close();
      process.exit(1);
    }
    console.log('   Reports page loaded; date range present.');

    const presetBar = await page.$('[data-testid="reports-date-presets"]');
    if (!presetBar) {
      console.log('   FAIL: Date preset bar (reports-date-presets) not found.');
      await browser.close();
      process.exit(1);
    }
    const presetBtnCount = await page.evaluate(() => {
      const bar = document.querySelector('[data-testid="reports-date-presets"]');
      return bar ? bar.querySelectorAll('button[type="button"]').length : 0;
    });
    if (presetBtnCount < 12) {
      console.log('   FAIL: Expected at least 12 date-preset buttons, got', presetBtnCount);
      await browser.close();
      process.exit(1);
    }
    console.log('   Date presets bar present (' + presetBtnCount + ' buttons).');

    const attendanceExcel = await page.$('[data-testid="reports-attendance-excel"]');
    if (!attendanceExcel) {
      console.log('   FAIL: Monthly attendance Excel block (reports-attendance-excel) not found.');
      await browser.close();
      process.exit(1);
    }
    console.log('   Monthly attendance Excel section present.');

    // Wait for report data to load (summary or by-product section)
    await page.waitForSelector('.report-section', { timeout: 15000 }).catch(() => null);
    await sleep(2000);

    console.log('4. Checking "Por producto": single table, bar per row in share column, no duplicate chart...');
    const byProductLayout = await page.evaluate(() => {
      const section = document.querySelector('[data-testid="reports-by-product"]');
      if (!section) return { present: false, ok: true, reason: 'section not rendered (no orders in period)' };
      const wrap = section.querySelector('.data-table-wrap');
      if (!wrap) return { present: true, ok: false, reason: 'data-table-wrap not found' };
      const table = wrap.querySelector('table.data-table');
      const standaloneChart = wrap.querySelector('.bar-chart.compact');
      const shareBars = wrap.querySelectorAll('td.share-with-bar .bar-track.inline');
      const ok = !!table && !standaloneChart && shareBars.length > 0;
      return {
        present: true,
        ok,
        hasTable: !!table,
        hasStandaloneChart: !!standaloneChart,
        shareBarCount: shareBars.length,
        reason: !table ? 'table not found' : standaloneChart ? 'standalone bar chart still present (should be removed)' : shareBars.length === 0 ? 'no inline bar in share column' : 'ok',
      };
    });

    if (byProductLayout.present && !byProductLayout.ok) {
      console.log('   FAIL:', byProductLayout.reason);
      console.log('   hasTable:', byProductLayout.hasTable, 'hasStandaloneChart:', byProductLayout.hasStandaloneChart, 'shareBarCount:', byProductLayout.shareBarCount);
      await browser.close();
      process.exit(1);
    }
    if (byProductLayout.present) {
      console.log('   By product: single table with inline bar per row (no duplicate chart).');
    } else {
      console.log('   By product section not shown (no orders) – layout check skipped.');
    }

    console.log('4b. Checking Security & activity is not on Reports (moved to Settings #543)...');
    const activityOnReports = await page.evaluate(() => {
      return !!document.querySelector('[data-testid="reports-activity-audit"]');
    });
    if (activityOnReports) {
      console.log('   FAIL: reports-activity-audit still present on /reports (should be Settings > Security).');
      await browser.close();
      process.exit(1);
    }
    console.log('   Reports no longer shows Security & activity block.');

    console.log('5. Checking "By payment method": single table, share % inline, no duplicate chart...');
    const byPaymentLayout = await page.evaluate(() => {
      const section = document.querySelector('[data-testid="reports-by-payment-method"]');
      if (!section) return { present: false, ok: true, reason: 'section not rendered (no payment data)' };
      const wraps = section.querySelectorAll(':scope > .data-table-wrap');
      const firstWrap = wraps[0];
      if (!firstWrap) return { present: true, ok: false, reason: 'primary data-table-wrap not found' };
      const table = firstWrap.querySelector('table.data-table');
      const standaloneChart = section.querySelector(':scope > .chart-block .bar-chart');
      const shareBars = firstWrap.querySelectorAll('td.share-with-bar .bar-track.inline');
      const shareValues = firstWrap.querySelectorAll('td.share-with-bar .share-value');
      const shareTd = firstWrap.querySelector('td.share-with-bar');
      const shareWidth = shareTd ? shareTd.getBoundingClientRect().width : 0;
      const overflowX = firstWrap.scrollWidth > firstWrap.clientWidth + 1;
      const ok =
        !!table &&
        !standaloneChart &&
        shareBars.length > 0 &&
        shareValues.length === shareBars.length &&
        shareWidth >= 48 &&
        !overflowX;
      return {
        present: true,
        ok,
        hasTable: !!table,
        hasStandaloneChart: !!standaloneChart,
        shareBarCount: shareBars.length,
        shareValueCount: shareValues.length,
        shareWidth: Math.round(shareWidth),
        overflowX,
        reason: !table
          ? 'table not found'
          : standaloneChart
            ? 'standalone bar chart still present (should be removed)'
            : shareBars.length === 0
              ? 'no inline bar in share column'
              : shareValues.length !== shareBars.length
                ? 'share % missing on some rows'
                : shareWidth < 48
                  ? 'share column width crushed (percentage not visible)'
                  : overflowX
                    ? 'primary payment-method table requires horizontal scroll'
                    : 'ok',
      };
    });

    if (byPaymentLayout.present && !byPaymentLayout.ok) {
      console.log('   FAIL:', byPaymentLayout.reason);
      console.log(
        '   hasTable:',
        byPaymentLayout.hasTable,
        'hasStandaloneChart:',
        byPaymentLayout.hasStandaloneChart,
        'shareBarCount:',
        byPaymentLayout.shareBarCount,
        'shareValueCount:',
        byPaymentLayout.shareValueCount,
        'overflowX:',
        byPaymentLayout.overflowX
      );
      await browser.close();
      process.exit(1);
    }
    if (byPaymentLayout.present) {
      console.log('   By payment method: single table with inline share % (no duplicate chart, no h-scroll).');
    } else {
      console.log('   By payment method section not shown – layout check skipped.');
    }

    await browser.close();
    console.log('\n>>> RESULT: Reports smoke test passed.');
    process.exit(0);
  } catch (err) {
    console.error('Error:', err.message);
    await browser.close();
    process.exit(1);
  }
}

main();
