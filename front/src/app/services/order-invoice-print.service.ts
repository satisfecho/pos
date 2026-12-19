import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';
import { environment } from '../../environments/environment';
import { intlLocaleFromTranslate } from '../shared/intl-locale';
import {
  ApiService,
  BillingCustomer,
  FiscalInvoicePublic,
  Order,
  OrderItem,
  OrderLineModifiers,
  TenantSettings,
  TseTransactionPublic,
} from './api.service';
import { PrintBridgeService } from './print-bridge.service';
import { StaffToastService } from './staff-toast.service';

/** Same browser invoice document as staff Orders (#529 / #645). */
export interface OrderInvoicePrintRequest {
  order: Order;
  billingCustomer?: BillingCustomer | null;
  fiscalMeta?: FiscalInvoicePublic | null;
  settings: TenantSettings | null;
  currencyCode: string | null;
  currencySymbol: string;
}

/**
 * Staff invoice / factura print. Orders and Waiter floor both call this so the
 * HTML document stays one path (fiscal QR, TSE, pre-cuenta disclaimer, print bridge).
 */
@Injectable({ providedIn: 'root' })
export class OrderInvoicePrintService {
  private api = inject(ApiService);
  private translate = inject(TranslateService);
  private printBridge = inject(PrintBridgeService);
  private staffToast = inject(StaffToastService);

