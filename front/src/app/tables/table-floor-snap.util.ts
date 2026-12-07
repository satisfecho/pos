/**
 * Soft / magnetic snap for tables canvas layout (#534).
 * Snaps toward grid lines or neighbour centers only within a small threshold;
 * outside the threshold position stays free (continuous drag).
 */

export const SNAP_GRID_SIZES = [10, 20, 25] as const;
export type SnapGridSize = (typeof SNAP_GRID_SIZES)[number];

export const DEFAULT_SNAP_GRID_SIZE: SnapGridSize = 20;
/** Magnetic radius in SVG units; independent of grid size so free placement stays easy. */
export const DEFAULT_SNAP_THRESHOLD = 8;

export interface SnapAlignTarget {
  x: number;
  y: number;
}

export interface SnapGuide {
  /** Vertical guide = constant x; horizontal = constant y. */
  orientation: 'vertical' | 'horizontal';
  position: number;
  kind: 'grid' | 'align';
}

export interface SoftSnapResult {
  x: number;
  y: number;
  guides: SnapGuide[];
}

export interface SoftSnapOptions {
  x: number;
  y: number;
  enabled: boolean;
  gridSize: number;
  threshold?: number;
  /** Other object centers (tables / décor) for edge/center align. */
  alignTargets?: SnapAlignTarget[];
}

/**
 * Pick the best snap target on one axis. Grid wins unless a neighbour align is
 * clearly closer (ALIGN_PREFERENCE_PX), so soft grid remains useful on busy floors.
 */
const ALIGN_PREFERENCE_PX = 2;

function nearestCandidate(
  value: number,
  candidates: Array<{ position: number; kind: 'grid' | 'align' }>,
  threshold: number
): { position: number; kind: 'grid' | 'align' } | null {
  let bestGrid: { position: number; dist: number } | null = null;
  let bestAlign: { position: number; dist: number } | null = null;
  for (const c of candidates) {
    const dist = Math.abs(value - c.position);
    if (dist > threshold) continue;
    if (c.kind === 'grid') {
      if (!bestGrid || dist < bestGrid.dist) bestGrid = { position: c.position, dist };
    } else if (!bestAlign || dist < bestAlign.dist) {
      bestAlign = { position: c.position, dist };
    }
  }
  if (bestGrid && bestAlign) {
    if (bestAlign.dist + ALIGN_PREFERENCE_PX < bestGrid.dist) {
      return { position: bestAlign.position, kind: 'align' };
    }
    return { position: bestGrid.position, kind: 'grid' };
  }
  if (bestGrid) return { position: bestGrid.position, kind: 'grid' };
  if (bestAlign) return { position: bestAlign.position, kind: 'align' };
  return null;
}

function gridLineNear(value: number, gridSize: number): number {
  const size = Math.max(1, gridSize);
  return Math.round(value / size) * size;
}

/**
 * Soft-snap a center point. When disabled (or Alt held by caller), returns the
 * raw coordinates with no guides.
 */
export function softSnapPosition(opts: SoftSnapOptions): SoftSnapResult {
  const { x, y, enabled } = opts;
  if (!enabled) {
    return { x, y, guides: [] };
  }

  const gridSize = Math.max(1, opts.gridSize || DEFAULT_SNAP_GRID_SIZE);
  const threshold = opts.threshold ?? DEFAULT_SNAP_THRESHOLD;
  const alignTargets = opts.alignTargets ?? [];
  const guides: SnapGuide[] = [];

  const xCandidates: Array<{ position: number; kind: 'grid' | 'align' }> = [
    { position: gridLineNear(x, gridSize), kind: 'grid' },
  ];
  const yCandidates: Array<{ position: number; kind: 'grid' | 'align' }> = [
    { position: gridLineNear(y, gridSize), kind: 'grid' },
  ];
  for (const t of alignTargets) {
    xCandidates.push({ position: t.x, kind: 'align' });
    yCandidates.push({ position: t.y, kind: 'align' });
  }

  const snapX = nearestCandidate(x, xCandidates, threshold);
  const snapY = nearestCandidate(y, yCandidates, threshold);

  const outX = snapX ? snapX.position : x;
  const outY = snapY ? snapY.position : y;

  if (snapX) {
    guides.push({ orientation: 'vertical', position: snapX.position, kind: snapX.kind });
  }
  if (snapY) {
    guides.push({ orientation: 'horizontal', position: snapY.position, kind: snapY.kind });
  }

  return { x: outX, y: outY, guides };
}

export function isValidSnapGridSize(value: unknown): value is SnapGridSize {
  return typeof value === 'number' && (SNAP_GRID_SIZES as readonly number[]).includes(value);
}
