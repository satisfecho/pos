/**
 * First-touch signup attribution (30-day localStorage).
 * Captures referrer host, UTMs, and a safe landing path on the first public hit.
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
const MAX_PATH = 500;
const CAPABILITY_PATH_PREFIXES = ['/menu/', '/display/', '/loyalty/card/'] as const;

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

function redactCapabilityPath(path: string): string {
  for (const prefix of CAPABILITY_PATH_PREFIXES) {
    if (path.startsWith(prefix) && path.length > prefix.length) {
      const rest = path.slice(prefix.length);
      const slash = rest.indexOf('/');
      const suffix = slash >= 0 ? rest.slice(slash) : '';
      return prefix.slice(0, -1) + suffix;
    }
  }
  return path;
}

/** Path-only landing value: drop query/fragment and guest capability path segments. */
export function sanitizeLandingPath(raw: string | null | undefined): string | null {
  if (!raw) return null;
  let text = raw.trim();
  if (!text) return null;
  if (text.startsWith('http://') || text.startsWith('https://')) {
    try {
      text = new URL(text).pathname || '/';
    } catch {
      return null;
    }
  } else {
    const q = text.indexOf('?');
    if (q >= 0) text = text.slice(0, q);
    const h = text.indexOf('#');
    if (h >= 0) text = text.slice(0, h);
  }
  if (!text.startsWith('/')) text = '/' + text;
  return redactCapabilityPath(text).slice(0, MAX_PATH);
}

function landingFromLocation(pathname: string): string {
  return sanitizeLandingPath(pathname || '/') || '/';
}

function persistBlob(blob: SignupAttributionBlob): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(blob));
  } catch {
    /* ignore quota */
  }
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
    const safePath = sanitizeLandingPath(parsed.landing_path);
    if (safePath !== parsed.landing_path) {
      parsed.landing_path = safePath;
      persistBlob(parsed);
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
    landing_path: landingFromLocation(window.location.pathname || '/'),
    captured_at: Date.now(),
  };
  persistBlob(blob);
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
  const landing = sanitizeLandingPath(blob.landing_path);
  if (landing) out['landing_path'] = landing;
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
