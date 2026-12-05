"""Allowlisted MCP tools for tenant Claude integrations (#494)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlmodel import Session, select

from . import models
from . import mcp_service as mcp_svc
from .order_discounts import order_level_discount_cents
from .reports_routes import _build_report_payload

READ_TOOLS: dict[str, dict[str, Any]] = {
    "get_daily_totals": {
        "description": "Daily sales totals and summary for a date range (paid/completed orders).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string", "description": "YYYY-MM-DD (default: today)"},
                "to_date": {"type": "string", "description": "YYYY-MM-DD (default: today)"},
            },
        },
    },
    "get_payment_method_breakdown": {
        "description": "Revenue breakdown by payment method for a date range.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
            },
        },
    },
    "get_tips": {
        "description": "Tip totals by day and waiter for a date range.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
            },
        },
    },
    "get_exceptions": {
        "description": "Recent order-change audit events (mark paid, unmark, deletes, edits).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
        },
    },
    "get_discounts": {
        "description": "Orders/items with discounts or loyalty redemptions in a date range.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
        },
    },
    "get_unpaid_bills": {
        "description": "Open unpaid orders (bills) for this tenant.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
        },
    },
    "get_open_tables": {
        "description": "Tables with active/open orders or occupied status.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    "get_order_change_events": {
        "description": "Order change audit events (same source as reports audit).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "integer"},
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
        },
    },
    "get_reports_by_category": {
        "description": "Sales report grouped by product category.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
            },
        },
    },
    "get_reports_by_product": {
        "description": "Sales report grouped by product.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
            },
        },
    },
    "get_reports_by_waiter": {
        "description": "Sales report grouped by waiter.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
            },
        },
    },
    "get_ticket_times": {
        "description": "Kitchen ticket timing samples (created → ready/completed) for a date range.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_date": {"type": "string"},
                "to_date": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
        },
    },
}

WRITE_TOOLS: dict[str, dict[str, Any]] = {
    "list_products": {
        "description": "List tenant products (id, name, price, availability) for menu edits.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional name filter"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200},
            },
        },
    },
    "update_product": {
        "description": "Update a tenant product name, price_cents, and/or active (TenantProduct.is_active when linked).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer"},
                "name": {"type": "string"},
                "price_cents": {"type": "integer", "minimum": 0},
                "active": {"type": "boolean"},
            },
            "required": ["product_id"],
        },
    },
}


def tools_for_scope(scope: str) -> list[dict[str, Any]]:
    """Return allowlisted tool descriptors for a key scope.

    ``mcp:write_menu`` includes all read tools (write implies read) so owners
    can use one key for Claude when they need both (#495).
    """
    catalog: dict[str, dict[str, Any]] = {}
    if scope == mcp_svc.SCOPE_READ:
        catalog = dict(READ_TOOLS)
    elif scope == mcp_svc.SCOPE_WRITE_MENU:
        catalog = {**READ_TOOLS, **WRITE_TOOLS}
    out: list[dict[str, Any]] = []
    for name, meta in catalog.items():
        out.append(
            {
                "name": name,
                "description": meta["description"],
                "inputSchema": meta["inputSchema"],
            }
        )
    return out


def _date_range(arguments: dict[str, Any] | None) -> tuple[date, date]:
    args = arguments or {}
    today = datetime.now(timezone.utc).date()
    from_d = mcp_svc.parse_date_arg(args.get("from_date"), default=today)
    to_d = mcp_svc.parse_date_arg(args.get("to_date"), default=from_d)
    if to_d < from_d:
        raise HTTPException(status_code=400, detail="to_date must be >= from_date")
    if (to_d - from_d).days > 92:
        raise HTTPException(status_code=400, detail="Date range max 93 days")
    return from_d, to_d


def _limit(arguments: dict[str, Any] | None, default: int = 50, max_n: int = 100) -> int:
    args = arguments or {}
    try:
        n = int(args.get("limit", default))
    except (TypeError, ValueError):
        n = default
    return max(1, min(n, max_n))


def _report(session: Session, tenant_id: int, arguments: dict[str, Any] | None) -> dict:
    from_d, to_d = _date_range(arguments)
    return _build_report_payload(tenant_id, session, from_d, to_d)


def _dt_bounds(from_d: date, to_d: date) -> tuple[datetime, datetime]:
    start = datetime(from_d.year, from_d.month, from_d.day, tzinfo=timezone.utc)
    end = datetime(to_d.year, to_d.month, to_d.day, tzinfo=timezone.utc) + timedelta(days=1)
    return start, end


def call_tool(
    session: Session,
    *,
    tenant_id: int,
    scope: str,
    tool_name: str,
    arguments: dict[str, Any] | None,
) -> Any:
    allowed = {t["name"] for t in tools_for_scope(scope)}
    if tool_name not in allowed:
        raise HTTPException(
            status_code=403,
            detail=f"Tool '{tool_name}' not allowed for scope {scope}",
        )
    args = arguments or {}

    if tool_name == "get_daily_totals":
        data = _report(session, tenant_id, args)
        return {
            "summary": data.get("summary"),
            "daily": data.get("summary", {}).get("daily")
            or data.get("daily")
            or data.get("by_day"),
            "reservations": data.get("reservations"),
        }

    if tool_name == "get_payment_method_breakdown":
        data = _report(session, tenant_id, args)
        return {
            "by_payment_method": data.get("by_payment_method"),
            "by_payment_method_daily": data.get("by_payment_method_daily"),
        }

    if tool_name == "get_tips":
        data = _report(session, tenant_id, args)
        summary = data.get("summary") or {}
        return {
            "total_tips_cents": summary.get("total_tips_cents"),
            "tips_by_day": [
                {"date": d.get("date"), "tips_cents": d.get("tips_cents", 0)}
                for d in (summary.get("daily") or [])
                if isinstance(d, dict)
            ],
            "by_waiter": [
                {
                    "waiter": w.get("waiter_name") or w.get("waiter") or w.get("name"),
                    "tips_cents": w.get("tips_cents", 0),
                }
                for w in (data.get("by_waiter") or [])
                if isinstance(w, dict)
            ],
        }

    if tool_name in ("get_exceptions", "get_order_change_events"):
        from_d, to_d = _date_range(args)
        start, end = _dt_bounds(from_d, to_d)
        limit = _limit(args)
        stmt = select(models.OrderChangeEvent).where(
            models.OrderChangeEvent.tenant_id == tenant_id,
            models.OrderChangeEvent.created_at >= start,
            models.OrderChangeEvent.created_at < end,
        )
        order_id = args.get("order_id")
        if order_id is not None:
            try:
                stmt = stmt.where(models.OrderChangeEvent.order_id == int(order_id))
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="order_id must be an integer")
        stmt = stmt.order_by(models.OrderChangeEvent.created_at.desc()).limit(limit)
        events = list(session.exec(stmt).all())
        return {
            "events": [
                {
                    "id": e.id,
                    "order_id": e.order_id,
                    "action": e.action,
                    "summary": e.summary,
                    "actor_user_id": e.actor_user_id,
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in events
            ],
            "count": len(events),
        }

    if tool_name == "get_discounts":
        from_d, to_d = _date_range(args)
        start, end = _dt_bounds(from_d, to_d)
        limit = _limit(args)
        orders = session.exec(
            select(models.Order)
            .where(
                models.Order.tenant_id == tenant_id,
                models.Order.deleted_at.is_(None),
                models.Order.created_at >= start,
                models.Order.created_at < end,
            )
            .order_by(models.Order.created_at.desc())
            .limit(500)
        ).all()
        rows: list[dict[str, Any]] = []
        for order in orders:
            items = session.exec(
                select(models.OrderItem).where(models.OrderItem.order_id == order.id)
            ).all()
            item_disc = sum(int(getattr(i, "discount_cents", 0) or 0) for i in items)
            order_disc = order_level_discount_cents(order)
            if item_disc <= 0 and order_disc <= 0:
                continue
            rows.append(
                {
                    "order_id": order.id,
                    "created_at": order.created_at.isoformat() if order.created_at else None,
                    "item_discount_cents": item_disc,
                    "order_discount_cents": order_disc,
                    "loyalty_discount_cents": int(getattr(order, "loyalty_discount_cents", 0) or 0),
                }
            )
            if len(rows) >= limit:
                break
        return {"discounts": rows, "count": len(rows)}

    if tool_name == "get_unpaid_bills":
        limit = _limit(args)
        unpaid_statuses = (
            models.OrderStatus.pending,
            models.OrderStatus.preparing,
            models.OrderStatus.ready,
            models.OrderStatus.partially_delivered,
            models.OrderStatus.completed,
        )
        orders = session.exec(
            select(models.Order)
            .where(
                models.Order.tenant_id == tenant_id,
                models.Order.deleted_at.is_(None),
                models.Order.paid_at.is_(None),
                models.Order.status.in_(unpaid_statuses),
            )
            .order_by(models.Order.created_at.desc())
            .limit(limit)
        ).all()
        return {
            "orders": [
                {
                    "id": o.id,
                    "table_id": o.table_id,
                    "status": o.status.value if hasattr(o.status, "value") else str(o.status),
                    "customer_name": o.customer_name,
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                    "bill_requested_at": (
                        o.bill_requested_at.isoformat()
                        if getattr(o, "bill_requested_at", None)
                        else None
                    ),
                }
                for o in orders
            ],
            "count": len(orders),
        }

    if tool_name == "get_open_tables":
        tables = session.exec(
            select(models.Table).where(models.Table.tenant_id == tenant_id)
        ).all()
        in_flight = (
            models.OrderStatus.pending,
            models.OrderStatus.preparing,
            models.OrderStatus.ready,
            models.OrderStatus.partially_delivered,
            models.OrderStatus.completed,
        )
        out: list[dict[str, Any]] = []
        for table in tables:
            active = None
            if table.active_order_id:
                cand = session.get(models.Order, table.active_order_id)
                if (
                    cand
                    and cand.tenant_id == tenant_id
                    and cand.deleted_at is None
                    and cand.status in in_flight
                ):
                    active = cand
            if active is None and not table.is_active:
                continue
            out.append(
                {
                    "id": table.id,
                    "name": table.name,
                    "is_active": table.is_active,
                    "active_order_id": active.id if active else table.active_order_id,
                    "order_status": (
                        active.status.value
                        if active and hasattr(active.status, "value")
                        else (str(active.status) if active else None)
                    ),
                    "paid_at": active.paid_at.isoformat() if active and active.paid_at else None,
                }
            )
        return {"tables": out, "count": len(out)}

    if tool_name == "get_reports_by_category":
        data = _report(session, tenant_id, args)
        return {"by_category": data.get("by_category")}

    if tool_name == "get_reports_by_product":
        data = _report(session, tenant_id, args)
        return {"by_product": data.get("by_product")}

    if tool_name == "get_reports_by_waiter":
        data = _report(session, tenant_id, args)
        return {"by_waiter": data.get("by_waiter")}

    if tool_name == "get_ticket_times":
        from_d, to_d = _date_range(args)
        start, end = _dt_bounds(from_d, to_d)
        limit = _limit(args)
        orders = session.exec(
            select(models.Order)
            .where(
                models.Order.tenant_id == tenant_id,
                models.Order.deleted_at.is_(None),
                models.Order.created_at >= start,
                models.Order.created_at < end,
                models.Order.status.in_(
                    (
                        models.OrderStatus.ready,
                        models.OrderStatus.completed,
                        models.OrderStatus.paid,
                    )
                ),
            )
            .order_by(models.Order.created_at.desc())
            .limit(limit)
        ).all()
        rows = []
        for o in orders:
            created = o.created_at
            done = getattr(o, "status_updated_at", None) or o.paid_at
            seconds = None
            if created and done:
                c = created if created.tzinfo else created.replace(tzinfo=timezone.utc)
                d = done if done.tzinfo else done.replace(tzinfo=timezone.utc)
                seconds = max(0, int((d - c).total_seconds()))
            rows.append(
                {
                    "order_id": o.id,
                    "table_id": o.table_id,
                    "status": o.status.value if hasattr(o.status, "value") else str(o.status),
                    "created_at": created.isoformat() if created else None,
                    "elapsed_seconds": seconds,
                }
            )
        return {"tickets": rows, "count": len(rows)}

    if tool_name == "list_products":
        limit = _limit(args, default=100, max_n=200)
        q = (str(args.get("query") or "")).strip().lower()
        products = session.exec(
            select(models.Product)
            .where(models.Product.tenant_id == tenant_id)
            .order_by(models.Product.name)
            .limit(500)
        ).all()
        rows = []
        for p in products:
            if q and q not in (p.name or "").lower():
                continue
            tp = session.exec(
                select(models.TenantProduct).where(
                    models.TenantProduct.tenant_id == tenant_id,
                    models.TenantProduct.product_id == p.id,
                )
            ).first()
            rows.append(
                {
                    "product_id": p.id,
                    "name": p.name,
                    "price_cents": p.price_cents,
                    "category": p.category,
                    "active": True if tp is None else bool(tp.is_active),
                    "tenant_product_id": tp.id if tp else None,
                }
            )
            if len(rows) >= limit:
                break
        return {"products": rows, "count": len(rows)}

    if tool_name == "update_product":
        try:
            product_id = int(args.get("product_id"))
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="product_id required")
        product = session.exec(
            select(models.Product).where(
                models.Product.id == product_id,
                models.Product.tenant_id == tenant_id,
            )
        ).first()
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        changed: dict[str, Any] = {"product_id": product.id}
        if "name" in args and args["name"] is not None:
            product.name = str(args["name"]).strip()[:200] or product.name
            changed["name"] = product.name
        if "price_cents" in args and args["price_cents"] is not None:
            try:
                pc = int(args["price_cents"])
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="price_cents must be an integer")
            if pc < 0:
                raise HTTPException(status_code=400, detail="price_cents must be >= 0")
            product.price_cents = pc
            changed["price_cents"] = pc
        tp = session.exec(
            select(models.TenantProduct).where(
                models.TenantProduct.tenant_id == tenant_id,
                models.TenantProduct.product_id == product.id,
            )
        ).first()
        if tp is not None:
            if "name" in changed:
                if hasattr(tp, "name") and tp.name is not None:
                    tp.name = changed["name"]
            if "price_cents" in changed:
                tp.price_cents = changed["price_cents"]
            if "active" in args and args["active"] is not None:
                tp.is_active = bool(args["active"])
                changed["active"] = tp.is_active
                session.add(tp)
        elif "active" in args and args["active"] is not None:
            # Legacy Product has no is_active; use availability window
            if bool(args["active"]):
                product.available_from = None
                product.available_until = None
                changed["active"] = True
            else:
                yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)
                product.available_until = yesterday
                changed["active"] = False
        session.add(product)
        session.commit()
        session.refresh(product)
        return {"updated": changed}

    raise HTTPException(status_code=404, detail=f"Unknown tool {tool_name}")
