import { Order } from './api.service';
import {
  buildKitchenTicketHtml,
  kitchenPlaceLabel,
  kitchenTicketItems,
  normalizeKitchenTicketLayout,
} from './kitchen-ticket-print';

function sampleOrder(partial: Partial<Order> = {}): Order {
  return {
    id: 674,
    table_name: 'T01',
    status: 'pending',
    created_at: '2026-12-26T18:00:00Z',
    total_cents: 1200,
    items: [
      {
        product_name: 'Burger',
        quantity: 1,
        price_cents: 1200,
      },
      {
        product_name: 'Cola',
        quantity: 1,
        price_cents: 200,
        skip_kitchen: true,
      },
    ],
    ...partial,
  };
}

describe('kitchen-ticket-print', () => {
  it('defaults unknown layouts to classic', () => {
    expect(normalizeKitchenTicketLayout(undefined)).toBe('classic');
    expect(normalizeKitchenTicketLayout('compact')).toBe('compact');
  });

  it('omits skip-kitchen lines', () => {
    const names = kitchenTicketItems(sampleOrder().items).map((i) => i.product_name);
    expect(names).toEqual(['Burger']);
  });

  it('labels delivery and takeaway places', () => {
    expect(kitchenPlaceLabel(sampleOrder())).toBe('T01');
    expect(kitchenPlaceLabel(sampleOrder({ order_channel: 'satisfecho_delivery', table_name: '' }))).toBe(
      'Delivery',
    );
    expect(kitchenPlaceLabel(sampleOrder({ table_name: 'Take away' }))).toBe('Takeaway');
  });

  it('classic html keeps the long kitchen header', () => {
    const html = buildKitchenTicketHtml(sampleOrder(), 'classic');
    expect(html).toContain('KITCHEN #674');
    expect(html).toContain('Table: T01');
    expect(html).toContain('Burger');
    expect(html).not.toContain('Cola');
  });

  it('compact html is shorter and still has station, time, table, items, short order number', () => {
    const now = new Date(2026, 11, 26, 18, 23);
    const compact = buildKitchenTicketHtml(sampleOrder(), 'compact', now);
    expect(compact).toContain('<h1>KITCHEN</h1>');
    expect(compact).toContain('18:23');
    expect(compact).toContain('T01');
    expect(compact).toContain('Burger');
    expect(compact).toContain('#674');
    expect(compact).not.toContain('Table: T01');
    expect(compact).not.toContain('KITCHEN #674');
  });
});
