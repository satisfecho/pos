/**
 * Client-side checks aligned with backend rules (authoritative validation on API).
 */

const EMAIL_MAX = 254;
/** Simplified RFC 5322-style local@domain check; backend uses email-validator. */
const EMAIL_PART = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** RFC 2606 documentation domains (signup only; #567). */
const RESERVED_EMAIL_DOMAINS = new Set(['example.com', 'example.net', 'example.org']);
/** Special-use TLDs that never receive real mail. */
const RESERVED_EMAIL_TLDS = new Set(['example', 'invalid', 'test', 'localhost']);

export function contactEmailValid(raw: string): boolean {
  const s = (raw || '').trim();
  if (!s || s.length > EMAIL_MAX) return false;
  if (s.includes('..') || s.startsWith('@') || s.endsWith('@')) return false;
  return EMAIL_PART.test(s);
}

/** True when domain is reserved for docs / special use (whole labels only). */
export function emailDomainReserved(raw: string): boolean {
  const s = (raw || '').trim().toLowerCase();
  const at = s.lastIndexOf('@');
  if (at < 0) return false;
  const domain = s.slice(at + 1).replace(/\.+$/, '');
  if (!domain) return false;
  if (RESERVED_EMAIL_DOMAINS.has(domain)) return true;
  for (const reserved of RESERVED_EMAIL_DOMAINS) {
    if (domain.endsWith('.' + reserved)) return true;
  }
  const tld = domain.includes('.') ? domain.slice(domain.lastIndexOf('.') + 1) : domain;
  return RESERVED_EMAIL_TLDS.has(tld);
}

/** Format + reserved-domain check for public self-serve signup forms. */
export function signupEmailValid(raw: string): boolean {
  return contactEmailValid(raw) && !emailDomainReserved(raw);
}

/** At least 8 digits, at most 15 (E.164 max significant digits). */
export function contactPhoneValid(raw: string): boolean {
  const digits = (raw || '').replace(/\D/g, '');
  return digits.length >= 8 && digits.length <= 15;
}

export function contactEmailValidator(control: { value: unknown }): Record<string, true> | null {
  const v = control.value;
  if (v == null || v === '') return null;
  return contactEmailValid(String(v)) ? null : { contactEmail: true };
}

/** Signup forms: reject reserved domains with a distinct error key. */
export function signupEmailValidator(control: { value: unknown }): Record<string, true> | null {
  const v = control.value;
  if (v == null || v === '') return null;
  const s = String(v);
  if (!contactEmailValid(s)) return { contactEmail: true };
  if (emailDomainReserved(s)) return { reservedEmailDomain: true };
  return null;
}

export function contactPhoneValidator(control: { value: unknown }): Record<string, true> | null {
  const v = control.value;
  if (v == null || v === '') return { contactPhone: true };
  return contactPhoneValid(String(v)) ? null : { contactPhone: true };
}

/** Use when phone is optional: empty is valid. */
export function optionalContactPhoneValidator(control: { value: unknown }): Record<string, true> | null {
  const v = control.value;
  if (v == null || String(v).trim() === '') return null;
  return contactPhoneValid(String(v)) ? null : { contactPhone: true };
}
