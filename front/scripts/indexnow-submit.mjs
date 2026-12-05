#!/usr/bin/env node
/**
 * Bounded IndexNow notifier (#507).
 *
 * - Explicit URL args only (no full-sitemap dump)
 * - Dedupe; max 50 URLs per run
 * - Key from INDEXNOW_KEY or INDEXNOW_KEY_FILE (never commit the key)
 * - Retries on 429 / 5xx
 *
 * Usage:
 *   INDEXNOW_KEY=... node scripts/indexnow-submit.mjs https://satisfecho.de/features
 *   DRY_RUN=1 INDEXNOW_KEY=... npm run indexnow:submit -- https://satisfecho.de/
 */
import { readFileSync } from 'node:fs';

const ENDPOINT = process.env.INDEXNOW_ENDPOINT || 'https://api.indexnow.org/indexnow';
const ORIGIN = (process.env.SEO_CANONICAL_ORIGIN || 'https://satisfecho.de').replace(/\/$/, '');
const MAX_URLS = Number(process.env.INDEXNOW_MAX_URLS || 50);
const MAX_ATTEMPTS = Number(process.env.INDEXNOW_RETRIES || 3);
const DRY_RUN = /^(1|true|yes)$/i.test(process.env.DRY_RUN || '');

function fail(msg) {
  console.error(`indexnow-submit: ${msg}`);
  process.exit(1);
}

function loadKey() {
  const fromEnv = (process.env.INDEXNOW_KEY || '').trim();
  if (fromEnv) return fromEnv;
  const file = (process.env.INDEXNOW_KEY_FILE || '').trim();
  if (!file) fail('set INDEXNOW_KEY or INDEXNOW_KEY_FILE (key must not be committed)');
  try {
    return readFileSync(file, 'utf8').trim();
  } catch (err) {
    fail(`cannot read INDEXNOW_KEY_FILE=${file}: ${err.message}`);
  }
}

function validateKey(key) {
  if (!/^[A-Za-z0-9-]{8,128}$/.test(key)) {
    fail('key must be 8-128 chars of A-Za-z0-9- only');
  }
}

function parseUrls(argv) {
  const raw = argv.filter((a) => a && !a.startsWith('-'));
  if (!raw.length) fail('pass one or more absolute https URLs as arguments');
  const allowedHost = new URL(ORIGIN).host;
  const seen = new Set();
  const out = [];
  for (const item of raw) {
    let u;
    try {
      u = new URL(item);
    } catch {
      fail(`invalid URL: ${item}`);
    }
    if (u.protocol !== 'https:') fail(`URLs must be https: ${item}`);
    if (u.host !== allowedHost) fail(`host must be ${allowedHost}: ${item}`);
    // Normalize: keep trailing slash only for origin root; drop hash; keep query if any.
    let path = u.pathname || '/';
    if (path.length > 1 && path.endsWith('/')) path = path.slice(0, -1);
    const norm = `${u.origin}${path}${u.search}`;
    if (seen.has(norm)) continue;
    seen.add(norm);
    out.push(norm);
  }
  if (out.length > MAX_URLS) fail(`max ${MAX_URLS} URLs per run (got ${out.length}); split batches`);
  return out;
}

function keyLocation(key) {
  const explicit = (process.env.INDEXNOW_KEY_LOCATION || '').trim();
  if (explicit) return explicit;
  // Prefer stable well-known path (operator hosts key file there on deploy host).
  return `${ORIGIN}/.well-known/indexnow-key.txt`;
}

async function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

async function postOnce(body) {
  const res = await fetch(ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
    body: JSON.stringify(body),
  });
  const text = await res.text().catch(() => '');
  return { status: res.status, text };
}

async function main() {
  const key = loadKey();
  validateKey(key);
  const urlList = parseUrls(process.argv.slice(2));
  const host = new URL(ORIGIN).host;
  const body = {
    host,
    key,
    keyLocation: keyLocation(key),
    urlList,
  };

  console.log(`indexnow-submit: ${urlList.length} URL(s) → ${ENDPOINT}`);
  for (const u of urlList) console.log(`  ${u}`);
  console.log(`keyLocation: ${body.keyLocation}`);

  if (DRY_RUN) {
    console.log('DRY_RUN=1 - payload only, no POST');
    console.log(JSON.stringify({ ...body, key: '[redacted]' }, null, 2));
    return;
  }

  let last;
  for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
    last = await postOnce(body);
    // 200 / 202 accepted; 204 also treated as ok by some engines
    if (last.status === 200 || last.status === 202 || last.status === 204) {
      console.log(`indexnow-submit: OK HTTP ${last.status}`);
      return;
    }
    const retryable = last.status === 429 || last.status >= 500;
    console.warn(
      `indexnow-submit: attempt ${attempt}/${MAX_ATTEMPTS} HTTP ${last.status} ${last.text.slice(0, 200)}`
    );
    if (!retryable || attempt === MAX_ATTEMPTS) break;
    await sleep(500 * 2 ** (attempt - 1));
  }
  fail(`gave up after ${MAX_ATTEMPTS} attempts (last HTTP ${last?.status})`);
}

main().catch((err) => fail(err?.stack || String(err)));
