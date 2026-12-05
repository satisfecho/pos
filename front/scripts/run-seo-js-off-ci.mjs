#!/usr/bin/env node
/**
 * CI / local helper for #505: serve production-static dist, run JS-off smoke with STRICT_404.
 *
 * Prerequisites: `npm run build -- --configuration production-static` (creates dist/front/browser).
 * After locale marketing URLs (#506), Angular emits `index.csr.html` + `/{lang}/index.html`
 * and may omit root `index.html` (nginx falls back to `index.csr.html`).
 *
 *   node scripts/run-seo-js-off-ci.mjs
 *   SEO_STATIC_PORT=8765 node scripts/run-seo-js-off-ci.mjs
 *
 * Optional: SEO_JS_OFF_BUILD=1 to build production-static before serving (slow).
 */
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const root = join(__dirname, '..');
const PORT = Number(process.env.SEO_STATIC_PORT || 8765);
const DIST = process.env.SEO_STATIC_ROOT || join(root, 'dist/front/browser');
const DO_BUILD = /^(1|true|yes)$/i.test(process.env.SEO_JS_OFF_BUILD || '');

function run(cmd, args, opts = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, {
      cwd: root,
      stdio: 'inherit',
      env: { ...process.env, ...opts.env },
    });
    child.on('error', reject);
    child.on('exit', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${cmd} ${args.join(' ')} exited ${code}`));
    });
  });
}

function assertDistReady() {
  const spaShell =
    (existsSync(join(DIST, 'index.html')) && 'index.html') ||
    (existsSync(join(DIST, 'index.csr.html')) && 'index.csr.html') ||
    null;
  const localeHome = join(DIST, 'en', 'index.html');
  if (!spaShell || !existsSync(localeHome)) {
    console.error(
      `Missing production-static dist under ${DIST}.` +
        ` Need SPA shell (index.html or index.csr.html) and en/index.html.\n` +
        `Build first:\n` +
        `  npm run build -- --configuration production-static\n` +
        `Or set SEO_JS_OFF_BUILD=1`,
    );
    process.exit(1);
  }
  return spaShell;
}

async function waitForServer(url, attempts = 40) {
  for (let i = 0; i < attempts; i++) {
    try {
      const res = await fetch(url, { redirect: 'manual' });
      if (res.status > 0) return;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error(`Server not ready at ${url}`);
}

async function main() {
  if (DO_BUILD) {
    console.log('SEO JS-off CI: building production-static…');
    await run('npm', ['run', 'build', '--', '--configuration', 'production-static']);
  }

  const spaShell = assertDistReady();
  console.log(`SEO JS-off CI: SPA shell=${spaShell}`);

  console.log(`SEO JS-off CI: serving ${DIST} on :${PORT}`);
  const server = spawn('node', [join(__dirname, 'serve-seo-static.mjs')], {
    cwd: root,
    stdio: ['ignore', 'pipe', 'pipe'],
    env: {
      ...process.env,
      SEO_STATIC_ROOT: DIST,
      SEO_STATIC_PORT: String(PORT),
    },
  });

  server.stdout.on('data', (d) => process.stdout.write(d));
  server.stderr.on('data', (d) => process.stderr.write(d));

  const base = `http://127.0.0.1:${PORT}`;
  try {
    await waitForServer(base);
    await run('node', [join(__dirname, 'test-seo-prerender.mjs')], {
      env: {
        BASE_URL: base,
        STRICT_404: '1',
      },
    });
    // Exhaustive sitemap crawl (#516) - every <loc> across en|de|es.
    await run('node', [join(__dirname, 'test-seo-sitemap-exhaustive.mjs')], {
      env: {
        BASE_URL: base,
      },
    });
  } finally {
    server.kill('SIGTERM');
    await new Promise((r) => setTimeout(r, 200));
    if (!server.killed) server.kill('SIGKILL');
  }

  console.log('SEO JS-off CI: OK');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
