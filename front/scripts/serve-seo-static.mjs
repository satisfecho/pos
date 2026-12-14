#!/usr/bin/env node
/**
 * Tiny static file server that mirrors prod nginx marketing try_files (#503):
 *   $uri → $uri/index.html → 404.html (HTTP 404)
 * Does not soft-fallback unknown paths to the SPA home shell.
 *
 * Usage (after production-static build):
 *   node scripts/serve-seo-static.mjs
 *   SEO_STATIC_ROOT=dist/front/browser SEO_STATIC_PORT=8765 node scripts/serve-seo-static.mjs
 */
import http from 'node:http';
import { createReadStream, existsSync, statSync } from 'node:fs';
import { dirname, extname, join, normalize, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(
  process.env.SEO_STATIC_ROOT || join(__dirname, '../dist/front/browser'),
);
const PORT = Number(process.env.SEO_STATIC_PORT || 8765);

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.ico': 'image/x-icon',
  '.webp': 'image/webp',
  '.avif': 'image/avif',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.md': 'text/markdown; charset=utf-8',
};

/** Hard JSON 404 for agent discovery probes (#565) - never soft HTML 404. */
const HARD_JSON_404 = new Set([
  '/.well-known/ard.json',
  '/.well-known/ai-catalog.json',
]);

function safeJoin(root, reqPath) {
  const decoded = decodeURIComponent(reqPath.split('?')[0].split('#')[0] || '/');
  const cleaned = normalize(decoded).replace(/^(\.\.[/\\])+/, '');
  const full = resolve(join(root, cleaned));
  if (full !== root && !full.startsWith(root + sep)) {
    return null;
  }
  return full;
}

function sendFile(res, filePath, status = 200) {
  const type = TYPES[extname(filePath).toLowerCase()] || 'application/octet-stream';
  res.writeHead(status, {
    'Content-Type': type,
    'Cache-Control': 'no-cache',
  });
  createReadStream(filePath).pipe(res);
}

function send404(res) {
  const notFound = join(ROOT, '404.html');
  if (existsSync(notFound)) {
    sendFile(res, notFound, 404);
    return;
  }
  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not Found');
}

const LEGACY_EXACT = new Set([
  '/features',
  '/pricing',
  '/about',
  '/news',
  '/register',
  '/orders',
  '/terms',
  '/privacy',
  '/manual-usuario',
]);

/** Fixed register redirects for locale signup paths (code-scanning:#15). */
const SIGNUP_LOCALE_REGISTER = Object.freeze({
  en: '/en/register',
  de: '/de/register',
  es: '/es/register',
});

function preferredLocale(acceptLanguage) {
  const raw = String(acceptLanguage || '');
  const first = raw.split(',')[0]?.trim().toLowerCase() || '';
  if (first.startsWith('de')) return 'de';
  if (first.startsWith('es')) return 'es';
  if (first.startsWith('en')) return 'en';
  return 'en';
}

const server = http.createServer((req, res) => {
  const urlPath = (req.url || '/').split('?')[0];

  if (HARD_JSON_404.has(urlPath)) {
    res.writeHead(404, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'public, max-age=300',
    });
    res.end(
      JSON.stringify({
        error: 'not_found',
        message: 'No ARD catalog published for this origin',
      }),
    );
    return;
  }

  // Match nginx (#506): `/` → 302 /{lang}/ ; legacy unprefixed → /en/…
  if (urlPath === '/' || urlPath === '') {
    const lang = preferredLocale(req.headers['accept-language']);
    res.writeHead(302, { Location: `/${lang}/` });
    res.end();
    return;
  }
  if (urlPath === '/blog' || urlPath === '/blog/' || urlPath.startsWith('/blog/')) {
    res.writeHead(301, { Location: '/en/news' });
    res.end();
    return;
  }
  // Signup → register (#515); bare /signup and locale /{lang}/signup.
  if (urlPath === '/signup' || urlPath === '/signup/') {
    res.writeHead(301, { Location: '/en/register' });
    res.end();
    return;
  }
  const signupLocale = /^\/(en|de|es)\/signup\/?$/.exec(urlPath);
  if (signupLocale) {
    const dest = SIGNUP_LOCALE_REGISTER[signupLocale[1]];
    if (dest) {
      res.writeHead(301, { Location: dest });
      res.end();
      return;
    }
  }
  if (LEGACY_EXACT.has(urlPath)) {
    res.writeHead(301, { Location: `/en${urlPath}` });
    res.end();
    return;
  }
  // Legacy unprefixed marketing HTML → /en/… (#506). Do not redirect news static
  // assets (`/news/index.json`, `/news/<slug>.md`) - detail pages fetch those (#569).
  const isNewsStaticAsset =
    urlPath === '/news/index.json' || /^\/news\/.+\.md$/i.test(urlPath);
  if (urlPath.startsWith('/features/') || (urlPath.startsWith('/news/') && !isNewsStaticAsset)) {
    res.writeHead(301, { Location: `/en${urlPath}` });
    res.end();
    return;
  }

  const candidate = safeJoin(ROOT, urlPath);
  if (!candidate) {
    res.writeHead(400, { 'Content-Type': 'text/plain' });
    res.end('Bad Request');
    return;
  }

  if (existsSync(candidate) && statSync(candidate).isFile()) {
    sendFile(res, candidate);
    return;
  }

  const asIndex = join(candidate, 'index.html');
  if (existsSync(asIndex) && statSync(asIndex).isFile()) {
    sendFile(res, asIndex);
    return;
  }

  // Trailing-slash-less marketing paths: /features → features/index.html
  if (!urlPath.endsWith('/')) {
    const nested = safeJoin(ROOT, urlPath + '/index.html');
    if (nested && existsSync(nested) && statSync(nested).isFile()) {
      sendFile(res, nested);
      return;
    }
  }

  send404(res);
});

if (!existsSync(ROOT)) {
  console.error('serve-seo-static: root missing:', ROOT);
  console.error('Build first: npm run build -- --configuration production-static');
  process.exit(1);
}

server.listen(PORT, '127.0.0.1', () => {
  console.log(`SEO static (nginx-like) http://127.0.0.1:${PORT}  root=${ROOT}`);
});
