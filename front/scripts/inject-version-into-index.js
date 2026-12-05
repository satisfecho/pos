#!/usr/bin/env node
/**
 * Injects <meta name="app-version" content="X.Y.Z"> into built HTML shells
 * so the landing page can be smoke-tested for version without login.
 * Run after production build (dist/front/browser/index.html and index.csr.html).
 */
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const pkgPath = path.join(root, 'package.json');
const browserDir = path.join(root, 'dist', 'front', 'browser');
const targets = ['index.html', 'index.csr.html'].map((f) => path.join(browserDir, f));

const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
const version = pkg.version || '0.0.0';
const meta = `<meta name="app-version" content="${version}">`;

let wrote = 0;
for (const indexPath of targets) {
  if (!fs.existsSync(indexPath)) {
    continue;
  }
  let html = fs.readFileSync(indexPath, 'utf8');
  if (html.indexOf('name="app-version"') !== -1) {
    wrote += 1;
    continue;
  }
  html = html.replace(/<\/head>/i, meta + '</head>');
  fs.writeFileSync(indexPath, html);
  wrote += 1;
  console.log('inject-version: injected app-version', version, 'into', path.basename(indexPath));
}

if (wrote === 0) {
  console.error('inject-version: no index.html found under', browserDir);
  process.exit(1);
}
