import { WaiterFloorViewPreferenceService } from './waiter-floor-view-preference.service';

describe('WaiterFloorViewPreferenceService', () => {
  let svc: WaiterFloorViewPreferenceService;
  let store: Record<string, string>;

  beforeEach(() => {
    svc = new WaiterFloorViewPreferenceService();
    store = {};
    spyOn(localStorage, 'getItem').and.callFake((key: string) =>
      Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null
    );
    spyOn(localStorage, 'setItem').and.callFake((key: string, value: string) => {
      store[key] = String(value);
    });
    spyOn(localStorage, 'removeItem').and.callFake((key: string) => {
      delete store[key];
    });
  });

  it('scopes keys by tenant and user so tenants do not collide', () => {
    expect(svc.viewKey(1, 9, 3)).toBe('waiter-floor.view.v1.t1.u9.f3');
    expect(svc.viewKey(2, 9, 3)).toBe('waiter-floor.view.v1.t2.u9.f3');
    expect(svc.viewKey(1, null, 3)).toBe('waiter-floor.view.v1.t1.uanon.f3');
  });

  it('writes and reads pan/zoom within float values; clear removes', () => {
    const view = { panX: 42.5, panY: -12.25, zoom: 1.45 };
    svc.writeView(1, 5, 10, view);
    const read = svc.readView(1, 5, 10);
    expect(read).toEqual(view);
    expect(svc.readView(2, 5, 10)).toBeNull();

    svc.clearView(1, 5, 10);
    expect(svc.readView(1, 5, 10)).toBeNull();
  });

  it('clamps zoom and rejects invalid payloads', () => {
    expect(svc.normalize({ panX: 0, panY: 0, zoom: 9 })?.zoom).toBe(2.5);
    expect(svc.normalize({ panX: 0, panY: 0, zoom: 0.1 })?.zoom).toBe(0.5);
    expect(svc.normalize({ panX: NaN, panY: 0, zoom: 1 })).toBeNull();
  });

  it('remembers last floor id per tenant/user', () => {
    svc.writeLastFloorId(1, 7, 22);
    expect(svc.readLastFloorId(1, 7)).toBe(22);
    expect(svc.readLastFloorId(1, 8)).toBeNull();
  });

  it('defaults panels to reservations open and strip collapsed (#539)', () => {
    expect(svc.defaultPanels()).toEqual({
      reservationsCollapsed: false,
      stripCollapsed: true,
    });
    expect(svc.readPanels(1, 3)).toEqual(svc.defaultPanels());
  });

  it('scopes panel prefs by tenant and migrates legacy unscoped keys', () => {
    expect(svc.panelsKey(1, 9)).toBe('waiter-floor.panels.v1.t1.u9');
    store['waiter-floor.reservationsCollapsed'] = '1';
    store['waiter-floor.stripCollapsed'] = '0';
    const migrated = svc.readPanels(1, 9);
    expect(migrated).toEqual({ reservationsCollapsed: true, stripCollapsed: false });
    expect(store['waiter-floor.panels.v1.t1.u9']).toContain('"reservationsCollapsed":true');
    expect(svc.readPanels(2, 9)).toEqual(svc.defaultPanels());

    svc.writePanels(1, 9, { reservationsCollapsed: false, stripCollapsed: true });
    expect(svc.readPanels(1, 9)).toEqual({
      reservationsCollapsed: false,
      stripCollapsed: true,
    });
  });

  it('persists floor theme per tenant/user and rejects unknown ids (#531)', () => {
    expect(svc.themeKey(1, 4)).toBe('waiter-floor.theme.v1.t1.u4');
    expect(svc.defaultTheme()).toBe('night');
    expect(svc.readTheme(1, 4)).toBe('night');
    svc.writeTheme(1, 4, 'day');
    expect(svc.readTheme(1, 4)).toBe('day');
    expect(svc.readTheme(2, 4)).toBe('night');
    expect(svc.normalizeTheme('grid')).toBe('grid');
    expect(svc.normalizeTheme('soft')).toBe('soft');
    expect(svc.normalizeTheme('neon')).toBeNull();
    store['waiter-floor.theme.v1.t1.u4'] = 'bogus';
    expect(svc.readTheme(1, 4)).toBe('night');
  });
});
