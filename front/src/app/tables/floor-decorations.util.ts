/** Floor décor (walls/plants) - visual only, not seats/orders (#524). */

export type FloorDecorationKind = 'wall' | 'plant';

export interface FloorDecoration {
  id: string;
  kind: FloorDecorationKind;
  /** Center X on the floor canvas */
  x: number;
  /** Center Y on the floor canvas */
  y: number;
  width: number;
  height: number;
  /** Degrees; tables do not rotate in UI yet, but walls may be angled. */
  rotation: number;
}

export interface DecorPaletteItem {
  id: string;
  kind: FloorDecorationKind;
  nameKey: string;
  width: number;
  height: number;
}

export const DECOR_PALETTE: DecorPaletteItem[] = [
  { id: 'wall', kind: 'wall', nameKey: 'TABLES.DECOR_WALL', width: 180, height: 16 },
  { id: 'plant', kind: 'plant', nameKey: 'TABLES.DECOR_PLANT', width: 36, height: 36 },
];

export function newDecorationId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `decor-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

export function normalizeFloorDecorations(raw: unknown): FloorDecoration[] {
  if (!Array.isArray(raw)) return [];
  const out: FloorDecoration[] = [];
  for (const item of raw) {
    if (!item || typeof item !== 'object') continue;
    const rec = item as Record<string, unknown>;
    const kind = String(rec['kind'] || '').toLowerCase();
    if (kind !== 'wall' && kind !== 'plant') continue;
    const id = String(rec['id'] || '').trim();
    if (!id) continue;
    const x = Number(rec['x']);
    const y = Number(rec['y']);
    const width = Number(rec['width']);
    const height = Number(rec['height']);
    const rotation = Number(rec['rotation'] ?? 0);
    if (![x, y, width, height].every(n => Number.isFinite(n))) continue;
    out.push({
      id,
      kind,
      x,
      y,
      width: Math.max(4, width),
      height: Math.max(4, height),
      rotation: Number.isFinite(rotation) ? rotation : 0,
    });
  }
  return out;
}

export function decorationTransform(d: FloorDecoration): string {
  const rot = d.rotation || 0;
  if (rot) return `translate(${d.x},${d.y}) rotate(${rot})`;
  return `translate(${d.x},${d.y})`;
}

export function createDecorationFromPalette(
  item: DecorPaletteItem,
  x: number,
  y: number
): FloorDecoration {
  return {
    id: newDecorationId(),
    kind: item.kind,
    x,
    y,
    width: item.width,
    height: item.height,
    rotation: 0,
  };
}
