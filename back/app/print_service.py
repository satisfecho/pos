"""Hardware print jobs + LAN agent auth (#317)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, select

from . import models
from .print_agent_version import agent_version_info

# Agent considered online if heartbeat within this window.
AGENT_ONLINE_SECONDS = 60
JOB_TYPES = frozenset({"kitchen", "receipt"})
PRINTER_ROLES = frozenset({"kitchen", "bar", "receipt"})
JOB_STATUSES = frozenset({"pending", "claimed", "done", "failed", "cancelled"})
# ESC/POS monospace columns for common roll widths.
PAPER_MM_COLUMNS = {58: 32, 80: 48}
# Soft cap so a stolen staff session cannot flood LAN printers forever.
MAX_PENDING_JOBS_PER_TENANT = 40

# Non-fiscal pre-cuenta / guest-bill disclaimer (#475). Spanish uses the legal phrasing.
_PRECUENTA_DISCLAIMER_BY_LANG: dict[str, str] = {
    "es": "Documento no válido como factura",
    "ca": "Document no vàlid com a factura",
    "en": "This document is not a valid invoice",
    "de": "Dieses Dokument ist keine gültige Rechnung",
    "fr": "Ce document n'est pas une facture valide",
    "bg": "Този документ не е валидна фактура",
    "ar": "هذا المستند ليس فاتورة صالحة",
    "hi": "यह दस्तावेज़ वैध चालान नहीं है",
    "ur": "یہ دستاویز درست انوائس نہیں ہے",
    "zh-cn": "本文件不是有效发票",
    "zh": "本文件不是有效发票",
}


def normalize_precuenta_disclaimer_mode(raw: str | None) -> str:
    mode = (raw or "auto").strip().lower()
    return mode if mode in ("auto", "on", "off") else "auto"


def precuenta_disclaimer_enabled(tenant: models.Tenant | None) -> bool:
    """Whether non-fiscal guest-bill / receipt prints should show the disclaimer."""
    if tenant is None:
        return False
    mode = normalize_precuenta_disclaimer_mode(
        getattr(tenant, "precuenta_print_disclaimer_mode", None)
    )
    if mode == "on":
        return True
    if mode == "off":
        return False
    cc = (getattr(tenant, "country_code", None) or "").strip().upper()
    if not cc:
        cc = (getattr(tenant, "fiscal_country", None) or "").strip().upper()
    return cc == "ES"


def receipt_merge_identical_enabled(tenant: models.Tenant | None) -> bool:
    """Guest bills/receipts merge identical lines unless the tenant turned it off."""
    if tenant is None:
        return True
    val = getattr(tenant, "receipt_merge_identical_items", True)
    if val is None:
        return True
    return bool(val)


KITCHEN_TICKET_LAYOUTS = frozenset({"classic", "compact"})
_TAKE_AWAY_TABLE_NAMES = frozenset({"take away", "home ordering", "takeaway", "take-away"})


def normalize_kitchen_ticket_layout(raw: str | None) -> str:
    layout = (raw or "classic").strip().lower()
    return layout if layout in KITCHEN_TICKET_LAYOUTS else "classic"


def kitchen_ticket_layout_is_compact(tenant: models.Tenant | None) -> bool:
    if tenant is None:
        return False
    return normalize_kitchen_ticket_layout(getattr(tenant, "kitchen_ticket_layout", None)) == "compact"


def kitchen_station_label(printer_role: str | None, *, test: bool = False) -> str:
    role = (printer_role or "kitchen").strip().lower()
    if role == "bar":
        return "BAR TEST" if test else "BAR"
    return "KITCHEN TEST" if test else "KITCHEN"


def short_kitchen_order_number(order_id: int | None) -> str:
    if order_id is None:
        return "#TEST"
    return f"#{int(order_id)}"


def compact_kitchen_time(printed_at: str | None) -> str:
    """HH:MM from a Printed stamp, else the stamp itself."""
    raw = (printed_at or "").strip()
    if len(raw) >= 16 and raw[10] == " " and raw[13] == ":":
        return raw[11:16]
    if len(raw) >= 5 and raw[2] == ":":
        return raw[:5]
    return raw or "-"


def kitchen_place_label(
    session: Session,
    order: models.Order,
    table_name: str | None,
) -> str:
    """Dine-in table name, or Takeaway / Delivery for off-table orders."""
    ch = getattr(order, "order_channel", None)
    ch_val = ch.value if isinstance(ch, models.OrderChannel) else (ch or "")
    if ch_val in (
        models.OrderChannel.satisfecho_delivery.value,
        models.OrderChannel.marketplace.value,
    ):
        return "Delivery"
    table = None
    if order.table_id is not None:
        table = session.get(models.Table, order.table_id)
    name = ((table.name if table else None) or table_name or "").strip()
    if name.lower() in _TAKE_AWAY_TABLE_NAMES or not name:
        return "Takeaway"
    return name


def _clip_thermal(text: str, width: int) -> str:
    raw = (text or "").replace("\n", " ").strip()
    if width <= 0:
        return raw
    return raw[:width]


def build_compact_kitchen_plain_lines(
    *,
    station: str,
    printed_at: str | None,
    place: str,
    short_order: str,
    lines: list[dict[str, Any]],
    width: int,
) -> list[str]:
    """Short kitchen/bar slip: station, time, table or order type, items, short order number."""
    time_s = compact_kitchen_time(printed_at)
    place_s = (place or "-").strip() or "-"
    short_s = (short_order or "").strip() or "#-"
    meta = f"{time_s}  {place_s}  {short_s}"
    out = [
        _clip_thermal(station or "KITCHEN", width),
        _clip_thermal(meta, width),
    ]
    for line in lines:
        qty = int(line.get("quantity") or 1)
        name = str(line.get("name") or "Item")
        out.append(_clip_thermal(f"{qty}x {name}", width))
        notes = str(line.get("notes") or "").strip()
        if notes:
            out.append(_clip_thermal(f"  {notes}", width))
    out.append(_clip_thermal(short_s, width))
    out.append("")
    return out


def receipt_item_notes(item: models.OrderItem) -> str | None:
    """Printed notes for a receipt/guest-bill line (customization + modifiers)."""
    note_bits: list[str] = []
    if getattr(item, "customization_summary", None):
        note_bits.append(str(item.customization_summary))
    if getattr(item, "line_modifiers_summary", None):
        note_bits.append(str(item.line_modifiers_summary))
    return " · ".join(note_bits) if note_bits else None


def kitchen_item_notes(item: models.OrderItem) -> str | None:
    """Printed notes for a kitchen/bar line (customization, modifiers, item comment)."""
    note_bits: list[str] = []
    base = receipt_item_notes(item)
    if base:
        note_bits.append(base)
    comment = (getattr(item, "notes", None) or "").strip()
    if comment:
        note_bits.append(comment)
    return " · ".join(note_bits) if note_bits else None


def merge_identical_guest_lines(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge guest-print lines with the same product, unit price, and notes.

    Quantity (and tax_amount_cents when present) are summed. First-seen order is kept.
    Does not change stored order items or payable totals.
    """
    merged: list[dict[str, Any]] = []
    index: dict[tuple[Any, ...], int] = {}
    for raw in lines:
        line = dict(raw)
        product_id = line.get("product_id")
        name = str(line.get("name") or line.get("product_name") or "").strip()
        price = int(line.get("price_cents") or 0)
        notes = str(line.get("notes") or "").strip()
        key = (product_id if product_id is not None else name, price, notes)
        qty = int(line.get("quantity") or 1)
        tax = int(line.get("tax_amount_cents") or 0)
        if key in index:
            dest = merged[index[key]]
            dest["quantity"] = int(dest.get("quantity") or 0) + qty
            if "tax_amount_cents" in dest or "tax_amount_cents" in line or tax:
                dest["tax_amount_cents"] = int(dest.get("tax_amount_cents") or 0) + tax
        else:
            line["quantity"] = qty
            line["price_cents"] = price
            line["notes"] = notes or None
            if "tax_amount_cents" in line or tax:
                line["tax_amount_cents"] = tax
            index[key] = len(merged)
            merged.append(line)
    return merged