  async printInvoice(req: OrderInvoicePrintRequest): Promise<void> {
    const order = req.order;
    const billingCustomer = req.billingCustomer;
    const fiscalMeta = req.fiscalMeta ?? null;
    const settings = req.settings;
    const currencyCode = (req.currencyCode || '').trim() || null;
    const currencySymbol = req.currencySymbol || '€';

    const formatPrice = (priceCents: number): string => {
      const locale = intlLocaleFromTranslate(this.translate);
      if (currencyCode) {
        return new Intl.NumberFormat(locale, {
          style: 'currency',
          currency: currencyCode,
          currencyDisplay: 'symbol',
        }).format(priceCents / 100);
      }
      return `${currencySymbol}${(priceCents / 100).toFixed(2)}`;
    };

    let tseMeta: TseTransactionPublic | null = null;
    if (order.id != null && this.tseEnabled(settings)) {
      try {
        tseMeta = await new Promise<TseTransactionPublic | null>((resolve) => {
          this.api.getOrderTseTransaction(order.id!).subscribe({
            next: (row) => resolve(row),
            error: () => resolve(null),
          });
        });
      } catch {
        tseMeta = null;
      }
    }

    // Invoice / Factura is always a browser HTML print (#529). Optionally also enqueue a
    // thermal receipt when a LAN agent is online — never skip the browser dialog on bridge success.
    if (order.id != null) {
      const result = await this.printBridge.tryEnqueue('receipt', order.id, 'receipt');
      if (result.ok) {
        this.showToast(this.translate.instant('ORDERS.PRINT_BRIDGE_ALSO_SENT'), 'success');
      }
      // Offline / error: continue to browser invoice without a bridge toast.
    }

    const tenantId = this.api.getCurrentUser()?.tenant_id;
    const logoUrl =
      settings?.logo_filename && tenantId
        ? this.api.getTenantLogoUrl(settings.logo_filename, tenantId)
        : null;

    const businessName = settings?.name || 'Business';
    const address = settings?.address ? `<p>${this.escapeHtml(settings.address)}</p>` : '';
    const taxLine: string[] = [];
    if (settings?.tax_id) taxLine.push(`Tax ID: ${this.escapeHtml(settings.tax_id)}`);
    if (settings?.cif) taxLine.push(`CIF: ${this.escapeHtml(settings.cif)}`);
    const taxBlock = taxLine.length
      ? `<p style="font-size:11px;color:#555;">${taxLine.join(' &nbsp;|&nbsp; ')}</p>`
      : '';

    const dateStr = order.created_at
      ? new Date(
          order.created_at.endsWith('Z') ||
          order.created_at.includes('+') ||
          order.created_at.includes('-', 10)
            ? order.created_at
            : order.created_at + 'Z',
        ).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
      : '';

    const items = (order.items || []).filter((i) => !i.removed_by_customer);
    const printItems = this.mergeIdenticalInvoiceItems(items, settings);
    const rows = printItems
      .map((i) => {
        const lineTotal = (i.price_cents || 0) * (i.quantity || 1);
        const taxCents = i.tax_amount_cents ?? 0;
        const cust = this.formatItemModifiersLine(i);
        const nameCell = cust
          ? `${this.escapeHtml(i.product_name || '')}<br/><span style="font-size:11px;color:#555;">${this.escapeHtml(cust)}</span>`
          : this.escapeHtml(i.product_name || '');
        return `<tr>
        <td>${nameCell}</td>
        <td style="text-align:center">${i.quantity || 1}</td>
        <td style="text-align:right">${formatPrice(i.price_cents || 0)}</td>
        <td style="text-align:right">${taxCents > 0 ? formatPrice(taxCents) : '—'}</td>
        <td style="text-align:right">${formatPrice(lineTotal)}</td>
      </tr>`;
      })
      .join('');

    const subtotalCents = items.reduce((s, i) => s + (i.price_cents || 0) * (i.quantity || 1), 0);
    const tipAmt = order.tip_amount_cents || 0;
    const tipPct = order.tip_percent_applied;
    const surchargeAmt = order.floor_surcharge_cents || 0;
    const surchargePct = order.floor_surcharge_percent;
    const tipTaxRate = Math.min(100, Math.max(0, Math.floor(Number(settings?.tip_tax_rate_percent) || 0)));
    let tipTaxPart = 0;
    if (tipAmt > 0 && tipTaxRate > 0) {
      const den = 100 + tipTaxRate;
      tipTaxPart = Math.floor((tipAmt * tipTaxRate + den / 2) / den);
    }
    const tipLabel =
      tipPct != null && tipPct > 0
        ? this.translate.instant('ORDERS.INVOICE_TIP_LINE', { percent: tipPct })
        : this.translate.instant('ORDERS.TIP');
    const surchargeLabel = this.translate.instant('ORDERS.FLOOR_SURCHARGE', {
      percent: surchargePct != null ? surchargePct : '',
    });
    const surchargeTaxPart = surchargeAmt > 0 ? Math.floor((surchargeAmt * 21 + 121 / 2) / 121) : 0;
    const surchargeRowHtml =
      surchargeAmt > 0
        ? `<tr>
        <td colspan="3">${this.escapeHtml(surchargeLabel)}</td>
        <td style="text-align:right">${formatPrice(surchargeTaxPart)}</td>
        <td style="text-align:right">${formatPrice(surchargeAmt)}</td>
      </tr>`
        : '';
    const tipRowsHtml =
      tipAmt > 0 || surchargeAmt > 0
        ? `<tr>
        <td colspan="4" style="text-align:right;font-size:12px;color:#555;">${this.escapeHtml(this.translate.instant('ORDERS.INVOICE_SUBTOTAL'))}</td>
        <td style="text-align:right">${formatPrice(subtotalCents)}</td>
      </tr>
      ${surchargeRowHtml}
      ${
        tipAmt > 0
          ? `<tr>
        <td colspan="3">${this.escapeHtml(tipLabel)}</td>
        <td style="text-align:right">${tipTaxPart > 0 ? formatPrice(tipTaxPart) : '—'}</td>
        <td style="text-align:right">${formatPrice(tipAmt)}</td>
      </tr>`
          : ''
      }`
        : '';

    const taxByRate: Record<number, number> = {};
    items.forEach((i) => {
      const rate = i.tax_rate_percent ?? 0;
      const cents = i.tax_amount_cents ?? 0;
      if (rate > 0 && cents > 0) {
        taxByRate[rate] = (taxByRate[rate] ?? 0) + cents;
      }
    });
    if (tipTaxPart > 0) {
      taxByRate[tipTaxRate] = (taxByRate[tipTaxRate] ?? 0) + tipTaxPart;
    }
    if (surchargeTaxPart > 0) {
      taxByRate[21] = (taxByRate[21] ?? 0) + surchargeTaxPart;
    }
    const totalTaxCents = Object.values(taxByRate).reduce((a, b) => a + b, 0);
    const taxSummaryRows = Object.entries(taxByRate)
      .sort(([a], [b]) => Number(a) - Number(b))
      .map(
        ([rate, cents]) =>
          `<tr><td colspan="4" style="text-align:right; font-size: 12px; color: #555;">IVA ${rate}%</td><td style="text-align:right">${formatPrice(cents)}</td></tr>`,
      )
      .join('');

    let qrDataUrl = '';
    if (fiscalMeta?.verification_qr_content) {
      try {
        const QRCode = (await import('qrcode')).default;
        qrDataUrl = await QRCode.toDataURL(fiscalMeta.verification_qr_content, { width: 180, margin: 1 });
      } catch (e) {
        console.warn('Fiscal QR generation failed', e);
      }
    }

    let tseQrDataUrl = '';
    if (tseMeta?.qr_content) {
      try {
        const QRCode = (await import('qrcode')).default;
        tseQrDataUrl = await QRCode.toDataURL(tseMeta.qr_content, { width: 180, margin: 1 });
      } catch (e) {
        console.warn('TSE QR generation failed', e);
      }
    }

    const fiscalNumberLine = fiscalMeta
      ? `${this.escapeHtml(this.translate.instant('ORDERS.FISCAL_INVOICE_NUMBER'))}: ${this.escapeHtml(fiscalMeta.full_number)}`
      : '';
    const fiscalBlock =
      fiscalMeta != null
        ? `
  <div class="fiscal-verifactu" style="margin-top: 20px; padding: 14px; border: 1px solid #cbd5e1; border-radius: 8px; background: #f8fafc;">
    <p style="margin: 0 0 10px; font-weight: 700; font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; color: #334155;">
      ${this.escapeHtml(this.translate.instant('ORDERS.FISCAL_INVOICE_LABEL'))}
    </p>
    <p style="margin: 0 0 12px; font-size: 14px;">${fiscalNumberLine}</p>
    ${qrDataUrl ? `<div style="text-align:center;margin:8px 0;"><img src="${qrDataUrl}" alt="" width="180" height="180" /></div>` : ''}
    <p style="margin: 8px 0 0; font-size: 10px; color: #475569; line-height: 1.45; white-space: pre-wrap;">${this.escapeHtml(fiscalMeta.verification_text)}</p>
  </div>`
        : '';

    // Non-fiscal pre-cuenta / guest bill only (#475) — never with VeriFactu fiscal block.
    const precuentaDisclaimerBlock =
      fiscalMeta == null && this.shouldShowPrecuentaDisclaimer(settings)
        ? `
  <div class="precuenta-disclaimer" data-testid="precuenta-print-disclaimer" style="margin-top: 16px; padding: 12px; border: 1px dashed #64748b; border-radius: 6px; text-align: center;">
    <p style="margin: 0; font-weight: 700; font-size: 12px; text-transform: uppercase; letter-spacing: 0.03em; color: #334155;">
      ${this.escapeHtml(this.translate.instant('ORDERS.PRECUENTA_DISCLAIMER'))}
    </p>
  </div>`
        : '';

    const tseBlock =
      tseMeta != null
        ? `
  <div class="tse-kassensichv" style="margin-top: 20px; padding: 14px; border: 1px solid #cbd5e1; border-radius: 8px; background: #f8fafc;">
    <p style="margin: 0 0 10px; font-weight: 700; font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; color: #334155;">
      ${this.escapeHtml(this.translate.instant('ORDERS.TSE_LABEL'))}
    </p>
    <p style="margin: 0 0 4px; font-size: 12px;">${this.escapeHtml(this.translate.instant('ORDERS.TSE_SERIAL'))}: ${this.escapeHtml(tseMeta.tse_serial || '')}</p>
    <p style="margin: 0 0 4px; font-size: 12px;">${this.escapeHtml(this.translate.instant('ORDERS.TSE_COUNTER'))}: ${tseMeta.signature_counter}</p>
    <p style="margin: 0 0 12px; font-size: 12px;">${this.escapeHtml(this.translate.instant('ORDERS.TSE_TIME'))}: ${this.escapeHtml(tseMeta.time_start || '')}</p>
    ${tseQrDataUrl ? `<div style="text-align:center;margin:8px 0;"><img src="${tseQrDataUrl}" alt="" width="180" height="180" /></div>` : ''}
    <p style="margin: 8px 0 0; font-size: 9px; color: #64748b; word-break: break-all;">${this.escapeHtml((tseMeta.signature_value || '').slice(0, 96))}</p>
    <p style="margin: 8px 0 0; font-size: 9px; color: #94a3b8;">${this.escapeHtml(this.translate.instant('ORDERS.TSE_DISCLAIMER'))}</p>
  </div>`
        : '';
    const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>${fiscalMeta ? this.escapeHtml(fiscalMeta.full_number) : 'Invoice #' + order.id}</title>
  <style>
    * { box-sizing: border-box; }
    body { font-family: 'Segoe UI', system-ui, sans-serif; font-size: 14px; line-height: 1.4; color: #1a1a1a; max-width: 400px; margin: 0 auto; padding: 20px; }
    .header { text-align: center; margin-bottom: 24px; border-bottom: 2px solid #333; padding-bottom: 16px; }
    .header img { max-height: 56px; max-width: 180px; }
    .header h1 { margin: 8px 0 4px; font-size: 1.5rem; font-weight: 700; }
    .meta { font-size: 12px; color: #555; margin-bottom: 20px; }
    table { width: 100%; border-collapse: collapse; margin-bottom: 16px; }
    th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: #666; border-bottom: 1px solid #ddd; padding: 8px 4px; }
    th:nth-child(2) { text-align: center; }
    th:nth-child(3), th:nth-child(4), th:nth-child(5) { text-align: right; }
    td { padding: 10px 4px; border-bottom: 1px solid #eee; }
    .total-row { font-weight: 700; font-size: 1.1rem; border-top: 2px solid #333; }
    .total-row td { padding-top: 12px; }
    .footer { margin-top: 24px; font-size: 11px; color: #888; text-align: center; }
    .invoice-oss { margin-top: 24px; padding-top: 12px; border-top: 1px solid #999; font-size: 9px; color: #999; text-align: center; line-height: 1.3; }
  </style>
</head>
<body>
  <div class="header">
    ${logoUrl ? `<img src="${this.escapeHtml(logoUrl)}" alt="" />` : ''}
    <h1>${this.escapeHtml(businessName)}</h1>
    ${address}
    ${taxBlock}
  </div>
  ${
    billingCustomer
      ? `
  <div class="bill-to" style="margin-bottom: 16px; padding: 12px; background: #f8fafc; border-radius: 6px; font-size: 13px;">
    <strong style="font-size: 11px; text-transform: uppercase; color: #64748b;">${this.translate.instant('CUSTOMERS.BILL_TO')}</strong>
    <p style="margin: 6px 0 0; font-weight: 600;">${this.escapeHtml(billingCustomer.company_name || billingCustomer.name)}</p>
    ${billingCustomer.tax_id ? `<p style="margin: 2px 0 0; color: #555;">Tax ID: ${this.escapeHtml(billingCustomer.tax_id)}</p>` : ''}
    ${billingCustomer.address ? `<p style="margin: 2px 0 0; color: #555;">${this.escapeHtml(billingCustomer.address)}</p>` : ''}
    ${billingCustomer.email ? `<p style="margin: 2px 0 0; color: #555;">${this.escapeHtml(billingCustomer.email)}</p>` : ''}
  </div>
  `
      : ''
  }
  <div class="meta">
    <strong>${this.translate.instant('ORDERS.INVOICE')}</strong>${fiscalMeta ? ' ' + this.escapeHtml(fiscalMeta.full_number) : ' #' + order.id} &nbsp;|&nbsp;
    ${this.translate.instant('ORDERS.ORDER_TIME')}: ${this.escapeHtml(dateStr)} &nbsp;|&nbsp;
    ${this.translate.instant('ORDERS.TABLE')}: ${this.escapeHtml(order.table_name || '—')}
    ${order.customer_name ? ` &nbsp;|&nbsp; ${this.translate.instant('ORDERS.CUSTOMER')}: ${this.escapeHtml(order.customer_name)}` : ''}
  </div>
  <table>
    <thead>
      <tr>
        <th>${this.translate.instant('COMMON.NAME')}</th>
        <th>${this.translate.instant('COMMON.QUANTITY')}</th>
        <th>${this.translate.instant('COMMON.PRICE')}</th>
        <th>${this.translate.instant('ORDERS.TAX')}</th>
        <th>${this.translate.instant('ORDERS.TOTAL')}</th>
      </tr>
    </thead>
    <tbody>
      ${rows}
      ${tipRowsHtml}
    </tbody>
    ${taxSummaryRows}
    ${totalTaxCents > 0 ? `<tr><td colspan="4" style="text-align:right; font-size: 12px;">${this.translate.instant('ORDERS.TOTAL_TAX')}</td><td style="text-align:right">${formatPrice(totalTaxCents)}</td></tr>` : ''}
    <tr class="total-row">
      <td colspan="4">${this.translate.instant('ORDERS.TOTAL')}</td>
      <td style="text-align:right">${formatPrice(order.total_cents || 0)}</td>
    </tr>
  </table>
  ${fiscalBlock}
  ${precuentaDisclaimerBlock}
  ${tseBlock}
  <div class="footer">${this.translate.instant('ORDERS.INVOICE_FOOTER')}</div>
  <div class="invoice-oss">${this.getInvoiceOssLine()}</div>
  <script>window.onload = function() { window.print(); window.onafterprint = function() { window.close(); }; }</script>
</body>
</html>`;

    const w = window.open('', '_blank');
    if (w) {
      w.document.write(html);
      w.document.close();
    } else {
      this.showToast(this.translate.instant('ORDERS.PRINT_POPUP_BLOCKED'), 'error');
    }
  }

  private tseEnabled(settings: TenantSettings | null): boolean {
    const m = settings?.tse_mode;
    return m === 'test' || m === 'live';
  }

  /** Default on: missing/null setting still merges identical guest-bill lines (#650). */
  private mergeIdenticalEnabled(settings: TenantSettings | null | undefined): boolean {
    return settings?.receipt_merge_identical_items !== false;
  }

  /**
   * Print-only merge: same product, unit price, and notes. Totals/tax summary still
   * use the unmerged `items` list.
   */
  private mergeIdenticalInvoiceItems(
    items: OrderItem[],
    settings: TenantSettings | null | undefined,
  ): OrderItem[] {
    if (!this.mergeIdenticalEnabled(settings)) {
      return items;
    }
    const merged: OrderItem[] = [];
    const index = new Map<string, number>();
    for (const item of items) {
      const notes = this.formatItemModifiersLine(item);
      const productKey =
        item.product_id != null ? `id:${item.product_id}` : `name:${item.product_name || ''}`;
      const key = `${productKey}|${item.price_cents || 0}|${notes}`;
      const existing = index.get(key);
      if (existing != null) {
        const dest = merged[existing];
        dest.quantity = (dest.quantity || 1) + (item.quantity || 1);
        dest.tax_amount_cents = (dest.tax_amount_cents || 0) + (item.tax_amount_cents || 0);
      } else {
        index.set(key, merged.length);
        merged.push({
          ...item,
          quantity: item.quantity || 1,
          tax_amount_cents: item.tax_amount_cents ?? 0,
        });
      }
    }
    return merged;
  }

  /** Non-fiscal guest bill disclaimer (#475): auto follows ES country, on/off overrides. */
  private shouldShowPrecuentaDisclaimer(settings: TenantSettings | null | undefined): boolean {
    const mode = (settings?.precuenta_print_disclaimer_mode || 'auto').toString().trim().toLowerCase();
    if (mode === 'on') return true;
    if (mode === 'off') return false;
    const cc = (settings?.country_code || settings?.fiscal_country || '').toString().trim().toUpperCase();
    return cc === 'ES';
  }

  private getInvoiceOssLine(): string {
    const prefix = this.translate.instant('ORDERS.INVOICE_OSS_PREFIX');
    const repoUrl = 'https://github.com/satisfecho/pos';
    const version = environment.version || '0.0.0';
    const commit = environment.commitHash || '';
    return `${this.escapeHtml(prefix)} · ${this.escapeHtml(repoUrl)} · v${this.escapeHtml(version)}${commit ? ` (${this.escapeHtml(commit)})` : ''}`;
  }

  private escapeHtml(s: string): string {
    const div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
  }

  private showToast(message: string, type: 'success' | 'error'): void {
    this.staffToast.show(message, type);
  }

  private formatItemModifiersLine(item: OrderItem): string {
    const c = this.formatCustomizationItem(item);
    const snap = item.line_modifiers_summary?.trim();
    const m = snap || this.formatLineModifiersFromJson(item.line_modifiers ?? undefined);
    if (c && m) return `${c} · ${m}`;
    return c || m || '';
  }

  private formatCustomizationItem(item: OrderItem): string {
    const snap = item.customization_summary?.trim();
    if (snap) return snap;
    return this.formatCustomizationFromAnswers(item.customization_answers);
  }

  private formatCustomizationFromAnswers(
    answers: Record<string, string | number | string[]> | null | undefined,
  ): string {
    if (!answers || Object.keys(answers).length === 0) return '';
    const parts: string[] = [];
    for (const v of Object.values(answers)) {
      if (Array.isArray(v)) parts.push(v.join(', '));
      else parts.push(String(v));
    }
    return parts.join(' · ');
  }

  private formatLineModifiersFromJson(m: OrderLineModifiers | null | undefined): string {
    if (!m) return '';
    const parts: string[] = [];
    if (m.remove?.length) parts.push(`Remove: ${m.remove.join(', ')}`);
    if (m.add?.length) parts.push(`Add: ${m.add.join(', ')}`);
    if (m.substitute?.length) {
      parts.push(`Sub: ${m.substitute.map((s) => `${s.from}→${s.to}`).join(', ')}`);
    }
    return parts.join(' · ');
  }
}
