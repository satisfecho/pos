"""Staff offline sale → online sync with idempotency (#319, #333, #590)."""

from __future__ import annotations

import hashlib
from datetime import date, datetime, timezone

from sqlmodel import Session, select

from app import models
from app.delivery_order_service import _add_order_items, _resolve_product_lines

TAKE_AWAY_TABLE_NAMES = ("take away", "home ordering", "takeaway", "take-away")
VALID_PAYMENT_INTENTS = frozenset({"cash", "card"})


def _is_take_away_table(table: models.Table | None) -> bool:
    if not table or not getattr(table, "name", None):
        return False
    return (table.name or "").strip().lower() in TAKE_AWAY_TABLE_NAMES


def _fingerprint_items(items: list[models.OrderItem]) -> list[models.OrderItem]:
    """Active lines used for conflict fingerprint (#590)."""
    out: list[models.OrderItem] = []
    for it in items:
        if getattr(it, "removed_by_customer", False):
            continue
        st = it.status
        st_val = st.value if hasattr(st, "value") else str(st)
        if st_val == models.OrderItemStatus.cancelled.value:
            continue
        out.append(it)
    return out


def compute_order_fingerprint(
    order: models.Order,
    items: list[models.OrderItem],
) -> str:
    """Stable short hash of unpaid-order line state for offline add-item conflict checks (#590).

    Canonical form (must match front/src/app/services/offline-order-fingerprint.ts):
    ``paid|id:qty:status|...`` sorted by the ``id:qty:status`` parts.
    """
    active = _fingerprint_items(items)
    parts = sorted(
        f"{it.id}:{it.quantity}:{it.status.value if hasattr(it.status, 'value') else it.status}"
        for it in active
        if it.id is not None
    )
    paid = "1" if order.paid_at else "0"
    canonical = f"{paid}|{'|'.join(parts)}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]


def _items_summary(items: list[models.OrderItem]) -> list[dict]:
    active = _fingerprint_items(items)
    return [
        {
            "id": it.id,
            "product_name": it.product_name,
            "quantity": it.quantity,
            "status": it.status.value if hasattr(it.status, "value") else str(it.status),
        }
        for it in sorted(active, key=lambda x: x.id or 0)
    ]


def add_items_to_open_order_offline(
    session: Session,
    *,
    tenant_id: int,
    user_id: int,
    idempotency_key: str,
    order_id: int,
    table_id: int,
    lines: list[dict],
    expected_fingerprint: str,
    force: bool = False,
) -> tuple[models.Order | None, dict]:
    """
    Sync staff add-item queued while offline onto an already-open order (#590).

    Idempotent on (tenant_id, idempotency_key) via OfflineOrderIdempotency.
    When ``force`` is false and the server fingerprint differs from
    ``expected_fingerprint``, returns conflict without mutating the order.
    Paid / cancelled / deleted orders always conflict (never apply).
    """
    key = (idempotency_key or "").strip()
    if not key or len(key) > 64:
        return None, {"status": "error", "detail": "invalid_idempotency_key"}

    expected = (expected_fingerprint or "").strip()
    if not expected or len(expected) > 64:
        return None, {"status": "error", "detail": "invalid_expected_fingerprint"}

    existing = session.exec(
        select(models.OfflineOrderIdempotency).where(
            models.OfflineOrderIdempotency.tenant_id == tenant_id,
            models.OfflineOrderIdempotency.idempotency_key == key,
        )
    ).first()
    if existing:
        order = session.get(models.Order, existing.order_id)
        if order and order.tenant_id == tenant_id and order.deleted_at is None:
            items = list(
                session.exec(
                    select(models.OrderItem).where(models.OrderItem.order_id == order.id)
                ).all()
            )
            return order, {
                "status": "duplicate",
                "order_id": order.id,
                "fingerprint": compute_order_fingerprint(order, items),
            }
        return None, {"status": "error", "detail": "idempotency_orphan"}

    order = session.get(models.Order, order_id)
    if not order or order.tenant_id != tenant_id or order.deleted_at is not None:
        return None, {"status": "error", "detail": "order_not_found"}

    table = session.get(models.Table, table_id)
    if not table or table.tenant_id != tenant_id:
        return None, {"status": "error", "detail": "table_not_found"}
    if order.table_id != table.id:
        return None, {"status": "error", "detail": "order_table_mismatch"}

    items = list(
        session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order.id)).all()
    )
    current_fp = compute_order_fingerprint(order, items)
    status_val = order.status.value if hasattr(order.status, "value") else str(order.status)

    if order.paid_at is not None or status_val in (
        models.OrderStatus.paid.value,
        models.OrderStatus.completed.value,
        models.OrderStatus.cancelled.value,
    ):
        return None, {
            "status": "conflict",
            "code": "order_not_open",
            "detail": "order_not_open",
            "order_id": order.id,
            "order_status": status_val,
            "paid": order.paid_at is not None,
            "current_fingerprint": current_fp,
            "items_summary": _items_summary(items),
        }

    if not force and current_fp != expected:
        return None, {
            "status": "conflict",
            "code": "order_changed",
            "detail": "order_changed",
            "order_id": order.id,
            "order_status": status_val,
            "paid": False,
            "current_fingerprint": current_fp,
            "expected_fingerprint": expected,
            "items_summary": _items_summary(items),
        }

    resolved_lines, err = _resolve_product_lines(session, tenant_id=tenant_id, lines=lines)
    if err:
        return None, err
    assert resolved_lines is not None

    order_date = order.created_at.date() if order.created_at else date.today()
    _add_order_items(
        session,
        order=order,
        tenant_id=tenant_id,
        resolved_lines=resolved_lines,
        order_date=order_date,
    )
    session.flush()

    all_items = list(
        session.exec(select(models.OrderItem).where(models.OrderItem.order_id == order.id)).all()
    )
    try:
        from app.main import recompute_order_status_preserving_payment

        recompute_order_status_preserving_payment(order, all_items)
    except Exception:
        pass

    now = datetime.now(timezone.utc)
    ledger = models.OfflineOrderIdempotency(
        tenant_id=tenant_id,
        idempotency_key=key,
        order_id=order.id,
        created_at=now,
    )
    session.add(ledger)
    session.add(order)
    session.commit()
    session.refresh(order)

    new_fp = compute_order_fingerprint(order, all_items)
    try:
        from app.main import publish_order_update

        publish_order_update(
            tenant_id,
            {
                "type": "items_added",
                "order_id": order.id,
                "table_name": table.name if table else "Unknown",
                "status": order.status.value if hasattr(order.status, "value") else str(order.status),
                "offline_sync": True,
                "offline_add_item": True,
                "forced": bool(force),
            },
            table_id=order.table_id,
        )
    except Exception:
        pass

    # Inventory for unpaid add-item follows online menu path (best-effort).
    try:
        tenant = session.get(models.Tenant, tenant_id)
        if tenant and getattr(tenant, "inventory_tracking_enabled", False):
            from app.inventory_service import deduct_inventory_for_order

            deduct_inventory_for_order(session, order, tenant)
            session.commit()
    except Exception:
        pass

    return order, {
        "status": "created" if not force else "forced",
        "order_id": order.id,
        "fingerprint": new_fp,
    }


