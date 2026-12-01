"""
Daily owner digest email (#464).

Per-tenant operational summary: yesterday's sales, optional unpaid tickets and
low-stock alerts, plus a channel mix line. Default off; one send per calendar day.
"""

from __future__ import annotations

import html
import logging
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from . import models
from .reports_routes import REVENUE_STATUSES, _build_report_payload, _revenue_date

logger = logging.getLogger(__name__)

DEFAULT_TZ = "Europe/Madrid"
DEFAULT_SEND_TIME = "07:00"
TAKE_AWAY_TABLE_NAMES = ("take away", "home ordering", "takeaway", "take-away")
_SEND_TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass
class DigestPayload:
    report_day: date
    total_revenue_cents: int
    total_orders: int
    dine_in_orders: int
    takeaway_orders: int
    delivery_orders: int
    unpaid_count: int
    unpaid_deferred_card_count: int
    low_stock: list[tuple[str, int, int]]  # name, qty, alert_level


def normalize_send_time(raw: str | None) -> str:
    """Return HH:MM (24h) or default 07:00."""
    if not raw or not isinstance(raw, str):
        return DEFAULT_SEND_TIME
    s = raw.strip()
    m = _SEND_TIME_RE.match(s)
    if not m:
        return DEFAULT_SEND_TIME
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def tenant_zone(tenant: models.Tenant) -> ZoneInfo:
    name = (tenant.timezone or "").strip() or DEFAULT_TZ
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo(DEFAULT_TZ)


def tenant_local_now(tenant: models.Tenant, now_utc: datetime | None = None) -> datetime:
    from datetime import timezone as tz

    utc = now_utc or datetime.now(tz.utc)
    if utc.tzinfo is None:
        utc = utc.replace(tzinfo=tz.utc)
    return utc.astimezone(tenant_zone(tenant))


def is_past_send_time(tenant: models.Tenant, now_utc: datetime | None = None) -> bool:
    local = tenant_local_now(tenant, now_utc)
    hhmm = normalize_send_time(getattr(tenant, "daily_owner_digest_send_time", None))
    hour, minute = map(int, hhmm.split(":"))
    return (local.hour, local.minute) >= (hour, minute)


def parse_extra_emails(raw: str | None) -> list[str]:
    if not raw or not isinstance(raw, str):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for part in raw.replace(";", ",").split(","):
        addr = part.strip().lower()
        if not addr or addr in seen:
            continue
        if not _EMAIL_RE.match(addr):
            continue
        if addr.endswith("@example.com"):
            continue
        seen.add(addr)
        out.append(addr)
    return out


def recipient_emails(session: Session, tenant: models.Tenant) -> list[str]:
    """Owner/admin with verified email + optional extra Settings addresses."""
    users = session.exec(
        select(models.User).where(
            models.User.tenant_id == tenant.id,
            models.User.role.in_([models.UserRole.owner, models.UserRole.admin]),
            models.User.email_verified == True,  # noqa: E712
        )
    ).all()
    seen: set[str] = set()
    out: list[str] = []
    for u in users:
        addr = (u.email or "").strip().lower()
        if not addr or addr in seen:
            continue
        if addr.endswith("@example.com"):
            continue
        seen.add(addr)
        out.append(addr)
    for addr in parse_extra_emails(getattr(tenant, "daily_owner_digest_extra_emails", None)):
        if addr not in seen:
            seen.add(addr)
            out.append(addr)
    return out


def _is_take_away_table(table: models.Table | None) -> bool:
    if table is None:
        return False
    return (table.name or "").strip().lower() in TAKE_AWAY_TABLE_NAMES


def _channel_bucket(order: models.Order, table: models.Table | None) -> str:
    ch = order.order_channel
    if ch in (models.OrderChannel.satisfecho_delivery, models.OrderChannel.marketplace):
        return "delivery"
    if ch == models.OrderChannel.table or ch is None:
        if _is_take_away_table(table):
            return "takeaway"
        return "dine_in"
    # Unknown channel: treat as dine-in for mix line
    return "dine_in"


def _format_money_cents(cents: int) -> str:
    return f"{cents / 100.0:,.2f}"


