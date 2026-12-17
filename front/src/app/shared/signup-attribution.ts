/**
 * First-touch signup attribution (30-day localStorage).
 * Captures referrer host, UTMs, and landing path on the first public hit.
 */

export type SignupAttributionBlob = {
  referrer_host: string | null;
  utm_source: string | null;
  utm_medium: string | null;
  utm_campaign: string | null;
  landing_path: string | null;
  captured_at: number;
};

const STORAGE_KEY = 'pos_signup_attribution_v1';
const TTL_MS = 30 * 24 * 60 * 60 * 1000;
const VISIT_SESSION_KEY = 'pos_register_visit_sent_v1';

function hostFromReferrer(raw: string | null | undefined): string | null {
  if (!raw) return null;
  try {
    const u = new URL(raw);
    const host = (u.hostname || '').toLowerCase().replace(/^\.+|\.+$/g, '');
    if (!host || host === 'localhost' || host === '127.0.0.1') return null;
    return host.slice(0, 253);
  } catch {
    return null;
  }
}

function readUtms(search: string): Pick<SignupAttributionBlob, 'utm_source' | 'utm_medium' | 'utm_campaign'> {
  const params = new URLSearchParams(search.startsWith('?') ? search : `?${search}`);
  const pick = (key: string) => {
    const v = (params.get(key) || '').trim();
    return v ? v.slice(0, 120) : null;
  };
  return {
    utm_source: pick('utm_source'),
    utm_medium: pick('utm_medium'),
    utm_campaign: pick('utm_campaign'),
  };
}

function landingFromLocation(pathname: string, search: string): string {
  const path = pathname || '/';
  const q = search || '';
  return `${path}${q}`.slice(0, 500);
}

export function loadSignupAttribution(): SignupAttributionBlob | null {
  if (typeof localStorage === 'undefined') return null;
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as SignupAttributionBlob;
    if (!parsed || typeof parsed.captured_at !== 'number') return null;
    if (Date.now() - parsed.captured_at > TTL_MS) {
      localStorage.removeItem(STORAGE_KEY);
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

/** Capture first-touch once; no-op if a valid blob already exists. */
export function captureSignupAttributionFirstTouch(): SignupAttributionBlob | null {
  if (typeof window === 'undefined' || typeof localStorage === 'undefined') return null;
  const existing = loadSignupAttribution();
  if (existing) return existing;

  const utms = readUtms(window.location.search || '');
  const blob: SignupAttributionBlob = {
    referrer_host: hostFromReferrer(document.referrer || null),
    utm_source: utms.utm_source,
    utm_medium: utms.utm_medium,
    utm_campaign: utms.utm_campaign,
    landing_path: landingFromLocation(window.location.pathname || '/', window.location.search || ''),
    captured_at: Date.now(),
  };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(blob));
  } catch {
    /* ignore quota */
  }
  return blob;
}

/** Flat fields for POST /register query params and /public/register-visit. */
export function attributionPayload(
  blob: SignupAttributionBlob | null = loadSignupAttribution(),
): Record<string, string> {
  if (!blob) return {};
  const out: Record<string, string> = {};
  if (blob.referrer_host) out['referrer_host'] = blob.referrer_host;
  if (blob.utm_source) out['utm_source'] = blob.utm_source;
  if (blob.utm_medium) out['utm_medium'] = blob.utm_medium;
  if (blob.utm_campaign) out['utm_campaign'] = blob.utm_campaign;
  if (blob.landing_path) out['landing_path'] = blob.landing_path;
  return out;
}

export function markRegisterVisitSent(): void {
  if (typeof sessionStorage === 'undefined') return;
  try {
    sessionStorage.setItem(VISIT_SESSION_KEY, '1');
  } catch {
    /* ignore */
  }
}

export function registerVisitAlreadySent(): boolean {
  if (typeof sessionStorage === 'undefined') return false;
  try {
    return sessionStorage.getItem(VISIT_SESSION_KEY) === '1';
  } catch {
    return false;
  }
}
