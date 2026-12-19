"""Build and send guest invoice / Factura HTML email (#549).

Server-side HTML mirrors the staff browser print layout closely enough for mailbox
delivery. No PDF attachment in v1 (email_service is HTML/plain only).
"""

from __future__ import annotations

import html
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlmodel import Session, select

from . import email_service as email_svc
from . import models
from .fiscal_invoice_service import fiscal_invoice_public_dict, get_fiscal_alta
from .order_payment_service import (
    order_due_cents,
    order_floor_surcharge_cents,
    order_floor_surcharge_percent_for_display,
    order_subtotal_cents,
)
from .print_service import (
    merge_identical_guest_lines,
    precuenta_disclaimer_enabled,
    precuenta_disclaimer_text,
    receipt_merge_identical_enabled,
)

logger = logging.getLogger(__name__)


def _fmt_money(cents: int) -> str:
    return f"{(cents or 0) / 100:.2f}"


def _item_modifier_line(item: models.OrderItem) -> str:
    summary = (getattr(item, "customization_summary", None) or "").strip()
    if summary:
        return summary
    return (getattr(item, "line_modifiers_summary", None) or "").strip()


def build_order_invoice_html(
    *,
    tenant: models.Tenant,
    order: models.Order,
    items: list[models.OrderItem],
    billing_customer: models.BillingCustomer | None = None,
    fiscal: dict[str, Any] | None = None,
    table_name: str | None = None,
    subtotal_cents: int = 0,
    surcharge_cents: int = 0,
    surcharge_percent: int = 0,
    total_cents: int = 0,
) -> tuple[str, str, str]:
    """Return (subject, html_content, text_content) for the invoice email."""
    business = (tenant.name or "Satisfecho").strip() or "Satisfecho"
    currency = (getattr(tenant, "currency_code", None) or "EUR").strip() or "EUR"
    order_id = order.id or 0
    subject = f"{business}: Invoice / Factura #{order_id}"

    address = html.escape((tenant.address or "").strip())
    tax_bits: list[str] = []
    if getattr(tenant, "tax_id", None):
        tax_bits.append(f"Tax ID: {html.escape(str(tenant.tax_id))}")
    if getattr(tenant, "cif", None):
        tax_bits.append(f"CIF: {html.escape(str(tenant.cif))}")
    tax_block = (
        f'<p style="font-size:11px;color:#555;">{" &nbsp;|&nbsp; ".join(tax_bits)}</p>'
        if tax_bits
        else ""
    )
    address_block = f"<p>{address}</p>" if address else ""

    created = order.created_at
    if created is not None:
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        date_str = created.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    else:
        date_str = ""

    live_items = [i for i in items if not getattr(i, "removed_by_customer", False)]
    rows_html: list[str] = []
    tax_by_rate: dict[float, int] = {}
    display_lines: list[dict[str, Any]] = []
    for i in live_items:
        qty = int(i.quantity or 1)
        unit = int(i.price_cents or 0)
        tax_cents = int(getattr(i, "tax_amount_cents", None) or 0)
        rate = float(getattr(i, "tax_rate_percent", None) or 0)
        if rate > 0 and tax_cents > 0:
            tax_by_rate[rate] = tax_by_rate.get(rate, 0) + tax_cents
        display_lines.append(
            {
                "product_id": getattr(i, "product_id", None),
                "name": i.product_name or "",
                "quantity": qty,
                "price_cents": unit,
                "notes": _item_modifier_line(i) or None,
                "tax_amount_cents": tax_cents,
            }
        )
    if receipt_merge_identical_enabled(tenant):
        display_lines = merge_identical_guest_lines(display_lines)
    for row in display_lines:
        qty = int(row.get("quantity") or 1)
        unit = int(row.get("price_cents") or 0)
        line = unit * qty
        tax_cents = int(row.get("tax_amount_cents") or 0)
        cust = (row.get("notes") or "").strip()
        name = html.escape(str(row.get("name") or ""))
        if cust:
            name = (
                f'{name}<br/><span style="font-size:11px;color:#555;">'
                f"{html.escape(cust)}</span>"
            )
        tax_cell = _fmt_money(tax_cents) if tax_cents > 0 else "—"
        rows_html.append(
            "<tr>"
            f"<td>{name}</td>"
            f'<td style="text-align:center">{qty}</td>'
            f'<td style="text-align:right">{_fmt_money(unit)}</td>'
            f'<td style="text-align:right">{tax_cell}</td>'
            f'<td style="text-align:right">{_fmt_money(line)}</td>'
            "</tr>"
        )

    tip_amt = int(order.tip_amount_cents or 0)
    tip_pct = order.tip_percent_applied
    tip_tax_rate = min(100, max(0, int(getattr(tenant, "tip_tax_rate_percent", None) or 0)))
    tip_tax_part = 0
    if tip_amt > 0 and tip_tax_rate > 0:
        den = 100 + tip_tax_rate
        tip_tax_part = (tip_amt * tip_tax_rate + den // 2) // den
        tax_by_rate[float(tip_tax_rate)] = tax_by_rate.get(float(tip_tax_rate), 0) + tip_tax_part

    surcharge_tax_part = 0
    if surcharge_cents > 0:
        surcharge_tax_part = (surcharge_cents * 21 + 121 // 2) // 121
        if surcharge_tax_part > 0:
            tax_by_rate[21.0] = tax_by_rate.get(21.0, 0) + surcharge_tax_part

    tip_label = f"Tip ({tip_pct}%)" if tip_pct else "Tip"
    surcharge_label = (
        f"Floor surcharge ({surcharge_percent}%)" if surcharge_percent else "Floor surcharge"
    )

    extra_rows = ""
    if tip_amt > 0 or surcharge_cents > 0:
        extra_rows += (
            f'<tr><td colspan="4" style="text-align:right;font-size:12px;color:#555;">'
            f"Subtotal</td>"
            f'<td style="text-align:right">{_fmt_money(subtotal_cents)}</td></tr>'
        )
        if surcharge_cents > 0:
            extra_rows += (
                f"<tr><td colspan=\"3\">{html.escape(surcharge_label)}</td>"
                f'<td style="text-align:right">{_fmt_money(surcharge_tax_part)}</td>'
                f'<td style="text-align:right">{_fmt_money(surcharge_cents)}</td></tr>'
            )
        if tip_amt > 0:
            tip_tax_cell = "—" if tip_tax_part <= 0 else _fmt_money(tip_tax_part)
            extra_rows += (
                f"<tr><td colspan=\"3\">{html.escape(tip_label)}</td>"
                f'<td style="text-align:right">{tip_tax_cell}</td>'
                f'<td style="text-align:right">{_fmt_money(tip_amt)}</td></tr>'
            )

    tax_summary = "".join(
        f'<tr><td colspan="4" style="text-align:right;font-size:12px;color:#555;">'
        f'IVA {rate:g}%</td><td style="text-align:right">{_fmt_money(cents)}</td></tr>'
        for rate, cents in sorted(tax_by_rate.items(), key=lambda x: x[0])
    )

    bill_to = ""
    if billing_customer is not None:
        lines = [
            billing_customer.company_name or billing_customer.name,
            billing_customer.tax_id,
            billing_customer.address,
            billing_customer.email,
        ]
        bill_lines = "".join(
            f"<div>{html.escape(str(x))}</div>" for x in lines if x and str(x).strip()
        )
        if bill_lines:
            bill_to = (
                '<div style="margin:16px 0;padding:12px;border:1px solid #e5e7eb;border-radius:8px;">'
                '<div style="font-size:11px;text-transform:uppercase;color:#64748b;margin-bottom:6px;">'
                "Bill to</div>"
                f"{bill_lines}</div>"
            )

    fiscal_block = ""
    if fiscal:
        full_number = html.escape(str(fiscal.get("full_number") or ""))
        vtext = html.escape(str(fiscal.get("verification_text") or ""))
        qr = (fiscal.get("verification_qr_content") or "").strip()
        qr_link = (
            f'<p style="margin:8px 0 0;font-size:12px;word-break:break-all;">'
            f'<a href="{html.escape(qr)}">{html.escape(qr)}</a></p>'
            if qr
            else ""
        )
        fiscal_block = (
            '<div style="margin-top:20px;padding:14px;border:1px solid #cbd5e1;'
            'border-radius:8px;background:#f8fafc;">'
            '<p style="margin:0 0 10px;font-weight:700;font-size:12px;text-transform:uppercase;'
            'letter-spacing:0.04em;color:#334155;">Fiscal invoice</p>'
            f'<p style="margin:0 0 12px;font-size:14px;">Invoice number: {full_number}</p>'
            f"{qr_link}"
            f'<p style="margin:8px 0 0;font-size:10px;color:#475569;line-height:1.45;'
            f'white-space:pre-wrap;">{vtext}</p></div>'
        )

    disclaimer = ""
    if fiscal is None and precuenta_disclaimer_enabled(tenant):
        d = html.escape(precuenta_disclaimer_text(tenant))
        disclaimer = (
            '<div style="margin-top:16px;padding:12px;border:1px dashed #64748b;'
            'border-radius:6px;text-align:center;">'
            f'<p style="margin:0;font-weight:700;font-size:12px;text-transform:uppercase;'
            f'letter-spacing:0.03em;color:#334155;">{d}</p></div>'
        )

    table_line = html.escape(table_name or "")
    total_display = _fmt_money(total_cents)

    html_content = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{html.escape(subject)}</title></head>
<body style="font-family:system-ui,-apple-system,sans-serif;color:#111;max-width:640px;margin:0 auto;padding:24px;">
  <h1 style="margin:0 0 4px;font-size:22px;color:#c45d35;">{html.escape(business)}</h1>
  {address_block}
  {tax_block}
  <p style="margin:16px 0 4px;font-size:14px;color:#555;">Order #{order_id}
  {" · " + table_line if table_line else ""}
  {" · " + html.escape(date_str) if date_str else ""}</p>
  {bill_to}
  <table style="width:100%;border-collapse:collapse;margin-top:12px;font-size:14px;">
    <thead>
      <tr style="border-bottom:2px solid #e5e7eb;text-align:left;">
        <th style="padding:8px 4px;">Item</th>
        <th style="padding:8px 4px;text-align:center;">Qty</th>
        <th style="padding:8px 4px;text-align:right;">Price</th>
        <th style="padding:8px 4px;text-align:right;">Tax</th>
        <th style="padding:8px 4px;text-align:right;">Total</th>
      </tr>
    </thead>
    <tbody>
      {"".join(rows_html)}
      {extra_rows}
      {tax_summary}
      <tr style="border-top:2px solid #111;font-weight:700;">
        <td colspan="4" style="padding:10px 4px;text-align:right;">Total ({html.escape(currency)})</td>
        <td style="padding:10px 4px;text-align:right;">{total_display}</td>
      </tr>
    </tbody>
  </table>
  {fiscal_block}
  {disclaimer}
  <p style="margin-top:24px;font-size:12px;color:#94a3b8;">Sent by {html.escape(business)} via Satisfecho POS.</p>
</body></html>"""

    text_lines: list[str] = [
        f"{business} - Invoice / Factura #{order_id}",
    ]
    if date_str:
        text_lines.append(date_str)
    if table_name:
        text_lines.append(f"Table: {table_name}")
    text_lines.append("")
    if billing_customer is not None:
        text_lines.append("Bill to:")
        for x in (
            billing_customer.company_name or billing_customer.name,
            billing_customer.tax_id,
            billing_customer.address,
            billing_customer.email,
        ):
            if x and str(x).strip():
                text_lines.append(f"  {x}")
        text_lines.append("")
    text_display = display_lines
    for row in text_display:
        qty = int(row.get("quantity") or 1)
        unit = int(row.get("price_cents") or 0)
        text_lines.append(
            f"{qty} x {row.get('name') or ''} = {_fmt_money(unit * qty)}"
        )
    if surcharge_cents > 0:
        text_lines.append(f"{surcharge_label}: {_fmt_money(surcharge_cents)}")
    if tip_amt > 0:
        text_lines.append(f"{tip_label}: {_fmt_money(tip_amt)}")
    text_lines.append(f"Total ({currency}): {total_display}")
    if fiscal:
        text_lines.append(f"Fiscal invoice: {fiscal.get('full_number') or ''}")
        if fiscal.get("verification_qr_content"):
            text_lines.append(str(fiscal["verification_qr_content"]))
    if fiscal is None and precuenta_disclaimer_enabled(tenant):
        text_lines.append(precuenta_disclaimer_text(tenant))
    text_content = "\n".join(text_lines)

    return subject, html_content, text_content


def build_order_invoice_email_payload(
    session: Session,
    tenant: models.Tenant,
    order: models.Order,
    *,
    billing_customer: models.BillingCustomer | None = None,
    include_fiscal: bool = True,
) -> tuple[str, str, str]:
    """Load items / optional fiscal alta and build email bodies."""
    items = list(
        session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == order.id)
        ).all()
    )
    table_name: str | None = None
    if order.table_id:
        table = session.get(models.Table, order.table_id)
        if table is not None:
            table_name = table.name

    subtotal = order_subtotal_cents(session, order)
    surcharge = order_floor_surcharge_cents(session, order)
    surcharge_pct = order_floor_surcharge_percent_for_display(session, order)
    total = order_due_cents(session, order)

    fiscal_dict: dict[str, Any] | None = None
    if include_fiscal and order.id is not None:
        fi = get_fiscal_alta(session, tenant.id, order.id)
        if fi is not None and (getattr(fi, "status", None) or "") != "cancelled":
            fiscal_dict = fiscal_invoice_public_dict(fi)

    return build_order_invoice_html(
        tenant=tenant,
        order=order,
        items=items,
        billing_customer=billing_customer,
        fiscal=fiscal_dict,
        table_name=table_name,
        subtotal_cents=subtotal,
        surcharge_cents=surcharge,
        surcharge_percent=surcharge_pct,
        total_cents=total,
    )


async def send_order_invoice_email(
    *,
    to_email: str,
    subject: str,
    html_content: str,
    text_content: str,
    tenant: models.Tenant | None = None,
    smtp_cfg: dict[str, Any] | None = None,
) -> bool:
    """Send via tenant/global SMTP stack. Returns True on success.

    Prefer ``smtp_cfg`` (plain dict snapshot) when the caller already closed or
    committed the DB session: after ``commit`` + ``expire_on_commit``, a detached
    Tenant raises DetachedInstanceError if SMTP attrs are read lazily (#549).
    """
    return await email_svc.send_email(
        to_email,
        subject,
        html_content,
        text_content=text_content,
        tenant=tenant,
        smtp_cfg=smtp_cfg,
    )


def mark_invoice_email_sent(order: models.Order, when: Optional[datetime] = None) -> datetime:
    """Stamp last successful send (allows honest resend hint)."""
    stamp = when or datetime.now(timezone.utc)
    order.invoice_email_sent_at = stamp
    return stamp
