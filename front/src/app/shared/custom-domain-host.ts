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

export type PublicHostResolution = {
  tenant_id: number;
  name?: string;
  public_slug?: string | null;
  custom_domain?: string | null;
  public_menu_path?: string;
  root_path?: string;
  public_layout_template?: string | null;
  storefront_nav_about?: boolean;
  storefront_nav_book?: boolean;
  storefront_nav_waitlist?: boolean;
};

function slugFromResolution(res: PublicHostResolution): string {
  const slug = (res.public_slug || '').trim();
  if (slug) return slug;
  return String(res.tenant_id);
}

function isStorefrontTemplate(res: PublicHostResolution): boolean {
  return (res.public_layout_template || '').trim().toLowerCase() === 'storefront';
}

/**
 * Guest path rewrite on a **verified** custom Host (#595).
 * Platform hosts never call this. Unverified hosts never resolve.
 */
export function customDomainGuestRedirect(
  pathname: string,
  res: PublicHostResolution,
): string | null {
  const p = (pathname || '/').split('?')[0] || '/';
  const slug = slugFromResolution(res);
  const menu = (res.public_menu_path || '').trim() || `/public-menu/${slug}`;
  const root = (res.root_path || '').trim() || menu;
  const storefront = isStorefrontTemplate(res);

  if (p === '/' || p === '') {
    return root.startsWith('/') ? root : menu;
  }
  // Never show Satisfecho marketing /about on a restaurant Host.
  if (p === '/about' || p === '/about/') {
    if (storefront && res.storefront_nav_about !== false) {
      return `/site/${slug}/about`;
    }
    return menu;
  }
  if (storefront && (p === '/book' || p === '/book/') && res.storefront_nav_book !== false) {
    return `/${slug}/book`;
  }
  if (
    storefront &&
    (p === '/waitlist' || p === '/waitlist/') &&
    res.storefront_nav_waitlist !== false
  ) {
    return `/waitlist/${res.tenant_id}`;
  }
  return null;
}