def build_digest_payload(
    session: Session,
    tenant: models.Tenant,
    *,
    report_day: date | None = None,
) -> DigestPayload:
    local_today = tenant_local_now(tenant).date()
    day = report_day or (local_today - timedelta(days=1))
    report = _build_report_payload(tenant.id, session, day, day)
    summary = report.get("summary") or {}
    total_revenue = int(summary.get("total_revenue_cents") or 0)
    total_orders = int(summary.get("total_orders") or 0)

    dine_in = takeaway = delivery = 0
    orders = session.exec(
        select(models.Order).where(
            models.Order.tenant_id == tenant.id,
            models.Order.deleted_at.is_(None),
            models.Order.status.in_([s.value for s in REVENUE_STATUSES]),
        )
    ).all()
    for order in orders:
        rev = _revenue_date(order)
        if not rev:
            continue
        # Match reports: calendar date of paid_at/created_at (naive .date())
        if rev.date() != day:
            continue
        table = session.get(models.Table, order.table_id) if order.table_id else None
        bucket = _channel_bucket(order, table)
        if bucket == "delivery":
            delivery += 1
        elif bucket == "takeaway":
            takeaway += 1
        else:
            dine_in += 1

    unpaid_count = 0
    unpaid_deferred = 0
    if getattr(tenant, "daily_owner_digest_include_unpaid", True):
        unpaid = session.exec(
            select(models.Order).where(
                models.Order.tenant_id == tenant.id,
                models.Order.deleted_at.is_(None),
                models.Order.paid_at.is_(None),
                models.Order.status != models.OrderStatus.cancelled,
            )
        ).all()
        unpaid_count = len(unpaid)
        unpaid_deferred = sum(
            1
            for o in unpaid
            if o.notes and "[offline-card-intent]" in (o.notes or "")
        )

    low_stock: list[tuple[str, int, int]] = []
    if getattr(tenant, "daily_owner_digest_include_low_stock", True):
        products = session.exec(
            select(models.Product).where(
                models.Product.tenant_id == tenant.id,
                models.Product.stock_alert_enabled == True,  # noqa: E712
            )
        ).all()
        for p in products:
            qty = int(p.stock_qty or 0)
            level = int(p.stock_alert_level or 0)
            if qty <= level:
                low_stock.append((p.name or f"#{p.id}", qty, level))
        low_stock.sort(key=lambda x: (x[1], x[0].lower()))

    return DigestPayload(
        report_day=day,
        total_revenue_cents=total_revenue,
        total_orders=total_orders,
        dine_in_orders=dine_in,
        takeaway_orders=takeaway,
        delivery_orders=delivery,
        unpaid_count=unpaid_count,
        unpaid_deferred_card_count=unpaid_deferred,
        low_stock=low_stock,
    )


def render_digest_email(
    tenant: models.Tenant,
    payload: DigestPayload,
    *,
    include_unpaid: bool,
    include_low_stock: bool,
) -> tuple[str, str, str]:
    """Return (subject, html, text)."""
    name = (tenant.name or "Restaurant").strip() or "Restaurant"
    day_s = payload.report_day.isoformat()
    subject = f"{name}: daily digest {day_s}"
    revenue = _format_money_cents(payload.total_revenue_cents)
    channel_line = (
        f"Channels: dine-in {payload.dine_in_orders}, "
        f"take-away {payload.takeaway_orders}, "
        f"delivery {payload.delivery_orders}"
    )

    text_parts = [
        f"Daily digest for {name}",
        f"Day: {day_s}",
        "",
        f"Paid sales: {revenue} ({payload.total_orders} orders)",
        channel_line,
    ]
    html_parts = [
        f"<h2>Daily digest for {html.escape(name)}</h2>",
        f"<p><strong>Day:</strong> {html.escape(day_s)}</p>",
        f"<p><strong>Paid sales:</strong> {html.escape(revenue)} "
        f"({payload.total_orders} orders)</p>",
        f"<p>{html.escape(channel_line)}</p>",
    ]

    if include_unpaid:
        unpaid_line = (
            f"Open unpaid tickets: {payload.unpaid_count}"
            f" (deferred card: {payload.unpaid_deferred_card_count})"
        )
        text_parts.append(unpaid_line)
        html_parts.append(f"<p>{html.escape(unpaid_line)}</p>")

    if include_low_stock:
        if payload.low_stock:
            text_parts.append("Low stock:")
            html_parts.append("<p><strong>Low stock:</strong></p><ul>")
            for pname, qty, level in payload.low_stock[:25]:
                line = f"- {pname}: {qty} (alert ≤ {level})"
                text_parts.append(line)
                html_parts.append(
                    f"<li>{html.escape(pname)}: {qty} (alert ≤ {level})</li>"
                )
            if len(payload.low_stock) > 25:
                more = f"… and {len(payload.low_stock) - 25} more"
                text_parts.append(more)
                html_parts.append(f"<li>{html.escape(more)}</li>")
            html_parts.append("</ul>")
        else:
            text_parts.append("Low stock: none")
            html_parts.append("<p><strong>Low stock:</strong> none</p>")

    text_parts.append("")
    text_parts.append("Open Satisfecho Reports for details.")
    html_parts.append("<p><em>Open Satisfecho Reports for details.</em></p>")

    return subject, "\n".join(html_parts), "\n".join(text_parts)


def should_send_today(tenant: models.Tenant, now_utc: datetime | None = None) -> bool:
    if not getattr(tenant, "daily_owner_digest_enabled", False):
        return False
    if getattr(tenant, "soft_deleted_at", None) is not None:
        return False
    if not is_past_send_time(tenant, now_utc):
        return False
    local_today = tenant_local_now(tenant, now_utc).date()
    last = getattr(tenant, "daily_owner_digest_last_sent_on", None)
    if last is not None and last == local_today:
        return False
    return True
