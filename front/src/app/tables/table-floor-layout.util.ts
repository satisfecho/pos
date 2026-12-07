/** Default floor-plan canvas size (matches tables-canvas.component). */
export const FLOOR_CANVAS_WIDTH = 1200;
export const FLOOR_CANVAS_HEIGHT = 800;

/**
 * Safety inset (SVG units) so shapes stay inside the black floor viewBox with a little
 * room for chrome (payment chip below, waiter badge above). Tables and décor clamp by
 * footprint using this inset - not a fixed 50px center barrier (#527).
 */
export const CANVAS_EDGE_INSET = 8;

export interface FloorTableLayout {
  x_position?: number | null;
  y_position?: number | null;
  width?: number | null;
  height?: number | null;
  shape?: string | null;
}

const OVERLAP_EPS = 1e-6;
const PLACEMENT_PAD = 24;

export function tableCenter(t: FloorTableLayout): { x: number; y: number } {
  return { x: t.x_position ?? 0, y: t.y_position ?? 0 };
}

/**
 * Clamp a center point so an axis-aligned footprint of `width`×`height` stays inside
 * the canvas with `inset` padding on each side.
 */
export function clampCenterToCanvas(
  x: number,
  y: number,
  width: number,
  height: number,
  canvasWidth: number = FLOOR_CANVAS_WIDTH,
  canvasHeight: number = FLOOR_CANVAS_HEIGHT,
  inset: number = CANVAS_EDGE_INSET
): { x: number; y: number } {
  const halfW = Math.max(0, width) / 2;
  const halfH = Math.max(0, height) / 2;
  const minX = inset + halfW;
  const maxX = canvasWidth - inset - halfW;
  const minY = inset + halfH;
  const maxY = canvasHeight - inset - halfH;
  return {
    x: minX > maxX ? canvasWidth / 2 : Math.max(minX, Math.min(maxX, x)),
    y: minY > maxY ? canvasHeight / 2 : Math.max(minY, Math.min(maxY, y)),
  };
}

/** Clamp a table center using its stored width/height (defaults 100×70). */
export function clampTableCenterToCanvas(
  t: FloorTableLayout,
  x: number,
  y: number,
  canvasWidth: number = FLOOR_CANVAS_WIDTH,
  canvasHeight: number = FLOOR_CANVAS_HEIGHT,
  inset: number = CANVAS_EDGE_INSET
): { x: number; y: number } {
  return clampCenterToCanvas(
    x,
    y,
    t.width ?? 100,
    t.height ?? 70,
    canvasWidth,
    canvasHeight,
    inset
  );
}

/** Axis-aligned bounds in floor SVG coordinates; center is x_position/y_position. */
export function tableCanvasBounds(t: FloorTableLayout): {
  left: number;
  right: number;
  top: number;
  bottom: number;
  cx: number;
  cy: number;
} {
  const w = t.width ?? 100;
  const h = t.height ?? 70;
  const { x: cx, y: cy } = tableCenter(t);
  return {
    left: cx - w / 2,
    right: cx + w / 2,
    top: cy - h / 2,
    bottom: cy + h / 2,
    cx,
    cy,
  };
}

function isRectLikeTableShape(shape: string | null | undefined): boolean {
  if (!shape) return true;
  return shape === 'rectangle' || shape === 'booth' || shape === 'bar';
}

function isEllipseTableShape(shape: string | null | undefined): boolean {
  return shape === 'circle' || shape === 'oval';
}

function aabbStrictPositiveOverlap(
  a: { left: number; right: number; top: number; bottom: number },
  b: { left: number; right: number; top: number; bottom: number }
): boolean {
  const iw = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const ih = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return iw > OVERLAP_EPS && ih > OVERLAP_EPS;
}

function axisAlignedEllipsesOverlapPositive(
  ba: { cx: number; cy: number },
  bb: { cx: number; cy: number },
  ta: FloorTableLayout,
  tb: FloorTableLayout
): boolean {
  const wa = ta.width ?? 100;
  const ha = ta.height ?? 70;
  const wb = tb.width ?? 100;
  const hb = tb.height ?? 70;
  const rxSum = wa / 2 + wb / 2;
  const rySum = ha / 2 + hb / 2;
  if (rxSum <= 0 || rySum <= 0) return false;
  const dx = ba.cx - bb.cx;
  const dy = ba.cy - bb.cy;
  const metric = (dx / rxSum) * (dx / rxSum) + (dy / rySum) * (dy / rySum);
  return metric < 1 - OVERLAP_EPS;
}

