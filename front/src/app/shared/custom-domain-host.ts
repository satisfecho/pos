/**
 * BYOD custom domain helpers (#570).
 * Platform hosts keep marketing / path-based public_slug URLs.
 */

const PLATFORM_EXACT = new Set([
  'localhost',
  '127.0.0.1',
  '0.0.0.0',
  'satisfecho.de',
  'www.satisfecho.de',
  'api.satisfecho.de',
]);

const PLATFORM_SUFFIXES = [
  '.satisfecho.de',
  '.localhost',
  '.local',
  '.sslip.io',
  '.nip.io',
];

/** Hostname without port (lowercase). */
export function stripHostPort(raw: string): string {
  const s = (raw || '').trim().toLowerCase();
  if (!s) return '';
  if (s.startsWith('[')) {
    const end = s.indexOf(']');
    if (end !== -1) return s.slice(1, end);
  }
  const colon = s.lastIndexOf(':');
  if (colon > 0 && /^\d+$/.test(s.slice(colon + 1))) {
    return s.slice(0, colon);
  }
  return s;
}

/** True for Satisfecho platform, local, and shared-dev hosts (no BYOD redirect). */
export function isPlatformHost(host: string | null | undefined): boolean {
  const h = stripHostPort(host || '');
  if (!h) return true;
  if (PLATFORM_EXACT.has(h)) return true;
  if (PLATFORM_SUFFIXES.some((suf) => h.endsWith(suf))) return true;
  if (h.startsWith('pos-dev.') || h.includes('pos-dev')) return true;
  return false;
}

/** Paths that should not be hijacked to the public menu on a custom domain. */
export function shouldRedirectCustomDomainRoot(pathname: string): boolean {
  const p = (pathname || '/').split('?')[0] || '/';
  return p === '/' || p === '';
}
