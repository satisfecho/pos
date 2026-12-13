/**
 * Smoke: BYOD resolve-host API + platform host still 404 (#570).
 * Usage: BASE_URL=http://127.0.0.1:4202 node front/scripts/test-byod-resolve-host.mjs
 */
const BASE = (process.env.BASE_URL || 'http://127.0.0.1:4202').replace(/\/$/, '');

async function main() {
  const platform = await fetch(`${BASE}/api/public/resolve-host?host=satisfecho.de`);
  if (platform.status !== 404) {
    throw new Error(`expected 404 for platform host, got ${platform.status}`);
  }

  const missing = await fetch(`${BASE}/api/public/resolve-host?host=nobody-byod-smoke.example.invalid`);
  if (missing.status !== 404) {
    throw new Error(`expected 404 for unknown host, got ${missing.status}`);
  }

  const landing = await fetch(`${BASE}/`);
  if (!landing.ok) {
    throw new Error(`platform landing not ok: ${landing.status}`);
  }

  console.log('PASS byod resolve-host smoke (platform 404 + landing ok)');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
