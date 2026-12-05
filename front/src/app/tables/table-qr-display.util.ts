/**
 * Human-readable labels for table QR print/display cards (#498).
 * QR payload stays the full menu URL; these helpers only affect visible text.
 */

/** Primary label shown on the QR card (table name, or fallback). */
export function tableQrHumanLabel(name: string | null | undefined, id?: number | null): string {
  const trimmed = (name ?? '').trim();
  if (trimmed) return trimmed;
  if (id != null && id > 0) return `Table ${id}`;
  return 'Table';
}

/**
 * Optional number line when the name embeds a distinct numeric id
 * (e.g. "Window - 5" → "5"). Returns null when the name is already just that id
 * (e.g. "T01", "Table 5") so we do not duplicate the primary label.
 */
export function tableQrNumberHint(name: string | null | undefined): string | null {
  const n = (name ?? '').trim();
  if (!n) return null;

  const match =
    n.match(/\b(?:T|Table|Mesa|Tisch)[\s\-#]*(\d{1,4})\b/i) ||
    n.match(/(?:^|[^\d])(\d{1,4})(?:\D|$)/) ||
    n.match(/^(\d{1,4})$/);
  if (!match) return null;

  const digits = match[1];
  const compact = n.replace(/[\s\-#_.]+/g, '').toLowerCase();
  const digitCompact = digits.toLowerCase();

  // Name is essentially the number or T/Table/Mesa/Tisch + number → not distinct
  if (compact === digitCompact) return null;
  if (compact === `t${digitCompact}`) return null;
  if (/^(table|mesa|tisch)\d+$/i.test(compact)) return null;

  return digits;
}

/** Host guests hit (matches getMenuUrl origin); includes port when non-default. */
export function platformHostFromOrigin(origin: string): string {
  const raw = (origin || '').trim();
  if (!raw) return '';
  try {
    const u = new URL(raw.includes('://') ? raw : `https://${raw}`);
    return u.host;
  } catch {
    return raw.replace(/^https?:\/\//i, '').replace(/\/.*$/, '');
  }
}
