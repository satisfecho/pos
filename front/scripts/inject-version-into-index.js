#!/usr/bin/env node
/**
 * Injects <meta name="app-version" content="X.Y.Z"> into built HTML shells
 * so the landing page can be smoke-tested for version without login.
 * Run after production build (dist/front/browser/**\/index.html and index.csr.html).
 * Must cover prerendered locale homes (/en/, /de/, /es/) not only the SPA shell.
 */
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const pkgPath = path.join(root, 'package.json');
const browserDir = path.join(root, 'dist', 'front', 'browser');

const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
const version = pkg.version || '0.0.0';
const meta = `<meta name="app-version" content="${version}">`;

function collectHtmlTargets(dir) {
  const out = [];
  if (!fs.existsSync(dir)) {
    return out;
  }
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  for (const ent of entries) {
    const full = path.join(dir, ent.name);
    if (ent.isDirectory()) {
      // Skip bulky asset dirs; prerendered routes are shallow folders with index.html.
      if (ent.name === 'assets' || ent.name === 'media' || ent.name.startsWith('.')) {
        continue;
      }
      out.push(...collectHtmlTargets(full));
      continue;
    }
    if (ent.isFile() && (ent.name === 'index.html' || ent.name === 'index.csr.html')) {
      out.push(full);
    }
  }
  return out;
}

const targets = collectHtmlTargets(browserDir);
let wrote = 0;
for (const indexPath of targets) {
  let html = fs.readFileSync(indexPath, 'utf8');
  if (html.indexOf('name="app-version"') !== -1) {
    wrote += 1;
    continue;
  }
  if (!/<\/head>/i.test(html)) {
    console.warn('inject-version: skip (no </head>):', path.relative(browserDir, indexPath));
    continue;
  }
  html = html.replace(/<\/head>/i, meta + '</head>');
  fs.writeFileSync(indexPath, html);
  wrote += 1;
  console.log(
    'inject-version: injected app-version',
    version,
    'into',
    path.relative(browserDir, indexPath),
  );
}

if (wrote === 0) {
  console.error('inject-version: no index.html found under', browserDir);
  process.exit(1);
}

console.log('inject-version: processed', wrote, 'HTML shell(s) for version', version);
