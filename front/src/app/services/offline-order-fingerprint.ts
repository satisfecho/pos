/**
 * Order fingerprint for offline add-item conflict checks (#590).
 * Must match back/app/offline_order_service.py compute_order_fingerprint.
 * Canonical: ``paid|id:qty:status|...`` (parts sorted). SHA-256 hex truncated to 32.
 */

export interface OfflineFingerprintOrderLike {
  paid_at?: string | null;
  items?: {
    id?: number;
    quantity: number;
    status?: string;
    removed_by_customer?: boolean;
  }[];
}

function toHex(buf: ArrayBuffer): string {
  return Array.from(new Uint8Array(buf))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

export function buildOrderFingerprintCanonical(order: OfflineFingerprintOrderLike): string {
  const active = (order.items || []).filter(
    (it) => !it.removed_by_customer && (it.status || 'pending') !== 'cancelled' && it.id != null
  );
  const parts = active
    .map((it) => `${it.id}:${it.quantity}:${it.status || 'pending'}`)
    .sort();
  const paid = order.paid_at ? '1' : '0';
  return `${paid}|${parts.join('|')}`;
}

export async function computeOrderFingerprint(order: OfflineFingerprintOrderLike): Promise<string> {
  const canonical = buildOrderFingerprintCanonical(order);
  if (typeof crypto === 'undefined' || !crypto.subtle) {
    throw new Error('SHA-256 unavailable for offline fingerprint');
  }
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(canonical));
  return toHex(buf).slice(0, 32);
}