def precuenta_disclaimer_text(tenant: models.Tenant | None) -> str:
    """Plain-text disclaimer for ESC/POS receipts; ES venues default to the Spanish legal phrase."""
    lang = (getattr(tenant, "default_language", None) or "").strip().lower().replace("_", "-")
    if not lang:
        cc = (getattr(tenant, "country_code", None) or getattr(tenant, "fiscal_country", None) or "")
        lang = "es" if str(cc).strip().upper() == "ES" else "en"
    if lang in _PRECUENTA_DISCLAIMER_BY_LANG:
        return _PRECUENTA_DISCLAIMER_BY_LANG[lang]
    primary = lang.split("-", 1)[0]
    return _PRECUENTA_DISCLAIMER_BY_LANG.get(primary, _PRECUENTA_DISCLAIMER_BY_LANG["en"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def hash_agent_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_agent_token() -> str:
    return secrets.token_urlsafe(32)


def normalize_thermal_paper_mm(raw: int | str | None) -> int:
    try:
        mm = int(raw) if raw is not None else 58
    except (TypeError, ValueError):
        return 58
    return 80 if mm == 80 else 58


def thermal_paper_columns(mm: int | str | None) -> int:
    return PAPER_MM_COLUMNS[normalize_thermal_paper_mm(mm)]


def normalize_thermal_print_protocol(raw: str | None) -> str:
    proto = (raw or "escpos").strip().lower()
    return proto if proto in ("escpos", "plain") else "escpos"


def agent_to_dict(agent: models.PrintAgent, *, include_online: bool = True) -> dict[str, Any]:
    online = False
    if include_online and agent.last_seen_at and agent.revoked_at is None:
        seen = agent.last_seen_at
        if seen.tzinfo is None:
            seen = seen.replace(tzinfo=timezone.utc)
        online = (_now() - seen) <= timedelta(seconds=AGENT_ONLINE_SECONDS)
    report = getattr(agent, "last_report", None)
    if report is not None and not isinstance(report, dict):
        report = None
    reported_ver = None
    if isinstance(report, dict):
        raw_ver = report.get("agent_version")
        if isinstance(raw_ver, str) and raw_ver.strip():
            reported_ver = raw_ver.strip()
    ver = agent_version_info(reported_ver)
    return {
        "id": agent.id,
        "tenant_id": agent.tenant_id,
        "device_id": agent.device_id,
        "display_name": agent.display_name,
        "last_seen_at": agent.last_seen_at.isoformat() if agent.last_seen_at else None,
        "revoked_at": agent.revoked_at.isoformat() if agent.revoked_at else None,
        "created_at": agent.created_at.isoformat() if agent.created_at else None,
        "online": online,
        "last_report": report,
        "agent_version": ver["reported_version"],
        "expected_agent_version": ver["expected_version"],
        "update_available": ver["update_available"],
        "update_url": ver["update_url"],
    }


def job_to_dict(job: models.PrintJob) -> dict[str, Any]:
    return {
        "id": job.id,
        "tenant_id": job.tenant_id,
        "job_type": job.job_type,
        "printer_role": job.printer_role,
        "status": job.status,
        "order_id": job.order_id,
        "payload": job.payload or {},
        "created_by_user_id": job.created_by_user_id,
        "claimed_by_agent_id": job.claimed_by_agent_id,
        "claimed_at": job.claimed_at.isoformat() if job.claimed_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


def create_agent(
    session: Session,
    *,
    tenant_id: int,
    device_id: str,
    display_name: str = "Print agent",
) -> tuple[models.PrintAgent, str]:
    device_id = (device_id or "").strip()
    if not device_id:
        raise HTTPException(status_code=400, detail="device_id is required")
    existing = session.exec(
        select(models.PrintAgent).where(
            models.PrintAgent.tenant_id == tenant_id,
            models.PrintAgent.device_id == device_id,
            models.PrintAgent.revoked_at.is_(None),  # type: ignore[attr-defined]
        )
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail="device_id already registered")

    raw = generate_agent_token()
    agent = models.PrintAgent(
        tenant_id=tenant_id,
        device_id=device_id,
        display_name=(display_name or "Print agent").strip()[:120] or "Print agent",
        token_hash=hash_agent_token(raw),
    )
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return agent, raw


def list_agents(session: Session, tenant_id: int) -> list[models.PrintAgent]:
    return list(
        session.exec(
            select(models.PrintAgent)
            .where(models.PrintAgent.tenant_id == tenant_id)
            .order_by(models.PrintAgent.created_at.desc())
        ).all()
    )


def revoke_agent(session: Session, tenant_id: int, agent_id: int) -> models.PrintAgent:
    agent = session.get(models.PrintAgent, agent_id)
    if agent is None or agent.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Print agent not found")
    if agent.revoked_at is None:
        agent.revoked_at = _now()
        session.add(agent)
        session.commit()
        session.refresh(agent)
    return agent


def get_agent_by_token(session: Session, raw_token: str) -> models.PrintAgent:
    token = (raw_token or "").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Missing agent token")
    agent = session.exec(
        select(models.PrintAgent).where(
            models.PrintAgent.token_hash == hash_agent_token(token)
        )
    ).first()
    if agent is None or agent.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Invalid or revoked agent token")
    return agent


def _sanitize_agent_report(raw: dict[str, Any] | None) -> dict[str, Any] | None:
    """Keep a small, safe heartbeat report for Settings UI (no secrets)."""
    if not raw or not isinstance(raw, dict):
        return None
    printers_out: list[dict[str, Any]] = []
    printers = raw.get("printers")
    if isinstance(printers, list):
        for row in printers[:8]:
            if not isinstance(row, dict):
                continue
            role = str(row.get("role") or "")[:32]
            host = str(row.get("host") or "")[:120]
            try:
                port = int(row.get("port") or 9100)
            except (TypeError, ValueError):
                port = 9100
            model = str(row.get("model") or "")[:120]
            source = str(row.get("source") or "")[:80]
            printers_out.append(
                {
                    "role": role,
                    "host": host,
                    "port": max(1, min(port, 65535)),
                    "model": model,
                    "source": source,
                }
            )
    out: dict[str, Any] = {
        "reported_at": _now().isoformat(),
        "dry_run": bool(raw.get("dry_run")),
        "printers": printers_out,
    }
    ver = raw.get("agent_version")
    if isinstance(ver, str) and ver.strip():
        out["agent_version"] = ver.strip()[:32]
    sha = raw.get("script_sha256")
    if isinstance(sha, str) and sha.strip():
        out["script_sha256"] = sha.strip()[:64]
    return out


def touch_agent(
    session: Session,
    agent: models.PrintAgent,
    *,
    report: dict[str, Any] | None = None,
) -> models.PrintAgent:
    agent.last_seen_at = _now()
    cleaned = _sanitize_agent_report(report)
    if cleaned is not None:
        agent.last_report = cleaned
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return agent


def tenant_bridge_status(session: Session, tenant_id: int) -> dict[str, Any]:
    agents = [a for a in list_agents(session, tenant_id) if a.revoked_at is None]
    online_agents = []
    update_available = False
    reported_versions: list[str] = []
    for a in agents:
        d = agent_to_dict(a)
        if d["online"]:
            online_agents.append(d)
            if d.get("update_available"):
                update_available = True
            if d.get("agent_version"):
                reported_versions.append(str(d["agent_version"]))
    latest = None
    for a in agents:
        if a.last_seen_at and (latest is None or a.last_seen_at > latest):
            latest = a.last_seen_at
    ver = agent_version_info(reported_versions[0] if reported_versions else None)
    # Any online outdated agent triggers the Settings banner.
    if update_available:
        ver = {**ver, "update_available": True}
    return {
        "agent_online": len(online_agents) > 0,
        "online_count": len(online_agents),
        "agent_count": len(agents),
        "last_seen_at": latest.isoformat() if latest else None,
        "online_window_seconds": AGENT_ONLINE_SECONDS,
        "expected_agent_version": ver["expected_version"],
        "reported_agent_version": ver["reported_version"],
        "update_available": bool(ver["update_available"]),
        "update_url": ver["update_url"],
        "docs_url": ver["docs_url"],
        "kitchen_ticket_layout": tenant_kitchen_ticket_layout(session, tenant_id),
    }


def tenant_kitchen_ticket_layout(session: Session, tenant_id: int) -> str:
    tenant = session.get(models.Tenant, tenant_id)
    return normalize_kitchen_ticket_layout(
        getattr(tenant, "kitchen_ticket_layout", None) if tenant else None
    )


def _default_role(job_type: str) -> str:
    return "kitchen" if job_type == "kitchen" else "receipt"


# Default when tenant paper size is unset (58 mm).
RECEIPT_WIDTH = 32


def _fmt_money(cents: int) -> str:
    return f"{(cents or 0) / 100:.2f}"


def _pad_columns(left: str, right: str, width: int = RECEIPT_WIDTH) -> str:
    """Left + right-aligned price on one thermal line."""
    left = (left or "").replace("\n", " ").strip()
    right = (right or "").strip()
    if len(left) + len(right) + 1 > width:
        left = left[: max(0, width - len(right) - 1)]
    space = width - len(left) - len(right)
    if space < 1:
        return (left + " " + right)[:width]
    return left + (" " * space) + right


def _order_table_name(session: Session, order: models.Order) -> str | None:
    if order.table_id is None:
        if getattr(order, "order_channel", None) == models.OrderChannel.satisfecho_delivery:
            return "Satisfecho Delivery"
        return None
    table = session.get(models.Table, order.table_id)
    return table.name if table else None


def _order_total_cents(
    session: Session, items: list[models.OrderItem], order: models.Order
) -> int:
    """Payable total for receipts: same path as POS billing (#455)."""
    from app.order_payment_service import order_due_cents

    _ = items  # lines already filtered for kitchen; due uses active DB lines
    return order_due_cents(session, order, include_tip=True)


def _build_order_payload(
    session: Session,
    order: models.Order,
    job_type: str,
    *,
    printer_role: str | None = None,
) -> dict[str, Any]:
    items = list(
        session.exec(
            select(models.OrderItem).where(models.OrderItem.order_id == order.id)
        ).all()
    )
    items = [i for i in items if not getattr(i, "removed_by_customer", False)]
    # Ready-made products (#454): omit from kitchen tickets; keep on receipts.
    skip_product_ids: set[int] = set()
    if job_type == "kitchen":
        from app.kitchen_stations_util import product_skips_kitchen

        product_ids = [i.product_id for i in items if i.product_id]
        if product_ids:
            for p in session.exec(
                select(models.Product).where(models.Product.id.in_(product_ids))
            ).all():
                if product_skips_kitchen(p) and p.id is not None:
                    skip_product_ids.add(p.id)
    lines = []
    for i in items:
        if job_type == "kitchen" and i.product_id in skip_product_ids:
            continue
        name = i.product_name or f"Item {i.id}"
        qty = i.quantity or 1
        lines.append(
            {
                "name": name,
                "quantity": qty,
                "price_cents": i.price_cents or 0,
                "notes": (
                    kitchen_item_notes(i)
                    if job_type == "kitchen"
                    else receipt_item_notes(i)
                ),
                "station_route": getattr(i, "kitchen_station_route", None),
                "product_id": i.product_id,
            }
        )
    table_name = _order_table_name(session, order)
    # Totals stay on unmerged items; merge is print-only for guest receipts.
    total_cents = _order_total_cents(session, items, order)
    title = "KITCHEN" if job_type == "kitchen" else "RECEIPT"
    tenant = session.get(models.Tenant, order.tenant_id) if order.tenant_id else None
    if job_type == "receipt" and receipt_merge_identical_enabled(tenant):
        lines = merge_identical_guest_lines(lines)
    paper_mm = normalize_thermal_paper_mm(
        getattr(tenant, "thermal_paper_mm", None) if tenant else None
    )
    width = thermal_paper_columns(paper_mm)
    sep = "-" * width
    business_name = (tenant.name or "").strip() if tenant else ""
    business_address = (tenant.address or "").strip() if tenant else ""
    tax_bits: list[str] = []
    if tenant and (tenant.tax_id or "").strip():
        tax_bits.append(f"Tax ID: {tenant.tax_id.strip()}")
    if tenant and (getattr(tenant, "cif", None) or "").strip():
        tax_bits.append(f"CIF: {str(tenant.cif).strip()}")
    printed_at = format_printed_at(tenant)
    compact = job_type == "kitchen" and kitchen_ticket_layout_is_compact(tenant)
    station = kitchen_station_label(printer_role or _default_role(job_type))
    place = kitchen_place_label(session, order, table_name)
    short_order = short_kitchen_order_number(order.id)
    plain_lines: list[str] = []
    if compact:
        title = station
        plain_lines = build_compact_kitchen_plain_lines(
            station=station,
            printed_at=printed_at,
            place=place,
            short_order=short_order,
            lines=lines,
            width=width,
        )
    else:
        if business_name:
            plain_lines.append(business_name)
        if business_address:
            plain_lines.append(business_address)
        if tax_bits:
            plain_lines.append(" | ".join(tax_bits))
        if plain_lines:
            plain_lines.append(sep)
        plain_lines.extend(
            [
                title,
                f"Order #{order.id}",
                f"Table: {table_name or '-'}",
                f"Customer: {order.customer_name or '-'}",
                f"Printed: {printed_at}",
                sep,
            ]
        )
        for line in lines:
            qty = int(line.get("quantity") or 1)
            unit = int(line.get("price_cents") or 0)
            qty_name = f"{qty}x {line['name']}"
            if job_type == "receipt":
                plain_lines.append(_pad_columns(qty_name, _fmt_money(qty * unit), width))
            else:
                plain_lines.append(qty_name)
            if line.get("notes"):
                plain_lines.append(f"  {line['notes']}")
    if job_type == "receipt":
        plain_lines.append(sep)
        plain_lines.append(_pad_columns("TOTAL", _fmt_money(total_cents), width))
        try:
            from app.tse_service import get_sale_tse, receipt_fields_dict

            tse_row = get_sale_tse(session, order.tenant_id, order.id)  # type: ignore[arg-type]
            tse_fields = receipt_fields_dict(tse_row)
            if tse_fields:
                plain_lines.append(sep)
                plain_lines.append("TSE (KassenSichV)")
                plain_lines.append(f"Serial: {tse_fields.get('tse_serial') or '-'}")
                plain_lines.append(f"SigCounter: {tse_fields.get('signature_counter')}")
                plain_lines.append(f"Time: {tse_fields.get('time_start') or '-'}")
                sig = (tse_fields.get("signature_value") or "")[:32]
                if sig:
                    plain_lines.append(f"Sig: {sig}...")
        except Exception:
            tse_fields = None
        # Non-fiscal guest bill / pre-cuenta disclaimer (#475); never on kitchen tickets.
        if precuenta_disclaimer_enabled(tenant):
            plain_lines.append(sep)
            plain_lines.append(precuenta_disclaimer_text(tenant))
    else:
        tse_fields = None
    if not compact:
        plain_lines.append("")
    out: dict[str, Any] = {
        "title": title,
        "order_id": order.id,
        "table_name": place if compact else table_name,
        "customer_name": None if compact else order.customer_name,
        "business_name": None if compact else (business_name or None),
        "business_address": None if compact else (business_address or None),
        "tax_line": None if compact else (" | ".join(tax_bits) if tax_bits else None),
        "total_cents": total_cents,
        "lines": lines,
        "plain_text": "\n".join(plain_lines),
        "paper_mm": paper_mm,
        "paper_columns": width,
        "printed_at": printed_at,
        "kitchen_layout": "compact" if compact else "classic",
        "station_label": station if job_type == "kitchen" else None,
        "place_label": place if job_type == "kitchen" else None,
        "short_order": short_order if job_type == "kitchen" else None,
    }
    if job_type == "receipt" and tse_fields:
        out["tse"] = tse_fields
    if job_type == "receipt" and precuenta_disclaimer_enabled(tenant):
        out["precuenta_disclaimer"] = precuenta_disclaimer_text(tenant)
    return out


def format_printed_at(tenant: models.Tenant | None = None) -> str:
    """Local date+time for ticket header (kitchen stress: when was this printed?)."""
    from zoneinfo import ZoneInfo

    tz_name = (getattr(tenant, "timezone", None) or "").strip() or "UTC"
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone.utc
    return datetime.now(tz).strftime("%Y-%m-%d %H:%M")


def _inject_paper_settings(
    session: Session, tenant_id: int, body: dict[str, Any], *, job_type: str | None = None
) -> dict[str, Any]:
    tenant = session.get(models.Tenant, tenant_id)
    paper_mm = normalize_thermal_paper_mm(
        getattr(tenant, "thermal_paper_mm", None) if tenant else None
    )
    protocol = normalize_thermal_print_protocol(
        getattr(tenant, "thermal_print_protocol", None) if tenant else None
    )
    printed_at = format_printed_at(tenant)
    body.setdefault("paper_mm", paper_mm)
    body.setdefault("paper_columns", thermal_paper_columns(paper_mm))
    body.setdefault("print_protocol", protocol)
    layout = normalize_kitchen_ticket_layout(
        body.get("kitchen_layout")
        if body.get("kitchen_layout") is not None
        else (getattr(tenant, "kitchen_ticket_layout", None) if tenant else None)
    )
    if (job_type or "").strip().lower() == "kitchen":
        body["kitchen_layout"] = layout
    # Always stamp enqueue time so reprints/tests show when the slip was made.
    body["printed_at"] = printed_at
    compact_kitchen = (
        (job_type or "").strip().lower() == "kitchen" and layout == "compact"
    )
    plain = body.get("plain_text")
    if (
        not compact_kitchen
        and isinstance(plain, str)
        and plain.strip()
        and "Printed:" not in plain
    ):
        # Insert after first non-empty block of header lines when possible.
        parts = plain.replace("\r\n", "\n").split("\n")
        insert_at = 0
        for i, line in enumerate(parts):
            if line.strip():
                insert_at = i + 1
                # Prefer after title / order meta before item list (first blank after content).
                if line.startswith("Customer:") or line.startswith("Table:") or line.startswith(
                    "Order #"
                ):
                    insert_at = i + 1
                    break
        parts.insert(insert_at, f"Printed: {printed_at}")
        body["plain_text"] = "\n".join(parts)
    return body


def create_job(
    session: Session,
    *,
    tenant_id: int,
    user_id: int | None,
    job_type: str,
    order_id: int | None = None,
    printer_role: str | None = None,
    payload: dict[str, Any] | None = None,
) -> models.PrintJob:
    jt = (job_type or "").strip().lower()
    if jt not in JOB_TYPES:
        raise HTTPException(status_code=400, detail="job_type must be kitchen or receipt")

    order: models.Order | None = None
    if order_id is not None:
        order = session.get(models.Order, order_id)
        if order is None or order.tenant_id != tenant_id:
            raise HTTPException(status_code=404, detail="Order not found")

    role = (printer_role or "").strip().lower() or _default_role(jt)
    if role not in PRINTER_ROLES:
        # Allow custom station names later; keep common roles validated lightly.
        role = role[:32] or _default_role(jt)

    body = dict(payload or {})
    if order is not None and not body.get("plain_text"):
        built = _build_order_payload(session, order, jt, printer_role=role)
        for k, v in built.items():
            body.setdefault(k, v)

    if not body.get("plain_text") and not body.get("lines"):
        raise HTTPException(
            status_code=400,
            detail="Provide order_id or payload with plain_text/lines",
        )

    from sqlalchemy import func

    pending_count = session.exec(
        select(func.count())
        .select_from(models.PrintJob)
        .where(
            models.PrintJob.tenant_id == tenant_id,
            models.PrintJob.status == "pending",
        )
    ).one()
    if int(pending_count or 0) >= MAX_PENDING_JOBS_PER_TENANT:
        raise HTTPException(
            status_code=429,
            detail=(
                f"Too many pending print jobs (max {MAX_PENDING_JOBS_PER_TENANT}). "
                "Wait for the LAN agent to drain the queue."
            ),
        )

    _inject_paper_settings(session, tenant_id, body, job_type=jt)
    job = models.PrintJob(
        tenant_id=tenant_id,
        job_type=jt,
        printer_role=role[:32],
        status="pending",
        order_id=order.id if order else None,
        payload=body,
        created_by_user_id=user_id,
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def create_test_job(
    session: Session,
    *,
    tenant_id: int,
    user_id: int | None,
    printer_role: str,
) -> models.PrintJob:
    """Sample ticket so staff can verify kitchen / bar / receipt printers."""
    role = (printer_role or "").strip().lower()
    if role not in PRINTER_ROLES:
        raise HTTPException(
            status_code=400,
            detail="printer_role must be kitchen, bar, or receipt",
        )
    jt = "receipt" if role == "receipt" else "kitchen"
    tenant = session.get(models.Tenant, tenant_id)
    paper_mm = normalize_thermal_paper_mm(
        getattr(tenant, "thermal_paper_mm", None) if tenant else None
    )
    width = thermal_paper_columns(paper_mm)
    business = (tenant.name or "Satisfecho").strip() if tenant else "Satisfecho"
    title = {"kitchen": "KITCHEN TEST", "bar": "BAR TEST", "receipt": "RECEIPT TEST"}[role]
    lines = [
        {"name": "Test item A", "quantity": 1, "price_cents": 350, "notes": "sample"},
        {"name": "Test item B", "quantity": 2, "price_cents": 250, "notes": None},
    ]
    total = sum(int(ln["quantity"]) * int(ln["price_cents"]) for ln in lines)
    sep = "-" * width
    printed_at = format_printed_at(tenant)
    compact = jt == "kitchen" and kitchen_ticket_layout_is_compact(tenant)
    station = kitchen_station_label(role, test=True)
    short_order = short_kitchen_order_number(None)
    if compact:
        title = station
        plain = "\n".join(
            build_compact_kitchen_plain_lines(
                station=station,
                printed_at=printed_at,
                place="TEST",
                short_order=short_order,
                lines=lines,
                width=width,
            )
        )
    else:
        plain = "\n".join(
            [
                business,
                title,
                f"Paper: {paper_mm} mm ({width} cols)",
                f"Printed: {printed_at}",
                sep,
                "1x Test item A",
                "2x Test item B",
                sep,
                _pad_columns("TOTAL", _fmt_money(total), width) if role == "receipt" else "END TEST",
                "",
            ]
        )
    payload: dict[str, Any] = {
        "title": title,
        "business_name": None if compact else business,
        "table_name": "TEST",
        "customer_name": None if compact else "Print test",
        "order_id": None,
        "lines": lines,
        "total_cents": total,
        "plain_text": plain,
        "paper_mm": paper_mm,
        "paper_columns": width,
        "printed_at": printed_at,
        "kitchen_layout": "compact" if compact else "classic",
        "station_label": station if jt == "kitchen" else None,
        "place_label": "TEST" if jt == "kitchen" else None,
        "short_order": short_order if jt == "kitchen" else None,
        "is_test_print": True,
    }
    return create_job(
        session,
        tenant_id=tenant_id,
        user_id=user_id,
        job_type=jt,
        printer_role=role,
        payload=payload,
    )


def list_jobs(
    session: Session,
    tenant_id: int,
    *,
    limit: int = 50,
    status: str | None = None,
) -> list[models.PrintJob]:
    q = select(models.PrintJob).where(models.PrintJob.tenant_id == tenant_id)
    if status:
        st = status.strip().lower()
        if st not in JOB_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid status filter")
        q = q.where(models.PrintJob.status == st)
    q = q.order_by(models.PrintJob.created_at.desc()).limit(min(max(limit, 1), 200))
    return list(session.exec(q).all())


def claim_pending_jobs(
    session: Session,
    agent: models.PrintAgent,
    *,
    limit: int = 10,
) -> list[models.PrintJob]:
    touch_agent(session, agent)
    rows = list(
        session.exec(
            select(models.PrintJob)
            .where(
                models.PrintJob.tenant_id == agent.tenant_id,
                models.PrintJob.status == "pending",
            )
            .order_by(models.PrintJob.created_at.asc())
            .limit(min(max(limit, 1), 50))
        ).all()
    )
    now = _now()
    claimed: list[models.PrintJob] = []
    for job in rows:
        job.status = "claimed"
        job.claimed_by_agent_id = agent.id
        job.claimed_at = now
        session.add(job)
        claimed.append(job)
    if claimed:
        session.commit()
        for job in claimed:
            session.refresh(job)
    return claimed


def complete_job(
    session: Session,
    agent: models.PrintAgent,
    job_id: int,
    *,
    status: str,
    error_message: str | None = None,
) -> models.PrintJob:
    st = (status or "").strip().lower()
    if st not in ("done", "failed"):
        raise HTTPException(status_code=400, detail="status must be done or failed")
    job = session.get(models.PrintJob, job_id)
    if job is None or job.tenant_id != agent.tenant_id:
        raise HTTPException(status_code=404, detail="Print job not found")
    if job.claimed_by_agent_id not in (None, agent.id) and job.status == "claimed":
        raise HTTPException(status_code=403, detail="Job claimed by another agent")
    job.status = st
    job.completed_at = _now()
    job.claimed_by_agent_id = agent.id
    if st == "failed":
        job.error_message = (error_message or "print failed")[:500]
    else:
        job.error_message = None
    session.add(job)
    touch_agent(session, agent)
    session.refresh(job)
    return job