/** True when two table footprints overlap on the floor plan (layout / join geometry). */
export function tablesFootprintsOverlap(a: FloorTableLayout, b: FloorTableLayout): boolean {
  const ba = tableCanvasBounds(a);
  const bb = tableCanvasBounds(b);
  const sa = a.shape;
  const sb = b.shape;
  if (isRectLikeTableShape(sa) && isRectLikeTableShape(sb)) {
    return aabbStrictPositiveOverlap(ba, bb);
  }
  if (isEllipseTableShape(sa) && isEllipseTableShape(sb)) {
    return axisAlignedEllipsesOverlapPositive(ba, bb, a, b);
  }
  return aabbStrictPositiveOverlap(ba, bb);
}

/**
 * Grid search for a center position that does not overlap existing tables on the floor.
 */
export function findNonOverlappingDefaultPosition(
  existing: FloorTableLayout[],
  width: number,
  height: number,
  shape: string = 'rectangle',
  canvasWidth: number = FLOOR_CANVAS_WIDTH,
  canvasHeight: number = FLOOR_CANVAS_HEIGHT
): { x: number; y: number } {
  const candidate: FloorTableLayout = { width, height, shape };
  const cellW = width + PLACEMENT_PAD;
  const cellH = height + PLACEMENT_PAD;
  const origin = clampCenterToCanvas(
    CANVAS_EDGE_INSET + width / 2,
    CANVAS_EDGE_INSET + height / 2,
    width,
    height,
    canvasWidth,
    canvasHeight
  );
  const maxPt = clampCenterToCanvas(
    canvasWidth,
    canvasHeight,
    width,
    height,
    canvasWidth,
    canvasHeight
  );

  for (let row = 0; row < 24; row++) {
    for (let col = 0; col < 24; col++) {
      const cx = origin.x + col * cellW;
      const cy = origin.y + row * cellH;
      if (cx > maxPt.x || cy > maxPt.y) continue;
      candidate.x_position = cx;
      candidate.y_position = cy;
      const overlaps = existing.some(t => tablesFootprintsOverlap(candidate, t));
      if (!overlaps) return { x: cx, y: cy };
    }
  }

  const n = existing.length;
  return clampCenterToCanvas(
    origin.x + (n % 10) * cellW,
    origin.y + Math.floor(n / 10) * cellH,
    width,
    height,
    canvasWidth,
    canvasHeight
  );
}

/** Gap between footprints when docking a dragged table beside its join target. */
export const JOIN_DOCK_GAP = 10;

/**
 * Place `moved` so it sits beside `target` (abutting with a small gap), on the side
 * suggested by the current relative centers. Keeps joined tables visually connected
 * without leaving them stacked/overlapping after a drag-to-join.
 */
export function dockTableBesideTarget(
  moved: FloorTableLayout,
  target: FloorTableLayout,
  gap: number = JOIN_DOCK_GAP,
  canvasWidth: number = FLOOR_CANVAS_WIDTH,
  canvasHeight: number = FLOOR_CANVAS_HEIGHT
): { x: number; y: number } {
  const ba = tableCanvasBounds(moved);
  const bb = tableCanvasBounds(target);
  const mw = moved.width ?? 100;
  const mh = moved.height ?? 70;
  const dx = ba.cx - bb.cx;
  const dy = ba.cy - bb.cy;
  let cx: number;
  let cy: number;
  if (Math.abs(dx) >= Math.abs(dy)) {
    cx = dx >= 0 ? bb.right + gap + mw / 2 : bb.left - gap - mw / 2;
    cy = bb.cy;
  } else {
    cy = dy >= 0 ? bb.bottom + gap + mh / 2 : bb.top - gap - mh / 2;
    cx = bb.cx;
  }
  return clampCenterToCanvas(cx, cy, mw, mh, canvasWidth, canvasHeight);
}
