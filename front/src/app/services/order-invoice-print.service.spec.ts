import { TestBed } from '@angular/core/testing';
import { TranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { ApiService, Order } from './api.service';
import { OrderInvoicePrintService } from './order-invoice-print.service';
import { PrintBridgeService } from './print-bridge.service';
import { StaffToastService } from './staff-toast.service';

describe('OrderInvoicePrintService', () => {
  let service: OrderInvoicePrintService;
  let written: string[];
  let toasts: { message: string; type: string }[];
  let bridgeOk: boolean;

  const order = {
    id: 42,
    created_at: '2026-12-15T12:00:00Z',
    table_name: 'T01',
    total_cents: 1000,
    items: [
      {
        product_name: 'Tortilla',
        quantity: 2,
        price_cents: 500,
        removed_by_customer: false,
      },
    ],
  } as Order;

  beforeEach(() => {
    written = [];
    toasts = [];
    bridgeOk = false;
    TestBed.configureTestingModule({
      providers: [
        OrderInvoicePrintService,
        {
          provide: TranslateService,
          useValue: { instant: (key: string) => key },
        },
        {
          provide: ApiService,
          useValue: {
            getCurrentUser: () => ({ tenant_id: 1 }),
            getTenantLogoUrl: () => '',
            getOrderTseTransaction: () => of(null),
          },
        },
        {
          provide: PrintBridgeService,
          useValue: {
            tryEnqueue: async () =>
              bridgeOk
                ? { ok: true, via: 'bridge', response: {} }
                : { ok: false, via: 'fallback', reason: 'offline' },
          },
        },
        {
          provide: StaffToastService,
          useValue: {
            show: (message: string, type: string) => toasts.push({ message, type }),
          },
        },
      ],
    });
    service = TestBed.inject(OrderInvoicePrintService);
  });

  function installWindow(win: { document: { write: (html: string) => void; close: () => void } } | null) {
    spyOn(window, 'open').and.returnValue(win as unknown as Window);
  }

  it('writes the shared staff invoice and keeps the browser dialog when the bridge is offline', async () => {
    installWindow({
      document: {
        write: (html: string) => written.push(html),
        close: () => undefined,
      },
    });
    await service.printInvoice({
      order,
      settings: {
        name: 'Demo',
        fiscal_mode: 'off',
        tse_mode: 'off',
        precuenta_print_disclaimer_mode: 'off',
        country_code: 'DE',
      },
      currencyCode: 'EUR',
      currencySymbol: '€',
    });
    expect(written.length).toBe(1);
    expect(written[0]).toContain('Invoice #42');
    expect(written[0]).toContain('Tortilla');
    expect(written[0]).toContain('ORDERS.INVOICE');
    expect(written[0]).not.toContain('precuenta-print-disclaimer');
    expect(toasts.length).toBe(0);
  });

  it('still opens the browser invoice when the print bridge accepts the receipt', async () => {
    bridgeOk = true;
    installWindow({
      document: {
        write: (html: string) => written.push(html),
        close: () => undefined,
      },
    });
    await service.printInvoice({
      order,
      settings: { name: 'Demo', fiscal_mode: 'off', tse_mode: 'off' },
      currencyCode: null,
      currencySymbol: '€',
    });
    expect(written[0]).toContain('Tortilla');
    expect(toasts).toEqual([{ message: 'ORDERS.PRINT_BRIDGE_ALSO_SENT', type: 'success' }]);
  });

  it('merges identical guest-bill lines and keeps the order total', async () => {
    installWindow({
      document: {
        write: (html: string) => written.push(html),
        close: () => undefined,
      },
    });
    const mergeOrder = {
      id: 77,
      created_at: '2026-12-15T12:00:00Z',
      table_name: 'T01',
      total_cents: 3200,
      items: [
        { product_id: 1, product_name: 'Burger', quantity: 1, price_cents: 1200, tax_amount_cents: 109 },
        { product_id: 1, product_name: 'Burger', quantity: 1, price_cents: 1200, tax_amount_cents: 109 },
        {
          product_id: 2,
          product_name: 'Salad',
          quantity: 1,
          price_cents: 800,
          customization_summary: 'No onion',
          tax_amount_cents: 73,
        },
      ],
    } as Order;
    await service.printInvoice({
      order: mergeOrder,
      settings: {
        name: 'Demo',
        fiscal_mode: 'off',
        tse_mode: 'off',
        precuenta_print_disclaimer_mode: 'off',
        receipt_merge_identical_items: true,
      },
      currencyCode: 'EUR',
      currencySymbol: '€',
    });
    expect(written[0]).toContain('Burger');
    expect((written[0].match(/Burger/g) || []).length).toBe(1);
    expect(written[0]).toContain('>2</td>');
    expect(written[0]).toContain('Salad');
    expect(written[0]).toContain('No onion');
    expect(written[0]).toMatch(/32[,.]00/);
  });

  it('keeps identical guest-bill lines separate when merge is off', async () => {
    installWindow({
      document: {
        write: (html: string) => written.push(html),
        close: () => undefined,
      },
    });
    const mergeOrder = {
      id: 78,
      created_at: '2026-12-15T12:00:00Z',
      table_name: 'T01',
      total_cents: 2400,
      items: [
        { product_id: 1, product_name: 'Burger', quantity: 1, price_cents: 1200 },
        { product_id: 1, product_name: 'Burger', quantity: 1, price_cents: 1200 },
      ],
    } as Order;
    await service.printInvoice({
      order: mergeOrder,
      settings: {
        name: 'Demo',
        fiscal_mode: 'off',
        tse_mode: 'off',
        receipt_merge_identical_items: false,
      },
      currencyCode: 'EUR',
      currencySymbol: '€',
    });
    expect((written[0].match(/Burger/g) || []).length).toBe(2);
  });

  it('toasts when the print window is blocked', async () => {
    installWindow(null);
    await service.printInvoice({
      order,
      settings: { name: 'Demo' },
      currencyCode: null,
      currencySymbol: '€',
    });
    expect(written.length).toBe(0);
    expect(toasts).toEqual([{ message: 'ORDERS.PRINT_POPUP_BLOCKED', type: 'error' }]);
  });
});
