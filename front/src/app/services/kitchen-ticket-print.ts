import type { Order, OrderItem } from './api.service';

export type KitchenTicketLayout = 'classic' | 'compact';

const TAKE_AWAY_TABLE_NAMES = new Set(['take away', 'home ordering', 'takeaway', 'take-away']);

export function normalizeKitchenTicketLayout(raw: string | null | undefined): KitchenTicketLayout {
  return (raw || '').trim().toLowerCase() === 'compact' ? 'compact' : 'classic';
}

/** Ready-made / skip-kitchen lines stay off kitchen tickets (#454). */
export function kitchenTicketItems(items: OrderItem[] | undefined): OrderItem[] {
  return (items || []).filter(
    (i) => !i.removed_by_customer && !i.skip_kitchen && i.kitchen_station_route !== 'none',
  );
}

export function kitchenPlaceLabel(order: Order): string {
  const channel = (order.order_channel || '').trim().toLowerCase();
  if (channel === 'satisfecho_delivery' || channel === 'marketplace') {
    return 'Delivery';
  }
  const table = (order.table_name || '').trim();
  if (!table || TAKE_AWAY_TABLE_NAMES.has(table.toLowerCase())) {
    return 'Takeaway';
  }
  return table;
}

export function compactKitchenTime(now: Date = new Date()): string {
  const hh = String(now.getHours()).padStart(2, '0');
  const mm = String(now.getMinutes()).padStart(2, '0');
  return `${hh}:${mm}`;
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function buildKitchenTicketHtml(
  order: Order,
  layout: KitchenTicketLayout,
  now: Date = new Date(),
): string {
  const items = kitchenTicketItems(order.items);

  if (layout === 'compact') {
    const rows = items
      .map((i) => {
        const notes = [i.customization_summary, i.line_modifiers_summary, i.notes]
          .map((n) => (n || '').trim())
          .filter(Boolean)
          .join(' · ');
        const noteHtml = notes ? `<div class="notes">${escapeHtml(notes)}</div>` : '';
        return `<tr><td>${i.quantity || 1}×</td><td>${escapeHtml(i.product_name || '')}${noteHtml}</td></tr>`;
      })
      .join('');
    const place = kitchenPlaceLabel(order);
    const time = compactKitchenTime(now);
    return `<!DOCTYPE html><html><head><title>KITCHEN #${order.id}</title>
<style>body{font-family:monospace;padding:12px} h1{font-size:18px;margin:0 0 4px} p{margin:0 0 8px} .notes{font-size:12px}</style></head><body>
<h1>KITCHEN</h1>
<p>${escapeHtml(time)} · ${escapeHtml(place)} · #${order.id}</p>
<table>${rows}</table>
<p>#${order.id}</p>
<script>window.onload=function(){window.print();window.onafterprint=function(){window.close();};}<\/script>
</body></html>`;
  }

  const rows = items
    .map(
      (i) =>
        `<tr><td>${i.quantity || 1}×</td><td>${escapeHtml(i.product_name || '')}</td></tr>`,
    )
    .join('');
  return `<!DOCTYPE html><html><head><title>Kitchen #${order.id}</title>
<style>body{font-family:monospace;padding:16px} h1{font-size:18px}</style></head><body>
<h1>KITCHEN #${order.id}</h1>
<p>Table: ${escapeHtml(order.table_name || '—')}</p>
<table>${rows}</table>
<script>window.onload=function(){window.print();window.onafterprint=function(){window.close();};}<\/script>
</body></html>`;
}