def create_offline_cash_order(
    session: Session,
    *,
    tenant_id: int,
    user_id: int,
    idempotency_key: str,
    table_id: int,
    lines: list[dict],
    notes: str | None = None,
    customer_name: str | None = None,
    payment_intent: str = "cash",
    tip_amount_cents: int | None = None,
) -> tuple[models.Order | None, dict]:
    """
    Sync a staff sale queued while offline.

    payment_intent:
      - cash: paid cash order (idempotent); optional tip_amount_cents (#591).
      - card: unpaid order; collect card online after reconnect (no PAN/CVV stored).
        Tips are not allowed on the deferred-card offline path.

    Idempotent on (tenant_id, idempotency_key): replay returns the existing order.
    lines: [{"product_id": int, "quantity": int, "notes": str|None}].

    Fiscal / VeriFactu numbering is never allocated here — issue invoices online after pay.
    """
    key = (idempotency_key or "").strip()
    if not key or len(key) > 64:
        return None, {"status": "error", "detail": "invalid_idempotency_key"}

    intent = (payment_intent or "cash").strip().lower()
    if intent not in VALID_PAYMENT_INTENTS:
        return None, {"status": "error", "detail": "invalid_payment_intent"}

    tip_amt = 0
    if tip_amount_cents is not None:
        try:
            tip_amt = int(tip_amount_cents)
        except (TypeError, ValueError):
            return None, {"status": "error", "detail": "invalid_tip_amount_cents"}
        if tip_amt < 0:
            return None, {"status": "error", "detail": "invalid_tip_amount_cents"}
        if tip_amt > 100_000_000:
            return None, {"status": "error", "detail": "tip_amount_cents_too_large"}
    if tip_amt > 0 and intent == "card":
        return None, {"status": "error", "detail": "tip_not_allowed_for_card"}

    existing = session.exec(
        select(models.OfflineOrderIdempotency).where(
            models.OfflineOrderIdempotency.tenant_id == tenant_id,
            models.OfflineOrderIdempotency.idempotency_key == key,
        )
    ).first()
    if existing:
        order = session.get(models.Order, existing.order_id)
        if order and order.tenant_id == tenant_id and order.deleted_at is None:
            return order, {
                "status": "duplicate",
                "order_id": order.id,
                "payment_intent": intent,
                "needs_payment": order.paid_at is None,
                "tip_amount_cents": int(order.tip_amount_cents or 0) or None,
            }
        return None, {"status": "error", "detail": "idempotency_orphan"}

    table = session.get(models.Table, table_id)
    if not table or table.tenant_id != tenant_id:
        return None, {"status": "error", "detail": "table_not_found"}

    # Prefer take-away; allow any tenant table that is active (staff may cash-out a walk-in).
    if not _is_take_away_table(table) and not table.is_active:
        return None, {"status": "error", "detail": "table_not_active"}

    resolved_lines, err = _resolve_product_lines(session, tenant_id=tenant_id, lines=lines)
    if err:
        return None, err
    assert resolved_lines is not None

    now = datetime.now(timezone.utc)
    note_parts: list[str] = []
    if intent == "card":
        note_parts.append("[offline-card-intent] Collect card payment online after sync.")
    if (notes or "").strip():
        note_parts.append((notes or "").strip())
    combined_notes = " ".join(note_parts) or None

    if intent == "cash":
        order = models.Order(
            table_id=table.id,
            tenant_id=tenant_id,
            status=models.OrderStatus.paid,
            session_id=None,
            customer_name=(customer_name or "").strip() or None,
            notes=combined_notes,
            paid_at=now,
            paid_by_user_id=user_id,
            payment_method="cash",
            tip_amount_cents=tip_amt if tip_amt else None,
            tip_percent_applied=None,
            created_at=now,
        )
    else:
        # Deferred card: open unpaid ticket; no Stripe/Revolut intent offline (#333).
        order = models.Order(
            table_id=table.id,
            tenant_id=tenant_id,
            status=models.OrderStatus.pending,
            session_id=None,
            customer_name=(customer_name or "").strip() or None,
            notes=combined_notes,
            paid_at=None,
            paid_by_user_id=None,
            payment_method=None,
            created_at=now,
        )
    session.add(order)
    session.flush()

    order_date = order.created_at.date() if order.created_at else date.today()
    _add_order_items(
        session,
        order=order,
        tenant_id=tenant_id,
        resolved_lines=resolved_lines,
        order_date=order_date,
    )
    session.flush()

    items = session.exec(
        select(models.OrderItem).where(models.OrderItem.order_id == order.id)
    ).all()
    if intent == "cash":
        for item in items:
            if item.status != models.OrderItemStatus.cancelled:
                item.status = models.OrderItemStatus.delivered
                item.status_updated_at = now
                item.delivered_by_user_id = user_id
                session.add(item)
        # Cash takeaway is paid and fully delivered → completed (leaves Active Orders #345).
        order.status = models.OrderStatus.completed
        # Do not leave a paid order as the table's active open ticket.
        if table.active_order_id is None or table.active_order_id == order.id:
            table.active_order_id = None
            session.add(table)
    else:
        # Keep unpaid deferred-card order findable on the take-away table.
        table.active_order_id = order.id
        session.add(table)

    ledger = models.OfflineOrderIdempotency(
        tenant_id=tenant_id,
        idempotency_key=key,
        order_id=order.id,
        created_at=now,
    )
    session.add(ledger)
    session.add(order)

    if intent == "cash":
        # Attribute tip like online mark-paid when a waiter is assigned (#591).
        if tip_amt > 0:
            try:
                from app.main import _effective_waiter_for_tip

                order.tip_attributed_user_id = _effective_waiter_for_tip(session, order)
            except Exception:
                order.tip_attributed_user_id = None
            session.add(order)

        # Audit leg so offline cash matches online mark-paid / split-bill ledger (#318).
        # Pass tip so due (include_tip) and leg tip_amount_cents cover cash tip (#591).
        try:
            from app.order_payment_service import ensure_full_payment_leg

            ensure_full_payment_leg(
                session,
                order=order,
                payment_method="cash",
                paid_by_user_id=user_id,
                tip_amount_cents=tip_amt if tip_amt else None,
            )
        except Exception:
            pass

    session.commit()
    session.refresh(order)

    try:
        from app.main import publish_order_update

        event_type = "order_paid" if intent == "cash" else "order_created"
        publish_order_update(
            tenant_id,
            {
                "type": event_type,
                "order_id": order.id,
                "table_name": table.name if table else "Unknown",
                "payment_method": "cash" if intent == "cash" else None,
                "payment_intent": intent,
                "offline_sync": True,
                "needs_payment": intent == "card",
            },
            table_id=order.table_id,
        )
    except Exception:
        pass

    if intent == "cash":
        # German TSE: auto-sign sale on offline-cash sync when tenant TSE is enabled (#316 / #331).
        # Deferred card: sign only after online mark-paid (never while unpaid).
        try:
            from app.tse_service import maybe_sign_sale_after_paid

            maybe_sign_sale_after_paid(session, order)
            session.refresh(order)
        except Exception:
            pass

        try:
            tenant = session.get(models.Tenant, tenant_id)
            if tenant and getattr(tenant, "inventory_tracking_enabled", False):
                from app.inventory_service import deduct_inventory_for_order

                deduct_inventory_for_order(session, order, tenant)
                session.commit()
        except Exception:
            pass

    return order, {
        "status": "created",
        "order_id": order.id,
        "payment_intent": intent,
        "needs_payment": intent == "card",
        "tip_amount_cents": tip_amt if tip_amt else None,
    }
