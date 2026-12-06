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
});
