import {
  DEFAULT_SNAP_GRID_SIZE,
  DEFAULT_SNAP_THRESHOLD,
  softSnapPosition,
  isValidSnapGridSize,
} from './table-floor-snap.util';

describe('table-floor-snap.util', () => {
  it('returns free position when snap disabled', () => {
    const r = softSnapPosition({
      x: 103,
      y: 47,
      enabled: false,
      gridSize: DEFAULT_SNAP_GRID_SIZE,
    });
    expect(r.x).toBe(103);
    expect(r.y).toBe(47);
    expect(r.guides.length).toBe(0);
  });

  it('snaps to nearest grid line within threshold', () => {
    const r = softSnapPosition({
      x: 102,
      y: 38,
      enabled: true,
      gridSize: 20,
      threshold: DEFAULT_SNAP_THRESHOLD,
    });
    expect(r.x).toBe(100);
    expect(r.y).toBe(40);
    expect(r.guides.some(g => g.orientation === 'vertical' && g.kind === 'grid')).toBeTrue();
    expect(r.guides.some(g => g.orientation === 'horizontal' && g.kind === 'grid')).toBeTrue();
  });

  it('keeps free position outside threshold', () => {
    const r = softSnapPosition({
      x: 111,
      y: 51,
      enabled: true,
      gridSize: 20,
      threshold: 8,
    });
    expect(r.x).toBe(111);
    expect(r.y).toBe(51);
    expect(r.guides.length).toBe(0);
  });

  it('prefers grid unless neighbour align is clearly closer', () => {
    // x=98: grid@100 (dist 2) and align@97 (dist 1) → grid wins (align not ≥2px closer)
    const near = softSnapPosition({
      x: 98,
      y: 200,
      enabled: true,
      gridSize: 20,
      threshold: 8,
      alignTargets: [{ x: 97, y: 200 }],
    });
    expect(near.x).toBe(100);
    expect(near.guides.find(g => g.orientation === 'vertical')?.kind).toBe('grid');

    // align@95 (dist 3) vs grid@100 (dist 6): align is >2px closer → align wins
    const clear = softSnapPosition({
      x: 98,
      y: 200,
      enabled: true,
      gridSize: 20,
      threshold: 8,
      alignTargets: [{ x: 95, y: 200 }],
    });
    expect(clear.x).toBe(95);
    expect(clear.guides.find(g => g.orientation === 'vertical')?.kind).toBe('align');
  });

  it('validates grid sizes', () => {
    expect(isValidSnapGridSize(10)).toBeTrue();
    expect(isValidSnapGridSize(20)).toBeTrue();
    expect(isValidSnapGridSize(25)).toBeTrue();
    expect(isValidSnapGridSize(15)).toBeFalse();
    expect(isValidSnapGridSize('20')).toBeFalse();
  });
});
